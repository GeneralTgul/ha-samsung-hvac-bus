"""Tests for sending: the frames, the queue and the confirmation rules.

The frame vectors are requests that an AR50F accepted on 2026-12-19 (each was
acknowledged and the new value was reported back). The capture holds the bus
traffic around one of them: the ack and the notification with the new value.
"""

from __future__ import annotations

import asyncio
import pathlib

from samsung_hvac_bus import protocol
from samsung_hvac_bus.control import Controller
from samsung_hvac_bus.protocol import Address, DataType, Msg, Packet, build_packet
from samsung_hvac_bus.state import BusState

INDOOR = Address.parse("20.00.00")
FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "capture_ar50f_set_temperature_2026-12-19.bin"

# (data type, packet number, values, frame as sent and accepted)
ACCEPTED = [
    (DataType.REQUEST, 247, {Msg.TARGET_TEMP: 245}, "32001280ff00200000c013f701420100f5f48034"),
    (DataType.REQUEST, 192, {Msg.POWER: 1, Msg.MODE: 4}, "32001480ff00200000c013c00240000140010426d434"),
    (DataType.REQUEST, 79, {Msg.POWER: 0}, "32001180ff00200000c0134f014000000ca634"),
    (DataType.REQUEST, 16, {Msg.SWING_VERTICAL: 1}, "32001180ff00200000c01310014011015c0e34"),
    (DataType.REQUEST, 38, {Msg.SWING_HORIZONTAL: 0}, "32001180ff00200000c0132601407e00965034"),
    (DataType.REQUEST, 237, {Msg.FAN_MODE: 1}, "32001180ff00200000c013ed01400601d8c634"),
    (DataType.REQUEST, 131, {Msg.ALT_MODE: 2}, "32001180ff00200000c01383014060029f5d34"),
    (DataType.REQUEST, 40, {Msg.FAN_MODE: 0, Msg.ALT_MODE: 2}, "32001480ff00200000c0132802400600406002abdb34"),
    (DataType.REQUEST, 176, {Msg.DISPLAY: 0}, "32001180ff00200000c013b001401600ffdc34"),
    (DataType.READ, 99, {Msg.SWING_VERTICAL: 0, Msg.DISPLAY: 0, Msg.TARGET_TEMP: 0},
     "32001880ff00200000c0116303401100401600420100002a9b34"),
]


def test_build_packet_matches_accepted_frames():
    for data_type, number, values, frame in ACCEPTED:
        assert build_packet(INDOOR, data_type, number, values).encode().hex() == frame


def test_read_sends_zero_values():
    packet = build_packet(INDOOR, DataType.READ, 1, {Msg.DISPLAY: 1})
    assert packet.messages[0].raw == b"\x00"


def test_capture_has_ack_and_new_value():
    packets = protocol.FrameDecoder().feed(FIXTURE.read_bytes())
    acks = [p for p in packets if p.destination == protocol.OWN_ADDRESS]
    assert [(str(p.source), p.data_type, p.packet_number) for p in acks] == [("20.00.00", DataType.ACK, 247)]
    reported = [m.value for p in packets if p.source == INDOOR for m in p.messages if m.number == Msg.TARGET_TEMP]
    assert reported and set(reported) == {245}


