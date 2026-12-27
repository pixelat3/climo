"""The Climo integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import CONF_SCAN_INTERVAL, DEFAULT_REFRESH_INTERVAL, DOMAIN
from .coordinator import ClimoCoordinator
from .services import async_setup_services

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS: list[Platform] = [Platform.WEATHER, Platform.SENSOR]

type ClimoConfigEntry = ConfigEntry[ClimoCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up Climo actions."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ClimoConfigEntry) -> bool:
    """Set up Climo from a config entry."""
    coordinator = ClimoCoordinator(hass, entry)
    await coordinator.async_initialize()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ClimoConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.async_shutdown_scheduler()
    return unload_ok


async def _async_options_updated(hass: HomeAssistant, entry: ClimoConfigEntry) -> None:
    """Apply a refresh-interval change without reloading the config entry."""
    interval = int(
        entry.options.get(
            CONF_SCAN_INTERVAL,
            entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_REFRESH_INTERVAL),
        )
    )
    await entry.runtime_data.async_handle_interval_change(interval)
