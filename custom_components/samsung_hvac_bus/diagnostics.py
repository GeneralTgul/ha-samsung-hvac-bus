"""Diagnostics: link health and the raw values of every unit."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from . import SamsungBusConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SamsungBusConfigEntry
) -> dict[str, Any]:
    hub = entry.runtime_data
    client, state = hub.client, hub.state
    return {
        "link": {
            "connected": client.connected,
            "reconnects": client.reconnects,
            "last_error": client.last_error,
            "frames": client.decoder.frames,
            "crc_errors": client.decoder.crc_errors,
            "dropped_bytes": client.decoder.dropped_bytes,
            "packets": state.packets,
            "frames_sent": client.frames_sent,
        },
        "control": asdict(hub.controller.stats),
        "units": {
            str(address): {f"0x{number:04x}": value for number, value in sorted(unit.values.items())}
            for address, unit in state.units.items()
        },
        "unknown_messages": {f"0x{n:04x}": v for n, v in sorted(state.unknown_messages.items())},
    }
