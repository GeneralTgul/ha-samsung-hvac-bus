![Samsung HVAC Bus (NASA) banner](https://raw.githubusercontent.com/GeneralTgul/ha-samsung-hvac-bus/main/assets/banner.png)

[![Open your Home Assistant instance and open this repository in the store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=GeneralTgul&repository=ha-samsung-hvac-bus&category=integration)

# Samsung HVAC Bus (NASA) for Home Assistant

Monitor your Samsung air conditioner or heat pump locally in Home Assistant, without a cloud account.
It requires a unit that talks Samsung's **NASA** protocol on the F1/F2 indoor–outdoor bus. An RS485 to
network bridge such as an **Elfin EW11** sits on F1/F2, and Home Assistant
listens to the bus over TCP.

> **Status: 0.1, read-only.** The integration only listens. It never writes to
> the bus. Control (power, mode, target temperature, fan, swing) comes in a
> later version, after it has been tested on real hardware.

Tested on: Samsung AR50F12C1CHNEE (Nordic Airise S2) with an Elfin EW11.

## What you get

For each **indoor unit**:
- a climate entity (mode, target temperature, room temperature, action)
- room temperature, evaporator inlet and outlet temperatures
- humidity (disabled by default: many wall units report a fixed value)

For each **outdoor unit**:
- outdoor temperature
- power (W) and energy (kWh, for the energy dashboard)
- error code

Units are found automatically from the traffic on the bus. Diagnostics show the
link health (frames, CRC errors, reconnects) and the raw value of every message.

## Hardware

| Part | Notes |
|---|---|
| Elfin EW11 (or EW11A) | RS485 to Wi-Fi bridge, 5–18 V DC |
| Two wires to F1/F2 | F1 → A, F2 → B on the EW11 |
| 12 V supply | Many indoor units have 12 V on a spare connector; otherwise a small 230 V → 12 V module |

![Wiring: F1 to A, 12 V to + and −, F2 to B](https://raw.githubusercontent.com/GeneralTgul/ha-samsung-hvac-bus/main/docs/images/wiring.png)

![A finished installation in a Samsung AR50F wall unit](https://raw.githubusercontent.com/GeneralTgul/ha-samsung-hvac-bus/main/docs/images/installation.jpg)

F1/F2 carries the bus between indoor and outdoor unit; it is low-voltage
signalling, but it sits on the same terminal block as mains. **Switch off the
breaker before opening the unit.**

The step-by-step **[installation guide](https://github.com/GeneralTgul/ha-samsung-hvac-bus/blob/main/docs/installation.md)**
has photos of each step, where to find 12 V and how to set up the EW11.

## EW11 settings

| Setting | Value |
|---|---|
| Baud rate | 9600 |
| Data bits | 8 |
| Parity | **Even** |
| Stop bits | 1 |
| Flow control | Half duplex |
| Socket | TCP server, port 8899 |

Even parity matters: with no parity most frames arrive with CRC errors.

Harden the bridge while you are in its web interface: change the admin
password, use STA mode only (no access point), and turn off its cloud and
discovery features. Give it a fixed address in your router.

## Installation

1. Click the button at the top to open this repository in your Home Assistant's
   store, or add `https://github.com/GeneralTgul/ha-samsung-hvac-bus` there as a
   custom repository (type: integration), and install it. Or copy `custom_components/samsung_hvac_bus`
   into your `config/custom_components` folder.
2. Restart Home Assistant.
3. Settings → Devices & services → Add integration → **Samsung HVAC Bus**.
   Enter the bridge's address and port. Setup waits for a valid NASA packet,
   so wrong wiring or parity is caught here.

## How it works

- Frames are `0x32 | size | source | destination | command | messages | CRC16 | 0x34`.
  The decoder resynchronises on bad data: a wrong start, size or end byte drops
  one byte; a wrong CRC drops the whole frame.
- Only *notifications* and *responses* update the state. Requests from other
  devices are someone asking for a change, not the result.
- A unit that has not been heard from for five minutes is shown as unavailable.
  If the bus is silent for a minute the connection is reopened.

## Verified against real data

Every message number and scale used here is checked by a test against a
capture from a real unit (`tests/fixtures`). Information from other projects
is treated as a hint until a test on real data confirms it.

## Development

```
pip install -r requirements_test.txt
python -m pytest tests
```

The codec, the state and the TCP client do not import Home Assistant, so the
tests run without it.

## Credits

The NASA codec is ported from
[esphome_samsung_hvac_bus](https://github.com/omerfaruk-aran/esphome_samsung_hvac_bus)
by Ömer Faruk ARAN, originally developed by lanwin, under the MIT licence. The
two request test vectors come from its test suite. See [LICENSE](LICENSE).

Not affiliated with Samsung.
