"""Sending commands to the units, one packet at a time, and confirming them.

This module does not import Home Assistant, so it can be tested on its own.

How a change is sent (each rule was learned on a real AR70F):
- Changes asked for while another packet is on its way are merged per unit
  and go out together in the next packet.
- A Request is sent once. The unit acknowledges it within a few hundred ms.
- The values are then read back with a Read request; the unit answers within
  about 0.15 s. Only that answer (or a notification) confirms the change.
- Without an ack the packet is taken as lost only if the read-back still
  shows the old value; then it is sent again, at most MAX_ATTEMPTS times.
  Nothing is ever resent blindly: a unit that got the first copy would act
  (and, other projects report, beep) twice.
- Acknowledged but not applied means the unit refused (for example a fan
  speed while the quiet preset holds the fan on auto). It is not resent.
- Power, mode and the rest go first, in their own packet, since a mode
  change or power off clears the preset. The unit takes a fan speed only
  while no preset is active (it acks and ignores it otherwise), so the fan
  goes after a preset is cleared and before a preset is set.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from .const import ACK_TIMEOUT, MAX_ATTEMPTS, READ_ATTEMPTS, READ_TIMEOUT, REJECT_RECHECK, SETTLE_DELAY
from .protocol import OWN_ADDRESS, Address, DataType, Msg, Packet, build_packet
from .state import BusState

_LOGGER = logging.getLogger(__name__)

# Read back with every change, so the state is fresh after side effects
# (a mode change clears the preset, fan-only sets the fan to low, ...).
READBACK = (Msg.POWER, Msg.MODE, Msg.TARGET_TEMP, Msg.FAN_MODE, Msg.ALT_MODE,
            Msg.SWING_VERTICAL, Msg.SWING_HORIZONTAL, Msg.SILENCE)

PRESET_FIELDS = (Msg.ALT_MODE, Msg.SILENCE)

# An AR70F answers a Read with up to 14 values and ignores one with 15 or more
# (tested 2026-12-19). Stay well below that.
MAX_READ = 10

# Commands that cannot be read back, and the value that shows they worked.
CONFIRMED_BY = {Msg.FILTER_RESET: (Msg.FILTER_HOURS, 0)}


def phase(number: int, writes: dict[int, int]) -> int:
    """Fields in a lower phase are sent, in their own packet, before the rest."""
    clearing = all(writes.get(n, 0) == 0 for n in PRESET_FIELDS if n in writes)
    if number in PRESET_FIELDS:
        return 1 if clearing else 2
    if number == Msg.FAN_MODE:
        return 2 if clearing else 1
    return 0


@dataclass
class ControlStats:
    requests: int = 0
    confirmed: int = 0
    rejected: int = 0
    lost: int = 0
    retries: int = 0
    failed: int = 0
    reads: int = 0
    reads_unanswered: int = 0
    last_failure: str | None = None


@dataclass
class _Pending:
    writes: dict[int, int] = field(default_factory=dict)
    reads: set[int] = field(default_factory=set)


class Controller:
    """Queue of changes and reads per unit, sent by one worker task."""

    def __init__(
        self,
        state: BusState,
        send: Callable[[bytes], Awaitable[None]],
        on_change: Callable[[Address], None],
        *,
        ack_timeout: float = ACK_TIMEOUT,
        read_timeout: float = READ_TIMEOUT,
        settle_delay: float = SETTLE_DELAY,
        reject_recheck: float = REJECT_RECHECK,
        max_attempts: int = MAX_ATTEMPTS,
    ) -> None:
        self._state = state
        self._send = send
        self._on_change = on_change
        self.ack_timeout = ack_timeout
        self.read_timeout = read_timeout
        self.settle_delay = settle_delay
        self.reject_recheck = reject_recheck
        self.max_attempts = max_attempts
        self._queue: dict[Address, _Pending] = {}
        self._wake = asyncio.Event()
        self._waiters: dict[tuple[Address, int], asyncio.Future[Packet]] = {}
        self._counter = 0
        self._task: asyncio.Task | None = None
        self._working = False
        self.stats = ControlStats()

    # -- public ---------------------------------------------------------

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="samsung_hvac_bus control")

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    def request(self, address: Address, values: dict[int, int]) -> None:
        """Ask for new values. Shown at once, confirmed or dropped later."""
        pending = self._queue.setdefault(address, _Pending())
        pending.writes.update(values)
        unit = self._state.units.get(address)
        if unit is not None:
            unit.optimistic.update(values)
        self.stats.requests += 1
        self._on_change(address)
        self._wake.set()

    def read(self, address: Address, numbers: set[int] | tuple[int, ...]) -> None:
        """Ask the unit for the current value of these messages."""
        self._queue.setdefault(address, _Pending()).reads.update(numbers)
        self._wake.set()

    @property
    def busy(self) -> bool:
        """True while anything is queued or on its way."""
        return self._working or bool(self._queue)

    def handle_packet(self, packet: Packet) -> None:
        """Feed every packet from the bus: resolves acks and read answers."""
        if packet.destination != OWN_ADDRESS:
            return
        future = self._waiters.get((packet.source, packet.packet_number))
        if future is not None and not future.done():
            future.set_result(packet)

    # -- worker ---------------------------------------------------------

    async def _run(self) -> None:
        while True:
            await self._wake.wait()
            self._wake.clear()
            self._working = True
            try:
                await self._work()
            finally:
                self._working = False

    async def _work(self) -> None:
        while self._queue:
            address, pending = next(iter(self._queue.items()))
            try:
                if pending.writes:
                    await self._send_writes(address, pending)
                else:
                    del self._queue[address]
                    await self._read(address, pending.reads)
            except asyncio.CancelledError:
                raise
            except Exception as err:  # keep the worker alive
                self.stats.failed += 1
                self.stats.last_failure = f"{type(err).__name__}: {err}"
                _LOGGER.warning("Sending to %s failed: %s", address, err)
                self._queue.pop(address, None)
                self._drop_optimistic(address, None)

    async def _send_writes(self, address: Address, pending: _Pending) -> None:
        phases = {n: phase(n, pending.writes) for n in pending.writes}
        first = min(phases.values())
        values = {n: v for n, v in pending.writes.items() if phases[n] == first}
        for number in values:
            del pending.writes[number]
        if not pending.writes:
            reads = pending.reads
            del self._queue[address]
        else:
            reads = set()
        try:
            await self._execute(address, values, reads)
        finally:
            self._drop_optimistic(address, values)

    async def _execute(self, address: Address, values: dict[int, int], extra_reads: set[int]) -> None:
        wanted = dict(values)
        readback = set(READBACK) | extra_reads
        for number in wanted:
            readback.add(CONFIRMED_BY[number][0] if number in CONFIRMED_BY else number)
        for attempt in range(1, self.max_attempts + 1):
            if attempt > 1:
                self.stats.retries += 1
            reply = await self._transact(address, DataType.REQUEST, wanted, self.ack_timeout)
            if reply is not None and reply.data_type == DataType.NACK:
                self._reject(address, wanted, "nack")
                return
            if reply is not None:
                await asyncio.sleep(self.settle_delay)
            answered = await self._read(address, readback)
            if not answered:
                # Neither the read nor (maybe) the ack came back: we do not
                # know the result, so we do not send again.
                self.stats.failed += 1
                self.stats.last_failure = f"no answer from {address}"
                _LOGGER.warning("No answer from %s, change %s not confirmed", address, _fmt(wanted))
                return
            missing = self._missing(address, wanted)
            if not missing:
                self.stats.confirmed += 1
                return
            if reply is not None:
                await asyncio.sleep(self.reject_recheck)
                await self._read(address, {CONFIRMED_BY.get(n, (n,))[0] for n in missing})
                missing = self._missing(address, missing)
                if missing:
                    self._reject(address, missing, "acknowledged but not applied")
                else:
                    self.stats.confirmed += 1
                return
            self.stats.lost += 1
            _LOGGER.debug("Request %s to %s lost (no ack, not applied)", _fmt(missing), address)
            wanted = missing
        self.stats.failed += 1
        self.stats.last_failure = f"{_fmt(wanted)} to {address}: no ack after {self.max_attempts} attempts"
        _LOGGER.warning("Gave up sending %s to %s after %s attempts", _fmt(wanted), address, self.max_attempts)

    def _missing(self, address: Address, values: dict[int, int]) -> dict[int, int]:
        """The values the unit does not report yet."""
        unit = self._state.units.get(address)
        if unit is None:
            return dict(values)
        missing = {}
        for number, value in values.items():
            shown_by, expected = CONFIRMED_BY.get(number, (number, value))
            if unit.reported(shown_by) != expected:
                missing[number] = value
        return missing

    def _reject(self, address: Address, values: dict[int, int], why: str) -> None:
        self.stats.rejected += 1
        self.stats.last_failure = f"{_fmt(values)} to {address}: {why}"
        _LOGGER.warning("%s refused %s (%s)", address, _fmt(values), why)

    async def _read(self, address: Address, numbers: set[int]) -> bool:
        """Read values, at most MAX_READ per packet; True when every packet was answered."""
        ordered = sorted(numbers)
        answered = True
        for start in range(0, len(ordered), MAX_READ):
            answered &= await self._read_packet(address, ordered[start:start + MAX_READ])
        return answered

    async def _read_packet(self, address: Address, numbers: list[int]) -> bool:
        """One Read request; a read changes nothing, so it may be repeated."""
        if not numbers:
            return True
        for _ in range(READ_ATTEMPTS):
            self.stats.reads += 1
            reply = await self._transact(
                address, DataType.READ, {n: 0 for n in numbers}, self.read_timeout
            )
            if reply is not None and reply.data_type == DataType.RESPONSE:
                return True
            self.stats.reads_unanswered += 1
        return False

    async def _transact(
        self, address: Address, data_type: int, values: dict[int, int], timeout: float
    ) -> Packet | None:
        number = self._next_number()
        packet = build_packet(address, data_type, number, values)
        key = (address, number)
        future: asyncio.Future[Packet] = asyncio.get_running_loop().create_future()
        self._waiters[key] = future
        try:
            await self._send(packet.encode())
            return await asyncio.wait_for(future, timeout)
        except TimeoutError:
            return None
        finally:
            self._waiters.pop(key, None)

    def _next_number(self) -> int:
        self._counter = self._counter % 255 + 1  # 1..255, 0 is skipped
        return self._counter

    def _drop_optimistic(self, address: Address, values: dict[int, int] | None) -> None:
        """Stop showing our requested values, unless a newer request is queued."""
        unit = self._state.units.get(address)
        if unit is None:
            return
        queued = self._queue.get(address)
        queued_writes = queued.writes if queued else {}
        for number in list(values if values is not None else unit.optimistic):
            if number not in queued_writes:
                unit.optimistic.pop(number, None)
        self._on_change(address)


def _fmt(values: dict[int, int]) -> str:
    return ", ".join(f"0x{n:04x}={v}" for n, v in values.items())
