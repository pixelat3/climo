"""Diagnostics support for Climo."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import ClimoConfigEntry
from .const import CONF_API_KEY, VERSION

TO_REDACT = {CONF_API_KEY, "api_key", "key", "apikey", "appid"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ClimoConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    payload = {
        "entry": {
            "title": entry.title,
            "version": VERSION,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "coordinator": coordinator.diagnostics_state(),
        "weather": coordinator.data.to_dict() if coordinator.data else None,
        "home_assistant": {
            "version": hass.config.as_dict().get("version")
            if hasattr(hass.config, "as_dict")
            else None,
            "latitude": hass.config.latitude,
            "longitude": hass.config.longitude,
            "elevation": hass.config.elevation,
            "time_zone": hass.config.time_zone,
        },
    }
    return async_redact_data(payload, TO_REDACT)
