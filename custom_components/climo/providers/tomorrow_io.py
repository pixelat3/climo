"""Tomorrow.io provider adapter."""

from __future__ import annotations

from typing import Any

from homeassistant.util import dt as dt_util

from custom_components.climo.const import PROVIDER_TOMORROW_IO
from custom_components.climo.models import CurrentWeather, ForecastEntry, WeatherData

from .base import (
    ProviderCapabilities,
    ProviderFetchResult,
    ProviderMetadata,
    ProviderRateLimit,
    WeatherProvider,
)
from .conditions import tomorrow_io_condition
from .errors import ProviderAuthError, ProviderInvalidResponseError
from .util import ms_to_kmh, optional_float, optional_int, parse_datetime

CAPABILITIES = ProviderCapabilities(
    temperature=True,
    apparent_temperature=True,
    humidity=True,
    pressure=True,
    wind_speed=True,
    wind_gust_speed=True,
    wind_bearing=True,
    uv_index=True,
    visibility=True,
    cloud_coverage=True,
    precipitation=True,
    precipitation_probability=True,
    dew_point=True,
    hourly_forecast=True,
    daily_forecast=True,
    twice_daily_forecast=False,
    alerts=False,
)

METADATA = ProviderMetadata(
    provider_id=PROVIDER_TOMORROW_IO,
    name="Tomorrow.io",
    docs_url="https://docs.tomorrow.io/reference/weather-forecast",
    pricing_url="https://www.tomorrow.io/pricing/",
    free_tier_summary=(
        "Free plan: 500 requests/day, 25 requests/hour, 3 requests/second. "
        "Hourly forecast covers 120 hours and daily forecast covers 5 days."
    ),
    requires_api_key=True,
    min_safe_interval_minutes=5,
    hourly_limit=25,
    daily_limit=500,
    monthly_limit=None,
    coverage="Global",
    requests_per_refresh=1,
    capabilities=CAPABILITIES,
)


