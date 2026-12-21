![Samsung HVAC Bus (NASA) banner](https://raw.githubusercontent.com/GeneralTgul/ha-samsung-hvac-bus/main/assets/banner.png)

[![Open Samsung HVAC Bus in Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=GeneralTgul&repository=ha-samsung-hvac-bus&category=integration)

# Samsung HVAC Bus (NASA) for Home Assistant

Local control of Samsung air conditioners and heat pumps in Home Assistant, with no cloud
account and no SmartThings. The integration talks to the unit's own communication bus, so
it keeps working when the internet is down.

No ESP board or custom firmware is needed. An off-the-shelf RS485 network bridge such as the
**Elfin EW11** connects to the **F1** and **F2** terminals, the bus between the indoor and
outdoor units, and Home Assistant talks to the bridge over TCP. Your unit must use Samsung's
**NASA** protocol: see [Status and compatibility](#status-and-compatibility) for the units
it is known or expected to work with, WindFree models among them.

## Quick start

You'll need Home Assistant 2026.12 or later and a Samsung unit that uses NASA on F1/F2.

1. **Connect the bridge.** Switch off the breaker before opening the unit.
   Follow the [wiring guide](docs/installation.md) for the Elfin EW11.
2. **[Set up the EW11](docs/installation.md#4-set-up-the-ew11).** Join your Wi-Fi,
   reserve the bridge's IP address and select **9600 8E1** (even parity),
   half duplex, **TCP server** on port **8899**.
3. **[Install Samsung HVAC Bus](#installation)** via Marketplace or manually, then
   restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration → Samsung HVAC Bus**.
   Enter the bridge's IP address and port **8899**. Setup finishes when the
   first valid NASA packet arrives. Units appear automatically as they send data.

## Status and compatibility

> **Status: 0.3, control and filter.** Power, mode, target temperature, fan,
> swing, presets and the display light are sent over the bus, and the filter
> hours, alarm and reset are read and sent the same way. Each command was
> tried on the unit below before it went in.

Tested on: Samsung AR70F12CABWNEE (Nordic WindFree Geo S2) with an Elfin EW11.

**Should work on** any Samsung unit that talks NASA on F1/F2. Only the unit
above has been tested with this integration; the rest is what other projects
report, so treat it as likely, not proven:

- **Expected, same family:** the other sizes of the AR70F CA series (Nordic
  WindFree Geo S2), which most likely use the same electronics.
- **Wall units reported working over NASA** by the ESPHome project
  ([compatibility list](https://github.com/omerfaruk-aran/esphome_samsung_hvac_bus/blob/main/docs_src/wiki/Compatibility.md)):
  AR07TXFCAWKNEU, AR09TXFCAWKNEU, AR12TSFABWKNCV, AR12TSFACWKX,
  AR24TXFCAWKN, AR24TXHZAWKNEU.
- **Talk NASA, but more than one indoor unit or not an air conditioner:**
  units are found automatically and each indoor unit gets its own entities,
  but this has not been tried here. Multi-split and commercial: AJ026TN1DKG,
  AJ080TXJ4KG, AC030KNZDCH/AA, AC071TNHDKG, AM040BXMDEH/EU (DVM S). EHS heat
  pumps: AE090RNYDEG, AE090RXEDEG, AE120MXTPEH, AE160JXYDEH/EU; their water
  and hot water values are not shown yet.
- **Will not work:** units that use the older NonNASA protocol
  (RJ100F5HXBA, AJ050NCJ2EG), and units without F1/F2 communication wires
  (AR12BSEAMWKX). The ESPHome project's
  [model checker](https://docs.samsung-hvac.aran.net.tr/wiki/model-checker/)
  tells NASA and NonNASA apart.

Got it working on another model? Open an issue with the model number, so it
can go on the list.

## Why

Samsung's own route into Home Assistant is the SmartThings cloud. This
integration exists because:

- **I do not want to pay Samsung a monthly fee to control my own air
  conditioner.** Since 4 November 2026 the SmartThings API requires a paid
  plan, and existing integrations stopped working after 15 December 2026
  ([Samsung's announcement](https://blog.smartthings.com/smartthings-updates/smartthings-api-additional-details-for-developers-and-business-partners/)).
  The smallest plan, Developer, costs $4.99 a month for 100k API calls and
  personal use only. It is only offered in a few countries, and not in Sweden,
  where this unit is, so here the cloud route simply ended:

  <img src="https://raw.githubusercontent.com/GeneralTgul/ha-samsung-hvac-bus/main/docs/images/smartthings-developer-plan.png" alt="SmartThings Developer plan: Country Not Supported" width="420">

- **The bus is more stable than the cloud.** Through SmartThings the
  integration regularly lost contact with the unit and filled the log with
  errors, and the power sensor gave 12 values in a week, all 0 W. Over F1/F2 the unit
  reports its state the moment it changes, power about once a minute, and
  nothing leaves the house.
- **The bus shows more than the cloud did.** The SmartThings integration
  only gave the indoor unit's view. On the bus the outdoor unit talks too: its
  outdoor temperature, current and error code, plus the evaporator
  temperatures, the filter hours and when the unit is defrosting, none of
  which SmartThings showed.

## What you get

For each **indoor unit**:
- a climate entity: on/off, mode (heat, cool, dry, fan only, auto), target
  temperature in 0.5 °C steps, fan (auto, low, medium, high, turbo), swing
  (off, vertical, horizontal, both), presets (none, sleep, quiet, eco), room
  temperature and action (heating, idle, defrosting, ...)
- a display switch (the light on the front of the unit)
- room temperature, evaporator inlet and outlet temperatures
- humidity (disabled by default: many wall units report a fixed value)
- the filter: hours since it was reset, the cleaning interval (500 h on the
  tested unit), a *needs cleaning* problem sensor (the unit's own alarm) and a
  *Reset filter* button to press after cleaning it

For each **outdoor unit**:
- outdoor temperature
- power (W) and energy (kWh, for the energy dashboard)
- current (A, disabled by default)
- error code

The fan, swing and preset names are the same as in Samsung's SmartThings
integration, so automations written for it carry over.
[Example automations](docs/examples.md): night mode, day mode, off when
nobody is home, and the energy dashboard.

<img src="https://raw.githubusercontent.com/GeneralTgul/ha-samsung-hvac-bus/main/docs/images/climate-dialog.png" alt="The climate entity: mode, preset, fan and swing" height="420"> <img src="https://raw.githubusercontent.com/GeneralTgul/ha-samsung-hvac-bus/main/docs/images/indoor-unit.png" alt="The indoor unit's entities" height="420"> <img src="https://raw.githubusercontent.com/GeneralTgul/ha-samsung-hvac-bus/main/docs/images/outdoor-unit.png" alt="The outdoor unit's entities" height="420">

Units are found automatically from the traffic on the bus. Diagnostics show the
link health (frames, CRC errors, reconnects) and the raw value of every message.

## Hardware

| Part | Notes |
|---|---|
| Elfin EW11 (or EW11A) **with its RJ45 pigtail** | RS485 to Wi-Fi bridge, 5–18 V DC. Buy it with the pigtail: it ends in a four-screw terminal for A, B, + and − |
| Two wires to F1/F2 | F1 → A, F2 → B on the EW11 |
| 12 V supply | Many indoor units have 12 V on a spare connector; otherwise a small 230 V → 12 V module |

![Wiring: F1 to A, 12 V to + and −, F2 to B](https://raw.githubusercontent.com/GeneralTgul/ha-samsung-hvac-bus/main/docs/images/wiring.png)

![Wired in a Samsung AR70F wall unit: the bus wires under F1 and F2, power from pins 9 and 10 of the spare connector](https://raw.githubusercontent.com/GeneralTgul/ha-samsung-hvac-bus/main/docs/images/wired.jpg)

F1/F2 carries the bus between indoor and outdoor unit; it is low-voltage
signalling, but it sits on the same terminal block as mains. **Switch off the
breaker before opening the unit.**

The step-by-step **[installation guide](https://github.com/GeneralTgul/ha-samsung-hvac-bus/blob/main/docs/installation.md)**
has photos of each step, where to find 12 V and how to set up the EW11.

## EW11 settings

Follow [Set up the EW11](docs/installation.md#4-set-up-the-ew11) to join
Wi-Fi, configure the serial port and TCP server, and secure the bridge.
Keep the access point enabled until you can sign in over your own network.

## Installation

Requires Home Assistant 2026.12 or later.

1. Click the button at the top to open this repository in Marketplace,
   or add `https://github.com/GeneralTgul/ha-samsung-hvac-bus` there as a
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

### Sending commands

- Commands are sent from address `80.ff.00` as *Request* packets, one packet at
  a time, and only after the bus has been quiet for 250 ms. Changes asked for
  while a packet is on its way are merged into the next one.
- The new value is shown at once and then confirmed by reading it back (a
  *Read* request, answered within about 0.15 s). If the unit does not take
  it, the entity goes back to the reported value and the log says why.
- About one packet in ten gets no answer at all, whatever the gap before it.
  A request without an ack is sent again only when the read-back still shows
  the old value, at most three times. Nothing is resent blindly, since a unit
  that received the first copy would act twice.
- Power off and a mode change clear the preset. The unit ignores a fan speed
  while a preset is active (it acknowledges and keeps the old one), so the
  fan is sent after a preset is cleared and before a new one is set.
- Turning the unit on takes power *and* mode: the mode alone does not switch
  it on.
- The display setting is not in the unit's notifications, so it is read when
  the unit is found and every five minutes.
- Diagnostics show the counters: confirmed, refused, lost, retries.

## Verified against real data

Every message number and scale used here is checked against a real unit
(captures in `tests/fixtures`, and commands sent to the unit while watching
the bus). Information from other projects is treated as a hint until it has
been tried. On an AR70F12CABWNEE, December 2026:

| Message | Meaning | How it was verified |
|---|---|---|
| 0x4000 | power | off and on: acked, reported |
| 0x4001 | mode: auto 0, cool 1, dry 2, fan 3, heat 4 | heat and fan only sent and reported; auto, cool and dry not tried |
| 0x4006 | fan: auto 0, low 1, medium 2, high 3, turbo 4 | auto and low sent and reported; refused under a preset |
| 0x4011, 0x407e | vertical and horizontal swing | each on and off, reported |
| 0x4016 | display light | off and on, read back |
| 0x4060 | preset: none 0, sleep 1, quiet 2, eco 7 | each sent and reported in heat mode; 9 (WindFree elsewhere) is acked but not applied |
| 0x4201 | target temperature × 10 | 24.0 → 24.5 → 24.0, reported |
| 0x4204 | room temperature × 10 | matched the old cloud history |
| 0x8217 | outdoor current × 0.1 A | 2.6 A at the same time as 559 W |
| 0x42e5 | filter cleaning interval, hours | reads 500, the same as the interval in the SmartThings app |
| 0x4027, 0x4222 | filter alarm and filter hours | read 1 and 1000 h, consistent with each other (1000 ≥ 500); not yet seen going back to 0 |
| 0x4025 | reset the filter hours (1) | from other projects; not yet tried. The button counts it as done only when 0x4222 reads 0 |

The beep is not on the bus: it follows the sound setting in the SmartThings
app, also for commands sent over the bus. Not exposed because it is not
verified: 0x4046 (another quiet mode that clears 0x4060).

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