class FakeUnit:
    """An indoor unit on a fake bus, answering what the controller sends."""

    def __init__(self, state: BusState, controller_ref: list, values: dict[int, int]) -> None:
        self.state = state
        self.controller_ref = controller_ref
        self.values = dict(values)
        self.sent: list[Packet] = []
        self.lose_requests = 0  # drop this many requests without a trace
        self.refuse: set[int] = set()  # ack, but do not apply
        self.mute = False  # answer nothing at all
        self.side_effects = True

    async def send(self, frame: bytes) -> None:
        packet = Packet.decode(frame)
        self.sent.append(packet)
        if self.mute:
            return
        if packet.data_type == DataType.REQUEST:
            if self.lose_requests:
                self.lose_requests -= 1
                return
            for m in packet.messages:
                if m.number in self.refuse:
                    continue
                if m.number == Msg.FILTER_RESET:
                    self.values[Msg.FILTER_HOURS] = 0  # the reset itself always reads 0xff
                    continue
                if m.number == Msg.FAN_MODE and self.values.get(Msg.ALT_MODE):
                    continue  # seen on the AR50F: no fan change under a preset
                self.values[m.number] = m.value
                if self.side_effects and m.number in (Msg.MODE, Msg.POWER):
                    self.values[Msg.ALT_MODE] = 0  # seen on the AR50F
            self._reply(packet, DataType.ACK, [])
        elif packet.data_type == DataType.READ:
            messages = [protocol.Message.make(m.number, self.values.get(m.number, 0)) for m in packet.messages]
            self._reply(packet, DataType.RESPONSE, messages)

    def _reply(self, request: Packet, data_type: int, messages) -> None:
        reply = Packet(INDOOR, request.source, True, 2, 0, 1, data_type, request.packet_number, messages)

        def deliver():
            self.state.apply(reply)
            self.controller_ref[0].handle_packet(reply)

        asyncio.get_running_loop().call_later(0.001, deliver)

    def requests(self) -> list[dict[int, int]]:
        return [{m.number: m.value for m in p.messages} for p in self.sent if p.data_type == DataType.REQUEST]


START = {Msg.POWER: 1, Msg.MODE: 4, Msg.TARGET_TEMP: 240, Msg.FAN_MODE: 0, Msg.ALT_MODE: 2,
         Msg.SWING_VERTICAL: 0, Msg.SWING_HORIZONTAL: 1, Msg.SILENCE: 0, Msg.DISPLAY: 1,
         Msg.FILTER_HOURS: 1000, Msg.FILTER_RESET: 0xFF}


def _setup(**unit_options):
    state = BusState()
    state.apply(Packet(INDOOR, Address.parse("b0.00.ff"), True, 2, 0, 1, DataType.NOTIFICATION, 1,
                       [protocol.Message.make(n, v) for n, v in START.items()]))
    ref: list = []
    unit = FakeUnit(state, ref, START)
    for key, value in unit_options.items():
        setattr(unit, key, value)
    changes: list = []
    controller = Controller(state, unit.send, changes.append, ack_timeout=0.05, read_timeout=0.05,
                            settle_delay=0, reject_recheck=0)
    ref.append(controller)
    return state, unit, controller, changes


async def _drain(controller: Controller) -> None:
    for _ in range(500):
        await asyncio.sleep(0.005)
        if not controller.busy:
            await asyncio.sleep(0.05)
            if not controller.busy:
                return
    raise AssertionError("controller never went idle")




def test_fan_under_a_preset_is_refused_not_resent():
    async def run():
        state, unit, controller, _ = _setup()
        controller.start()
        controller.request(INDOOR, {Msg.FAN_MODE: 1})  # the quiet preset is on
        await _drain(controller)
        await controller.stop()
        return unit, controller

    unit, controller = asyncio.run(run())
    assert unit.requests() == [{Msg.FAN_MODE: 1}]
    assert controller.stats.rejected == 1


def test_change_is_confirmed_by_read_back():
    async def run():
        state, unit, controller, changes = _setup()
        controller.start()
        controller.request(INDOOR, {Msg.TARGET_TEMP: 245})
        indoor = state.units[INDOOR]
        assert indoor.get(Msg.TARGET_TEMP) == 245  # optimistic at once
        assert indoor.reported(Msg.TARGET_TEMP) == 240
        await _drain(controller)
        await controller.stop()
        return state, unit, controller

    state, unit, controller = asyncio.run(run())
    indoor = state.units[INDOOR]
    assert unit.requests() == [{Msg.TARGET_TEMP: 245}]
    assert indoor.reported(Msg.TARGET_TEMP) == 245
    assert indoor.optimistic == {}
    assert controller.stats.confirmed == 1 and controller.stats.retries == 0
    reads = [p for p in unit.sent if p.data_type == DataType.READ]
    assert len(reads) == 1 and Msg.TARGET_TEMP in {m.number for m in reads[0].messages}


