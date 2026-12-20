# Installation guide

How the integration was installed on a Samsung **AR70F12CABWNEE** (Nordic WindFree
Geo S2) wall unit with an **Elfin EW11**. Other Samsung indoor units with an F1/F2
terminal are wired the same way, but the location of the terminal block and the
spare 12 V connector can differ: check your unit's installation manual.

> **Safety.** The F1/F2 terminals sit next to L and N, which carry 230 V.
> Switch off the breaker before you open the unit. Opening the terminal cover
> may affect your warranty.

![The indoor unit with the front panel on](images/unit-closed.jpg)

## Parts

| Part | Notes |
|---|---|
| Elfin EW11 (or EW11A) with its RJ45 pigtail | the pigtail ends in a green four-screw terminal |
| Two thin wires for the bus | from F1 and F2 to A and B |
| Two **solid-core** wires for power | from an installation (wall) network cable: the solid conductors fit the 2.0 mm spare connector perfectly. Stranded patch-cable wire is too soft and can short |
| A multimeter | to find the 12 V pins before connecting anything |
| Optional: ferrules | make the thin wires hold under the F1/F2 screws |

No 230 V to 12 V supply is needed on this unit: it has 12 V on a spare connector.

## 1. Open the terminal cover

Remove the front panel's lower edge. The terminal block sits at the bottom
right, marked in red.

![The front panel's lower edge removed, the terminal block marked in red at the bottom right](images/front-panel-off.jpg)

It is behind a metal cover: remove its screw and slide it towards *OPEN*.

![The metal cover over the terminal block](images/terminal-cover.jpg)

## 2. Find F1, F2 and 12 V

The terminal block has **1(L), 2(N), F1 and F2**. There are no V1/V2 terminals,
so there is no 12 V on the block itself. F1/F2 is the RS485 bus between the
indoor and outdoor unit (9600 baud, 8 data bits, even parity).

![Terminal block 1(L), 2(N), F1, F2, and the spare connector to the left](images/terminal-block-unwired.jpg)

To the left hangs a loose white multi-pin connector (2.0 mm pitch, 14 holes)
that is not plugged into anything. It is the Sub PBA connector for accessories.
On this unit it has **+12 V on pin 10 (pink) and ground on pin 9 (white)**.

**Measure before you connect anything.** The pin-out can differ between models
and revisions. With the unit powered, set a multimeter to DC volts, put the
black probe on a ground pin and touch the other pins with the red probe until
you read about 12 V. A minus sign only means the probes are the other way
round: the pin under the black probe is then +12 V. Note which pins they are,
then switch the power off at the fuse before wiring. Solid-core wire from an installation network cable pushes
straight into the connector's holes and holds without a matching plug.

The photo below was taken after the installation, so the bus and power wires
are already in place; before wiring, only the loose connector hangs there. A
probe tip does not reach into the holes where the wires go, so measure on the
small metal contacts on the side of the connector, as in the photo.

![Measuring on the contacts on the side of the spare connector](images/measure-12v.jpg)

![The multimeter reads −12.85 V: the probes were the other way round](images/multimeter-12v.jpg)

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

4. Plug the pigtail into the EW11. The EW11 does not fit under the metal
   cover.

   ![Wired: the bus wires under F1 and F2, power from pins 9 and 10 of the spare connector](images/wired.jpg)

   ![The pigtail plugged into the EW11](images/ew11-connected.jpg)

   No termination resistor is needed: the bus is already terminated. The
   extra cable with a button on the pigtail is the EW11's *Reload* button; a
   press longer than 4 seconds restores factory settings, so leave it alone.

   I placed the EW11 on top of one of the unit's wall brackets. The cable length
   suited that spot, the EW11 stays put there, and the unit's plastic casing
   keeps it from falling down. A piece of double-sided tape underneath stops
   it from vibrating and making noise.

   ![The EW11 on the wall bracket behind the unit](images/ew11-placement.jpg)

5. Close the cover, clip the front panel back and switch the breaker on. The
   EW11 should light up.

## 4. Set up the EW11

### Initial setup

1. On your phone or computer, join the EW11's open Wi-Fi network. Look for
   `EW11_XXXX`, where `XXXX` is the last four characters of its MAC address.
   Stay connected even if your device reports no internet access.
2. Open [http://10.10.100.254](http://10.10.100.254) in a browser. Sign in
   with `admin` for both the username and password.
3. Open **System Setting** and select **AP + STA**. This keeps the EW11's
   access point available if it can't join your Wi-Fi.
4. Click **Scan**, select your Wi-Fi network and enter its password.
   Click **Save** at the bottom of the page.
5. Restart the EW11 so it joins your network. Reconnect your phone or
   computer to that network.
6. Find the EW11 in your router's client list and reserve its IP address.
   Open that address in your browser and sign in again. If you can't reach
   it, reconnect to the EW11's access point and check the Wi-Fi settings
   at `10.10.100.254` before disabling the access point.

### Serial and TCP settings

Configure the serial port and TCP server as follows:

| Setting | Value |
|---|---|
| Baud rate | 9600 |
| Data bits | 8 |
| Parity | **Even** |
| Stop bits | 1 |
| Flow control | Half duplex |
| Socket | TCP server, port 8899 |

Save the settings. With no parity, most frames fail the CRC check.

### Harden the EW11

The EW11 ships with the login `admin`/`admin`, an open access point and cloud
features. Out of the box anyone on your network, or near the unit, can change
its settings. The steps below were done on the unit in the photos (firmware
1.50.0), except the cloud setting, which is advice:

- **Change the admin password.** Afterwards `admin`/`admin` must be refused.
- **Wi-Fi mode STA only**, so its own access point is gone once it is on your
  network.
- **Cloud/IoT off** if your firmware shows it; Home Assistant only needs the
  TCP server on port 8899.
- **Telnet off** (it was already off on 1.50.0).
- **Point DNS at your own resolver** instead of a public one.

Two things cannot be turned off on 1.50.0: *SmartLink* (it only starts when the
Reload button is held, so it needs physical access) and the discovery service
on UDP port 48899. Port 8899 accepts commands from anyone who can reach it, so
the best protection is a firewall rule in your router that lets only Home
Assistant reach the EW11, or a separate network for IoT devices.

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
| Room temperature is empty after a restart | The integration requests missing values when it discovers the unit. If the temperature stays empty, check the connection and diagnostics for CRC errors. |
