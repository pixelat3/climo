"""Provider adapter tests."""

from __future__ import annotations

import re

import pytest
from homeassistant.core import HomeAssistant

from custom_components.climo.providers import (
    ProviderAuthError,
    ProviderConnectionError,
    ProviderInvalidResponseError,
    ProviderOutOfCoverageError,
    ProviderRateLimitError,
    create_provider,
)
from custom_components.climo.providers.noaa import NoaaProvider

from .helpers import (
    mock_noaa,
    mock_openweather,
    mock_tomorrow,
    mock_visual_crossing,
    mock_weatherapi,
)


async def test_weatherapi_parses_current_forecast_and_alerts(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """WeatherAPI.com returns normalized current, forecast, and alert data."""
    mock_weatherapi(aioclient_mock)
    provider = create_provider(
        hass,
        "weatherapi",
        api_key="test-key",
        latitude=38.8894,
        longitude=-77.0352,
    )
    result = await provider.async_fetch()
    assert result.request_count == 1
    assert result.weather.current.temperature == 21.5
    assert result.weather.current.condition == "sunny"
    assert result.weather.hourly_forecast
    assert result.weather.daily_forecast[0].native_templow == 10.0
    assert result.weather.alerts[0].event == "Wind Advisory"
    assert result.rate_limit.limit == 10
    assert result.weather.current.uv_index == 4.0


async def test_weatherapi_missing_fields_stay_none(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """Unsupported WeatherAPI fields remain None."""
    mock_weatherapi(
        aioclient_mock,
        {
            "location": {},
            "current": {"temp_c": 10.0, "condition": {"code": 1003}, "is_day": 1},
            "forecast": {"forecastday": []},
        },
    )
    provider = create_provider(hass, "weatherapi", api_key="k", latitude=1, longitude=2)
    result = await provider.async_fetch()
    assert result.weather.current.temperature == 10.0
    assert result.weather.current.uv_index is None
    assert result.weather.current.dew_point is None


async def test_weatherapi_auth_and_quota_errors(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """WeatherAPI.com maps auth, monthly quota, and per-second limit errors."""
    provider = create_provider(
        hass, "weatherapi", api_key="bad", latitude=1, longitude=2
    )
    aioclient_mock.get(
        re.compile(r"https://api\.weatherapi\.com/v1/forecast\.json.*"),
        status=401,
        json={"error": {"code": 2006}},
    )
    with pytest.raises(ProviderAuthError):
        await provider.async_fetch()

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        re.compile(r"https://api\.weatherapi\.com/v1/forecast\.json.*"),
        status=403,
        json={"error": {"code": 2007}},
    )
    with pytest.raises(ProviderRateLimitError):
        await provider.async_fetch()

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        re.compile(r"https://api\.weatherapi\.com/v1/forecast\.json.*"),
        status=429,
        json={"error": {"code": 2012}},
        headers={"Retry-After": "1"},
    )
    with pytest.raises(ProviderRateLimitError) as err:
        await provider.async_fetch()
    assert err.value.retry_after == 1.0


async def test_weatherapi_invalid_json(hass: HomeAssistant, aioclient_mock) -> None:
    """Invalid JSON becomes a provider invalid-response error."""
    aioclient_mock.get(
        re.compile(r"https://api\.weatherapi\.com/v1/forecast\.json.*"),
        text="not-json",
    )
    provider = create_provider(hass, "weatherapi", api_key="k", latitude=1, longitude=2)
    with pytest.raises(ProviderInvalidResponseError):
        await provider.async_fetch()


async def test_tomorrow_io_derives_current_from_hourly(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """Tomorrow.io current conditions come from the hourly timeline."""
    mock_tomorrow(aioclient_mock)
    provider = create_provider(
        hass, "tomorrow_io", api_key="k", latitude=1, longitude=2
    )
    result = await provider.async_fetch()
    assert result.request_count == 1
    assert result.weather.current.temperature == 18.0
    assert result.weather.current.wind_speed == pytest.approx(10.8)
    assert result.weather.current.condition == "partlycloudy"
    assert result.weather.hourly_forecast
    assert result.weather.daily_forecast[0].native_templow == 8.0
    assert result.weather.alerts == []


async def test_tomorrow_io_rate_limit(hass: HomeAssistant, aioclient_mock) -> None:
    """Tomorrow.io HTTP 429 becomes a rate-limit error."""
    aioclient_mock.get(
        re.compile(r"https://api\.tomorrow\.io/v4/weather/forecast.*"),
        status=429,
        json={"message": "rate"},
    )
    provider = create_provider(
        hass, "tomorrow_io", api_key="k", latitude=1, longitude=2
    )
    with pytest.raises(ProviderRateLimitError):
        await provider.async_fetch()


async def test_openweather_uses_two_free_endpoints(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """OpenWeather uses the free 2.5 endpoints and leaves UV unsupported."""
    mock_openweather(aioclient_mock)
    provider = create_provider(
        hass, "openweather", api_key="k", latitude=1, longitude=2
    )
    result = await provider.async_fetch()
    assert result.request_count == 2
    assert result.weather.current.temperature == 16.0
    assert result.weather.current.uv_index is None
    assert result.weather.current.dew_point is None
    assert result.weather.current.visibility == 10.0
    assert result.weather.current.wind_speed == pytest.approx(9.0)
    assert len(result.weather.hourly_forecast) == 2
    assert result.weather.daily_forecast[0].native_temperature == 17.0
    assert result.weather.daily_forecast[0].native_templow == 16.5
    assert result.weather.alerts == []


async def test_openweather_auth_and_rate_limit(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """OpenWeather maps 401 and 429 responses."""
    provider = create_provider(
        hass, "openweather", api_key="k", latitude=1, longitude=2
    )
    aioclient_mock.get(
        re.compile(r"https://api\.openweathermap\.org/data/2\.5/weather.*"),
        status=401,
        json={"cod": 401},
    )
    with pytest.raises(ProviderAuthError):
        await provider.async_fetch()

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        re.compile(r"https://api\.openweathermap\.org/data/2\.5/weather.*"),
        status=429,
        json={"cod": 429},
    )
    with pytest.raises(ProviderRateLimitError):
        await provider.async_fetch()


async def test_visual_crossing_query_cost(hass: HomeAssistant, aioclient_mock) -> None:
    """Visual Crossing records queryCost from the forecast payload."""
    mock_visual_crossing(aioclient_mock)
    provider = create_provider(
        hass, "visual_crossing", api_key="k", latitude=1, longitude=2
    )
    result = await provider.async_fetch()
    assert result.request_count == 1
    assert result.record_cost == 1
    assert result.rate_limit.query_cost == 1
    assert result.weather.current.condition == "cloudy"
    assert result.weather.hourly_forecast
    assert result.weather.daily_forecast[0].native_templow == 6.0
    assert result.weather.alerts[0].event == "Frost Advisory"


async def test_visual_crossing_auth_and_concurrency(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """Visual Crossing maps 401 and 429 responses."""
    provider = create_provider(
        hass, "visual_crossing", api_key="k", latitude=1, longitude=2
    )
    aioclient_mock.get(
        re.compile(r"https://weather\.visualcrossing\.com/.+"),
        status=401,
        json={"message": "bad key"},
    )
    with pytest.raises(ProviderAuthError):
        await provider.async_fetch()

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        re.compile(r"https://weather\.visualcrossing\.com/.+"),
        status=429,
        json={"message": "Maximum concurrent jobs has been exceeded"},
    )
    with pytest.raises(ProviderRateLimitError):
        await provider.async_fetch()


async def test_noaa_forecasts_alerts_and_null_observation_fields(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """NOAA returns twice-daily, daily, hourly, alerts, and null-safe observations."""
    mock_noaa(aioclient_mock)
    provider = create_provider(
        hass, "noaa", api_key=None, latitude=38.8894123, longitude=-77.0352123
    )
    result = await provider.async_fetch()
    assert result.request_count >= 4
    assert result.weather.current.temperature == 6.5
    assert result.weather.current.wind_gust_speed is None
    assert result.weather.current.precipitation is None
    assert result.weather.twice_daily_forecast
    assert result.weather.daily_forecast[0].native_temperature == 8
    assert result.weather.daily_forecast[0].native_templow == 1
    assert result.weather.daily_forecast[0].humidity is None
    assert result.weather.hourly_forecast[0].humidity == 50
    assert result.weather.alerts[0].sender == "NWS Baltimore"
    assert result.weather.current.uv_index is None


async def test_noaa_out_of_coverage(hass: HomeAssistant, aioclient_mock) -> None:
    """NOAA 404 InvalidPoint is reported as out of coverage."""
    aioclient_mock.get(
        re.compile(r"https://api\.weather\.gov/points/.*"),
        status=404,
        json={
            "type": "https://api.weather.gov/problems/InvalidPoint",
            "title": "Data Unavailable For Requested Point",
        },
    )
    provider = NoaaProvider(hass, api_key=None, latitude=51.5, longitude=-0.12)
    with pytest.raises(ProviderOutOfCoverageError):
        await provider.async_fetch()


async def test_noaa_points_cache_avoids_repeat_lookup(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """A cached NOAA points response is reused on the next refresh."""
    mock_noaa(aioclient_mock)
    provider = create_provider(
        hass, "noaa", api_key=None, latitude=38.8894, longitude=-77.0352
    )
    first = await provider.async_fetch()
    second = await provider.async_fetch()
    assert second.request_count < first.request_count


async def test_provider_network_error(hass: HomeAssistant, aioclient_mock) -> None:
    """Network failures become provider connection errors."""
    aioclient_mock.get(
        re.compile(r"https://api\.weatherapi\.com/v1/forecast\.json.*"),
        exc=TimeoutError(),
    )
    provider = create_provider(hass, "weatherapi", api_key="k", latitude=1, longitude=2)
    with pytest.raises(ProviderConnectionError):
        await provider.async_fetch()
