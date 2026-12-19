"""Samsung HVAC Bus: local control of Samsung air conditioners over the F1/F2 bus.

The bus speaks Samsung's NASA protocol. A network bridge such as an Elfin
EW11 sits on F1/F2 and exposes it as a TCP socket.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant

from .hub import BusHub

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.CLIMATE, Platform.SENSOR, Platform.SWITCH]

type SamsungBusConfigEntry = ConfigEntry[BusHub]


async def async_setup_entry(hass: HomeAssistant, entry: SamsungBusConfigEntry) -> bool:
    hub = BusHub(hass, entry.entry_id, entry.data[CONF_HOST], entry.data[CONF_PORT])
    entry.runtime_data = hub
    # Platforms first, so their listeners are in place before the first packet.
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await hub.async_start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SamsungBusConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_stop()
    return unloaded
