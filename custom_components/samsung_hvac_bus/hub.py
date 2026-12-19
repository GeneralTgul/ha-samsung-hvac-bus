"""Ties the bus link and the bus state to Home Assistant."""

from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .client import BusClient
from .const import SIGNAL_CONNECTION, SIGNAL_NEW_DEVICE, SIGNAL_UPDATE, STALE_AFTER
from .protocol import Packet
from .state import BusState, UnitState

_LOGGER = logging.getLogger(__name__)


class BusHub:
    """One bridge, one bus, any number of units."""

    def __init__(self, hass: HomeAssistant, entry_id: str, host: str, port: int) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.state = BusState()
        self.client = BusClient(host, port, self._handle_packet, self._handle_connection)
        self._logged_unknown: set[int] = set()

    async def async_start(self) -> None:
        await self.client.start()

    async def async_stop(self) -> None:
        await self.client.stop()

    def is_available(self, unit: UnitState) -> bool:
        return self.client.connected and not self.state.is_stale(unit, STALE_AFTER)

    @callback
    def _handle_packet(self, packet: Packet) -> None:
        unit, is_new = self.state.apply(packet)
        if unit is None:
            return
        for number in self.state.unknown_messages.keys() - self._logged_unknown:
            self._logged_unknown.add(number)
            _LOGGER.debug("Unknown message 0x%04x from %s", number, unit.address)
        if is_new:
            _LOGGER.info("Found unit %s", unit.address)
            async_dispatcher_send(self.hass, SIGNAL_NEW_DEVICE.format(entry_id=self.entry_id), unit)
        async_dispatcher_send(
            self.hass, SIGNAL_UPDATE.format(entry_id=self.entry_id, address=unit.address)
        )

    @callback
    def _handle_connection(self, connected: bool) -> None:
        async_dispatcher_send(self.hass, SIGNAL_CONNECTION.format(entry_id=self.entry_id), connected)
