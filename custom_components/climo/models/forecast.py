"""Forecast entry model."""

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
class ForecastEntry:
    """Normalized forecast period in metric/SI units."""

    datetime: datetime
    condition: str | None = None
    native_temperature: float | None = None
    native_templow: float | None = None
    native_precipitation: float | None = None
    precipitation_probability: float | None = None
    native_wind_speed: float | None = None
    native_wind_gust_speed: float | None = None
    wind_bearing: float | None = None
    humidity: float | None = None
    cloud_coverage: float | None = None
    uv_index: float | None = None
    native_pressure: float | None = None
    native_dew_point: float | None = None
    is_daytime: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize a forecast entry for Store caching."""
        data = asdict(self)
        data["datetime"] = self.datetime.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ForecastEntry:
        """Restore a forecast entry from cached data."""
        parsed = _parse_datetime(data.get("datetime"))
        if parsed is None:
            raise ValueError("Forecast entry is missing datetime")
        is_daytime = data.get("is_daytime")
        return cls(
            datetime=parsed,
            condition=data.get("condition"),
            native_temperature=_optional_float(data.get("native_temperature")),
            native_templow=_optional_float(data.get("native_templow")),
            native_precipitation=_optional_float(data.get("native_precipitation")),
            precipitation_probability=_optional_float(
                data.get("precipitation_probability")
            ),
            native_wind_speed=_optional_float(data.get("native_wind_speed")),
            native_wind_gust_speed=_optional_float(data.get("native_wind_gust_speed")),
            wind_bearing=_optional_float(data.get("wind_bearing")),
            humidity=_optional_float(data.get("humidity")),
            cloud_coverage=_optional_float(data.get("cloud_coverage")),
            uv_index=_optional_float(data.get("uv_index")),
            native_pressure=_optional_float(data.get("native_pressure")),
            native_dew_point=_optional_float(data.get("native_dew_point")),
            is_daytime=None if is_daytime is None else bool(is_daytime),
        )
