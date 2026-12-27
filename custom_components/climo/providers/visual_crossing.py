"""Visual Crossing provider adapter."""

from __future__ import annotations

from typing import Any

from homeassistant.util import dt as dt_util

from custom_components.climo.const import PROVIDER_VISUAL_CROSSING
from custom_components.climo.models import (
    CurrentWeather,
    ForecastEntry,
    WeatherAlert,
    WeatherData,
)

from .base import (
    ProviderCapabilities,
    ProviderFetchResult,
    ProviderMetadata,
    ProviderRateLimit,
    WeatherProvider,
)
from .conditions import visual_crossing_condition
from .errors import (
    ProviderAuthError,
    ProviderInvalidResponseError,
    ProviderRateLimitError,
)
from .util import optional_float, parse_datetime

CAPABILITIES = ProviderCapabilities(
    temperature=True,
    apparent_temperature=True,
    humidity=True,
    pressure=True,
    wind_speed=True,
    wind_gust_speed=True,
    wind_bearing=True,
    uv_index=True,
    visibility=True,
    cloud_coverage=True,
    precipitation=True,
    precipitation_probability=True,
    dew_point=True,
    hourly_forecast=True,
    daily_forecast=True,
    twice_daily_forecast=False,
    alerts=True,
)

METADATA = ProviderMetadata(
    provider_id=PROVIDER_VISUAL_CROSSING,
    name="Visual Crossing",
    docs_url="https://www.visualcrossing.com/resources/documentation/weather-api/timeline-weather-api/",
    pricing_url="https://www.visualcrossing.com/weather-data-pricing/",
    free_tier_summary=(
        "Free plan: 1,000 records/day and concurrency of 1. A forecast query "
        "costs 1 record. 15-day forecast with current conditions and alerts."
    ),
    requires_api_key=True,
    min_safe_interval_minutes=2,
    hourly_limit=None,
    daily_limit=1_000,
    monthly_limit=30_000,
    coverage="Global",
    requests_per_refresh=1,
    capabilities=CAPABILITIES,
)


