# Example automations

Short automations that work with this integration. They use the default entity
IDs for an indoor unit at 20.00.00 and an outdoor unit at 10.00.00; if you
renamed your entities, change the IDs to match.

| Entity | Default ID |
|---|---|
| Climate | `climate.samsung_indoor_unit_20_00_00` |
| Display | `switch.samsung_indoor_unit_20_00_00_display` |
| Energy | `sensor.samsung_outdoor_unit_10_00_00_energy` |

A few things the unit does that matter when you write automations:

- **Turning the unit off or changing the mode clears the preset.** Set the
  preset after the mode, not before.
- **With a preset on, the fan speed is fixed.** The unit accepts a fan change
  but does not apply it while sleep, quiet or eco is on.
- **The beep follows the sound setting in the SmartThings app**, also for
  commands from Home Assistant. That setting is not on the bus: turn sound off
  once in the app if you do not want a beep for every change.

## Night mode at bedtime

Quiet preset, swing off and the display dark.

```yaml
alias: "AC: night mode"
triggers:
  - trigger: time
    at: "22:30:00"
conditions:
  - condition: not
    conditions:
      - condition: state
        entity_id: climate.samsung_indoor_unit_20_00_00
        state: "off"
actions:
  - action: climate.set_swing_mode
    target:
      entity_id: climate.samsung_indoor_unit_20_00_00
    data:
      swing_mode: "off"
  - action: climate.set_preset_mode
    target:
      entity_id: climate.samsung_indoor_unit_20_00_00
    data:
      preset_mode: quiet
  - action: switch.turn_off
    target:
      entity_id: switch.samsung_indoor_unit_20_00_00_display
```

## Morning: back to normal

```yaml
alias: "AC: day mode"
triggers:
  - trigger: time
    at: "06:30:00"
conditions:
  - condition: not
    conditions:
      - condition: state
        entity_id: climate.samsung_indoor_unit_20_00_00
        state: "off"
actions:
  - action: climate.set_preset_mode
    target:
      entity_id: climate.samsung_indoor_unit_20_00_00
    data:
      preset_mode: none
  - action: climate.set_fan_mode
    target:
      entity_id: climate.samsung_indoor_unit_20_00_00
    data:
      fan_mode: auto
  - action: climate.set_swing_mode
    target:
      entity_id: climate.samsung_indoor_unit_20_00_00
    data:
      swing_mode: horizontal
```

## Off when nobody is home

Turns the unit off when everyone has been away for two hours, and back to heat
when someone comes home. `zone.home` counts the people at home.

```yaml
alias: "AC: off when away"
triggers:
  - trigger: numeric_state
    entity_id: zone.home
    below: 1
    for: "02:00:00"
    id: away
  - trigger: numeric_state
    entity_id: zone.home
    above: 0
    id: home
actions:
  - choose:
      - conditions:
          - condition: trigger
            id: away
        sequence:
          - action: climate.turn_off
            target:
              entity_id: climate.samsung_indoor_unit_20_00_00
      - conditions:
          - condition: trigger
            id: home
          - condition: state
            entity_id: climate.samsung_indoor_unit_20_00_00
            state: "off"
        sequence:
          - action: climate.set_hvac_mode
            target:
              entity_id: climate.samsung_indoor_unit_20_00_00
            data:
              hvac_mode: heat
```

The second branch turns the unit on even if you had turned it off yourself
before leaving. Add a helper that remembers the state if that matters.

## Energy dashboard

No automation needed: the outdoor unit's energy sensor counts kWh as a
`total_increasing` sensor. Add `sensor.samsung_outdoor_unit_10_00_00_energy`
under **Settings → Dashboards → Energy → Individual devices**. The power sensor
(W) updates about once a minute and works in a history graph.