def test_lost_request_is_sent_again_only_after_read_back():
    async def run():
        state, unit, controller, _ = _setup(lose_requests=1)
        controller.start()
        controller.request(INDOOR, {Msg.SWING_VERTICAL: 1})
        await _drain(controller)
        await controller.stop()
        return state, unit, controller

    state, unit, controller = asyncio.run(run())
    kinds = [p.data_type for p in unit.sent]
    assert kinds == [DataType.REQUEST, DataType.READ, DataType.REQUEST, DataType.READ]
    assert controller.stats.lost == 1 and controller.stats.retries == 1 and controller.stats.confirmed == 1
    assert state.units[INDOOR].reported(Msg.SWING_VERTICAL) == 1


def test_lost_every_time_gives_up_after_max_attempts():
    async def run():
        state, unit, controller, _ = _setup(lose_requests=99)
        controller.start()
        controller.request(INDOOR, {Msg.FAN_MODE: 3})
        await _drain(controller)
        await controller.stop()
        return state, unit, controller

    state, unit, controller = asyncio.run(run())
    assert len(unit.requests()) == controller.max_attempts
    assert controller.stats.failed == 1
    assert state.units[INDOOR].get(Msg.FAN_MODE) == 0  # back to the reported value


def test_refused_change_is_not_sent_again():
    async def run():
        state, unit, controller, _ = _setup(refuse={Msg.FAN_MODE})
        controller.start()
        controller.request(INDOOR, {Msg.FAN_MODE: 1})
        await _drain(controller)
        await controller.stop()
        return state, unit, controller

    state, unit, controller = asyncio.run(run())
    assert unit.requests() == [{Msg.FAN_MODE: 1}]
    assert controller.stats.rejected == 1
    assert state.units[INDOOR].get(Msg.FAN_MODE) == 0


def test_no_answer_at_all_is_not_resent():
    async def run():
        state, unit, controller, _ = _setup(mute=True)
        controller.start()
        controller.request(INDOOR, {Msg.POWER: 0})
        await _drain(controller)
        await controller.stop()
        return state, unit, controller

    state, unit, controller = asyncio.run(run())
    assert len(unit.requests()) == 1
    assert controller.stats.failed == 1
    assert state.units[INDOOR].get(Msg.POWER) == 1


def test_mode_goes_first_and_fan_before_a_preset_is_set():
    async def run():
        state, unit, controller, _ = _setup()
        controller.start()
        controller.request(INDOOR, {Msg.FAN_MODE: 0})
        controller.request(INDOOR, {Msg.ALT_MODE: 2})
        controller.request(INDOOR, {Msg.POWER: 1, Msg.MODE: 3, Msg.TARGET_TEMP: 230})
        await _drain(controller)
        await controller.stop()
        return state, unit

    state, unit = asyncio.run(run())
    assert unit.requests() == [
        {Msg.POWER: 1, Msg.MODE: 3, Msg.TARGET_TEMP: 230},
        {Msg.FAN_MODE: 0},
        {Msg.ALT_MODE: 2},
    ]
    # The mode change cleared the preset; the later packet set it again.
    assert state.units[INDOOR].reported(Msg.ALT_MODE) == 2


def test_preset_is_cleared_before_the_fan_is_set():
    async def run():
        state, unit, controller, _ = _setup()
        controller.start()
        controller.request(INDOOR, {Msg.FAN_MODE: 1, Msg.ALT_MODE: 0})
        await _drain(controller)
        await controller.stop()
        return unit

    assert asyncio.run(run()).requests() == [{Msg.ALT_MODE: 0}, {Msg.FAN_MODE: 1}]


