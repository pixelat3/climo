"""Scheduler and coordinator tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.climo.const import (
    CONF_API_KEY,
    CONF_PROVIDER,
    CONF_SCAN_INTERVAL,
    DOMAIN,
)

from .helpers import mock_noaa, mock_weatherapi


async def _setup_entry(
    hass: HomeAssistant, provider: str = "weatherapi", interval: int = 10
) -> MockConfigEntry:
    """Create and set up a Climo config entry."""
    data = {CONF_PROVIDER: provider, CONF_SCAN_INTERVAL: interval}
    if provider != "noaa":
        data[CONF_API_KEY] = "secret"
    entry = MockConfigEntry(domain=DOMAIN, data=data, title="Climo")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_normal_refresh_fetches_once(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """Initial setup performs a single provider refresh."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    coordinator = entry.runtime_data
    assert coordinator.data is not None
    assert coordinator.data.current.temperature == 21.5
    assert aioclient_mock.call_count == 1
    assert coordinator.next_eligible_at == datetime(2026, 12, 27, 12, 10, tzinfo=UTC)


async def test_restart_before_interval_makes_no_calls(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """Restart at 12:04 after a 12:00 refresh makes zero API calls."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    assert aioclient_mock.call_count == 1

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    aioclient_mock.clear_requests()
    mock_weatherapi(aioclient_mock)

    freezer.move_to("2026-12-27T12:04:00+00:00")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert aioclient_mock.call_count == 0
    assert coordinator.data is not None
    assert coordinator.next_eligible_at == datetime(2026, 12, 27, 12, 10, tzinfo=UTC)


async def test_restart_after_interval_makes_one_call(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """Restart at 12:15 after a 12:00 refresh makes exactly one catch-up call."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    aioclient_mock.clear_requests()
    mock_weatherapi(aioclient_mock)

    freezer.move_to("2026-12-27T12:15:00+00:00")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 1


async def test_reload_preserves_history_without_duplicate_call(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """Reloading the entry keeps scheduler history and does not refetch early."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    first_total = entry.runtime_data.total_requests
    aioclient_mock.clear_requests()

    freezer.move_to("2026-12-27T12:03:00+00:00")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert aioclient_mock.call_count == 0
    assert coordinator.total_requests == first_total
    assert coordinator.last_request_at == datetime(2026, 12, 27, 12, 0, tzinfo=UTC)


async def test_interval_change_does_not_fetch_immediately(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """Changing the interval from 10 to 30 minutes recalculates without a fetch."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    aioclient_mock.clear_requests()

    hass.config_entries.async_update_entry(entry, options={CONF_SCAN_INTERVAL: 30})
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert aioclient_mock.call_count == 0
    assert coordinator.configured_interval_minutes == 30
    assert coordinator.next_eligible_at == datetime(2026, 12, 27, 12, 30, tzinfo=UTC)


async def test_failure_preserves_cached_data(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """A failed refresh keeps the last valid weather payload."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    coordinator = entry.runtime_data
    cached_temp = coordinator.data.current.temperature

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        "https://api.weatherapi.com/v1/forecast.json",
        status=500,
        json={"error": "nope"},
    )
    freezer.move_to("2026-12-27T12:10:00+00:00")
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    await coordinator.async_refresh_scheduled()
    assert coordinator.data is not None
    assert coordinator.data.current.temperature == cached_temp
    assert coordinator.last_error is not None
    assert coordinator.consecutive_failures >= 1


async def test_provider_switch_invalidates_cache(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """Switching providers drops the previous provider cache and fetches once."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    mock_noaa(aioclient_mock)
    entry = await _setup_entry(hass)
    assert entry.runtime_data.data.provider == "weatherapi"

    hass.config_entries.async_update_entry(
        entry,
        data={CONF_PROVIDER: "noaa", CONF_SCAN_INTERVAL: 10},
    )
    aioclient_mock.clear_requests()
    mock_noaa(aioclient_mock)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert coordinator.data is not None
    assert coordinator.data.provider == "noaa"
    assert aioclient_mock.call_count >= 1


async def test_scheduled_refresh_after_interval(
    hass: HomeAssistant, aioclient_mock, freezer
) -> None:
    """The point-in-time scheduler refreshes when the interval elapses."""
    freezer.move_to("2026-12-27T12:00:00+00:00")
    mock_weatherapi(aioclient_mock)
    entry = await _setup_entry(hass)
    aioclient_mock.clear_requests()
    mock_weatherapi(aioclient_mock)

    freezer.move_to("2026-12-27T12:10:00+00:00")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 1
    assert entry.runtime_data.last_success_at is not None
