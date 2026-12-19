"""TCP link to an RS485-to-network bridge (for example an Elfin EW11).

This module does not import Home Assistant, so it can be tested on its own.
It only writes what the controller hands it, one frame at a time, and only
after the bus has been quiet for a while (the bridge does not echo what we
send, so a collision cannot be seen; waiting for a gap makes it rare).
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable

from .const import BACKOFF_MAX, BACKOFF_MIN, CONNECT_TIMEOUT, IDLE_TIMEOUT, QUIET_GAP, QUIET_MAX_WAIT
from .protocol import FrameDecoder, Packet

_LOGGER = logging.getLogger(__name__)


class BusClient:
    """Keeps a connection open, reconnecting with backoff, and hands out packets."""

    def __init__(
        self,
        host: str,
        port: int,
        on_packet: Callable[[Packet], None],
        on_connection: Callable[[bool], None] | None = None,
        quiet_gap: float = QUIET_GAP,
    ) -> None:
        self.host = host
        self.port = port
        self._on_packet = on_packet
        self._on_connection = on_connection
        self._task: asyncio.Task | None = None
        self._writer: asyncio.StreamWriter | None = None
        self.decoder = FrameDecoder()
        self.connected = False
        self.reconnects = 0
        self.last_error: str | None = None
        self.quiet_gap = quiet_gap
        self.last_rx = 0.0
        self.frames_sent = 0
        self._send_lock = asyncio.Lock()

    async def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name=f"samsung_hvac_bus {self.host}")

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        await self._close()

    async def _close(self) -> None:
        writer, self._writer = self._writer, None
        if writer is not None:
            writer.close()
            try:
                await writer.wait_closed()
            except (OSError, asyncio.CancelledError):
                pass
        self._set_connected(False)

    def _set_connected(self, value: bool) -> None:
        if value != self.connected:
            self.connected = value
            if self._on_connection is not None:
                self._on_connection(value)

    async def _run(self) -> None:
        backoff = BACKOFF_MIN
        while True:
            try:
                reader, self._writer = await asyncio.wait_for(
                    asyncio.open_connection(self.host, self.port), CONNECT_TIMEOUT
                )
                _LOGGER.info("Connected to %s:%s", self.host, self.port)
                self.last_error = None
                self._set_connected(True)
                backoff = BACKOFF_MIN
                # A new connection starts mid-stream: forget any half frame.
                self.decoder = _fresh_decoder(self.decoder)
                while True:
                    data = await asyncio.wait_for(reader.read(1024), IDLE_TIMEOUT)
                    if not data:
                        raise ConnectionError("connection closed by the bridge")
                    self.last_rx = time.monotonic()
                    for packet in self.decoder.feed(data):
                        try:
                            self._on_packet(packet)
                        except Exception:  # a bad handler must not kill the link
                            _LOGGER.exception("Error handling packet from %s", packet.source)
            except asyncio.CancelledError:
                raise
            except TimeoutError:
                self.last_error = "timeout"
                _LOGGER.warning("No data from %s:%s, reconnecting", self.host, self.port)
            except (OSError, ConnectionError) as err:
                self.last_error = str(err)
                _LOGGER.warning("Link to %s:%s lost: %s", self.host, self.port, err)
            await self._close()
            self.reconnects += 1
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, BACKOFF_MAX)


    async def send(self, frame: bytes) -> None:
        """Write one frame once the bus has been quiet for quiet_gap seconds."""
        async with self._send_lock:
            deadline = time.monotonic() + QUIET_MAX_WAIT
            while True:
                if self._writer is None or not self.connected:
                    raise ConnectionError("not connected to the bridge")
                quiet = time.monotonic() - self.last_rx
                if quiet >= self.quiet_gap:
                    break
                if time.monotonic() > deadline:
                    raise TimeoutError("the bus never went quiet")
                await asyncio.sleep(self.quiet_gap - quiet)
            self._writer.write(frame)
            await self._writer.drain()
            self.frames_sent += 1


def _fresh_decoder(old: FrameDecoder) -> FrameDecoder:
    """A new decoder that keeps the counters of the old one."""
    new = FrameDecoder()
    new.frames, new.crc_errors, new.dropped_bytes = old.frames, old.crc_errors, old.dropped_bytes
    return new


async def probe(host: str, port: int, timeout: float = 10.0) -> int:
    """Connect, listen until one valid packet arrives, and return its size.

    Used by the config flow to check that the address really carries NASA
    traffic (right baud rate and parity on the bridge).
    """
    reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout)
    try:
        decoder = FrameDecoder()

        async def first_packet() -> int:
            while True:
                data = await reader.read(1024)
                if not data:
                    raise ConnectionError("connection closed by the bridge")
                packets = decoder.feed(data)
                if packets:
                    return len(packets)

        return await asyncio.wait_for(first_packet(), timeout)
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass
