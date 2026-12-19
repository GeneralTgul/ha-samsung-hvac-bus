"""Base entity: one unit on the bus."""

from __future__ import annotations

from collections.abc import Callable

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, SIGNAL_CONNECTION, SIGNAL_NEW_DEVICE, SIGNAL_UPDATE
from .hub import BusHub
from .state import UnitState


def unit_identifier(hub: BusHub, unit: UnitState) -> tuple[str, str]:
    return (DOMAIN, f"{hub.entry_id}_{unit.address}")


class UnitEntity(Entity):
    """An entity that follows one unit and updates when it sends a packet."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hub: BusHub, unit: UnitState, key: str) -> None:
        self.hub = hub
        self.unit = unit
        self._attr_unique_id = f"{hub.entry_id}_{unit.address}_{key}"
        kind = "Indoor unit" if unit.address.is_indoor else "Outdoor unit"
        via = None
        if unit.address.is_indoor:
            outdoor = next((u for u in hub.state.units.values() if u.address.is_outdoor), None)
            if outdoor is not None:
                via = unit_identifier(hub, outdoor)
        # Built in one go: device infos are dataclasses now, and setting a
        # key afterwards is deprecated.
        self._attr_device_info = DeviceInfo(
            identifiers={unit_identifier(hub, unit)},
            manufacturer="Samsung",
            name=f"Samsung {kind.lower()} {unit.address}",
            model=kind,
            **({"via_device": via} if via is not None else {}),
        )

    @property
    def available(self) -> bool:
        return self.hub.is_available(self.unit)

    async def async_added_to_hass(self) -> None:
        entry_id = self.hub.entry_id
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_UPDATE.format(entry_id=entry_id, address=self.unit.address),
                self._handle_update,
            )
        )
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL_CONNECTION.format(entry_id=entry_id), self._handle_connection
            )
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    @callback
    def _handle_connection(self, _connected: bool) -> None:
        self.async_write_ha_state()


def listen_for_units(
    hub: BusHub, add: Callable[[UnitState], None]
) -> Callable[[], None]:
    """Call add() for every unit already known and for every new one."""
    for unit in list(hub.state.units.values()):
        add(unit)
    return async_dispatcher_connect(
        hub.hass, SIGNAL_NEW_DEVICE.format(entry_id=hub.entry_id), add
    )
