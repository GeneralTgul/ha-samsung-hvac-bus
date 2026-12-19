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


def test_send_waits_for_a_quiet_bus():
    """A frame is written only after the bridge has been silent for quiet_gap."""

    async def run():
        received = asyncio.get_running_loop().create_future()
        last_chunk = [0.0]

        async def handle(reader, writer):
            loop = asyncio.get_running_loop()
            for i in range(0, 400, 40):
                writer.write(CAPTURE[i : i + 40])
                await writer.drain()
                last_chunk[0] = loop.time()
                await asyncio.sleep(0.03)
            data = await reader.read(100)
            received.set_result((loop.time(), data))
            await asyncio.sleep(3600)

        server = await asyncio.start_server(handle, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        client = BusClient("127.0.0.1", port, lambda p: None, quiet_gap=0.1)
        await client.start()
        while not client.connected:
            await asyncio.sleep(0.005)
        frame = bytes.fromhex("32001180ff00200000c0130101400001c24734")
        await client.send(frame)
        when, data = await asyncio.wait_for(received, 5)
        await client.stop()
        server.close()
        return when - last_chunk[0], data, frame, client.frames_sent

    gap, data, frame, sent = asyncio.run(asyncio.wait_for(run(), 10))
    assert data == frame and sent == 1
    assert gap >= 0.09


def test_send_refuses_without_connection():
    async def run():
        client = BusClient("127.0.0.1", 1, lambda p: None)
        try:
            await client.send(b"\x32")
        except ConnectionError:
            return True
        return False

    assert asyncio.run(run())
