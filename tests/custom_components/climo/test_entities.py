"""Weather, sensor, and diagnostics entity tests."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.diagnostics import get_diagnostics_for_config_entry

from custom_components.climo.const import (
    CONF_API_KEY,
    CONF_PROVIDER,
    CONF_SCAN_INTERVAL,
    DOMAIN,
)

from .helpers import mock_openweather, mock_weatherapi


async def _setup(hass: HomeAssistant, provider: str = "weatherapi") -> MockConfigEntry:
    """Set up a Climo entry for entity tests."""
    data = {CONF_PROVIDER: provider, CONF_SCAN_INTERVAL: 10}
    if provider != "noaa":
        data[CONF_API_KEY] = "super-secret-key"
    entry = MockConfigEntry(domain=DOMAIN, data=data, title="Climo")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_weather_entity_exposes_forecasts(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """The weather entity reports current conditions and hourly/daily forecasts."""
    mock_weatherapi(aioclient_mock)
    await _setup(hass)
    state = hass.states.get("weather.climo")
    assert state is not None
    assert state.state == "sunny"
    assert state.attributes["temperature"] == 21.5

    hourly = await hass.services.async_call(
        "weather",
        "get_forecasts",
        {"entity_id": "weather.climo", "type": "hourly"},
        blocking=True,
        return_response=True,
    )
    daily = await hass.services.async_call(
        "weather",
        "get_forecasts",
        {"entity_id": "weather.climo", "type": "daily"},
        blocking=True,
        return_response=True,
    )
    assert hourly["weather.climo"]["forecast"]
    assert daily["weather.climo"]["forecast"]


async def test_capability_gated_sensors(hass: HomeAssistant, aioclient_mock) -> None:
    """OpenWeather creates supported sensors and omits UV and dew point."""
    mock_openweather(aioclient_mock)
    await _setup(hass, "openweather")
    assert hass.states.get("sensor.climo_temperature") is not None
    assert hass.states.get("sensor.climo_uv_index") is None
    assert hass.states.get("sensor.climo_dew_point") is None
    assert hass.states.get("sensor.climo_provider_status") is not None
    assert hass.states.get("sensor.climo_api_requests_this_hour") is not None


async def test_weatherapi_creates_uv_sensor(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """WeatherAPI.com creates the UV sensor because the provider supports it."""
    mock_weatherapi(aioclient_mock)
    await _setup(hass)
    state = hass.states.get("sensor.climo_uv_index")
    assert state is not None
    assert float(state.state) == 4.0
    assert hass.states.get("sensor.climo_temperature").state == "21.5"


async def test_diagnostics_redacts_api_key(
    hass: HomeAssistant, aioclient_mock, hass_client
) -> None:
    """Diagnostics redact the stored API key."""
    mock_weatherapi(aioclient_mock)
    entry = await _setup(hass)
    diagnostics = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    dumped = str(diagnostics)
    assert "super-secret-key" not in dumped
    assert diagnostics["entry"]["data"][CONF_API_KEY] == "**REDACTED**"
    assert diagnostics["coordinator"]["provider"] == "weatherapi"
