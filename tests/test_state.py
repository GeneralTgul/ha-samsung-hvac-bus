"""Tests for the bus state, fed with the real capture."""

from __future__ import annotations

from conftest import CAPTURE
from samsung_hvac_bus.protocol import (
    Address,
    DataType,
    FrameDecoder,
    Message,
    Msg,
    Packet,
    PacketType,
)
from samsung_hvac_bus.state import BusState, UnitState, indoor_reads

INDOOR = Address.parse("20.00.00")
OUTDOOR = Address.parse("10.00.00")


def _state_from_capture() -> BusState:
    state = BusState(clock=lambda: 100.0)
    for packet in FrameDecoder().feed(CAPTURE):
        state.apply(packet)
    return state


def test_units_found():
    assert set(_state_from_capture().units) == {INDOOR, OUTDOOR}


def test_values_from_capture():
    state = _state_from_capture()
    indoor, outdoor = state.units[INDOOR], state.units[OUTDOOR]
    assert indoor.get(Msg.POWER) == 1
    assert indoor.get(Msg.MODE) == 4  # heat
    assert indoor.get(Msg.TARGET_TEMP) == 240
    assert indoor.get(Msg.ROOM_TEMP) == 240
    assert outdoor.get(Msg.OUTDOOR_TEMP) == 50
    assert outdoor.get(Msg.POWER_CONSUMPTION) == 496
    assert outdoor.get(Msg.ENERGY_CONSUMPTION) == 517790


def _packet(data_type: int, value: int) -> Packet:
    return Packet(
        source=INDOOR,
        destination=Address.parse("b0.00.ff"),
        packet_info=True,
        protocol_version=2,
        retry_count=0,
        packet_type=PacketType.NORMAL,
        data_type=data_type,
        packet_number=1,
        messages=[Message.make(Msg.TARGET_TEMP, value)],
    )


def test_only_notifications_change_state():
    state = BusState()
    state.apply(_packet(DataType.NOTIFICATION, 240))
    unit, _ = state.apply(_packet(DataType.REQUEST, 300))
    assert unit is None
    assert state.units[INDOOR].get(Msg.TARGET_TEMP) == 240


def test_new_unit_reported_once():
    state = BusState()
    assert state.apply(_packet(DataType.NOTIFICATION, 240))[1] is True
    assert state.apply(_packet(DataType.NOTIFICATION, 245))[1] is False


def test_stale():
    now = [0.0]
    state = BusState(clock=lambda: now[0])
    unit, _ = state.apply(_packet(DataType.NOTIFICATION, 240))
    now[0] = 299.0
    assert not state.is_stale(unit, 300)
    now[0] = 301.0
    assert state.is_stale(unit, 300)


def test_indoor_reads_fills_what_is_missing():
    # A calm room sends no room temperature after a reload, so it is read.
    unit = UnitState(address=INDOOR)
    assert Msg.ROOM_TEMP in indoor_reads(unit)
    assert Msg.DISPLAY in indoor_reads(unit)
    unit.values[Msg.ROOM_TEMP] = 192
    reads = indoor_reads(unit)
    assert Msg.ROOM_TEMP not in reads
    assert Msg.DISPLAY in reads  # never in notifications, always read
