"""Config flow, options flow, and reconfigure tests."""

from __future__ import annotations

import re

from homeassistant.config_entries import SOURCE_RECONFIGURE, SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.climo.const import (
    CONF_API_KEY,
    CONF_PROVIDER,
    CONF_SCAN_INTERVAL,
    DOMAIN,
)

from .helpers import mock_noaa, mock_weatherapi


async def test_user_flow_hides_api_key_for_noaa(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """NOAA setup does not ask for an API key."""
    mock_noaa(aioclient_mock)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PROVIDER: "noaa"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "configure"
    schema_keys = {str(key) for key in result["data_schema"].schema}
    assert CONF_API_KEY not in schema_keys
    assert (
        "10 minutes or longer" in result["description_placeholders"]["recommendation"]
    )

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: "10"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_PROVIDER] == "noaa"
    assert CONF_API_KEY not in result["data"]


async def test_missing_location_aborts(hass: HomeAssistant) -> None:
    """Setup aborts when the Home Assistant home location is missing."""
    hass.config.latitude = 0
    hass.config.longitude = 0
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "missing_location"


async def test_noaa_out_of_coverage_error(hass: HomeAssistant, aioclient_mock) -> None:
    """NOAA setup reports US-only coverage when the point is invalid."""
    hass.config.latitude = 51.5074
    hass.config.longitude = -0.1278
    aioclient_mock.get(
        re.compile(r"https://api\.weather\.gov/points/.*"),
        status=404,
        json={"type": "https://api.weather.gov/problems/InvalidPoint"},
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PROVIDER: "noaa"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: "10"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"]["base"] == "out_of_coverage"


async def test_weatherapi_flow_requires_key_and_creates_entry(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """WeatherAPI.com setup validates the API key and stores the interval."""
    mock_weatherapi(aioclient_mock)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PROVIDER: "weatherapi"}
    )
    schema_keys = {str(key) for key in result["data_schema"].schema}
    assert CONF_API_KEY in schema_keys

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_API_KEY: "secret", CONF_SCAN_INTERVAL: "10"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_API_KEY] == "secret"
    assert result["data"][CONF_SCAN_INTERVAL] == 10


async def test_options_flow_updates_interval(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """Options flow stores a new refresh interval and reloads the entry."""
    mock_weatherapi(aioclient_mock)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_PROVIDER: "weatherapi",
            CONF_API_KEY: "secret",
            CONF_SCAN_INTERVAL: 10,
        },
        unique_id="weatherapi_38.8894_-77.0352",
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "init"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "settings"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: "30"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_SCAN_INTERVAL] == 30
    await hass.async_block_till_done()
    assert entry.runtime_data.configured_interval_minutes == 30


async def test_reconfigure_switches_provider(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """Reconfigure can switch provider, API key, and interval."""
    mock_weatherapi(aioclient_mock)
    mock_noaa(aioclient_mock)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_PROVIDER: "weatherapi",
            CONF_API_KEY: "secret",
            CONF_SCAN_INTERVAL: 10,
        },
        unique_id="weatherapi_38.8894_-77.0352",
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_PROVIDER: "noaa", CONF_SCAN_INTERVAL: "15"},
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_PROVIDER] == "noaa"
    assert CONF_API_KEY not in entry.data
    assert entry.data[CONF_SCAN_INTERVAL] == 15
