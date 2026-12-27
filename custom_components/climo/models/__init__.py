"""Shared data models for Climo."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .alerts import WeatherAlert
from .current import CurrentWeather
from .forecast import ForecastEntry

__all__ = [
    "CurrentWeather",
    "ForecastEntry",
    "WeatherAlert",
    "WeatherData",
]


def _parse_datetime(value: Any) -> datetime | None:
    """Parse an ISO-8601 datetime if present."""
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


@dataclass(slots=True)
class WeatherData:
    """Normalized weather payload returned by every provider adapter."""

    provider: str
    fetched_at: datetime
    current: CurrentWeather
    hourly_forecast: list[ForecastEntry] = field(default_factory=list)
    daily_forecast: list[ForecastEntry] = field(default_factory=list)
    twice_daily_forecast: list[ForecastEntry] = field(default_factory=list)
    alerts: list[WeatherAlert] = field(default_factory=list)
    capabilities: dict[str, bool] = field(default_factory=dict)
    rate_limit: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize weather data for Store caching."""
        return {
            "provider": self.provider,
            "fetched_at": self.fetched_at.isoformat(),
            "current": self.current.to_dict(),
            "hourly_forecast": [entry.to_dict() for entry in self.hourly_forecast],
            "daily_forecast": [entry.to_dict() for entry in self.daily_forecast],
            "twice_daily_forecast": [
                entry.to_dict() for entry in self.twice_daily_forecast
            ],
            "alerts": [alert.to_dict() for alert in self.alerts],
            "capabilities": dict(self.capabilities),
            "rate_limit": dict(self.rate_limit),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WeatherData:
        """Restore weather data from cached Store contents."""
        fetched_at = _parse_datetime(data.get("fetched_at"))
        if fetched_at is None:
            raise ValueError("Cached weather data is missing fetched_at")
        return cls(
            provider=str(data["provider"]),
            fetched_at=fetched_at,
            current=CurrentWeather.from_dict(data.get("current")),
            hourly_forecast=[
                ForecastEntry.from_dict(entry)
                for entry in data.get("hourly_forecast") or []
            ],
            daily_forecast=[
                ForecastEntry.from_dict(entry)
                for entry in data.get("daily_forecast") or []
            ],
            twice_daily_forecast=[
                ForecastEntry.from_dict(entry)
                for entry in data.get("twice_daily_forecast") or []
            ],
            alerts=[
                WeatherAlert.from_dict(alert) for alert in data.get("alerts") or []
            ],
            capabilities=dict(data.get("capabilities") or {}),
            rate_limit=dict(data.get("rate_limit") or {}),
        )
