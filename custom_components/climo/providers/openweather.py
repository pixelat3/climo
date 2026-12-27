"""OpenWeather provider adapter using the free 2.5 endpoints."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from homeassistant.util import dt as dt_util

from custom_components.climo.const import PROVIDER_OPENWEATHER
from custom_components.climo.models import CurrentWeather, ForecastEntry, WeatherData

from .base import (
    ProviderCapabilities,
    ProviderFetchResult,
    ProviderMetadata,
    ProviderRateLimit,
    WeatherProvider,
)
from .conditions import openweather_condition
from .errors import (
    ProviderAuthError,
    ProviderInvalidResponseError,
    ProviderRateLimitError,
)
from .util import meters_to_km, ms_to_kmh, optional_float, optional_int, parse_datetime

CAPABILITIES = ProviderCapabilities(
    temperature=True,
    apparent_temperature=True,
    humidity=True,
    pressure=True,
    wind_speed=True,
    wind_gust_speed=True,
    wind_bearing=True,
    uv_index=False,
    visibility=True,
    cloud_coverage=True,
    precipitation=True,
    precipitation_probability=True,
    dew_point=False,
    hourly_forecast=True,
    daily_forecast=True,
    twice_daily_forecast=False,
    alerts=False,
)

METADATA = ProviderMetadata(
    provider_id=PROVIDER_OPENWEATHER,
    name="OpenWeather",
    docs_url="https://openweathermap.org/api",
    pricing_url="https://openweathermap.org/price",
    free_tier_summary=(
        "Free plan: 60 calls/minute and 1,000,000 calls/month on the 2.5 "
        "current weather and 5-day/3-hour forecast endpoints. No credit card required."
    ),
    requires_api_key=True,
    min_safe_interval_minutes=1,
    hourly_limit=None,
    daily_limit=None,
    monthly_limit=1_000_000,
    coverage="Global",
    requests_per_refresh=2,
    capabilities=CAPABILITIES,
)


class OpenWeatherProvider(WeatherProvider):
    """Fetch weather from OpenWeather 2.5 endpoints."""

    metadata = METADATA

    async def async_fetch(self) -> ProviderFetchResult:
        """Fetch current weather and the 3-hour forecast."""
        if not self.api_key:
            raise ProviderAuthError("OpenWeather requires an API key")

        params = {
            "lat": self.latitude,
            "lon": self.longitude,
            "appid": self.api_key,
            "units": "metric",
        }
        current_status, current_payload, current_headers = await self._async_request(
            "https://api.openweathermap.org/data/2.5/weather",
            params=params,
        )
        self._raise_openweather_errors(current_status, current_payload, current_headers)

        forecast_status, forecast_payload, forecast_headers = await self._async_request(
            "https://api.openweathermap.org/data/2.5/forecast",
            params=params,
        )
        self._raise_openweather_errors(
            forecast_status, forecast_payload, forecast_headers
        )

        if not isinstance(current_payload, dict) or not isinstance(
            forecast_payload, dict
        ):
            raise ProviderInvalidResponseError(
                "OpenWeather returned an invalid payload"
            )

        hourly = self._parse_hourly(forecast_payload.get("list") or [])
        daily = self._aggregate_daily(hourly)
        current = self._parse_current(current_payload)
        rate_limit = ProviderRateLimit(
            monthly_limit=METADATA.monthly_limit,
            source="estimated",
        )
        weather = WeatherData(
            provider=PROVIDER_OPENWEATHER,
            fetched_at=dt_util.utcnow(),
            current=current,
            hourly_forecast=hourly,
            daily_forecast=daily,
            capabilities=CAPABILITIES.to_dict(),
            rate_limit=rate_limit.to_dict(),
        )
        return ProviderFetchResult(
            weather=weather,
            request_count=2,
            record_cost=2,
            rate_limit=rate_limit,
            provider_cache=self.provider_cache,
        )

    def _raise_openweather_errors(
        self, status: int, payload: Any, headers: dict[str, str]
    ) -> None:
        """Map OpenWeather HTTP errors to typed exceptions."""
        if status == 401:
            raise ProviderAuthError("OpenWeather rejected the API key")
        if status == 429:
            raise ProviderRateLimitError("OpenWeather rate limit exceeded")
        self._raise_for_status(status, payload, headers, auth_statuses=(401,))

    def _parse_current(self, payload: dict[str, Any]) -> CurrentWeather:
        """Normalize the current weather payload."""
        weather = (payload.get("weather") or [{}])[0]
        main = payload.get("main") or {}
        wind = payload.get("wind") or {}
        clouds = payload.get("clouds") or {}
        rain = payload.get("rain") or {}
        snow = payload.get("snow") or {}
        sys_data = payload.get("sys") or {}
        precipitation = optional_float(rain.get("1h"))
        if precipitation is None:
            precipitation = optional_float(snow.get("1h"))
        sunrise = _from_unix(sys_data.get("sunrise"))
        sunset = _from_unix(sys_data.get("sunset"))
        icon = weather.get("icon")
        feels = optional_float(main.get("feels_like"))
        return CurrentWeather(
            temperature=optional_float(main.get("temp")),
            apparent_temperature=feels,
            feels_like=feels,
            humidity=optional_float(main.get("humidity")),
            pressure=optional_float(main.get("pressure")),
            wind_speed=ms_to_kmh(wind.get("speed")),
            wind_bearing=optional_float(wind.get("deg")),
            wind_gust_speed=ms_to_kmh(wind.get("gust")),
            visibility=meters_to_km(payload.get("visibility")),
            cloud_coverage=optional_float(clouds.get("all")),
            precipitation=precipitation,
            condition=openweather_condition(optional_int(weather.get("id")), icon),
            condition_icon=icon,
            sunrise=sunrise,
            sunset=sunset,
        )

    def _parse_hourly(self, items: list[dict[str, Any]]) -> list[ForecastEntry]:
        """Normalize 3-hour forecast slots as hourly forecast entries."""
        entries: list[ForecastEntry] = []
        for item in items:
            parsed = parse_datetime(item.get("dt_txt")) or _from_unix(item.get("dt"))
            if parsed is None:
                continue
            weather = (item.get("weather") or [{}])[0]
            main = item.get("main") or {}
            wind = item.get("wind") or {}
            clouds = item.get("clouds") or {}
            rain = item.get("rain") or {}
            snow = item.get("snow") or {}
            precipitation = optional_float(rain.get("3h"))
            if precipitation is None:
                precipitation = optional_float(snow.get("3h"))
            pop = optional_float(item.get("pop"))
            sys_data = item.get("sys") or {}
            pod = sys_data.get("pod")
            entries.append(
                ForecastEntry(
                    datetime=parsed,
                    condition=openweather_condition(
                        optional_int(weather.get("id")), weather.get("icon")
                    ),
                    native_temperature=optional_float(main.get("temp")),
                    native_precipitation=precipitation,
                    precipitation_probability=None if pop is None else pop * 100.0,
                    native_wind_speed=ms_to_kmh(wind.get("speed")),
                    native_wind_gust_speed=ms_to_kmh(wind.get("gust")),
                    wind_bearing=optional_float(wind.get("deg")),
                    humidity=optional_float(main.get("humidity")),
                    cloud_coverage=optional_float(clouds.get("all")),
                    native_pressure=optional_float(main.get("pressure")),
                    is_daytime=None if pod is None else pod == "d",
                )
            )
        return entries

    def _aggregate_daily(self, hourly: list[ForecastEntry]) -> list[ForecastEntry]:
        """Aggregate 3-hour slots into calendar-day min/max/pop values."""
        grouped: dict[str, list[ForecastEntry]] = defaultdict(list)
        for entry in hourly:
            grouped[entry.datetime.date().isoformat()].append(entry)

        daily: list[ForecastEntry] = []
        for day, entries in grouped.items():
            temps = [
                entry.native_temperature
                for entry in entries
                if entry.native_temperature is not None
            ]
            pops = [
                entry.precipitation_probability
                for entry in entries
                if entry.precipitation_probability is not None
            ]
            precips = [
                entry.native_precipitation
                for entry in entries
                if entry.native_precipitation is not None
            ]
            winds = [
                entry.native_wind_speed
                for entry in entries
                if entry.native_wind_speed is not None
            ]
            humidity = [
                entry.humidity for entry in entries if entry.humidity is not None
            ]
            midday = next(
                (entry for entry in entries if entry.is_daytime),
                entries[0],
            )
            daily.append(
                ForecastEntry(
                    datetime=datetime.fromisoformat(f"{day}T00:00:00+00:00"),
                    condition=midday.condition,
                    native_temperature=max(temps) if temps else None,
                    native_templow=min(temps) if temps else None,
                    native_precipitation=sum(precips) if precips else None,
                    precipitation_probability=max(pops) if pops else None,
                    native_wind_speed=max(winds) if winds else None,
                    humidity=(sum(humidity) / len(humidity)) if humidity else None,
                    is_daytime=True,
                )
            )
        return daily


def _from_unix(value: Any) -> datetime | None:
    """Convert a unix timestamp to UTC."""
    number = optional_int(value)
    if number is None:
        return None
    return datetime.fromtimestamp(number, tz=UTC)
