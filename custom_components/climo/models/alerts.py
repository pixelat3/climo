"""Weather alert model."""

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


@dataclass(slots=True)
class WeatherAlert:
    """A provider weather alert."""

    event: str | None = None
    headline: str | None = None
    severity: str | None = None
    description: str | None = None
    effective: datetime | None = None
    expires: datetime | None = None
    sender: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize an alert for Store caching."""
        data = asdict(self)
        data["effective"] = self.effective.isoformat() if self.effective else None
        data["expires"] = self.expires.isoformat() if self.expires else None
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WeatherAlert:
        """Restore an alert from cached data."""
        return cls(
            event=data.get("event"),
            headline=data.get("headline"),
            severity=data.get("severity"),
            description=data.get("description"),
            effective=_parse_datetime(data.get("effective")),
            expires=_parse_datetime(data.get("expires")),
            sender=data.get("sender"),
        )
