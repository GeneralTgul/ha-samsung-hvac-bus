# Changelog

Each version has a section here. When `version` in `custom_components/samsung_hvac_bus/manifest.json` changes on `main`, a GitHub release is published with that section as its notes, so Home Assistant shows them before you update. `tests/test_changelog.py` fails if the section is missing.

## 0.3.1

- Reads are split into packets of at most 10 values. An AR50F ignores a read request for 15 values or more, so after a restart the display, the room temperature and the filter stayed unknown.

## 0.3.0

- Filter: filter hours, filter interval, a filter alarm (binary sensor) and a button that resets the filter after cleaning.

## 0.2.2

- Missing indoor values are read after a restart. The indoor unit only notifies on change, so a steady room temperature stayed unknown until it moved.

## 0.2.1

- Device info no longer links the indoor unit to the outdoor unit. Home Assistant 2026.12 refuses such entities, so they disappeared when they were renamed.
- Requires Home Assistant 2026.12.

## 0.2.0

- Control over the bus. The climate entity sets power, mode, target temperature, fan, swing (off, vertical, horizontal, both) and presets (none, sleep, quiet, eco).
- A switch for the display light.
- Outdoor current sensor (disabled by default).
- Changes are sent one packet at a time when the bus is quiet, and confirmed by reading the values back.

## 0.1.1

- The climate entity shows the target temperature.

## 0.1.0

- First version, read only: climate entity and sensors for indoor and outdoor units, read from the F1/F2 bus through an Elfin EW11.
