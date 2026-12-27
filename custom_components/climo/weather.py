"""Weather entity for Climo."""

from __future__ import annotations

from homeassistant.components.weather import (
    Forecast,
    SingleCoordinatorWeatherEntity,
    WeatherEntityFeature,
)
from homeassistant.const import (
    UnitOfLength,
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ClimoConfigEntry
from .const import DOMAIN
from .coordinator import ClimoCoordinator
from .models import ForecastEntry


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ClimoConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Climo weather entity."""
    async_add_entities([ClimoWeatherEntity(entry.runtime_data, entry)])


class ClimoWeatherEntity(SingleCoordinatorWeatherEntity[ClimoCoordinator]):
    """Native weather entity backed by the Climo coordinator."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_pressure_unit = UnitOfPressure.HPA
    _attr_native_wind_speed_unit = UnitOfSpeed.KILOMETERS_PER_HOUR
    _attr_native_visibility_unit = UnitOfLength.KILOMETERS
    _attr_native_precipitation_unit = UnitOfPrecipitationDepth.MILLIMETERS

    def __init__(self, coordinator: ClimoCoordinator, entry: ClimoConfigEntry) -> None:
        """Initialize the weather entity."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_weather"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Climo",
            manufacturer="Climo",
            model=coordinator.metadata.name,
        )
        features = WeatherEntityFeature(0)
        capabilities = coordinator.metadata.capabilities
        if capabilities.daily_forecast:
            features |= WeatherEntityFeature.FORECAST_DAILY
        if capabilities.hourly_forecast:
            features |= WeatherEntityFeature.FORECAST_HOURLY
        if capabilities.twice_daily_forecast:
            features |= WeatherEntityFeature.FORECAST_TWICE_DAILY
        self._attr_supported_features = features

    @property
    def available(self) -> bool:
        """Return True when cached or fresh weather data exists."""
        return self.coordinator.data is not None

    @property
    def condition(self) -> str | None:
        """Return the current condition."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.current.condition

    @property
    def native_temperature(self) -> float | None:
        """Return the current temperature."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.current.temperature

    @property
    def native_apparent_temperature(self) -> float | None:
        """Return the apparent temperature."""
        if self.coordinator.data is None:
            return None
        current = self.coordinator.data.current
        return current.apparent_temperature or current.feels_like

    @property
    def humidity(self) -> float | None:
        """Return the current humidity."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.current.humidity

    @property
    def native_pressure(self) -> float | None:
        """Return the current pressure."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.current.pressure

    @property
    def native_wind_speed(self) -> float | None:
        """Return the current wind speed."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.current.wind_speed

    @property
    def native_wind_gust_speed(self) -> float | None:
        """Return the current wind gust speed."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.current.wind_gust_speed

    @property
    def wind_bearing(self) -> float | None:
        """Return the current wind bearing."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.current.wind_bearing

    @property
    def uv_index(self) -> float | None:
        """Return the current UV index."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.current.uv_index

    @property
    def native_visibility(self) -> float | None:
        """Return the current visibility."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.current.visibility

    @property
    def cloud_coverage(self) -> float | None:
        """Return the current cloud coverage."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.current.cloud_coverage

    @property
    def native_dew_point(self) -> float | None:
        """Return the current dew point."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.current.dew_point

    @callback
    def _async_forecast_daily(self) -> list[Forecast] | None:
        """Return the daily forecast."""
        if (
            self.coordinator.data is None
            or not self.coordinator.metadata.capabilities.daily_forecast
        ):
            return None
        return [_forecast_dict(entry) for entry in self.coordinator.data.daily_forecast]

    @callback
    def _async_forecast_hourly(self) -> list[Forecast] | None:
        """Return the hourly forecast."""
        if (
            self.coordinator.data is None
            or not self.coordinator.metadata.capabilities.hourly_forecast
        ):
            return None
        return [
            _forecast_dict(entry) for entry in self.coordinator.data.hourly_forecast
        ]

    @callback
    def _async_forecast_twice_daily(self) -> list[Forecast] | None:
        """Return the twice-daily forecast."""
        if (
            self.coordinator.data is None
            or not self.coordinator.metadata.capabilities.twice_daily_forecast
        ):
            return None
        return [
            _forecast_dict(entry)
            for entry in self.coordinator.data.twice_daily_forecast
        ]


def _forecast_dict(entry: ForecastEntry) -> Forecast:
    """Convert a forecast entry into a Home Assistant forecast dict."""
    forecast: Forecast = {"datetime": entry.datetime.isoformat()}
    if entry.condition is not None:
        forecast["condition"] = entry.condition
    if entry.native_temperature is not None:
        forecast["native_temperature"] = entry.native_temperature
    if entry.native_templow is not None:
        forecast["native_templow"] = entry.native_templow
    if entry.native_precipitation is not None:
        forecast["native_precipitation"] = entry.native_precipitation
    if entry.precipitation_probability is not None:
        forecast["precipitation_probability"] = entry.precipitation_probability
    if entry.native_wind_speed is not None:
        forecast["native_wind_speed"] = entry.native_wind_speed
    if entry.native_wind_gust_speed is not None:
        forecast["native_wind_gust_speed"] = entry.native_wind_gust_speed
    if entry.wind_bearing is not None:
        forecast["wind_bearing"] = entry.wind_bearing
    if entry.humidity is not None:
        forecast["humidity"] = entry.humidity
    if entry.cloud_coverage is not None:
        forecast["cloud_coverage"] = entry.cloud_coverage
    if entry.uv_index is not None:
        forecast["uv_index"] = entry.uv_index
    if entry.native_pressure is not None:
        forecast["native_pressure"] = entry.native_pressure
    if entry.native_dew_point is not None:
        forecast["native_dew_point"] = entry.native_dew_point
    if entry.is_daytime is not None:
        forecast["is_daytime"] = entry.is_daytime
    return forecast
