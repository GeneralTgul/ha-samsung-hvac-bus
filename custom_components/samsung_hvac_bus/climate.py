"""Climate entity for each indoor unit. Read-only in version 0.1."""

from __future__ import annotations

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SamsungBusConfigEntry
from .entity import UnitEntity, listen_for_units
from .protocol import (
    MODE_AUTO,
    MODE_COOL,
    MODE_DRY,
    MODE_FAN,
    MODE_HEAT,
    Msg,
    to_signed16,
)
from .state import UnitState

MODES = {
    MODE_AUTO: HVACMode.HEAT_COOL,
    MODE_COOL: HVACMode.COOL,
    MODE_DRY: HVACMode.DRY,
    MODE_FAN: HVACMode.FAN_ONLY,
    MODE_HEAT: HVACMode.HEAT,
}

ACTIVE_ACTION = {
    HVACMode.HEAT: HVACAction.HEATING,
    HVACMode.COOL: HVACAction.COOLING,
    HVACMode.DRY: HVACAction.DRYING,
    HVACMode.FAN_ONLY: HVACAction.FAN,
}


async def async_setup_entry(
    hass: HomeAssistant, entry: SamsungBusConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    hub = entry.runtime_data

    @callback
    def add(unit: UnitState) -> None:
        if unit.address.is_indoor:
            async_add_entities([SamsungClimate(hub, unit)])

    entry.async_on_unload(listen_for_units(hub, add))


class SamsungClimate(UnitEntity, ClimateEntity):
    _attr_name = None  # the device name is enough
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.OFF, *MODES.values()]
    # Declared so Home Assistant shows the target temperature; setting it is
    # refused until control is implemented.
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE
    _attr_target_temperature_step = 0.5
    _attr_min_temp = 16
    _attr_max_temp = 30

    def __init__(self, hub, unit) -> None:
        super().__init__(hub, unit, "climate")

    @property
    def hvac_mode(self) -> HVACMode | None:
        power = self.unit.get(Msg.POWER)
        if power is None:
            return None
        if not power:
            return HVACMode.OFF
        return MODES.get(self.unit.get(Msg.MODE))

    @property
    def hvac_action(self) -> HVACAction | None:
        mode = self.hvac_mode
        if mode is None:
            return None
        if mode == HVACMode.OFF:
            return HVACAction.OFF
        if self.unit.get(Msg.DEFROST) and hasattr(HVACAction, "DEFROSTING"):
            return HVACAction.DEFROSTING
        if mode in (HVACMode.HEAT, HVACMode.COOL, HVACMode.HEAT_COOL):
            thermo = self.unit.get(Msg.THERMO)
            if thermo is None:
                return None
            if not thermo:
                return HVACAction.IDLE
            if mode == HVACMode.HEAT_COOL:
                return None  # running, but the bus does not say which way
        return ACTIVE_ACTION.get(mode)

    @property
    def target_temperature(self) -> float | None:
        value = self.unit.get(Msg.TARGET_TEMP)
        return None if value is None else value / 10

    @property
    def current_temperature(self) -> float | None:
        value = self.unit.get(Msg.ROOM_TEMP)
        return None if value is None else to_signed16(value) / 10

    async def async_set_temperature(self, **kwargs) -> None:
        raise HomeAssistantError("Samsung HVAC Bus 0.1 is read-only: control comes in a later version")
