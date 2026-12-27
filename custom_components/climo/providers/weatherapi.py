"""WeatherAPI.com provider adapter."""

from __future__ import annotations

from typing import Any

from homeassistant.util import dt as dt_util

from custom_components.climo.const import PROVIDER_WEATHERAPI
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
from .conditions import weatherapi_condition
from .errors import (
    ProviderAuthError,
    ProviderInvalidResponseError,
    ProviderRateLimitError,
)
from .util import optional_float, optional_int, parse_datetime, parse_retry_after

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
    alerts=True,
)

METADATA = ProviderMetadata(
    provider_id=PROVIDER_WEATHERAPI,
    name="WeatherAPI.com",
    docs_url="https://www.weatherapi.com/docs/",
    pricing_url="https://www.weatherapi.com/pricing.aspx",
    free_tier_summary=(
        "Free plan: 100,000 calls/month, 10 requests/second, 3-day forecast, "
        "limited alerts. No credit card required."
    ),
    requires_api_key=True,
    min_safe_interval_minutes=1,
    hourly_limit=None,
    daily_limit=None,
    monthly_limit=100_000,
    coverage="Global",
    requests_per_refresh=1,
    capabilities=CAPABILITIES,
)


class WeatherApiProvider(WeatherProvider):
    """Fetch weather from WeatherAPI.com."""

    metadata = METADATA

    async def async_fetch(self) -> ProviderFetchResult:
        """Fetch current conditions, forecast, and alerts in one request."""
        if not self.api_key:
            raise ProviderAuthError("WeatherAPI.com requires an API key")

        status, payload, headers = await self._async_request(
            "https://api.weatherapi.com/v1/forecast.json",
            params={
                "key": self.api_key,
                "q": f"{self.latitude},{self.longitude}",
                "days": 3,
                "alerts": "yes",
            },
        )
        self._raise_weatherapi_errors(status, payload, headers)
        if not isinstance(payload, dict) or "current" not in payload:
            raise ProviderInvalidResponseError(
                "WeatherAPI.com response is missing data"
            )

        rate_limit = ProviderRateLimit(
            limit=optional_int(headers.get("X-RateLimit-Limit")),
            remaining=optional_int(headers.get("X-RateLimit-Remaining")),
            source="provider"
            if headers.get("X-RateLimit-Limit") or headers.get("X-RateLimit-Remaining")
            else "estimated",
            monthly_limit=METADATA.monthly_limit,
        )
        weather = self._parse(payload, rate_limit)
        return ProviderFetchResult(
            weather=weather,
            request_count=1,
            record_cost=1,
            rate_limit=rate_limit,
            provider_cache=self.provider_cache,
        )

    def _raise_weatherapi_errors(
        self, status: int, payload: Any, headers: dict[str, str]
    ) -> None:
        """Map WeatherAPI.com error codes to typed exceptions."""
        error = payload.get("error") if isinstance(payload, dict) else None
        code = error.get("code") if isinstance(error, dict) else None
        if status == 403 and code == 2007:
            raise ProviderRateLimitError("WeatherAPI.com monthly quota exhausted")
        if status == 429 or code == 2012:
            raise ProviderRateLimitError(
                "WeatherAPI.com rate limit exceeded",
                retry_after=parse_retry_after(headers.get("Retry-After")),
            )
        if status in {401, 403} or code in {1002, 2006, 2008}:
            raise ProviderAuthError("WeatherAPI.com rejected the API key")
        self._raise_for_status(status, payload, headers)

    def _parse(
        self, payload: dict[str, Any], rate_limit: ProviderRateLimit
    ) -> WeatherData:
        """Normalize a WeatherAPI.com forecast payload."""
        current_raw = payload.get("current") or {}
        location = payload.get("location") or {}
        forecast_days = (payload.get("forecast") or {}).get("forecastday") or []
        is_day = bool(current_raw.get("is_day")) if "is_day" in current_raw else None
        condition_obj = current_raw.get("condition") or {}

        astro = {}
        if forecast_days:
            astro = forecast_days[0].get("astro") or {}

        current = CurrentWeather(
            temperature=optional_float(current_raw.get("temp_c")),
            apparent_temperature=optional_float(current_raw.get("feelslike_c")),
            feels_like=optional_float(current_raw.get("feelslike_c")),
            humidity=optional_float(current_raw.get("humidity")),
            pressure=optional_float(current_raw.get("pressure_mb")),
            wind_speed=optional_float(current_raw.get("wind_kph")),
            wind_bearing=optional_float(current_raw.get("wind_degree")),
            wind_gust_speed=optional_float(current_raw.get("gust_kph")),
            uv_index=optional_float(current_raw.get("uv")),
            visibility=optional_float(current_raw.get("vis_km")),
            cloud_coverage=optional_float(current_raw.get("cloud")),
            precipitation=optional_float(current_raw.get("precip_mm")),
            condition=weatherapi_condition(
                optional_int(condition_obj.get("code")), is_day
            ),
            condition_icon=condition_obj.get("icon"),
            dew_point=optional_float(current_raw.get("dewpoint_c")),
            sunrise=_parse_astro_time(forecast_days, astro.get("sunrise"), location),
            sunset=_parse_astro_time(forecast_days, astro.get("sunset"), location),
        )

        hourly: list[ForecastEntry] = []
        daily: list[ForecastEntry] = []
        for day in forecast_days:
            day_info = day.get("day") or {}
            day_condition = (day_info.get("condition") or {}).get("code")
            daily.append(
                ForecastEntry(
                    datetime=parse_datetime(f"{day.get('date')}T00:00:00+00:00")
                    or dt_util.utcnow(),
                    condition=weatherapi_condition(optional_int(day_condition), True),
                    native_temperature=optional_float(day_info.get("maxtemp_c")),
                    native_templow=optional_float(day_info.get("mintemp_c")),
                    native_precipitation=optional_float(day_info.get("totalprecip_mm")),
                    precipitation_probability=optional_float(
                        day_info.get("daily_chance_of_rain")
                    ),
                    native_wind_speed=optional_float(day_info.get("maxwind_kph")),
                    humidity=optional_float(day_info.get("avghumidity")),
                    uv_index=optional_float(day_info.get("uv")),
                    native_pressure=None,
                    native_dew_point=None,
                    is_daytime=True,
                )
            )
            for hour in day.get("hour") or []:
                hour_is_day = bool(hour.get("is_day")) if "is_day" in hour else None
                hour_condition = (hour.get("condition") or {}).get("code")
                parsed_time = parse_datetime(hour.get("time"))
                if parsed_time is None and hour.get("time_epoch") is not None:
                    parsed_time = dt_util.utc_from_timestamp(int(hour["time_epoch"]))
                if parsed_time is None:
                    continue
                hourly.append(
                    ForecastEntry(
                        datetime=parsed_time,
                        condition=weatherapi_condition(
                            optional_int(hour_condition), hour_is_day
                        ),
                        native_temperature=optional_float(hour.get("temp_c")),
                        native_precipitation=optional_float(hour.get("precip_mm")),
                        precipitation_probability=optional_float(
                            hour.get("chance_of_rain")
                        ),
                        native_wind_speed=optional_float(hour.get("wind_kph")),
                        native_wind_gust_speed=optional_float(hour.get("gust_kph")),
                        wind_bearing=optional_float(hour.get("wind_degree")),
                        humidity=optional_float(hour.get("humidity")),
                        cloud_coverage=optional_float(hour.get("cloud")),
                        uv_index=optional_float(hour.get("uv")),
                        native_pressure=optional_float(hour.get("pressure_mb")),
                        native_dew_point=optional_float(hour.get("dewpoint_c")),
                        is_daytime=hour_is_day,
                    )
                )

        alerts = [
            WeatherAlert(
                event=alert.get("event"),
                headline=alert.get("headline"),
                severity=alert.get("severity"),
                description=alert.get("desc"),
                effective=parse_datetime(alert.get("effective")),
                expires=parse_datetime(alert.get("expires")),
                sender=alert.get("sender_name") or alert.get("areas"),
            )
            for alert in (payload.get("alerts") or {}).get("alert") or []
        ]

        return WeatherData(
            provider=PROVIDER_WEATHERAPI,
            fetched_at=dt_util.utcnow(),
            current=current,
            hourly_forecast=hourly,
            daily_forecast=daily,
            alerts=alerts,
            capabilities=CAPABILITIES.to_dict(),
            rate_limit=rate_limit.to_dict(),
        )


def _parse_astro_time(
    forecast_days: list[dict[str, Any]], value: Any, location: dict[str, Any]
) -> Any:
    """Parse WeatherAPI sunrise/sunset clock times using the forecast date."""
    if not value or not forecast_days:
        return None
    date = forecast_days[0].get("date")
    if not date:
        return None
    parsed = parse_datetime(f"{date} {value}")
    if parsed is not None:
        return parsed
    # WeatherAPI often returns "06:12 AM".
    try:
        from datetime import datetime

        naive = datetime.strptime(f"{date} {value}", "%Y-%m-%d %I:%M %p")
    except ValueError:
        return None
    tz_name = location.get("tz_id")
    if tz_name:
        try:
            from zoneinfo import ZoneInfo

            return naive.replace(tzinfo=ZoneInfo(str(tz_name)))
        except Exception:  # noqa: BLE001
            return naive
    return naive
