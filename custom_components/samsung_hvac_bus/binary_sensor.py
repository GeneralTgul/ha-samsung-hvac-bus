"""Binary sensors for indoor units: the filter alarm."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SamsungBusConfigEntry
from .entity import UnitEntity, listen_for_units
from .protocol import Msg
from .state import UnitState


async def async_setup_entry(
    hass: HomeAssistant, entry: SamsungBusConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    hub = entry.runtime_data

    @callback
    def add(unit: UnitState) -> None:
        if unit.address.is_indoor:
            async_add_entities([FilterAlarm(hub, unit)])

    entry.async_on_unload(listen_for_units(hub, add))


class FilterAlarm(UnitEntity, BinarySensorEntity):
    """On when the unit asks for the filter to be cleaned (0x4027, read every few minutes)."""

    _attr_translation_key = "filter_alarm"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:air-filter"

    def __init__(self, hub, unit) -> None:
        super().__init__(hub, unit, "filter_alarm")

    @property
    def is_on(self) -> bool | None:
        value = self.unit.get(Msg.FILTER_ALARM)
        return None if value is None else bool(value)
