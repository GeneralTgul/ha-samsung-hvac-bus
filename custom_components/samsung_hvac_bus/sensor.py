"""Sensors for indoor and outdoor units."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SamsungBusConfigEntry
from .entity import UnitEntity, listen_for_units
from .protocol import Msg, to_signed16
from .state import UnitState


def _temperature(raw: int) -> float:
    return to_signed16(raw) / 10


@dataclass(frozen=True, kw_only=True)
class BusSensorDescription(SensorEntityDescription):
    message: int
    convert: Callable[[int], float | int] = lambda raw: raw


TEMPERATURE = {
    "device_class": SensorDeviceClass.TEMPERATURE,
    "state_class": SensorStateClass.MEASUREMENT,
    "native_unit_of_measurement": UnitOfTemperature.CELSIUS,
    "convert": _temperature,
}

INDOOR_SENSORS = (
    BusSensorDescription(key="room_temperature", translation_key="room_temperature",
                         message=Msg.ROOM_TEMP, **TEMPERATURE),
    BusSensorDescription(key="evaporator_in_temperature", translation_key="evaporator_in_temperature",
                         message=Msg.EVA_IN_TEMP, entity_category=EntityCategory.DIAGNOSTIC,
                         **TEMPERATURE),
    BusSensorDescription(key="evaporator_out_temperature", translation_key="evaporator_out_temperature",
                         message=Msg.EVA_OUT_TEMP, entity_category=EntityCategory.DIAGNOSTIC,
                         **TEMPERATURE),
    # Many wall units report a fixed value here; off until proven useful.
    BusSensorDescription(key="humidity", device_class=SensorDeviceClass.HUMIDITY,
                         state_class=SensorStateClass.MEASUREMENT,
                         native_unit_of_measurement=PERCENTAGE, message=Msg.HUMIDITY,
                         entity_registry_enabled_default=False),
    # Not in notifications: read with a Read request on every poll.
    BusSensorDescription(key="filter_hours", translation_key="filter_hours",
                         message=Msg.FILTER_HOURS, device_class=SensorDeviceClass.DURATION,
                         state_class=SensorStateClass.TOTAL_INCREASING,
                         native_unit_of_measurement=UnitOfTime.HOURS, icon="mdi:air-filter"),
    BusSensorDescription(key="filter_interval", translation_key="filter_interval",
                         message=Msg.FILTER_INTERVAL, device_class=SensorDeviceClass.DURATION,
                         native_unit_of_measurement=UnitOfTime.HOURS,
                         entity_category=EntityCategory.DIAGNOSTIC, icon="mdi:air-filter"),
)

OUTDOOR_SENSORS = (
    BusSensorDescription(key="outdoor_temperature", translation_key="outdoor_temperature",
                         message=Msg.OUTDOOR_TEMP, **TEMPERATURE),
    BusSensorDescription(key="power", device_class=SensorDeviceClass.POWER,
                         state_class=SensorStateClass.MEASUREMENT,
                         native_unit_of_measurement=UnitOfPower.WATT,
                         message=Msg.POWER_CONSUMPTION),
    BusSensorDescription(key="energy", device_class=SensorDeviceClass.ENERGY,
                         state_class=SensorStateClass.TOTAL_INCREASING,
                         native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
                         suggested_display_precision=1,
                         message=Msg.ENERGY_CONSUMPTION, convert=lambda raw: raw / 1000),
    # Scale 0.1 A: 26 with 559 W reported at the same time (2.6 A at 230 V).
    BusSensorDescription(key="current", device_class=SensorDeviceClass.CURRENT,
                         state_class=SensorStateClass.MEASUREMENT,
                         native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
                         suggested_display_precision=1, entity_category=EntityCategory.DIAGNOSTIC,
                         entity_registry_enabled_default=False,
                         message=Msg.OUTDOOR_CURRENT, convert=lambda raw: raw / 10),
    BusSensorDescription(key="error_code", translation_key="error_code",
                         entity_category=EntityCategory.DIAGNOSTIC, message=Msg.ERROR_CODE),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: SamsungBusConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    hub = entry.runtime_data

    @callback
    def add(unit: UnitState) -> None:
        descriptions = INDOOR_SENSORS if unit.address.is_indoor else OUTDOOR_SENSORS
        async_add_entities(BusSensor(hub, unit, d) for d in descriptions)

    entry.async_on_unload(listen_for_units(hub, add))


class BusSensor(UnitEntity, SensorEntity):
    entity_description: BusSensorDescription

    def __init__(self, hub, unit, description: BusSensorDescription) -> None:
        super().__init__(hub, unit, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | int | None:
        raw = self.unit.get(self.entity_description.message)
        return None if raw is None else self.entity_description.convert(raw)
