"""Constants for the Climo integration."""

from __future__ import annotations

DOMAIN = "climo"

REFRESH_INTERVALS: tuple[int, ...] = (1, 2, 5, 10, 15, 20, 30, 45, 60)
DEFAULT_REFRESH_INTERVAL = 10

PROVIDER_WEATHERAPI = "weatherapi"
PROVIDER_NOAA = "noaa"
PROVIDER_TOMORROW_IO = "tomorrow_io"
PROVIDER_OPENWEATHER = "openweather"
PROVIDER_VISUAL_CROSSING = "visual_crossing"

PROVIDERS: tuple[str, ...] = (
    PROVIDER_WEATHERAPI,
    PROVIDER_NOAA,
    PROVIDER_TOMORROW_IO,
    PROVIDER_OPENWEATHER,
    PROVIDER_VISUAL_CROSSING,
)
