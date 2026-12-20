"""Samsung NASA protocol codec for the F1/F2 RS485 bus.

The frame layout, message kinds, address classes and the resync rules are
ported from the ESPHome component esphome_samsung_hvac_bus
(https://github.com/omerfaruk-aran/esphome_samsung_hvac_bus),
Copyright (c) 2024 Ömer Faruk ARAN, originally developed by lanwin,
used under the MIT License. See LICENSE.

This module has no Home Assistant dependency so it can be tested on its own.

Frame layout:
    0x32 | size (2, big endian) | source (3) | destination (3) | command (3)
    | capacity (1) | messages ... | crc16 (2, big endian) | 0x34

The total frame length is size + 2. The CRC is CRC-16/XMODEM over the bytes
from the source address up to, but not including, the CRC itself.
"""

from __future__ import annotations

import binascii
from dataclasses import dataclass, field
from enum import IntEnum

START_BYTE = 0x32
END_BYTE = 0x34
MIN_SIZE = 14
MAX_SIZE = 1500


class AddressClass(IntEnum):
    """First byte of an address."""

    OUTDOOR = 0x10
    INDOOR = 0x20
    WIRED_REMOTE = 0x50
    WIFI_KIT = 0x62
    JIG_TESTER = 0x80


class PacketType(IntEnum):
    """Upper nibble of the second command byte."""

    STANDBY = 0
    NORMAL = 1
    GATHERING = 2
    INSTALL = 3
    DOWNLOAD = 4


class DataType(IntEnum):
    """Lower nibble of the second command byte."""

    UNDEFINED = 0
    READ = 1
    WRITE = 2
    REQUEST = 3
    NOTIFICATION = 4
    RESPONSE = 5
    ACK = 6
    NACK = 7


class MessageKind(IntEnum):
    """Bits 9-10 of the message number give the payload size."""

    ENUM = 0  # 1 byte
    VARIABLE = 1  # 2 bytes
    LONG_VARIABLE = 2  # 4 bytes
    STRUCTURE = 3  # rest of the packet


class Msg(IntEnum):
    """Message numbers this integration understands."""

    POWER = 0x4000
    MODE = 0x4001
    MODE_REAL = 0x4002
    FAN_MODE = 0x4006
    FAN_MODE_REAL = 0x4007
    SWING_VERTICAL = 0x4011
    DISPLAY = 0x4016  # not in notifications: read with a Read request
    FILTER_RESET = 0x4025  # command only: 1 resets the filter hours; reads 0xff
    FILTER_ALARM = 0x4027  # 1 when the filter needs cleaning
    THERMO = 0x4028
    DEFROST = 0x402E
    SILENCE = 0x4046
    HUMIDITY = 0x4038
    ALT_MODE = 0x4060  # the presets: none, sleep, quiet, eco
    SWING_HORIZONTAL = 0x407E
    TARGET_TEMP = 0x4201
    FILTER_HOURS = 0x4222  # hours since the filter was reset (read only)
    ROOM_TEMP = 0x4204
    EVA_IN_TEMP = 0x4205
    EVA_OUT_TEMP = 0x4206
    FILTER_INTERVAL = 0x42E5  # cleaning interval in hours (500 on an AR70F)
    OUTDOOR_TEMP = 0x8204
    OUTDOOR_CURRENT = 0x8217
    ERROR_CODE = 0x8235
    POWER_CONSUMPTION = 0x8413
    ENERGY_CONSUMPTION = 0x8414


# Mode values on the wire (0x4001).
MODE_AUTO = 0
MODE_COOL = 1
MODE_DRY = 2
MODE_FAN = 3
MODE_HEAT = 4

# Preset values on the wire (0x4060), each accepted by an AR70F in heat mode.
# 9 (WindFree in other projects) is acknowledged but not applied there.
ALT_NONE = 0
ALT_SLEEP = 1
ALT_QUIET = 2
ALT_ECO = 7

# Fan values on the wire (0x4006). 0x4007 reports 10-15 for auto.
FAN_AUTO = 0
FAN_LOW = 1
FAN_MID = 2
FAN_HIGH = 3
FAN_TURBO = 4


# Our own address on the bus, the same one the ESPHome component uses.
OWN_ADDRESS_TEXT = "80.ff.00"


def crc16(data: bytes) -> int:
    """CRC-16/XMODEM as used by NASA frames."""
    return binascii.crc_hqx(data, 0)


def to_signed16(value: int) -> int:
    """Interpret a 16-bit value as signed (temperatures can be negative)."""
    return value - 0x10000 if value >= 0x8000 else value


@dataclass(frozen=True)
class Address:
    """A three-byte bus address, written as 20.00.00."""

    klass: int
    channel: int
    address: int

    @classmethod
    def from_bytes(cls, data: bytes) -> Address:
        return cls(data[0], data[1], data[2])

    @classmethod
    def parse(cls, text: str) -> Address:
        parts = [int(p, 16) for p in text.split(".")]
        if len(parts) != 3:
            raise ValueError(f"Bad address {text!r}")
        return cls(*parts)

    def to_bytes(self) -> bytes:
        return bytes((self.klass, self.channel, self.address))

    def __str__(self) -> str:
        return f"{self.klass:02x}.{self.channel:02x}.{self.address:02x}"

    @property
    def is_indoor(self) -> bool:
        return self.klass == AddressClass.INDOOR

    @property
    def is_outdoor(self) -> bool:
        return self.klass == AddressClass.OUTDOOR


