"""Current weather observation model."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any


def _parse_datetime(value: Any) -> datetime | None:
    """Parse an ISO-8601 datetime if present."""
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def _optional_float(value: Any) -> float | None:
    """Return a float or None without inventing a value."""
    if value is None or value == "":
        return None
    return float(value)


@dataclass(slots=True)
class CurrentWeather:
    """Normalized current conditions in metric/SI units."""

    temperature: float | None = None
    apparent_temperature: float | None = None
    feels_like: float | None = None
    humidity: float | None = None
    pressure: float | None = None
    wind_speed: float | None = None
    wind_bearing: float | None = None
    wind_gust_speed: float | None = None
    uv_index: float | None = None
    visibility: float | None = None
    cloud_coverage: float | None = None
    precipitation: float | None = None
    condition: str | None = None
    condition_icon: str | None = None
    dew_point: float | None = None
    sunrise: datetime | None = None
    sunset: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize current weather for Store caching."""
        data = asdict(self)
        data["sunrise"] = self.sunrise.isoformat() if self.sunrise else None
        data["sunset"] = self.sunset.isoformat() if self.sunset else None
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> CurrentWeather:
        """Restore current weather from cached data."""
        if not data:
            return cls()
        return cls(
            temperature=_optional_float(data.get("temperature")),
            apparent_temperature=_optional_float(data.get("apparent_temperature")),
            feels_like=_optional_float(data.get("feels_like")),
            humidity=_optional_float(data.get("humidity")),
            pressure=_optional_float(data.get("pressure")),
            wind_speed=_optional_float(data.get("wind_speed")),
            wind_bearing=_optional_float(data.get("wind_bearing")),
            wind_gust_speed=_optional_float(data.get("wind_gust_speed")),
            uv_index=_optional_float(data.get("uv_index")),
            visibility=_optional_float(data.get("visibility")),
            cloud_coverage=_optional_float(data.get("cloud_coverage")),
            precipitation=_optional_float(data.get("precipitation")),
            condition=data.get("condition"),
            condition_icon=data.get("condition_icon"),
            dew_point=_optional_float(data.get("dew_point")),
            sunrise=_parse_datetime(data.get("sunrise")),
            sunset=_parse_datetime(data.get("sunset")),
        )
