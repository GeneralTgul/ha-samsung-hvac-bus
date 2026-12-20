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

# Sending. The bridge forwards bus traffic in bursts with gaps of 150-200 ms
# inside a burst, so a frame is only written after a longer silence.
QUIET_GAP = 0.25
QUIET_MAX_WAIT = 10.0
# An AR70F acknowledges a request within 0.1-0.3 s and answers a read within
# about 0.15 s. About one packet in ten (requests and reads alike, whatever
# the silence before it) gets no answer at all. A lost request is read back
# and only sent again when the old value is still there; reads are repeated.
ACK_TIMEOUT = 1.5
READ_TIMEOUT = 1.5
SETTLE_DELAY = 0.5  # after the ack, before reading the values back
REJECT_RECHECK = 2.0  # acked but not applied: read once more after this
MAX_ATTEMPTS = 3
READ_ATTEMPTS = 3
# The display setting is never in notifications, so it is read this often.
POLL_INTERVAL = 300.0

SIGNAL_UPDATE = f"{DOMAIN}_update_{{entry_id}}_{{address}}"
SIGNAL_NEW_DEVICE = f"{DOMAIN}_new_device_{{entry_id}}"
SIGNAL_CONNECTION = f"{DOMAIN}_connection_{{entry_id}}"