class VisualCrossingProvider(WeatherProvider):
    """Fetch weather from the Visual Crossing Timeline API."""

    metadata = METADATA

    async def async_fetch(self) -> ProviderFetchResult:
        """Fetch current conditions, forecast, and alerts in one request."""
        if not self.api_key:
            raise ProviderAuthError("Visual Crossing requires an API key")

        status, payload, headers = await self._async_request(
            (
                "https://weather.visualcrossing.com/VisualCrossingWebServices/"
                f"rest/services/timeline/{self.latitude},{self.longitude}"
            ),
            params={
                "key": self.api_key,
                "unitGroup": "metric",
                "include": "current,hours,days,alerts",
            },
        )
        if status == 401:
            raise ProviderAuthError("Visual Crossing rejected the API key")
        if status == 429:
            raise ProviderRateLimitError(
                "Visual Crossing rate or concurrency limit exceeded"
            )
        self._raise_for_status(status, payload, headers, auth_statuses=(401,))
        if not isinstance(payload, dict):
            raise ProviderInvalidResponseError(
                "Visual Crossing returned an invalid payload"
            )

        query_cost = optional_float(payload.get("queryCost"))
        record_cost = int(query_cost) if query_cost is not None else 1
        rate_limit = ProviderRateLimit(
            daily_limit=METADATA.daily_limit,
            monthly_limit=METADATA.monthly_limit,
            query_cost=record_cost,
            source="provider" if query_cost is not None else "estimated",
        )
        weather = self._parse(payload, rate_limit)
        return ProviderFetchResult(
            weather=weather,
            request_count=1,
            record_cost=record_cost,
            rate_limit=rate_limit,
            provider_cache=self.provider_cache,
        )

    def _parse(
        self, payload: dict[str, Any], rate_limit: ProviderRateLimit
    ) -> WeatherData:
        """Normalize a Visual Crossing timeline payload."""
        current_raw = payload.get("currentConditions") or {}
        days = payload.get("days") or []
        current = self._parse_current(current_raw, days)
        hourly: list[ForecastEntry] = []
        daily: list[ForecastEntry] = []
        for day in days:
            daily_entry = self._parse_day(day)
            if daily_entry is not None:
                daily.append(daily_entry)
            for hour in day.get("hours") or []:
                hourly_entry = self._parse_hour(day, hour)
                if hourly_entry is not None:
                    hourly.append(hourly_entry)

        alerts = [
            WeatherAlert(
                event=alert.get("event"),
                headline=alert.get("headline"),
                severity=alert.get("severity"),
                description=alert.get("description"),
                effective=parse_datetime(alert.get("onset") or alert.get("effective")),
                expires=parse_datetime(alert.get("ends") or alert.get("expires")),
                sender=alert.get("sender") or alert.get("sendername"),
            )
            for alert in payload.get("alerts") or []
        ]
        return WeatherData(
            provider=PROVIDER_VISUAL_CROSSING,
            fetched_at=dt_util.utcnow(),
            current=current,
            hourly_forecast=hourly,
            daily_forecast=daily,
            alerts=alerts,
            capabilities=CAPABILITIES.to_dict(),
            rate_limit=rate_limit.to_dict(),
        )

    def _parse_current(
        self, current_raw: dict[str, Any], days: list[dict[str, Any]]
    ) -> CurrentWeather:
        """Normalize current conditions."""
        first_day = days[0] if days else {}
        feels = optional_float(current_raw.get("feelslike"))
        sunrise = _combine_day_time(
            first_day.get("datetime"), current_raw.get("sunrise")
        )
        sunset = _combine_day_time(first_day.get("datetime"), current_raw.get("sunset"))
        if sunrise is None:
            sunrise = _combine_day_time(
                first_day.get("datetime"), first_day.get("sunrise")
            )
        if sunset is None:
            sunset = _combine_day_time(
                first_day.get("datetime"), first_day.get("sunset")
            )
        return CurrentWeather(
            temperature=optional_float(current_raw.get("temp")),
            apparent_temperature=feels,
            feels_like=feels,
            humidity=optional_float(current_raw.get("humidity")),
            pressure=optional_float(current_raw.get("pressure")),
            wind_speed=optional_float(current_raw.get("windspeed")),
            wind_bearing=optional_float(current_raw.get("winddir")),
            wind_gust_speed=optional_float(current_raw.get("windgust")),
            uv_index=optional_float(current_raw.get("uvindex")),
            visibility=optional_float(current_raw.get("visibility")),
            cloud_coverage=optional_float(current_raw.get("cloudcover")),
            precipitation=optional_float(current_raw.get("precip")),
            condition=visual_crossing_condition(
                current_raw.get("icon"), current_raw.get("conditions")
            ),
            condition_icon=current_raw.get("icon"),
            dew_point=optional_float(current_raw.get("dew")),
            sunrise=sunrise,
            sunset=sunset,
        )

    def _parse_day(self, day: dict[str, Any]) -> ForecastEntry | None:
        """Normalize one daily forecast entry."""
        parsed = parse_datetime(f"{day.get('datetime')}T00:00:00+00:00")
        if parsed is None:
            return None
        return ForecastEntry(
            datetime=parsed,
            condition=visual_crossing_condition(day.get("icon"), day.get("conditions")),
            native_temperature=optional_float(day.get("tempmax")),
            native_templow=optional_float(day.get("tempmin")),
            native_precipitation=optional_float(day.get("precip")),
            precipitation_probability=optional_float(day.get("precipprob")),
            native_wind_speed=optional_float(day.get("windspeed")),
            native_wind_gust_speed=optional_float(day.get("windgust")),
            wind_bearing=optional_float(day.get("winddir")),
            humidity=optional_float(day.get("humidity")),
            cloud_coverage=optional_float(day.get("cloudcover")),
            uv_index=optional_float(day.get("uvindex")),
            native_pressure=optional_float(day.get("pressure")),
            native_dew_point=optional_float(day.get("dew")),
            is_daytime=True,
        )

    def _parse_hour(
        self, day: dict[str, Any], hour: dict[str, Any]
    ) -> ForecastEntry | None:
        """Normalize one hourly forecast entry."""
        parsed = parse_datetime(hour.get("datetimeEpoch"))
        if parsed is None:
            parsed = _combine_day_time(day.get("datetime"), hour.get("datetime"))
        if parsed is None:
            return None
        return ForecastEntry(
            datetime=parsed,
            condition=visual_crossing_condition(
                hour.get("icon"), hour.get("conditions")
            ),
            native_temperature=optional_float(hour.get("temp")),
            native_precipitation=optional_float(hour.get("precip")),
            precipitation_probability=optional_float(hour.get("precipprob")),
            native_wind_speed=optional_float(hour.get("windspeed")),
            native_wind_gust_speed=optional_float(hour.get("windgust")),
            wind_bearing=optional_float(hour.get("winddir")),
            humidity=optional_float(hour.get("humidity")),
            cloud_coverage=optional_float(hour.get("cloudcover")),
            uv_index=optional_float(hour.get("uvindex")),
            native_pressure=optional_float(hour.get("pressure")),
            native_dew_point=optional_float(hour.get("dew")),
        )


def _combine_day_time(day: Any, clock: Any):
    """Combine a Visual Crossing date and clock time."""
    if not day or not clock:
        return None
    if isinstance(clock, (int, float)):
        return parse_datetime(clock)
    text = str(clock)
    if "T" in text:
        return parse_datetime(text)
    return parse_datetime(f"{day}T{text}+00:00")