def test_changes_while_busy_are_merged_into_one_packet():
    async def run():
        state, unit, controller, _ = _setup()
        controller.start()
        controller.request(INDOOR, {Msg.TARGET_TEMP: 250})
        await asyncio.sleep(0.002)  # first packet is on its way
        controller.request(INDOOR, {Msg.SWING_VERTICAL: 1})
        controller.request(INDOOR, {Msg.SWING_HORIZONTAL: 1})
        controller.request(INDOOR, {Msg.TARGET_TEMP: 255})
        await _drain(controller)
        await controller.stop()
        return state, unit

    state, unit = asyncio.run(run())
    assert unit.requests() == [
        {Msg.TARGET_TEMP: 250},
        {Msg.SWING_VERTICAL: 1, Msg.SWING_HORIZONTAL: 1, Msg.TARGET_TEMP: 255},
    ]
    assert state.units[INDOOR].get(Msg.TARGET_TEMP) == 255


def test_newer_request_keeps_its_optimistic_value():
    async def run():
        state, unit, controller, _ = _setup(lose_requests=1)
        controller.start()
        controller.request(INDOOR, {Msg.TARGET_TEMP: 250})
        await asyncio.sleep(0.002)
        controller.request(INDOOR, {Msg.TARGET_TEMP: 260})
        shown = []
        for _ in range(40):
            await asyncio.sleep(0.005)
            shown.append(state.units[INDOOR].get(Msg.TARGET_TEMP))
        await _drain(controller)
        await controller.stop()
        return state, shown

    state, shown = asyncio.run(run())
    assert 240 not in shown
    assert state.units[INDOOR].reported(Msg.TARGET_TEMP) == 260


def test_packet_numbers_skip_zero_and_wrap():
    state = BusState()
    controller = Controller(state, None, lambda a: None)
    numbers = [controller._next_number() for _ in range(300)]
    assert 0 not in numbers and numbers[0] == 1 and numbers[255] == 1


def test_reads_go_out_when_no_writes_wait():
    async def run():
        state, unit, controller, _ = _setup()
        controller.start()
        controller.read(INDOOR, (Msg.DISPLAY,))
        await _drain(controller)
        await controller.stop()
        return state, unit

    state, unit = asyncio.run(run())
    assert [p.data_type for p in unit.sent] == [DataType.READ]
    assert state.units[INDOOR].reported(Msg.DISPLAY) == 1


def test_filter_reset_is_confirmed_by_the_hours():
    # 0x4025 always reads 0xff, so the reset counts as done when 0x4222 reads 0.
    async def run():
        state, unit, controller, _ = _setup()
        controller.start()
        controller.request(INDOOR, {Msg.FILTER_RESET: 1})
        await _drain(controller)
        await controller.stop()
        return state, unit, controller

    state, unit, controller = asyncio.run(run())
    assert unit.requests() == [{Msg.FILTER_RESET: 1}]
    assert controller.stats.confirmed == 1 and controller.stats.retries == 0
    assert state.units[INDOOR].reported(Msg.FILTER_HOURS) == 0
    reads = [{m.number for m in p.messages} for p in unit.sent if p.data_type == DataType.READ]
    assert Msg.FILTER_HOURS in reads[0] and Msg.FILTER_RESET not in reads[0]


def test_filter_reset_that_is_ignored_is_not_resent():
    async def run():
        state, unit, controller, _ = _setup(refuse={Msg.FILTER_RESET})
        controller.start()
        controller.request(INDOOR, {Msg.FILTER_RESET: 1})
        await _drain(controller)
        await controller.stop()
        return unit, controller

    unit, controller = asyncio.run(run())
    assert unit.requests() == [{Msg.FILTER_RESET: 1}]
    assert controller.stats.rejected == 1


def test_reads_are_split_into_small_packets():
    # A Read with 15 or more values gets no answer from an AR50F.
    async def run():
        state, unit, controller, _ = _setup()
        controller.start()
        controller.read(INDOOR, set(range(0x4000, 0x4000 + 23)))
        await _drain(controller)
        await controller.stop()
        return unit

    unit = asyncio.run(run())
    sizes = [len(p.messages) for p in unit.sent if p.data_type == DataType.READ]
    assert sizes == [10, 10, 3]
