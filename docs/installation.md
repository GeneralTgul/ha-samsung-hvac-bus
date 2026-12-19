# Installation guide

How the integration was installed on a Samsung **AR50F12C1CHNEE** (Nordic Airise
S2) wall unit with an **Elfin EW11**. Other Samsung indoor units with an F1/F2
terminal are wired the same way, but the location of the terminal block and the
spare 12 V connector can differ: check your unit's installation manual.

> **Safety.** The F1/F2 terminals sit next to L and N, which carry 230 V.
> Switch off the breaker before you open the unit. Opening the terminal cover
> may affect your warranty.

## Parts

| Part | Notes |
|---|---|
| Elfin EW11 (or EW11A) with its RJ45 pigtail | the pigtail ends in a green four-screw terminal |
| Two thin wires for the bus | from F1 and F2 to A and B |
| Two **solid-core** wires for power | from an installation (wall) network cable; stranded patch-cable wire is too soft and can short |
| Optional: ferrules | make the thin wires hold under the F1/F2 screws |

No 230 V to 12 V supply is needed on this unit: it has 12 V on a spare connector.

## 1. Open the terminal cover

Remove the front panel's lower edge. The terminal block is behind a metal cover
at the bottom right; slide it towards *OPEN* after removing its screw.

![The metal cover over the terminal block](images/terminal-cover.jpg)

## 2. Find F1, F2 and 12 V

The terminal block has **1(L), 2(N), F1 and F2**. There are no V1/V2 terminals,
so there is no 12 V on the block itself. F1/F2 is the RS485 bus between the
indoor and outdoor unit (9600 baud, 8 data bits, even parity).

![Terminal block: 1(L), 2(N), F1, F2](images/terminal-block.jpg)

To the left hangs a loose white multi-pin connector (2.0 mm pitch, 14 holes)
that is not plugged into anything. It is the Sub PBA connector for accessories.
On this unit it has **+12 V on pin 10 (pink) and ground on pin 9 (white)**.
Measure before you connect anything.

## 3. Wire it

| Pigtail screw, from the left | Marking | Wire | From |
|---|---|---|---|
| 1 | A | blue | F1 |
| 2 | + | orange | pin 10 of the spare connector (+12 V) |
| 3 | − | green | pin 9 of the spare connector (GND) |
| 4 | B | brown | F2 |

![Wiring: F1 to A, pin 10 to +, pin 9 to −, F2 to B](images/wiring.png)

1. Put each thin wire next to the existing wire under the F1 and F2 screws and
   tighten. Pull on the wire afterwards. Do not tin wire ends that go under a
   screw.
2. Strip the two solid-core wires and push them straight into pins 9 and 10 of
   the spare connector. Standard 2.54 mm Dupont pins are too thick and can
   widen the holes; thin 0.5 mm header pins sit loose.
3. Connect the four wires to the pigtail terminal. The pigtail is marked with
   two rows, **A + − B** and **Tx + − Rx**; for the EW11 (RS485) the top row
   applies.

![The pigtail terminal, marked A + − B](images/ew11-pigtail.jpg)

4. Plug the pigtail into the EW11. If Wi-Fi is weak inside the unit, place the
   EW11 outside the metal cover.
5. Close the cover, clip the front panel back and switch the breaker on. The
   EW11 should light up.

![The finished installation: the bus wires under F1 and F2, power from the spare connector](images/installation.jpg)

No termination resistor is needed: the bus is already terminated. The extra
cable with a button on the pigtail is the EW11's *Reload* button; a press longer
than 4 seconds restores factory settings, so leave it alone.

## 4. Set up the EW11

Connect to the EW11's own access point, open its web interface and set:

| Setting | Value |
|---|---|
| Baud rate | 9600 |
| Data bits | 8 |
| Parity | **Even** |
| Stop bits | 1 |
| Flow control | Half duplex |
| Socket | TCP server, port 8899 |
| Wi-Fi | STA (join your network) |

Give it a fixed address in your router. While you are there: change the admin
password, turn off the access point once it is on your network, and turn off
the cloud and discovery features you do not use.

## 5. Add the integration

Install the integration (see the [README](../README.md#installation)) and add
**Samsung HVAC Bus** with the EW11's address and port 8899. The setup only
succeeds once a valid NASA packet has arrived, so wiring or parity mistakes
show up here.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Setup says it connected but no packets arrived | A and B swapped, or the EW11 is not set to 9600 8E1 |
| Diagnostics show many CRC errors | parity is not set to Even |
| Room temperature is empty after a restart | the indoor unit only sends it every few minutes; wait |