@dataclass(frozen=True)
class Message:
    """One message in a packet: a number and its raw value."""

    number: int
    raw: bytes

    @property
    def kind(self) -> MessageKind:
        return MessageKind((self.number >> 9) & 0x3)

    @property
    def value(self) -> int:
        """Unsigned integer value (structures return 0)."""
        if self.kind == MessageKind.STRUCTURE:
            return 0
        return int.from_bytes(self.raw, "big")

    def to_bytes(self) -> bytes:
        return self.number.to_bytes(2, "big") + self.raw

    @classmethod
    def make(cls, number: int, value: int) -> Message:
        size = {MessageKind.ENUM: 1, MessageKind.VARIABLE: 2, MessageKind.LONG_VARIABLE: 4}.get(
            MessageKind((number >> 9) & 0x3)
        )
        if size is None:
            raise ValueError(f"Cannot build a structure message 0x{number:04x}")
        return cls(number, (value & ((1 << (8 * size)) - 1)).to_bytes(size, "big"))


@dataclass
class Packet:
    """A decoded NASA packet."""

    source: Address
    destination: Address
    packet_info: bool
    protocol_version: int
    retry_count: int
    packet_type: int
    data_type: int
    packet_number: int
    messages: list[Message] = field(default_factory=list)

    @classmethod
    def decode(cls, frame: bytes) -> Packet:
        """Decode one complete frame, including start, CRC and end bytes."""
        if len(frame) < MIN_SIZE + 2 or frame[0] != START_BYTE or frame[-1] != END_BYTE:
            raise ValueError("Not a NASA frame")
        size = int.from_bytes(frame[1:3], "big")
        if size + 2 != len(frame):
            raise ValueError("Size field does not match frame length")
        body = frame[3:-3]
        if crc16(body) != int.from_bytes(frame[-3:-1], "big"):
            raise ValueError("CRC mismatch")
        cmd = body[6:9]
        packet = cls(
            source=Address.from_bytes(body[0:3]),
            destination=Address.from_bytes(body[3:6]),
            packet_info=bool(cmd[0] & 0x80),
            protocol_version=(cmd[0] >> 5) & 0x3,
            retry_count=(cmd[0] >> 3) & 0x3,
            packet_type=cmd[1] >> 4,
            data_type=cmd[1] & 0x0F,
            packet_number=cmd[2],
        )
        capacity = body[9]
        pos = 10
        for _ in range(capacity):
            if pos + 2 > len(body):
                raise ValueError("Truncated message list")
            number = int.from_bytes(body[pos : pos + 2], "big")
            kind = MessageKind((number >> 9) & 0x3)
            if kind == MessageKind.STRUCTURE:
                if capacity != 1:
                    raise ValueError("Structure message in a multi-message packet")
                raw = body[pos + 2 :]
            else:
                length = {MessageKind.ENUM: 1, MessageKind.VARIABLE: 2, MessageKind.LONG_VARIABLE: 4}[kind]
                raw = body[pos + 2 : pos + 2 + length]
                if len(raw) != length:
                    raise ValueError("Truncated message value")
            packet.messages.append(Message(number, bytes(raw)))
            pos += 2 + len(raw)
        return packet

    def encode(self) -> bytes:
        """Encode the packet as a complete frame."""
        cmd0 = (0x80 if self.packet_info else 0) | ((self.protocol_version & 3) << 5) | ((self.retry_count & 3) << 3)
        cmd1 = ((self.packet_type & 0xF) << 4) | (self.data_type & 0xF)
        body = (
            self.source.to_bytes()
            + self.destination.to_bytes()
            + bytes((cmd0, cmd1, self.packet_number & 0xFF, len(self.messages)))
            + b"".join(m.to_bytes() for m in self.messages)
        )
        size = len(body) + 4  # size counts itself (2), the CRC (2) and the body
        return bytes((START_BYTE,)) + size.to_bytes(2, "big") + body + crc16(body).to_bytes(2, "big") + bytes((END_BYTE,))


class FrameDecoder:
    """Turns a byte stream into packets, resynchronising on bad data.

    Rules (from the ESPHome component): when the start byte, size or end
    byte is wrong, drop one byte and search again; when the CRC is wrong the
    frame boundary is already trusted, so drop the whole frame.
    """

    def __init__(self) -> None:
        self._buffer = bytearray()
        self.frames = 0
        self.crc_errors = 0
        self.dropped_bytes = 0

    def feed(self, data: bytes) -> list[Packet]:
        self._buffer.extend(data)
        packets: list[Packet] = []
        buf = self._buffer
        while True:
            start = buf.find(START_BYTE)
            if start < 0:
                self.dropped_bytes += len(buf)
                buf.clear()
                break
            if start:
                self.dropped_bytes += start
                del buf[:start]
            if len(buf) < 3:
                break
            size = int.from_bytes(buf[1:3], "big")
            if not MIN_SIZE <= size <= MAX_SIZE:
                self.dropped_bytes += 1
                del buf[0]
                continue
            total = size + 2
            if len(buf) < total:
                break
            if buf[total - 1] != END_BYTE:
                self.dropped_bytes += 1
                del buf[0]
                continue
            frame = bytes(buf[:total])
            del buf[:total]
            try:
                packets.append(Packet.decode(frame))
                self.frames += 1
            except ValueError:
                self.crc_errors += 1
        return packets


OWN_ADDRESS = Address.parse(OWN_ADDRESS_TEXT)


def build_packet(
    destination: Address, data_type: int, packet_number: int, values: dict[int, int]
) -> Packet:
    """A packet from us: a Request to change values or a Read to fetch them.

    For a Read the values are ignored and sent as 0, as the unit expects.
    """
    read = data_type == DataType.READ
    return Packet(
        source=OWN_ADDRESS,
        destination=destination,
        packet_info=True,
        protocol_version=2,
        retry_count=0,
        packet_type=PacketType.NORMAL,
        data_type=data_type,
        packet_number=packet_number,
        messages=[Message.make(number, 0 if read else value) for number, value in values.items()],
    )