class TomorrowIoProvider(WeatherProvider):
    """Fetch weather from Tomorrow.io."""

    metadata = METADATA

    async def async_fetch(self) -> ProviderFetchResult:
        """Fetch hourly and daily timelines in one request."""
        if not self.api_key:
            raise ProviderAuthError("Tomorrow.io requires an API key")

        status, payload, headers = await self._async_request(
            "https://api.tomorrow.io/v4/weather/forecast",
            headers={"apikey": self.api_key},
            params={
                "location": f"{self.latitude},{self.longitude}",
                "units": "metric",
            },
        )
        self._raise_for_status(status, payload, headers, auth_statuses=(401, 403))
        if not isinstance(payload, dict):
            raise ProviderInvalidResponseError(
                "Tomorrow.io returned an invalid payload"
            )

        timelines = payload.get("timelines") or {}
        hourly_raw = timelines.get("hourly") or []
        daily_raw = timelines.get("daily") or []
        if not hourly_raw and not daily_raw:
            raise ProviderInvalidResponseError(
                "Tomorrow.io response is missing timelines"
            )

        hourly = [self._parse_hourly(item) for item in hourly_raw]
        hourly = [item for item in hourly if item is not None]
        daily = [self._parse_daily(item) for item in daily_raw]
        daily = [item for item in daily if item is not None]
        current = self._current_from_hourly(hourly_raw)

        rate_limit = ProviderRateLimit(
            hourly_limit=METADATA.hourly_limit,
            daily_limit=METADATA.daily_limit,
            source="estimated",
        )
        weather = WeatherData(
            provider=PROVIDER_TOMORROW_IO,
            fetched_at=dt_util.utcnow(),
            current=current,
            hourly_forecast=hourly,
            daily_forecast=daily,
            capabilities=CAPABILITIES.to_dict(),
            rate_limit=rate_limit.to_dict(),
        )
        return ProviderFetchResult(
            weather=weather,
            request_count=1,
            record_cost=1,
            rate_limit=rate_limit,
            provider_cache=self.provider_cache,
        )

    def _current_from_hourly(self, hourly_raw: list[dict[str, Any]]) -> CurrentWeather:
        """Derive current conditions from the nearest hourly timeline entry."""
        if not hourly_raw:
            return CurrentWeather()
        now = dt_util.utcnow()
        chosen = hourly_raw[0]
        chosen_delta = None
        for item in hourly_raw:
            parsed = parse_datetime(item.get("time"))
            if parsed is None:
                continue
            delta = abs((parsed - now).total_seconds())
            if chosen_delta is None or delta < chosen_delta:
                chosen = item
                chosen_delta = delta
        values = chosen.get("values") or {}
        apparent = optional_float(values.get("temperatureApparent"))
        return CurrentWeather(
            temperature=optional_float(values.get("temperature")),
            apparent_temperature=apparent,
            feels_like=apparent,
            humidity=optional_float(values.get("humidity")),
            pressure=optional_float(values.get("pressureSurfaceLevel")),
            wind_speed=ms_to_kmh(values.get("windSpeed")),
            wind_bearing=optional_float(values.get("windDirection")),
            wind_gust_speed=ms_to_kmh(values.get("windGust")),
            uv_index=optional_float(values.get("uvIndex")),
            visibility=optional_float(values.get("visibility")),
            cloud_coverage=optional_float(values.get("cloudCover")),
            precipitation=optional_float(values.get("rainIntensity")),
            condition=tomorrow_io_condition(optional_int(values.get("weatherCode"))),
            dew_point=optional_float(values.get("dewPoint")),
        )

    def _parse_hourly(self, item: dict[str, Any]) -> ForecastEntry | None:
        """Normalize one hourly timeline entry."""
        parsed = parse_datetime(item.get("time"))
        if parsed is None:
            return None
        values = item.get("values") or {}
        return ForecastEntry(
            datetime=parsed,
            condition=tomorrow_io_condition(optional_int(values.get("weatherCode"))),
            native_temperature=optional_float(values.get("temperature")),
            native_precipitation=optional_float(values.get("rainAccumulation")),
            precipitation_probability=optional_float(
                values.get("precipitationProbability")
            ),
            native_wind_speed=ms_to_kmh(values.get("windSpeed")),
            native_wind_gust_speed=ms_to_kmh(values.get("windGust")),
            wind_bearing=optional_float(values.get("windDirection")),
            humidity=optional_float(values.get("humidity")),
            cloud_coverage=optional_float(values.get("cloudCover")),
            uv_index=optional_float(values.get("uvIndex")),
            native_pressure=optional_float(values.get("pressureSurfaceLevel")),
            native_dew_point=optional_float(values.get("dewPoint")),
        )

    def _parse_daily(self, item: dict[str, Any]) -> ForecastEntry | None:
        """Normalize one daily timeline entry."""
        parsed = parse_datetime(item.get("time"))
        if parsed is None:
            return None
        values = item.get("values") or {}
        code = optional_int(
            values.get("weatherCodeFullDay")
            or values.get("weatherCodeMax")
            or values.get("weatherCode")
        )
        return ForecastEntry(
            datetime=parsed,
            condition=tomorrow_io_condition(code, True),
            native_temperature=optional_float(
                values.get("temperatureMax") or values.get("temperature")
            ),
            native_templow=optional_float(values.get("temperatureMin")),
            native_precipitation=optional_float(values.get("rainAccumulation")),
            precipitation_probability=optional_float(
                values.get("precipitationProbability")
            ),
            native_wind_speed=ms_to_kmh(
                values.get("windSpeedMax") or values.get("windSpeed")
            ),
            native_wind_gust_speed=ms_to_kmh(
                values.get("windGustMax") or values.get("windGust")
            ),
            wind_bearing=optional_float(values.get("windDirection")),
            humidity=optional_float(
                values.get("humidityAvg") or values.get("humidity")
            ),
            cloud_coverage=optional_float(
                values.get("cloudCoverAvg") or values.get("cloudCover")
            ),
            uv_index=optional_float(values.get("uvIndexMax") or values.get("uvIndex")),
            native_pressure=optional_float(values.get("pressureSurfaceLevelAvg")),
            native_dew_point=optional_float(
                values.get("dewPointAvg") or values.get("dewPoint")
            ),
            is_daytime=True,
        )
