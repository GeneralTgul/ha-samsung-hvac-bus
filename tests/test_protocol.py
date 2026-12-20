"""Tests for the NASA codec.

The two request vectors come from the ESPHome component's test suite
(esphome_samsung_hvac_bus, MIT). The capture is 40 seconds of real traffic
from a Samsung AR70F wall unit, recorded through an Elfin EW11.
"""

from __future__ import annotations

from conftest import CAPTURE
from samsung_hvac_bus import protocol

POWER_ON = bytes.fromhex("32001180ff00200000c0130101400001c24734")
SET_TEMP = bytes.fromhex("32001280ff00200002c013f201420101186e5434")


def test_decode_power_on_vector():
    packet = protocol.Packet.decode(POWER_ON)
    assert str(packet.source) == "80.ff.00"
    assert str(packet.destination) == "20.00.00"
    assert packet.data_type == protocol.DataType.REQUEST
    assert packet.packet_type == protocol.PacketType.NORMAL
    assert packet.packet_number == 1
    assert [(m.number, m.value) for m in packet.messages] == [(protocol.Msg.POWER, 1)]


def test_decode_set_temperature_vector():
    packet = protocol.Packet.decode(SET_TEMP)
    assert packet.packet_number == 0xF2
    assert [(m.number, m.value) for m in packet.messages] == [(protocol.Msg.TARGET_TEMP, 280)]


def test_encode_round_trip():
    for frame in (POWER_ON, SET_TEMP):
        assert protocol.Packet.decode(frame).encode() == frame


def test_build_request_matches_vector():
    packet = protocol.Packet(
        source=protocol.Address.parse("80.ff.00"),
        destination=protocol.Address.parse("20.00.00"),
        packet_info=True,
        protocol_version=2,
        retry_count=0,
        packet_type=protocol.PacketType.NORMAL,
        data_type=protocol.DataType.REQUEST,
        packet_number=1,
        messages=[protocol.Message.make(protocol.Msg.POWER, 1)],
    )
    assert packet.encode() == POWER_ON


def test_bad_crc_rejected():
    broken = bytearray(POWER_ON)
    broken[-4] ^= 0xFF
    try:
        protocol.Packet.decode(bytes(broken))
    except ValueError:
        return
    raise AssertionError("CRC error not detected")


def test_capture_decodes_cleanly():
    decoder = protocol.FrameDecoder()
    packets = decoder.feed(CAPTURE)
    assert len(packets) == 69
    assert decoder.crc_errors == 0
    sources = {str(p.source) for p in packets}
    assert sources == {"10.00.00", "20.00.00"}


def test_capture_values():
    values = {}
    for packet in protocol.FrameDecoder().feed(CAPTURE):
        if packet.data_type != protocol.DataType.NOTIFICATION:
            continue
        for message in packet.messages:
            values[(str(packet.source), message.number)] = message.value
    indoor = "20.00.00"
    assert values[(indoor, protocol.Msg.POWER)] == 1
    assert values[(indoor, protocol.Msg.MODE)] == protocol.MODE_HEAT
    assert values[(indoor, protocol.Msg.TARGET_TEMP)] == 240
    assert protocol.to_signed16(values[(indoor, protocol.Msg.ROOM_TEMP)]) == 240
    assert protocol.to_signed16(values[("10.00.00", protocol.Msg.OUTDOOR_TEMP)]) == 50


def test_byte_by_byte_feed_gives_same_result():
    decoder = protocol.FrameDecoder()
    packets = []
    for byte in CAPTURE:
        packets.extend(decoder.feed(bytes((byte,))))
    assert len(packets) == 69


def test_garbage_between_frames_is_skipped():
    decoder = protocol.FrameDecoder()
    packets = decoder.feed(b"\xf9\xfb\x32\x00\x01\xff" + POWER_ON + b"\x55\x55" + SET_TEMP)
    assert len(packets) == 2


def test_negative_temperature():
    assert protocol.to_signed16(0xFFCE) == -50
    assert protocol.to_signed16(0x00FA) == 250
