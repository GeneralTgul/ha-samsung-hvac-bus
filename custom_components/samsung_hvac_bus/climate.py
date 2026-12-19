"""Climate entity for each indoor unit."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SamsungBusConfigEntry
from .entity import UnitEntity, listen_for_units
from .protocol import (
    ALT_ECO,
    ALT_NONE,
    ALT_QUIET,
    ALT_SLEEP,
    FAN_AUTO,
    FAN_HIGH,
    FAN_LOW,
    FAN_MID,
    FAN_TURBO,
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
MODES_TO_WIRE = {v: k for k, v in MODES.items()}

# The same names as Samsung's SmartThings integration, so automations carry over.
FAN_MODES = {FAN_AUTO: "auto", FAN_LOW: "low", FAN_MID: "medium", FAN_HIGH: "high", FAN_TURBO: "turbo"}
FAN_TO_WIRE = {v: k for k, v in FAN_MODES.items()}

PRESETS = {ALT_NONE: "none", ALT_SLEEP: "sleep", ALT_QUIET: "quiet", ALT_ECO: "eco"}
PRESET_TO_WIRE = {v: k for k, v in PRESETS.items()}

SWING_OFF, SWING_VERTICAL, SWING_HORIZONTAL, SWING_BOTH = "off", "vertical", "horizontal", "both"
# (vertical 0x4011, horizontal 0x407e)
SWING_TO_WIRE = {
    SWING_OFF: (0, 0),
    SWING_VERTICAL: (1, 0),
    SWING_HORIZONTAL: (0, 1),
    SWING_BOTH: (1, 1),
}
SWING_FROM_WIRE = {v: k for k, v in SWING_TO_WIRE.items()}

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
    _attr_translation_key = "samsung"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.OFF, *MODES.values()]
    _attr_fan_modes = list(FAN_MODES.values())
    _attr_preset_modes = list(PRESETS.values())
    _attr_swing_modes = list(SWING_TO_WIRE)
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.SWING_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )
    _attr_target_temperature_step = 0.5
    _attr_min_temp = 16
    _attr_max_temp = 30

    def __init__(self, hub, unit) -> None:
        super().__init__(hub, unit, "climate")

    # -- state ------------------------------------------------------------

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
    def native_target_temperature(self) -> float | None:
        value = self.unit.get(Msg.TARGET_TEMP)
        return None if value is None else value / 10

    @property
    def native_current_temperature(self) -> float | None:
        value = self.unit.get(Msg.ROOM_TEMP)
        return None if value is None else to_signed16(value) / 10

    @property
    def fan_mode(self) -> str | None:
        return FAN_MODES.get(self.unit.get(Msg.FAN_MODE))

    @property
    def preset_mode(self) -> str | None:
        return PRESETS.get(self.unit.get(Msg.ALT_MODE))

    @property
    def swing_mode(self) -> str | None:
        vertical = self.unit.get(Msg.SWING_VERTICAL)
        horizontal = self.unit.get(Msg.SWING_HORIZONTAL)
        if vertical is None or horizontal is None:
            return None
        return SWING_FROM_WIRE.get((1 if vertical else 0, 1 if horizontal else 0))

    # -- control ----------------------------------------------------------

    def _send(self, values: dict[int, int]) -> None:
        self.hub.request(self.unit, values)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        values: dict[int, int] = {}
        if (mode := kwargs.get(ATTR_HVAC_MODE)) is not None:
            values.update(_hvac_mode_values(mode))
        if (temperature := kwargs.get(ATTR_TEMPERATURE)) is not None:
            values[Msg.TARGET_TEMP] = int(round(float(temperature) * 2)) * 5  # 0.5 steps, x10
        if values:
            self._send(values)

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        self._send(_hvac_mode_values(hvac_mode))

    async def async_turn_on(self) -> None:
        self._send({Msg.POWER: 1})

    async def async_turn_off(self) -> None:
        self._send({Msg.POWER: 0})

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        if fan_mode not in FAN_TO_WIRE:
            raise ServiceValidationError(f"Unknown fan mode {fan_mode}")
        self._send({Msg.FAN_MODE: FAN_TO_WIRE[fan_mode]})

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if preset_mode not in PRESET_TO_WIRE:
            raise ServiceValidationError(f"Unknown preset {preset_mode}")
        self._send({Msg.ALT_MODE: PRESET_TO_WIRE[preset_mode]})

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        if swing_mode not in SWING_TO_WIRE:
            raise ServiceValidationError(f"Unknown swing mode {swing_mode}")
        vertical, horizontal = SWING_TO_WIRE[swing_mode]
        self._send({Msg.SWING_VERTICAL: vertical, Msg.SWING_HORIZONTAL: horizontal})


def _hvac_mode_values(hvac_mode: HVACMode | str) -> dict[int, int]:
    """Off is power 0. Any other mode needs power 1 too: the mode alone does
    not switch the unit on."""
    hvac_mode = HVACMode(hvac_mode)
    if hvac_mode == HVACMode.OFF:
        return {Msg.POWER: 0}
    if hvac_mode not in MODES_TO_WIRE:
        raise ServiceValidationError(f"Unsupported mode {hvac_mode}")
    return {Msg.POWER: 1, Msg.MODE: MODES_TO_WIRE[hvac_mode]}
