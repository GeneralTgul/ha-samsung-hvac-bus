"""Switches for indoor units: the display light."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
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
            async_add_entities([DisplaySwitch(hub, unit)])

    entry.async_on_unload(listen_for_units(hub, add))


class DisplaySwitch(UnitEntity, SwitchEntity):
    """The light on the front of the unit (0x4016, read every few minutes)."""

    _attr_translation_key = "display"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, hub, unit) -> None:
        super().__init__(hub, unit, "display")

    @property
    def is_on(self) -> bool | None:
        value = self.unit.get(Msg.DISPLAY)
        return None if value is None else bool(value)

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.hub.request(self.unit, {Msg.DISPLAY: 1})

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.hub.request(self.unit, {Msg.DISPLAY: 0})
