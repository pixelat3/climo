"""National Weather Service (NOAA) provider adapter."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from homeassistant.util import dt as dt_util

from custom_components.climo.const import (
    NOAA_POINTS_CACHE_TTL,
    NOAA_USER_AGENT,
    PROVIDER_NOAA,
)
from custom_components.climo.models import (
    CurrentWeather,
    ForecastEntry,
    WeatherAlert,
    WeatherData,
)

from .base import (
    ProviderCapabilities,
    ProviderFetchResult,
    ProviderMetadata,
    ProviderRateLimit,
    WeatherProvider,
)
from .conditions import text_condition
from .errors import (
    ProviderInvalidResponseError,
    ProviderOutOfCoverageError,
)
from .util import (
    nested_quantity,
    optional_float,
    pa_to_hpa,
    parse_datetime,
    parse_speed_kmh,
    parse_wind_bearing,
)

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
    cloud_coverage=False,
    precipitation=True,
    precipitation_probability=True,
    dew_point=True,
    hourly_forecast=True,
    daily_forecast=True,
    twice_daily_forecast=True,
    alerts=True,
)

METADATA = ProviderMetadata(
    provider_id=PROVIDER_NOAA,
    name="National Weather Service (NOAA)",
    docs_url="https://www.weather.gov/documentation/services-web-api",
    pricing_url="https://www.weather.gov/documentation/services-web-api",
    free_tier_summary=(
        "Free public API with no API key. Coverage is limited to the United States "
        "and its territories. A User-Agent header is required."
    ),
    requires_api_key=False,
    min_safe_interval_minutes=1,
    hourly_limit=None,
    daily_limit=None,
    monthly_limit=None,
    coverage="United States only",
    requests_per_refresh=4,
    capabilities=CAPABILITIES,
)

NOAA_HEADERS = {
    "User-Agent": NOAA_USER_AGENT,
    "Accept": "application/geo+json",
}


class NoaaProvider(WeatherProvider):
    """Fetch weather from api.weather.gov."""

    metadata = METADATA

    async def async_fetch(self) -> ProviderFetchResult:
        """Fetch NOAA point metadata, forecasts, observation, and alerts."""
        request_count = 0
        lat = round(self.latitude, 4)
        lon = round(self.longitude, 4)
        points = await self._async_get_points(lat, lon)
        request_count += points[1]
        point_data = points[0]

        forecast_url = _with_si_units(point_data["forecast"])
        hourly_url = _with_si_units(point_data["forecastHourly"])
        station_id = await self._async_get_station_id(point_data)
        request_count += station_id[1]

        forecast_status, forecast_payload, forecast_headers = await self._async_request(
            forecast_url, headers=NOAA_HEADERS
        )
        request_count += 1
        self._raise_for_status(
            forecast_status, forecast_payload, forecast_headers, auth_statuses=()
        )

        hourly_status, hourly_payload, hourly_headers = await self._async_request(
            hourly_url, headers=NOAA_HEADERS
        )
        request_count += 1
        self._raise_for_status(
            hourly_status, hourly_payload, hourly_headers, auth_statuses=()
        )

        observation_payload = None
        if station_id[0]:
            obs_status, observation_payload, obs_headers = await self._async_request(
                f"https://api.weather.gov/stations/{station_id[0]}/observations/latest",
                headers=NOAA_HEADERS,
            )
            request_count += 1
            if obs_status >= 400:
                observation_payload = None

        alerts_status, alerts_payload, alerts_headers = await self._async_request(
            "https://api.weather.gov/alerts/active",
            headers=NOAA_HEADERS,
            params={"point": f"{lat},{lon}"},
        )
        request_count += 1
        if alerts_status >= 400:
            alerts_payload = {"features": []}
        else:
            self._raise_for_status(
                alerts_status, alerts_payload, alerts_headers, auth_statuses=()
            )

        twice_daily = self._parse_twice_daily(forecast_payload)
        daily = self._aggregate_daily(twice_daily)
        hourly = self._parse_hourly(hourly_payload)
        current = self._parse_current(observation_payload, hourly, twice_daily)
        alerts = self._parse_alerts(alerts_payload)
        rate_limit = ProviderRateLimit(source="estimated")
        weather = WeatherData(
            provider=PROVIDER_NOAA,
            fetched_at=dt_util.utcnow(),
            current=current,
            hourly_forecast=hourly,
            daily_forecast=daily,
            twice_daily_forecast=twice_daily,
            alerts=alerts,
            capabilities=CAPABILITIES.to_dict(),
            rate_limit=rate_limit.to_dict(),
        )
        self.provider_cache["last_request_count"] = request_count
        return ProviderFetchResult(
            weather=weather,
            request_count=request_count,
            record_cost=request_count,
            rate_limit=rate_limit,
            provider_cache=self.provider_cache,
        )

    async def _async_get_points(
        self, lat: float, lon: float
    ) -> tuple[dict[str, Any], int]:
        """Return cached or freshly resolved /points metadata."""
        cached = self.provider_cache.get("points")
        fetched_at = parse_datetime(self.provider_cache.get("points_fetched_at"))
        cache_key = f"{lat},{lon}"
        if (
            isinstance(cached, dict)
            and fetched_at is not None
            and self.provider_cache.get("points_key") == cache_key
            and dt_util.utcnow() - fetched_at < NOAA_POINTS_CACHE_TTL
            and cached.get("forecast")
            and cached.get("forecastHourly")
        ):
            return cached, 0

        status, payload, headers = await self._async_request(
            f"https://api.weather.gov/points/{lat},{lon}",
            headers=NOAA_HEADERS,
        )
        if status == 404 or _is_invalid_point(payload):
            raise ProviderOutOfCoverageError(
                "National Weather Service coverage is limited to the United States"
            )
        self._raise_for_status(status, payload, headers, auth_statuses=())
        properties = payload.get("properties") if isinstance(payload, dict) else None
        if not isinstance(properties, dict):
            raise ProviderInvalidResponseError("NOAA points response is missing data")
        cached_points = {
            "forecast": properties.get("forecast"),
            "forecastHourly": properties.get("forecastHourly"),
            "observationStations": properties.get("observationStations"),
        }
        if not cached_points["forecast"] or not cached_points["forecastHourly"]:
            raise ProviderInvalidResponseError("NOAA points response is missing URLs")
        self.provider_cache["points"] = cached_points
        self.provider_cache["points_fetched_at"] = dt_util.utcnow().isoformat()
        self.provider_cache["points_key"] = cache_key
        return cached_points, 1

    async def _async_get_station_id(
        self, point_data: dict[str, Any]
    ) -> tuple[str | None, int]:
        """Return a cached observation station ID or resolve one."""
        cached_station = self.provider_cache.get("station_id")
        if cached_station:
            return str(cached_station), 0
        stations_url = point_data.get("observationStations")
        if not stations_url:
            return None, 0
        status, payload, headers = await self._async_request(
            stations_url, headers=NOAA_HEADERS
        )
        if status >= 400:
            return None, 1
        self._raise_for_status(status, payload, headers, auth_statuses=())
        features = payload.get("features") if isinstance(payload, dict) else None
        station_id = None
        if features:
            props = features[0].get("properties") or {}
            station_id = props.get("stationIdentifier")
        if station_id:
            self.provider_cache["station_id"] = station_id
        return station_id, 1

    def _parse_twice_daily(self, payload: Any) -> list[ForecastEntry]:
        """Normalize NOAA 12-hour forecast periods."""
        periods = ((payload or {}).get("properties") or {}).get("periods") or []
        entries: list[ForecastEntry] = []
        for period in periods:
            parsed = parse_datetime(period.get("startTime"))
            if parsed is None:
                continue
            is_day = period.get("isDaytime")
            temp = optional_float(period.get("temperature"))
            entries.append(
                ForecastEntry(
                    datetime=parsed,
                    condition=text_condition(period.get("shortForecast"), is_day),
                    native_temperature=temp if is_day is not False else None,
                    native_templow=temp if is_day is False else None,
                    precipitation_probability=nested_quantity(
                        period.get("probabilityOfPrecipitation")
                    ),
                    native_wind_speed=parse_speed_kmh(period.get("windSpeed")),
                    wind_bearing=parse_wind_bearing(period.get("windDirection")),
                    humidity=nested_quantity(period.get("relativeHumidity")),
                    native_dew_point=nested_quantity(period.get("dewpoint")),
                    is_daytime=None if is_day is None else bool(is_day),
                )
            )
        return entries

    def _aggregate_daily(self, periods: list[ForecastEntry]) -> list[ForecastEntry]:
        """Aggregate 12-hour periods into calendar-day min/max values."""
        grouped: dict[str, list[ForecastEntry]] = defaultdict(list)
        for period in periods:
            grouped[period.datetime.date().isoformat()].append(period)

        daily: list[ForecastEntry] = []
        for day, entries in grouped.items():
            highs = [
                entry.native_temperature
                for entry in entries
                if entry.native_temperature is not None
            ]
            lows = [
                entry.native_templow
                for entry in entries
                if entry.native_templow is not None
            ]
            pops = [
                entry.precipitation_probability
                for entry in entries
                if entry.precipitation_probability is not None
            ]
            daytime = next((entry for entry in entries if entry.is_daytime), entries[0])
            parsed = parse_datetime(f"{day}T00:00:00+00:00")
            if parsed is None:
                continue
            daily.append(
                ForecastEntry(
                    datetime=parsed,
                    condition=daytime.condition,
                    native_temperature=max(highs) if highs else None,
                    native_templow=min(lows) if lows else None,
                    precipitation_probability=max(pops) if pops else None,
                    native_wind_speed=daytime.native_wind_speed,
                    wind_bearing=daytime.wind_bearing,
                    is_daytime=True,
                )
            )
        return daily

    def _parse_hourly(self, payload: Any) -> list[ForecastEntry]:
        """Normalize NOAA hourly forecast periods."""
        periods = ((payload or {}).get("properties") or {}).get("periods") or []
        entries: list[ForecastEntry] = []
        for period in periods:
            parsed = parse_datetime(period.get("startTime"))
            if parsed is None:
                continue
            is_day = period.get("isDaytime")
            entries.append(
                ForecastEntry(
                    datetime=parsed,
                    condition=text_condition(period.get("shortForecast"), is_day),
                    native_temperature=optional_float(period.get("temperature")),
                    precipitation_probability=nested_quantity(
                        period.get("probabilityOfPrecipitation")
                    ),
                    native_wind_speed=parse_speed_kmh(period.get("windSpeed")),
                    wind_bearing=parse_wind_bearing(period.get("windDirection")),
                    humidity=nested_quantity(period.get("relativeHumidity")),
                    native_dew_point=nested_quantity(period.get("dewpoint")),
                    is_daytime=None if is_day is None else bool(is_day),
                )
            )
        return entries

    def _parse_current(
        self,
        observation_payload: Any,
        hourly: list[ForecastEntry],
        twice_daily: list[ForecastEntry],
    ) -> CurrentWeather:
        """Normalize the latest station observation, falling back to forecast."""
        props = {}
        if isinstance(observation_payload, dict):
            props = observation_payload.get("properties") or {}
        temperature = nested_quantity(props.get("temperature"))
        dew_point = nested_quantity(props.get("dewpoint"))
        humidity = nested_quantity(props.get("relativeHumidity"))
        pressure = pa_to_hpa(nested_quantity(props.get("barometricPressure")))
        if pressure is None:
            pressure = pa_to_hpa(nested_quantity(props.get("seaLevelPressure")))
        wind_speed = nested_quantity(props.get("windSpeed"))
        wind_gust = nested_quantity(props.get("windGust"))
        visibility_m = nested_quantity(props.get("visibility"))
        visibility = None if visibility_m is None else visibility_m / 1000.0
        heat_index = nested_quantity(props.get("heatIndex"))
        wind_chill = nested_quantity(props.get("windChill"))
        apparent = heat_index if heat_index is not None else wind_chill
        precip = nested_quantity(props.get("precipitationLastHour"))
        condition_text = props.get("textDescription")
        fallback = hourly[0] if hourly else (twice_daily[0] if twice_daily else None)
        return CurrentWeather(
            temperature=temperature
            if temperature is not None
            else (fallback.native_temperature if fallback else None),
            apparent_temperature=apparent,
            feels_like=apparent,
            humidity=humidity
            if humidity is not None
            else (fallback.humidity if fallback else None),
            pressure=pressure,
            wind_speed=wind_speed
            if wind_speed is not None
            else (fallback.native_wind_speed if fallback else None),
            wind_bearing=nested_quantity(props.get("windDirection"))
            if nested_quantity(props.get("windDirection")) is not None
            else (fallback.wind_bearing if fallback else None),
            wind_gust_speed=wind_gust,
            visibility=visibility,
            precipitation=precip,
            condition=text_condition(condition_text)
            or (fallback.condition if fallback else None),
            dew_point=dew_point
            if dew_point is not None
            else (fallback.native_dew_point if fallback else None),
        )

    def _parse_alerts(self, payload: Any) -> list[WeatherAlert]:
        """Normalize active NOAA alerts."""
        features = payload.get("features") if isinstance(payload, dict) else None
        alerts: list[WeatherAlert] = []
        for feature in features or []:
            props = feature.get("properties") or {}
            alerts.append(
                WeatherAlert(
                    event=props.get("event"),
                    headline=props.get("headline"),
                    severity=props.get("severity"),
                    description=props.get("description"),
                    effective=parse_datetime(
                        props.get("effective") or props.get("onset")
                    ),
                    expires=parse_datetime(props.get("expires") or props.get("ends")),
                    sender=props.get("senderName"),
                )
            )
        return alerts


def _with_si_units(url: str) -> str:
    """Request NOAA forecast values in SI units."""
    if "units=" in url:
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}units=si"


def _is_invalid_point(payload: Any) -> bool:
    """Return True when NOAA reports an InvalidPoint problem."""
    if not isinstance(payload, dict):
        return False
    problem_type = str(payload.get("type") or "")
    return problem_type.endswith("InvalidPoint")
