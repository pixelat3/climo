"""Confirmed manual refresh tests for options, coordinator, and services."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.climo.const import (
    ATTR_CONFIRM,
    ATTR_ENTRY_ID,
    CONF_API_KEY,
    CONF_PROVIDER,
    CONF_SCAN_INTERVAL,
    DOMAIN,
    SERVICE_MANUAL_REFRESH,
)
from custom_components.climo.coordinator import (
    ManualRefreshBlockedError,
    ManualRefreshFailedError,
    ManualRefreshInProgressError,
)
from custom_components.climo.providers.errors import ProviderError

from .helpers import mock_weatherapi

API_KEY = "super-secret-manual-key"


async def _setup_entry(
    hass: HomeAssistant, *, interval: int = 10, api_key: str = API_KEY
) -> MockConfigEntry:
    """Create and set up a Climo config entry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_PROVIDER: "weatherapi",
            CONF_API_KEY: api_key,
            CONF_SCAN_INTERVAL: interval,
        },
        title="Climo",
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _open_manual_refresh_form(hass: HomeAssistant, entry: MockConfigEntry):
    """Open the options-flow manual refresh confirmation form."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "init"
    assert result["menu_options"] == ["settings", "manual_refresh"]
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "manual_refresh"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "manual_refresh"
    return result


async def test_options_menu_opens_settings_and_manual_refresh(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """The options menu exposes settings and confirmed manual refresh."""
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "settings"

    result = await _open_manual_refresh_form(hass, entry)
    placeholders = result["description_placeholders"]
    assert placeholders["provider_name"] == "WeatherAPI.com"
    assert placeholders["last_request_at"] != "Never"
    schema_keys = {str(key) for key in result["data_schema"].schema}
    assert "confirm" in schema_keys


async def test_manual_refresh_without_confirm_makes_no_api_call(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """Submitting the confirmation form unchecked makes zero API calls."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    assert aioclient_mock.call_count == 1
    aioclient_mock.clear_requests()
    mock_weatherapi(aioclient_mock)

    result = await _open_manual_refresh_form(hass, entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"confirm": False}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"]["base"] == "confirmation_required"
    assert aioclient_mock.call_count == 0


async def test_confirmed_options_refresh_makes_one_call_without_reload(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """A confirmed options refresh makes one call and does not reload the entry."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    coordinator = entry.runtime_data
    first_total = coordinator.total_requests
    aioclient_mock.clear_requests()
    mock_weatherapi(aioclient_mock)

    freezer.move_to("2026-12-27T12:04:00+00:00")
    result = await _open_manual_refresh_form(hass, entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"confirm": True}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "manual_refresh_successful"
    assert aioclient_mock.call_count == 1
    assert entry.runtime_data is coordinator
    assert coordinator.total_requests == first_total + 1
    assert coordinator.last_request_at == datetime(2026, 12, 27, 12, 4, tzinfo=UTC)
    assert coordinator.last_success_at == datetime(2026, 12, 27, 12, 4, tzinfo=UTC)
    assert coordinator.next_eligible_at == datetime(2026, 12, 27, 12, 14, tzinfo=UTC)

    stored = await coordinator.store.async_load()
    assert stored is not None
    assert stored["last_request_at"] == "2026-12-27T12:04:00+00:00"
    assert stored["next_eligible_at"] == "2026-12-27T12:14:00+00:00"
    assert stored["total_requests"] == first_total + 1

    aioclient_mock.clear_requests()
    mock_weatherapi(aioclient_mock)
    freezer.move_to("2026-12-27T12:10:00+00:00")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 0

    freezer.move_to("2026-12-27T12:14:00+00:00")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 1


async def test_options_refresh_reports_in_progress_without_second_call(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """The confirmation form reports an in-progress refresh and makes no extra call."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    coordinator = entry.runtime_data
    aioclient_mock.clear_requests()
    mock_weatherapi(aioclient_mock)

    await coordinator._lock.acquire()
    try:
        result = await _open_manual_refresh_form(hass, entry)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"confirm": True}
        )
        assert result["type"] is FlowResultType.FORM
        assert result["errors"]["base"] == "refresh_in_progress"
        assert aioclient_mock.call_count == 0
    finally:
        coordinator._lock.release()


