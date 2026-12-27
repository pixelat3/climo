"""Base classes and metadata for Climo weather providers."""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.climo.const import HTTP_TIMEOUT
from custom_components.climo.models import WeatherData

from .errors import (
    ProviderAuthError,
    ProviderConnectionError,
    ProviderInvalidResponseError,
    ProviderRateLimitError,
)
from .util import parse_retry_after, redact_url

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class ProviderCapabilities:
    """Fields and forecast types a provider can supply."""

    temperature: bool = True
    apparent_temperature: bool = False
    humidity: bool = False
    pressure: bool = False
    wind_speed: bool = False
    wind_gust_speed: bool = False
    wind_bearing: bool = False
    uv_index: bool = False
    visibility: bool = False
    cloud_coverage: bool = False
    precipitation: bool = False
    precipitation_probability: bool = False
    dew_point: bool = False
    hourly_forecast: bool = False
    daily_forecast: bool = False
    twice_daily_forecast: bool = False
    alerts: bool = False

    def to_dict(self) -> dict[str, bool]:
        """Return capabilities as a plain dictionary."""
        return asdict(self)


@dataclass(slots=True)
class ProviderRateLimit:
    """Provider-reported or estimated quota state."""

    limit: int | None = None
    remaining: int | None = None
    reset: str | None = None
    source: str = "estimated"
    hourly_limit: int | None = None
    daily_limit: int | None = None
    monthly_limit: int | None = None
    hourly_remaining: int | None = None
    daily_remaining: int | None = None
    monthly_remaining: int | None = None
    query_cost: int | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return rate-limit data as a plain dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> ProviderRateLimit:
        """Restore rate-limit data from cached contents."""
        if not data:
            return cls()
        return cls(
            **{key: data.get(key) for key in cls.__dataclass_fields__}  # type: ignore[arg-type]
        )


@dataclass(slots=True)
class ProviderMetadata:
    """Human-readable provider information shown during setup."""

    provider_id: str
    name: str
    docs_url: str
    pricing_url: str
    free_tier_summary: str
    requires_api_key: bool
    min_safe_interval_minutes: int
    hourly_limit: int | None
    daily_limit: int | None
    monthly_limit: int | None
    coverage: str
    requests_per_refresh: int
    capabilities: ProviderCapabilities = field(default_factory=ProviderCapabilities)


@dataclass(slots=True)
class ProviderFetchResult:
    """Result of a provider refresh."""

    weather: WeatherData
    request_count: int
    record_cost: int
    rate_limit: ProviderRateLimit
    provider_cache: dict[str, Any] = field(default_factory=dict)


class WeatherProvider(ABC):
    """Abstract weather provider adapter."""

    metadata: ProviderMetadata

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        api_key: str | None,
        latitude: float,
        longitude: float,
        provider_cache: dict[str, Any] | None = None,
    ) -> None:
        """Initialize the provider adapter."""
        self.hass = hass
        self.api_key = api_key
        self.latitude = latitude
        self.longitude = longitude
        self.provider_cache = dict(provider_cache or {})
        self.session: ClientSession = async_get_clientsession(hass)

    @abstractmethod
    async def async_fetch(self) -> ProviderFetchResult:
        """Fetch and normalize weather data."""

    async def async_validate(self) -> ProviderFetchResult:
        """Validate credentials and coverage with a live request."""
        return await self.async_fetch()

    async def _async_request(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
    ) -> tuple[int, Any, dict[str, str]]:
        """Perform an HTTPS GET and return status, payload, and headers."""
        if not url.startswith("https://"):
            raise ProviderInvalidResponseError("Provider URL must use HTTPS")
        try:
            async with self.session.get(
                url,
                headers=headers,
                params=params,
                timeout=ClientTimeout(total=HTTP_TIMEOUT),
            ) as response:
                raw = await response.text()
                payload: Any
                if not raw:
                    payload = None
                else:
                    try:
                        payload = json.loads(raw)
                    except json.JSONDecodeError as err:
                        raise ProviderInvalidResponseError(
                            "Provider returned invalid JSON"
                        ) from err
                return response.status, payload, dict(response.headers)
        except ProviderInvalidResponseError:
            raise
        except TimeoutError as err:
            raise ProviderConnectionError("Timed out connecting to provider") from err
        except ClientError as err:
            raise ProviderConnectionError("Unable to connect to provider") from err
        except Exception as err:
            _LOGGER.debug("Provider request failed for %s", redact_url(url))
            raise ProviderConnectionError("Unable to connect to provider") from err

    def _raise_for_status(
        self,
        status: int,
        payload: Any,
        headers: dict[str, str],
        *,
        auth_statuses: tuple[int, ...] = (401, 403),
    ) -> None:
        """Raise a typed error for common HTTP failure statuses."""
        if status in auth_statuses:
            raise ProviderAuthError("Provider rejected the API credentials")
        if status == 429:
            raise ProviderRateLimitError(
                "Provider rate limit exceeded",
                retry_after=parse_retry_after(headers.get("Retry-After")),
            )
        if status >= 500:
            raise ProviderConnectionError("Provider is temporarily unavailable")
        if status >= 400:
            raise ProviderInvalidResponseError(
                f"Provider returned unexpected HTTP status {status}"
            )
        if payload is None:
            raise ProviderInvalidResponseError("Provider returned an empty response")
