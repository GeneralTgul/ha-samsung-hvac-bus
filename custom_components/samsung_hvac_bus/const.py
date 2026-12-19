"""Constants for the Samsung HVAC Bus integration."""

from __future__ import annotations

DOMAIN = "samsung_hvac_bus"

DEFAULT_PORT = 8899

# The bus is busy: the outdoor unit alone sends a packet every second or so.
# Silence this long means the link is dead even if the socket looks open.
IDLE_TIMEOUT = 60.0
CONNECT_TIMEOUT = 10.0
BACKOFF_MIN = 1.0
BACKOFF_MAX = 60.0

# A unit that has not been heard from for this long is shown as unavailable.
STALE_AFTER = 300.0

SIGNAL_UPDATE = f"{DOMAIN}_update_{{entry_id}}_{{address}}"
SIGNAL_NEW_DEVICE = f"{DOMAIN}_new_device_{{entry_id}}"
SIGNAL_CONNECTION = f"{DOMAIN}_connection_{{entry_id}}"