async def test_overlapping_manual_refreshes_make_one_api_call(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """Overlapping manual refreshes never trigger more than one API call."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    coordinator = entry.runtime_data
    aioclient_mock.clear_requests()
    mock_weatherapi(aioclient_mock)

    started = asyncio.Event()
    release = asyncio.Event()
    original = coordinator._async_perform_refresh

    async def _delayed_refresh() -> None:
        started.set()
        await release.wait()
        await original()

    with patch.object(coordinator, "_async_perform_refresh", _delayed_refresh):
        first = asyncio.create_task(coordinator.async_manual_refresh())
        await started.wait()
        with pytest.raises(ManualRefreshInProgressError):
            await coordinator.async_manual_refresh()
        release.set()
        await first

    assert aioclient_mock.call_count == 1


async def test_manual_refresh_respects_backoff(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """Manual refresh does not bypass an active provider backoff."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    coordinator = entry.runtime_data
    coordinator.backoff_until = datetime(2026, 12, 27, 12, 8, tzinfo=UTC)
    coordinator.next_eligible_at = coordinator.backoff_until
    aioclient_mock.clear_requests()
    mock_weatherapi(aioclient_mock)

    freezer.move_to("2026-12-27T12:04:00+00:00")
    with pytest.raises(ManualRefreshBlockedError) as err:
        await coordinator.async_manual_refresh()
    assert err.value.reason == "backoff"
    assert aioclient_mock.call_count == 0


async def test_manual_refresh_service_requires_confirm(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """The manual refresh service rejects confirm=false and makes no API call."""
    mock_weatherapi(aioclient_mock)
    await _setup_entry(hass)
    aioclient_mock.clear_requests()
    mock_weatherapi(aioclient_mock)

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_MANUAL_REFRESH,
            {ATTR_CONFIRM: False},
            blocking=True,
        )
    assert aioclient_mock.call_count == 0

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_MANUAL_REFRESH,
            {},
            blocking=True,
        )
    assert aioclient_mock.call_count == 0


async def test_manual_refresh_service_runs_one_cycle(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """The confirmed service makes exactly one refresh cycle."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    coordinator = entry.runtime_data
    aioclient_mock.clear_requests()
    mock_weatherapi(aioclient_mock)

    freezer.move_to("2026-12-27T12:03:00+00:00")
    await hass.services.async_call(
        DOMAIN,
        SERVICE_MANUAL_REFRESH,
        {ATTR_CONFIRM: True, ATTR_ENTRY_ID: entry.entry_id},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 1
    assert coordinator.last_request_at == datetime(2026, 12, 27, 12, 3, tzinfo=UTC)
    assert coordinator.next_eligible_at == datetime(2026, 12, 27, 12, 13, tzinfo=UTC)


async def test_manual_refresh_service_requires_entry_id_when_multiple_exist(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """The service refuses to guess when more than one Climo entry exists."""
    mock_weatherapi(aioclient_mock)
    first = await _setup_entry(hass)
    second = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_PROVIDER: "weatherapi",
            CONF_API_KEY: "second-key",
            CONF_SCAN_INTERVAL: 10,
        },
        unique_id="weatherapi_second",
        title="Climo 2",
    )
    second.add_to_hass(hass)
    assert await hass.config_entries.async_setup(second.entry_id)
    await hass.async_block_till_done()
    aioclient_mock.clear_requests()
    mock_weatherapi(aioclient_mock)

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_MANUAL_REFRESH,
            {ATTR_CONFIRM: True},
            blocking=True,
        )
    assert aioclient_mock.call_count == 0

    await hass.services.async_call(
        DOMAIN,
        SERVICE_MANUAL_REFRESH,
        {ATTR_CONFIRM: True, ATTR_ENTRY_ID: first.entry_id},
        blocking=True,
    )
    assert aioclient_mock.call_count == 1


async def test_manual_refresh_redacts_api_key_on_error(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """A failed manual refresh never exposes the configured API key."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    coordinator = entry.runtime_data
    aioclient_mock.clear_requests()

    async def _fail_with_key() -> None:
        raise ProviderError(
            f"provider rejected {API_KEY} at https://api.weatherapi.com/v1/forecast.json?key={API_KEY}"
        )

    with patch(
        "custom_components.climo.coordinator.create_provider"
    ) as create_provider:
        provider = create_provider.return_value
        provider.async_fetch.side_effect = _fail_with_key
        with pytest.raises(ManualRefreshFailedError) as err:
            await coordinator.async_manual_refresh()

    assert API_KEY not in str(err.value)
    assert API_KEY not in (coordinator.last_error or "")
    assert "***" in (coordinator.last_error or "")

    mock_weatherapi(aioclient_mock)
    result = await _open_manual_refresh_form(hass, entry)
    with patch(
        "custom_components.climo.coordinator.create_provider"
    ) as create_provider:
        provider = create_provider.return_value
        provider.async_fetch.side_effect = _fail_with_key
        # Backoff from the previous failure would block a second call, so expire it.
        coordinator.backoff_until = None
        coordinator.next_eligible_at = None
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"confirm": True}
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"]["base"] == "refresh_failed"
    assert API_KEY not in str(result)
    assert API_KEY not in result["description_placeholders"]["error"]

    coordinator.backoff_until = None
    coordinator.next_eligible_at = None
    with patch(
        "custom_components.climo.coordinator.create_provider"
    ) as create_provider:
        provider = create_provider.return_value
        provider.async_fetch.side_effect = _fail_with_key
        with pytest.raises(HomeAssistantError) as service_err:
            await hass.services.async_call(
                DOMAIN,
                SERVICE_MANUAL_REFRESH,
                {ATTR_CONFIRM: True},
                blocking=True,
            )
    assert API_KEY not in str(service_err.value)
