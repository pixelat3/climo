"""Constants for the Climo integration."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "climo"
VERSION = "0.1.0"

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

CONF_PROVIDER = "provider"
CONF_API_KEY = "api_key"
CONF_SCAN_INTERVAL = "scan_interval"

ATTR_ENTRY_ID = "entry_id"
ATTR_CONFIRM = "confirm"
SERVICE_MANUAL_REFRESH = "manual_refresh"

STORAGE_VERSION = 1
NOAA_POINTS_CACHE_TTL = timedelta(hours=24)
NOAA_USER_AGENT = "ClimoHomeAssistant/0.1.0 (+https://github.com/pixelat3/climo)"

ATTR_PROVIDER = "provider"
ATTR_FETCHED_AT = "fetched_at"

MAX_BACKOFF = timedelta(minutes=60)
HTTP_TIMEOUT = 30
