"""Sensor entities for Climo."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    DEGREE,
    PERCENTAGE,
    EntityCategory,
    UnitOfLength,
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import ClimoConfigEntry
from .const import DOMAIN
from .coordinator import ClimoCoordinator
from .models import WeatherData


@dataclass(frozen=True, kw_only=True)
class ClimoSensorDescription(SensorEntityDescription):
    """Describe a Climo sensor."""

    value_fn: Callable[[ClimoCoordinator], Any]
    capability: str | None = None


def _current_value(attr: str) -> Callable[[ClimoCoordinator], Any]:
    """Return a getter for a current-weather attribute."""

    def _getter(coordinator: ClimoCoordinator) -> Any:
        data: WeatherData | None = coordinator.data
        if data is None:
            return None
        return getattr(data.current, attr)

    return _getter


def _precip_probability(coordinator: ClimoCoordinator) -> float | None:
    """Return precipitation probability from the nearest hourly forecast."""
    data = coordinator.data
    if data is None or not data.hourly_forecast:
        return None
    return data.hourly_forecast[0].precipitation_probability


def _freshness_minutes(coordinator: ClimoCoordinator) -> float | None:
    """Return minutes since the last successful update."""
    if coordinator.last_success_at is None:
        return None
    delta = dt_util.utcnow() - coordinator.last_success_at
    return round(delta.total_seconds() / 60.0, 1)


def _provider_status(coordinator: ClimoCoordinator) -> str:
    """Return a compact provider status string."""
    if coordinator.delay_reason:
        return coordinator.delay_reason
    if coordinator.last_error:
        return "error"
    if coordinator.last_success_at:
        return "ok"
    return "pending"


SENSORS: tuple[ClimoSensorDescription, ...] = (
    ClimoSensorDescription(
        key="temperature",
        name="Climo Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_current_value("temperature"),
        capability="temperature",
    ),
    ClimoSensorDescription(
        key="feels_like",
        name="Climo Feels Like",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_current_value("feels_like"),
        capability="apparent_temperature",
    ),
    ClimoSensorDescription(
        key="humidity",
        name="Climo Humidity",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_current_value("humidity"),
        capability="humidity",
    ),
    ClimoSensorDescription(
        key="pressure",
        name="Climo Pressure",
        native_unit_of_measurement=UnitOfPressure.HPA,
        device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_current_value("pressure"),
        capability="pressure",
    ),
    ClimoSensorDescription(
        key="wind_speed",
        name="Climo Wind Speed",
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        device_class=SensorDeviceClass.WIND_SPEED,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_current_value("wind_speed"),
        capability="wind_speed",
    ),
    ClimoSensorDescription(
        key="wind_gust",
        name="Climo Wind Gusts",
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        device_class=SensorDeviceClass.WIND_SPEED,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_current_value("wind_gust_speed"),
        capability="wind_gust_speed",
    ),
    ClimoSensorDescription(
        key="wind_direction",
        name="Climo Wind Direction",
        native_unit_of_measurement=DEGREE,
        device_class=SensorDeviceClass.WIND_DIRECTION,
        state_class=SensorStateClass.MEASUREMENT_ANGLE,
        value_fn=_current_value("wind_bearing"),
        capability="wind_bearing",
    ),
    ClimoSensorDescription(
        key="uv_index",
        name="Climo UV Index",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:weather-sunny",
        value_fn=_current_value("uv_index"),
        capability="uv_index",
    ),
    ClimoSensorDescription(
        key="visibility",
        name="Climo Visibility",
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_current_value("visibility"),
        capability="visibility",
    ),
    ClimoSensorDescription(
        key="cloud_coverage",
        name="Climo Cloud Coverage",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:cloud",
        value_fn=_current_value("cloud_coverage"),
        capability="cloud_coverage",
    ),
    ClimoSensorDescription(
        key="precipitation",
        name="Climo Precipitation",
        native_unit_of_measurement=UnitOfPrecipitationDepth.MILLIMETERS,
        device_class=SensorDeviceClass.PRECIPITATION,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_current_value("precipitation"),
        capability="precipitation",
    ),
    ClimoSensorDescription(
        key="precipitation_probability",
        name="Climo Precipitation Probability",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:weather-pouring",
        value_fn=_precip_probability,
        capability="precipitation_probability",
    ),
    ClimoSensorDescription(
        key="dew_point",
        name="Climo Dew Point",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_current_value("dew_point"),
        capability="dew_point",
    ),
    ClimoSensorDescription(
        key="last_successful_update",
        name="Climo Last Successful Update",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda coordinator: coordinator.last_success_at,
    ),
    ClimoSensorDescription(
        key="data_freshness",
        name="Climo Data Freshness",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:clock-outline",
        value_fn=_freshness_minutes,
    ),
    ClimoSensorDescription(
        key="api_requests_hour",
        name="Climo API Requests This Hour",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:counter",
        value_fn=lambda coordinator: coordinator.requests_current_hour,
    ),
    ClimoSensorDescription(
        key="api_requests_today",
        name="Climo API Requests Today",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:counter",
        value_fn=lambda coordinator: coordinator.requests_current_day,
    ),
    ClimoSensorDescription(
        key="provider_status",
        name="Climo Provider Status",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:weather-partly-cloudy",
        value_fn=_provider_status,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ClimoConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up capability-gated Climo sensors."""
    coordinator = entry.runtime_data
    capabilities = coordinator.metadata.capabilities.to_dict()
    entities = [
        ClimoSensor(coordinator, entry, description)
        for description in SENSORS
        if description.capability is None or capabilities.get(description.capability)
    ]
    async_add_entities(entities)


class ClimoSensor(CoordinatorEntity[ClimoCoordinator], SensorEntity):
    """A coordinator-backed Climo sensor."""

    entity_description: ClimoSensorDescription
    _attr_has_entity_name = False

    def __init__(
        self,
        coordinator: ClimoCoordinator,
        entry: ClimoConfigEntry,
        description: ClimoSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Climo",
            manufacturer="Climo",
            model=coordinator.metadata.name,
        )

    @property
    def native_value(self) -> Any:
        """Return the sensor value."""
        value = self.entity_description.value_fn(self.coordinator)
        if isinstance(value, datetime):
            return value
        return value
