"""Ties the bus link, the bus state and the controller to Home Assistant."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval

from .client import BusClient
from .const import POLL_INTERVAL, SIGNAL_CONNECTION, SIGNAL_NEW_DEVICE, SIGNAL_UPDATE, STALE_AFTER
from .control import Controller
from .protocol import Address, Msg, Packet
from .state import BusState, UnitState

_LOGGER = logging.getLogger(__name__)

# Values that are never in notifications and have to be read.
POLLED = (Msg.DISPLAY,)


class BusHub:
    """One bridge, one bus, any number of units."""

    def __init__(self, hass: HomeAssistant, entry_id: str, host: str, port: int) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.state = BusState()
        self.client = BusClient(host, port, self._handle_packet, self._handle_connection)
        self.controller = Controller(self.state, self.client.send, self._signal_update)
        self._logged_unknown: set[int] = set()
        self._unsub_poll = None

    async def async_start(self) -> None:
        self.controller.start()
        await self.client.start()
        self._unsub_poll = async_track_time_interval(
            self.hass, self._poll, timedelta(seconds=POLL_INTERVAL)
        )

    async def async_stop(self) -> None:
        if self._unsub_poll is not None:
            self._unsub_poll()
            self._unsub_poll = None
        await self.controller.stop()
        await self.client.stop()

    def is_available(self, unit: UnitState) -> bool:
        return self.client.connected and not self.state.is_stale(unit, STALE_AFTER)

    def request(self, unit: UnitState, values: dict[int, int]) -> None:
        """Queue a change for a unit; the entities show it at once."""
        if not self.is_available(unit):
            raise HomeAssistantError(f"Samsung unit {unit.address} is not reachable")
        self.controller.request(unit.address, values)

    @callback
    def _poll(self, _now=None) -> None:
        if not self.client.connected:
            return
        for unit in self.state.units.values():
            if unit.address.is_indoor:
                self.controller.read(unit.address, POLLED)

    @callback
    def _signal_update(self, address: Address) -> None:
        async_dispatcher_send(self.hass, SIGNAL_UPDATE.format(entry_id=self.entry_id, address=address))

    @callback
    def _handle_packet(self, packet: Packet) -> None:
        unit, is_new = self.state.apply(packet)
        # After the state, so a read answer is recorded before it is awaited.
        self.controller.handle_packet(packet)
        if unit is None:
            return
        for number in self.state.unknown_messages.keys() - self._logged_unknown:
            self._logged_unknown.add(number)
            _LOGGER.debug("Unknown message 0x%04x from %s", number, unit.address)
        if is_new:
            _LOGGER.info("Found unit %s", unit.address)
            async_dispatcher_send(self.hass, SIGNAL_NEW_DEVICE.format(entry_id=self.entry_id), unit)
            if unit.address.is_indoor:
                self.controller.read(unit.address, POLLED)
        self._signal_update(unit.address)

    @callback
    def _handle_connection(self, connected: bool) -> None:
        async_dispatcher_send(self.hass, SIGNAL_CONNECTION.format(entry_id=self.entry_id), connected)
        if connected:
            self._poll()
