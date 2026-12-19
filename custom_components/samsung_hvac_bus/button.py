"""Buttons for indoor units: reset the filter after cleaning it."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
            async_add_entities([FilterResetButton(hub, unit)])

    entry.async_on_unload(listen_for_units(hub, add))


class FilterResetButton(UnitEntity, ButtonEntity):
    """Sets the filter hours back to 0 (0x4025 = 1); confirmed when 0x4222 reads 0."""

    _attr_translation_key = "filter_reset"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:air-filter"

    def __init__(self, hub, unit) -> None:
        super().__init__(hub, unit, "filter_reset")

    async def async_press(self) -> None:
        self.hub.request(self.unit, {Msg.FILTER_RESET: 1})
