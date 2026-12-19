"""What the bus has told us about each unit.

This module does not import Home Assistant, so it can be tested on its own.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from .protocol import Address, DataType, Msg, Packet

KNOWN_MESSAGES = {int(m) for m in Msg}

# Only these carry the unit's real state. Requests are someone asking for a
# change, and acks say nothing about the result.
STATE_TYPES = (DataType.NOTIFICATION, DataType.RESPONSE)


@dataclass
class UnitState:
    """Latest raw value of every message one unit has sent."""

    address: Address
    values: dict[int, int] = field(default_factory=dict)
    last_seen: float = 0.0
    # Values we asked for and that are not confirmed yet. Shown instead of
    # the reported value until the controller confirms or drops them.
    optimistic: dict[int, int] = field(default_factory=dict)

    def get(self, number: int) -> int | None:
        if number in self.optimistic:
            return self.optimistic[number]
        return self.values.get(number)

    def reported(self, number: int) -> int | None:
        """The value the unit itself reported last, ignoring our requests."""
        return self.values.get(number)


class BusState:
    """State for every unit on the bus, fed one packet at a time."""

    def __init__(self, clock=time.monotonic) -> None:
        self._clock = clock
        self.units: dict[Address, UnitState] = {}
        self.packets = 0
        self.unknown_messages: dict[int, int] = {}  # number -> last raw value

    def apply(self, packet: Packet) -> tuple[UnitState | None, bool]:
        """Record a packet. Returns (unit, is_new_unit); unit is None if ignored."""
        self.packets += 1
        if packet.data_type not in STATE_TYPES:
            return None, False
        source = packet.source
        if not (source.is_indoor or source.is_outdoor):
            return None, False
        unit = self.units.get(source)
        is_new = unit is None
        if is_new:
            unit = self.units[source] = UnitState(source)
        unit.last_seen = self._clock()
        for message in packet.messages:
            unit.values[message.number] = message.value
            if message.number not in KNOWN_MESSAGES:
                self.unknown_messages[message.number] = message.value
        return unit, is_new

    def is_stale(self, unit: UnitState, max_age: float) -> bool:
        return self._clock() - unit.last_seen > max_age


# Values that are never in notifications and have to be read every time.
POLLED = (Msg.DISPLAY, Msg.FILTER_HOURS, Msg.FILTER_ALARM)

# Values the indoor entities show. The unit only sends a notification when
# one changes, so after a restart or reload a steady value (the room
# temperature in a calm room) would stay unknown: read whatever is missing.
INDOOR_SHOWN = (
    Msg.POWER, Msg.MODE, Msg.FAN_MODE, Msg.SWING_VERTICAL, Msg.SWING_HORIZONTAL,
    Msg.ALT_MODE, Msg.THERMO, Msg.DEFROST, Msg.TARGET_TEMP, Msg.ROOM_TEMP,
    Msg.EVA_IN_TEMP, Msg.EVA_OUT_TEMP, Msg.HUMIDITY, Msg.FILTER_INTERVAL,
)


def indoor_reads(unit: UnitState) -> set[int]:
    """What to read from an indoor unit: the polled values and any shown value still missing."""
    return set(POLLED) | {n for n in INDOOR_SHOWN if unit.reported(n) is None}
