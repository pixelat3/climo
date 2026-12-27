"""Persistent refresh scheduler and data coordinator for Climo."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_API_KEY,
    CONF_PROVIDER,
    CONF_SCAN_INTERVAL,
    DEFAULT_REFRESH_INTERVAL,
    DOMAIN,
    MAX_BACKOFF,
    STORAGE_VERSION,
)
from .models import WeatherData
from .providers import (
    ProviderRateLimitError,
    create_provider,
    get_provider_metadata,
)
from .providers.errors import ProviderError
from .providers.util import redact_secrets

_LOGGER = logging.getLogger(__name__)


class ManualRefreshError(Exception):
    """Base error raised by a confirmed manual refresh."""


class ManualRefreshInProgressError(ManualRefreshError):
    """Raised when a refresh is already running."""


class ManualRefreshBlockedError(ManualRefreshError):
    """Raised when backoff or quota protection blocks a manual refresh."""

    def __init__(self, reason: str) -> None:
        """Initialize the blocked-refresh error."""
        super().__init__(reason)
        self.reason = reason


class ManualRefreshFailedError(ManualRefreshError):
    """Raised when the provider request fails during a manual refresh."""

    def __init__(self, message: str) -> None:
        """Initialize the failed-refresh error."""
        super().__init__(message)
        self.message = message


def _parse_dt(value: Any) -> datetime | None:
    """Parse a stored ISO timestamp."""
    if not value:
        return None
    if isinstance(value, datetime):
        return dt_util.as_utc(value)
    parsed = dt_util.parse_datetime(str(value))
    if parsed is None:
        return None
    return dt_util.as_utc(parsed)


def _dump_dt(value: datetime | None) -> str | None:
    """Serialize a timestamp for Store."""
    if value is None:
        return None
    return dt_util.as_utc(value).isoformat()


class ClimoCoordinator(DataUpdateCoordinator[WeatherData | None]):
    """Coordinate weather refreshes without Home Assistant auto-polling."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=None,
        )
        self.entry = entry
        self.store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._lock = asyncio.Lock()
        self._unsub_schedule: CALLBACK_TYPE | None = None
        self._initialized = False
        self.provider_id = str(entry.data[CONF_PROVIDER])
        self.configured_interval_minutes = int(
            entry.options.get(
                CONF_SCAN_INTERVAL,
                entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_REFRESH_INTERVAL),
            )
        )
        metadata = get_provider_metadata(self.provider_id)
        self.effective_interval_minutes = max(
            self.configured_interval_minutes, metadata.min_safe_interval_minutes
        )
        self.last_request_at: datetime | None = None
        self.last_success_at: datetime | None = None
        self.last_failure_at: datetime | None = None
        self.next_eligible_at: datetime | None = None
        self.backoff_until: datetime | None = None
        self.total_requests = 0
        self.requests_current_hour = 0
        self.requests_current_day = 0
        self.requests_current_month = 0
        self.records_current_day = 0
        self.hour_bucket: str | None = None
        self.day_bucket: str | None = None
        self.month_bucket: str | None = None
        self.provider_rate_limit: dict[str, Any] = {}
        self.last_error: str | None = None
        self.delay_reason: str | None = None
        self.consecutive_failures = 0
        self.provider_cache: dict[str, Any] = {}
        self.last_request_count = 0

    @property
    def metadata(self):
        """Return metadata for the active provider."""
        return get_provider_metadata(self.provider_id)

    async def async_initialize(self) -> None:
        """Load persisted state and schedule or perform at most one refresh."""
        stored = await self.store.async_load() or {}
        self._restore_state(stored)
        stored_provider = stored.get("provider")
        if stored_provider and stored_provider != self.provider_id:
            self.data = None
            self.provider_cache = {}
            self.last_request_at = None
            self.next_eligible_at = None
            self.backoff_until = None
            self.last_error = None
            self.delay_reason = None
            self.consecutive_failures = 0
        self._recalculate_interval()
        now = dt_util.utcnow()
        self._roll_usage_buckets(now)

        cached = stored.get("cached_weather")
        if cached and stored_provider == self.provider_id:
            try:
                self.data = WeatherData.from_dict(cached)
                self.async_set_updated_data(self.data)
            except KeyError, TypeError, ValueError:
                _LOGGER.debug("Ignoring unreadable cached weather data")

        if self._should_wait(now):
            self._schedule_next()
            self._initialized = True
            return

        await self.async_refresh_scheduled()
        self._initialized = True

    async def async_refresh_scheduled(self) -> None:
        """Refresh once if eligible, then schedule the next point in time."""
        async with self._lock:
            now = dt_util.utcnow()
            self._roll_usage_buckets(now)
            if self._should_wait(now):
                self._schedule_next()
                await self._async_save_state()
                return
            delay_reason = self._quota_delay_reason()
            if delay_reason:
                self.delay_reason = delay_reason
                self.next_eligible_at = self._next_quota_reset(now)
                self._schedule_next()
                await self._async_save_state()
                self.async_update_listeners()
                return
            await self._async_perform_refresh()
            self._schedule_next()

    async def async_manual_refresh(self) -> None:
        """Perform exactly one confirmed refresh cycle.

        Manual refresh bypasses the normal interval wait so the user can update
        weather immediately. It still respects the refresh lock, active backoff,
        HTTP 429 cooldowns, and provider quota protection. If a refresh is
        already running, this method does not queue a second API call.
        """
        if self._lock.locked():
            raise ManualRefreshInProgressError
        async with self._lock:
            now = dt_util.utcnow()
            self._roll_usage_buckets(now)
            if self.backoff_until and now < self.backoff_until:
                self.delay_reason = "backoff"
                await self._async_save_state()
                self.async_update_listeners()
                raise ManualRefreshBlockedError("backoff")
            delay_reason = self._quota_delay_reason()
            if delay_reason:
                self.delay_reason = delay_reason
                await self._async_save_state()
                self.async_update_listeners()
                raise ManualRefreshBlockedError(delay_reason)
            try:
                await self._async_perform_refresh()
            except UpdateFailed as err:
                self._schedule_next()
                raise ManualRefreshFailedError(self._redact_message(str(err))) from err
            self._schedule_next()
            if self.last_error:
                raise ManualRefreshFailedError(self._redact_message(self.last_error))

    async def async_handle_interval_change(self, interval_minutes: int) -> None:
        """Recalculate the next eligible time after an interval change."""
        self.configured_interval_minutes = interval_minutes
        self._recalculate_interval()
        if self.last_request_at is not None:
            self.next_eligible_at = self.last_request_at + timedelta(
                minutes=self.effective_interval_minutes
            )
        self.delay_reason = None
        await self._async_save_state()
        self._schedule_next()
        self.async_update_listeners()

    async def async_shutdown_scheduler(self) -> None:
        """Cancel the point-in-time listener and persist state."""
        self._cancel_schedule()
        await self._async_save_state()
        await super().async_shutdown()

    async def _async_update_data(self) -> WeatherData | None:
        """Handle coordinator refresh requests without overlapping calls."""
        async with self._lock:
            now = dt_util.utcnow()
            if self._should_wait(now):
                return self.data
            delay_reason = self._quota_delay_reason()
            if delay_reason:
                self.delay_reason = delay_reason
                return self.data
            await self._async_perform_refresh()
            self._schedule_next()
            return self.data

    async def _async_perform_refresh(self) -> None:
        """Fetch provider data, preserving cache on failure."""
        now = dt_util.utcnow()
        self.last_request_at = now
        self.delay_reason = None
        await self._async_save_state()

        latitude = self.hass.config.latitude
        longitude = self.hass.config.longitude
        provider = create_provider(
            self.hass,
            self.provider_id,
            api_key=self.entry.data.get(CONF_API_KEY),
            latitude=latitude,
            longitude=longitude,
            provider_cache=self.provider_cache,
        )
        try:
            result = await provider.async_fetch()
        except ProviderRateLimitError as err:
            await self._async_handle_failure(str(err), retry_after=err.retry_after)
            if self.data is None:
                raise UpdateFailed(str(err)) from err
            return
        except ProviderError as err:
            await self._async_handle_failure(str(err))
            if self.data is None:
                raise UpdateFailed(str(err)) from err
            return
        except Exception as err:
            await self._async_handle_failure("Unexpected provider error")
            if self.data is None:
                raise UpdateFailed("Unexpected provider error") from err
            return

        self.provider_cache = dict(result.provider_cache)
        self.last_request_count = result.request_count
        self._increment_usage(result.request_count, result.record_cost)
        self.provider_rate_limit = result.rate_limit.to_dict()
        self.data = result.weather
        self.last_success_at = dt_util.utcnow()
        self.last_error = None
        self.consecutive_failures = 0
        self.backoff_until = None
        self.next_eligible_at = self.last_request_at + timedelta(
            minutes=self.effective_interval_minutes
        )
        self.async_set_updated_data(self.data)
        await self._async_save_state()

    async def _async_handle_failure(
        self, message: str, retry_after: float | None = None
    ) -> None:
        """Record a failed refresh and apply backoff."""
        self.last_failure_at = dt_util.utcnow()
        self.last_error = self._redact_message(message)
        self.consecutive_failures += 1
        backoff_seconds = min(
            MAX_BACKOFF.total_seconds(),
            (2 ** min(self.consecutive_failures, 6)) * 30,
        )
        if retry_after is not None:
            backoff_seconds = max(backoff_seconds, retry_after)
        self.backoff_until = self.last_failure_at + timedelta(seconds=backoff_seconds)
        interval_next = (self.last_request_at or self.last_failure_at) + timedelta(
            minutes=self.effective_interval_minutes
        )
        self.next_eligible_at = max(interval_next, self.backoff_until)
        self.delay_reason = "backoff"
        await self._async_save_state()
        self.async_update_listeners()

    def _restore_state(self, stored: dict[str, Any]) -> None:
        """Restore scheduler state from Store."""
        self.last_request_at = _parse_dt(stored.get("last_request_at"))
        self.last_success_at = _parse_dt(stored.get("last_success_at"))
        self.last_failure_at = _parse_dt(stored.get("last_failure_at"))
        self.next_eligible_at = _parse_dt(stored.get("next_eligible_at"))
        self.backoff_until = _parse_dt(stored.get("backoff_until"))
        self.total_requests = int(stored.get("total_requests") or 0)
        self.requests_current_hour = int(stored.get("requests_current_hour") or 0)
        self.requests_current_day = int(stored.get("requests_current_day") or 0)
        self.requests_current_month = int(stored.get("requests_current_month") or 0)
        self.records_current_day = int(stored.get("records_current_day") or 0)
        self.hour_bucket = stored.get("hour_bucket")
        self.day_bucket = stored.get("day_bucket")
        self.month_bucket = stored.get("month_bucket")
        self.provider_rate_limit = dict(stored.get("provider_rate_limit") or {})
        self.last_error = stored.get("last_error")
        self.delay_reason = stored.get("delay_reason")
        self.consecutive_failures = int(stored.get("consecutive_failures") or 0)
        self.provider_cache = dict(stored.get("provider_cache") or {})
        stored_interval = stored.get("configured_interval_minutes")
        if stored_interval:
            self.configured_interval_minutes = int(
                self.entry.options.get(
                    CONF_SCAN_INTERVAL,
                    self.entry.data.get(CONF_SCAN_INTERVAL, stored_interval),
                )
            )

    def _recalculate_interval(self) -> None:
        """Apply the provider safe minimum to the configured interval."""
        metadata = self.metadata
        self.effective_interval_minutes = max(
            self.configured_interval_minutes, metadata.min_safe_interval_minutes
        )
        if (
            self.last_request_at is not None
            and self.backoff_until is None
            and self.delay_reason != "quota"
        ):
            self.next_eligible_at = self.last_request_at + timedelta(
                minutes=self.effective_interval_minutes
            )

    def _should_wait(self, now: datetime) -> bool:
        """Return True when a refresh must not run yet."""
        if self.next_eligible_at and now < self.next_eligible_at:
            self.delay_reason = self.delay_reason or "scheduled"
            return True
        if self.backoff_until and now < self.backoff_until:
            self.delay_reason = "backoff"
            return True
        return False

    def _quota_delay_reason(self) -> str | None:
        """Return a delay reason if the next refresh would exceed quota."""
        metadata = self.metadata
        cost = metadata.requests_per_refresh
        if (
            metadata.hourly_limit is not None
            and self.requests_current_hour + cost > metadata.hourly_limit
        ):
            return "hourly_quota"
        daily_limit = metadata.daily_limit
        daily_usage = (
            self.records_current_day
            if self.provider_id == "visual_crossing"
            else self.requests_current_day
        )
        daily_cost = 1 if self.provider_id == "visual_crossing" else cost
        if daily_limit is not None and daily_usage + daily_cost > daily_limit:
            return "daily_quota"
        if (
            metadata.monthly_limit is not None
            and self.requests_current_month + cost > metadata.monthly_limit
        ):
            return "monthly_quota"
        remaining = self.provider_rate_limit.get("remaining")
        if remaining is not None and remaining < cost:
            return "provider_quota"
        return None

    def _next_quota_reset(self, now: datetime) -> datetime:
        """Return the next UTC boundary for the active quota window."""
        reason = self.delay_reason
        if reason == "hourly_quota":
            return now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        if reason == "daily_quota":
            return now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(
                days=1
            )
        if reason == "monthly_quota":
            if now.month == 12:
                return now.replace(
                    year=now.year + 1,
                    month=1,
                    day=1,
                    hour=0,
                    minute=0,
                    second=0,
                    microsecond=0,
                )
            return now.replace(
                month=now.month + 1,
                day=1,
                hour=0,
                minute=0,
                second=0,
                microsecond=0,
            )
        return now + timedelta(minutes=self.effective_interval_minutes)

    def _roll_usage_buckets(self, now: datetime) -> None:
        """Reset usage counters when the UTC hour, day, or month changes."""
        hour_bucket = now.strftime("%Y-%m-%dT%H")
        day_bucket = now.strftime("%Y-%m-%d")
        month_bucket = now.strftime("%Y-%m")
        if self.hour_bucket != hour_bucket:
            self.hour_bucket = hour_bucket
            self.requests_current_hour = 0
        if self.day_bucket != day_bucket:
            self.day_bucket = day_bucket
            self.requests_current_day = 0
            self.records_current_day = 0
        if self.month_bucket != month_bucket:
            self.month_bucket = month_bucket
            self.requests_current_month = 0

    def _increment_usage(self, request_count: int, record_cost: int) -> None:
        """Increment persisted usage counters after a completed request."""
        self.total_requests += request_count
        self.requests_current_hour += request_count
        self.requests_current_day += request_count
        self.requests_current_month += request_count
        self.records_current_day += record_cost

    def _schedule_next(self) -> None:
        """Schedule the next refresh at next_eligible_at."""
        self._cancel_schedule()
        when = self.next_eligible_at or (
            dt_util.utcnow() + timedelta(minutes=self.effective_interval_minutes)
        )
        self.next_eligible_at = when
        self._unsub_schedule = async_track_point_in_utc_time(
            self.hass, self._async_scheduled_refresh, when
        )

    async def _async_scheduled_refresh(self, _now: datetime) -> None:
        """Run a scheduled refresh."""
        self._unsub_schedule = None
        await self.async_refresh_scheduled()

    @callback
    def _cancel_schedule(self) -> None:
        """Cancel any pending point-in-time refresh."""
        if self._unsub_schedule is not None:
            self._unsub_schedule()
            self._unsub_schedule = None

    async def _async_save_state(self) -> None:
        """Persist scheduler state and cached weather."""
        payload = {
            "provider": self.provider_id,
            "configured_interval_minutes": self.configured_interval_minutes,
            "effective_interval_minutes": self.effective_interval_minutes,
            "last_request_at": _dump_dt(self.last_request_at),
            "last_success_at": _dump_dt(self.last_success_at),
            "last_failure_at": _dump_dt(self.last_failure_at),
            "next_eligible_at": _dump_dt(self.next_eligible_at),
            "backoff_until": _dump_dt(self.backoff_until),
            "total_requests": self.total_requests,
            "requests_current_hour": self.requests_current_hour,
            "requests_current_day": self.requests_current_day,
            "requests_current_month": self.requests_current_month,
            "records_current_day": self.records_current_day,
            "hour_bucket": self.hour_bucket,
            "day_bucket": self.day_bucket,
            "month_bucket": self.month_bucket,
            "provider_rate_limit": self.provider_rate_limit,
            "last_error": self.last_error,
            "delay_reason": self.delay_reason,
            "consecutive_failures": self.consecutive_failures,
            "cached_weather": self.data.to_dict() if self.data else None,
            "provider_cache": self.provider_cache,
            "last_request_count": self.last_request_count,
        }
        await self.store.async_save(payload)

    def _redact_message(self, message: str) -> str:
        """Return a message with the configured API key removed."""
        return redact_secrets(message, self.entry.data.get(CONF_API_KEY))

    def diagnostics_state(self) -> dict[str, Any]:
        """Return scheduler state for diagnostics."""
        metadata = self.metadata
        estimated = {
            "hourly_limit": metadata.hourly_limit,
            "daily_limit": metadata.daily_limit,
            "monthly_limit": metadata.monthly_limit,
            "hourly_used": self.requests_current_hour,
            "daily_used": self.requests_current_day,
            "monthly_used": self.requests_current_month,
            "records_used_today": self.records_current_day,
        }
        return {
            "provider": self.provider_id,
            "configured_interval_minutes": self.configured_interval_minutes,
            "effective_interval_minutes": self.effective_interval_minutes,
            "last_request_at": _dump_dt(self.last_request_at),
            "last_success_at": _dump_dt(self.last_success_at),
            "last_failure_at": _dump_dt(self.last_failure_at),
            "next_eligible_at": _dump_dt(self.next_eligible_at),
            "backoff_until": _dump_dt(self.backoff_until),
            "total_requests": self.total_requests,
            "requests_current_hour": self.requests_current_hour,
            "requests_current_day": self.requests_current_day,
            "requests_current_month": self.requests_current_month,
            "provider_rate_limit": self.provider_rate_limit,
            "estimated_quota": estimated,
            "last_error": self.last_error,
            "delay_reason": self.delay_reason,
            "consecutive_failures": self.consecutive_failures,
            "capabilities": metadata.capabilities.to_dict(),
            "last_request_count": self.last_request_count,
        }
