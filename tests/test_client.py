"""Tests for the TCP client against a fake bridge that replays the capture."""

from __future__ import annotations

import asyncio

from conftest import CAPTURE
from samsung_hvac_bus.client import BusClient, probe


async def _serve(chunks: list[bytes], close: bool = True):
    async def handle(reader, writer):
        for chunk in chunks:
            writer.write(chunk)
            await writer.drain()
            await asyncio.sleep(0)
        if close:
            writer.close()
        else:
            await asyncio.sleep(3600)

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    return server, server.sockets[0].getsockname()[1]


def test_client_receives_all_packets():
    async def run():
        server, port = await _serve([CAPTURE[i : i + 37] for i in range(0, len(CAPTURE), 37)], close=False)
        got, states = [], []
        client = BusClient("127.0.0.1", port, got.append, states.append)
        await client.start()
        for _ in range(100):
            if len(got) >= 69:
                break
            await asyncio.sleep(0.02)
        await client.stop()
        server.close()
        return got, states

    got, states = asyncio.run(run())
    assert len(got) == 69
    assert states == [True, False]


def test_client_reconnects_after_close():
    async def run():
        server, port = await _serve([CAPTURE[:500]], close=True)
        client = BusClient("127.0.0.1", port, lambda p: None)
        await client.start()
        for _ in range(200):
            if client.reconnects >= 1 and client.connected:
                break
            await asyncio.sleep(0.02)
        result = client.reconnects
        await client.stop()
        server.close()
        return result

    assert asyncio.run(run()) >= 1


def test_probe_finds_packets():
    async def run():
        server, port = await _serve([CAPTURE], close=False)
        count = await probe("127.0.0.1", port, timeout=5)
        server.close()
        return count

    assert asyncio.run(run()) >= 1
