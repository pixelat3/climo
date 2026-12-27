"""Shared parsing helpers for provider adapters."""

from __future__ import annotations

import math
import re
from datetime import UTC, datetime
from typing import Any

WIND_DIRECTIONS: dict[str, float] = {
    "N": 0.0,
    "NNE": 22.5,
    "NE": 45.0,
    "ENE": 67.5,
    "E": 90.0,
    "ESE": 112.5,
    "SE": 135.0,
    "SSE": 157.5,
    "S": 180.0,
    "SSW": 202.5,
    "SW": 225.0,
    "WSW": 247.5,
    "W": 270.0,
    "WNW": 292.5,
    "NW": 315.0,
    "NNW": 337.5,
}


def optional_float(value: Any) -> float | None:
    """Return a float when the provider supplied a numeric value."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except TypeError, ValueError:
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def optional_int(value: Any) -> int | None:
    """Return an int when the provider supplied a numeric value."""
    number = optional_float(value)
    if number is None:
        return None
    return int(number)


def parse_datetime(value: Any) -> datetime | None:
    """Parse a provider timestamp into an aware UTC datetime when possible."""
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def parse_retry_after(value: str | None) -> float | None:
    """Parse a Retry-After header as seconds."""
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def ms_to_kmh(value: Any) -> float | None:
    """Convert meters per second to kilometers per hour."""
    number = optional_float(value)
    if number is None:
        return None
    return number * 3.6


def meters_to_km(value: Any) -> float | None:
    """Convert meters to kilometers."""
    number = optional_float(value)
    if number is None:
        return None
    return number / 1000.0


def pa_to_hpa(value: Any) -> float | None:
    """Convert pascals to hectopascals."""
    number = optional_float(value)
    if number is None:
        return None
    return number / 100.0


def parse_wind_bearing(value: Any) -> float | None:
    """Parse a numeric bearing or compass direction."""
    number = optional_float(value)
    if number is not None:
        return number
    if not isinstance(value, str):
        return None
    return WIND_DIRECTIONS.get(value.strip().upper())


def parse_speed_kmh(value: Any) -> float | None:
    """Parse a numeric speed or a NOAA speed string into km/h."""
    number = optional_float(value)
    if number is not None:
        return number
    if not isinstance(value, str):
        return None
    matches = re.findall(r"(\d+(?:\.\d+)?)", value)
    if not matches:
        return None
    speeds = [float(item) for item in matches]
    speed = max(speeds)
    lowered = value.lower()
    if "mph" in lowered:
        return speed * 1.60934
    if "m/s" in lowered:
        return speed * 3.6
    return speed


def nested_quantity(payload: Any) -> float | None:
    """Read a NOAA quantitative value object."""
    if isinstance(payload, dict):
        return optional_float(payload.get("value"))
    return optional_float(payload)


def redact_url(url: str) -> str:
    """Remove API keys from a URL before logging."""
    redacted = re.sub(r"([?&](?:key|appid|apikey)=)[^&]+", r"\1***", url)
    return redacted


def redact_secrets(message: str, api_key: str | None = None) -> str:
    """Remove API keys and credential query parameters from a message."""
    redacted = redact_url(message)
    if api_key:
        redacted = redacted.replace(api_key, "***")
    return redacted
