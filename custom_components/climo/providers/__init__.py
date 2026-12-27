"""Weather provider adapters for Climo."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from custom_components.climo.const import (
    PROVIDER_NOAA,
    PROVIDER_OPENWEATHER,
    PROVIDER_TOMORROW_IO,
    PROVIDER_VISUAL_CROSSING,
    PROVIDER_WEATHERAPI,
)

from .base import (
    ProviderCapabilities,
    ProviderFetchResult,
    ProviderMetadata,
    ProviderRateLimit,
    WeatherProvider,
)
from .errors import (
    ProviderAuthError,
    ProviderConnectionError,
    ProviderError,
    ProviderInvalidResponseError,
    ProviderOutOfCoverageError,
    ProviderRateLimitError,
)
from .noaa import METADATA as NOAA_METADATA
from .noaa import NoaaProvider
from .openweather import METADATA as OPENWEATHER_METADATA
from .openweather import OpenWeatherProvider
from .tomorrow_io import METADATA as TOMORROW_IO_METADATA
from .tomorrow_io import TomorrowIoProvider
from .visual_crossing import METADATA as VISUAL_CROSSING_METADATA
from .visual_crossing import VisualCrossingProvider
from .weatherapi import METADATA as WEATHERAPI_METADATA
from .weatherapi import WeatherApiProvider

PROVIDER_METADATA: dict[str, ProviderMetadata] = {
    PROVIDER_WEATHERAPI: WEATHERAPI_METADATA,
    PROVIDER_NOAA: NOAA_METADATA,
    PROVIDER_TOMORROW_IO: TOMORROW_IO_METADATA,
    PROVIDER_OPENWEATHER: OPENWEATHER_METADATA,
    PROVIDER_VISUAL_CROSSING: VISUAL_CROSSING_METADATA,
}

PROVIDER_CLASSES: dict[str, type[WeatherProvider]] = {
    PROVIDER_WEATHERAPI: WeatherApiProvider,
    PROVIDER_NOAA: NoaaProvider,
    PROVIDER_TOMORROW_IO: TomorrowIoProvider,
    PROVIDER_OPENWEATHER: OpenWeatherProvider,
    PROVIDER_VISUAL_CROSSING: VisualCrossingProvider,
}


def get_provider_metadata(provider_id: str) -> ProviderMetadata:
    """Return metadata for a provider ID."""
    return PROVIDER_METADATA[provider_id]


def create_provider(
    hass: HomeAssistant,
    provider_id: str,
    *,
    api_key: str | None,
    latitude: float,
    longitude: float,
    provider_cache: dict[str, Any] | None = None,
) -> WeatherProvider:
    """Create a provider adapter for the given provider ID."""
    try:
        provider_cls = PROVIDER_CLASSES[provider_id]
    except KeyError as err:
        raise ValueError(f"Unknown provider: {provider_id}") from err
    return provider_cls(
        hass,
        api_key=api_key,
        latitude=latitude,
        longitude=longitude,
        provider_cache=provider_cache,
    )


__all__ = [
    "PROVIDER_METADATA",
    "ProviderAuthError",
    "ProviderCapabilities",
    "ProviderConnectionError",
    "ProviderError",
    "ProviderFetchResult",
    "ProviderInvalidResponseError",
    "ProviderMetadata",
    "ProviderOutOfCoverageError",
    "ProviderRateLimit",
    "ProviderRateLimitError",
    "WeatherProvider",
    "create_provider",
    "get_provider_metadata",
]
