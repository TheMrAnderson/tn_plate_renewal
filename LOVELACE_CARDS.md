# Lovelace Card Examples

All examples assume your entities follow this naming pattern:
`sensor.tn_plate_<plate>`.

## Full Plate Status List

```yaml
type: entities
title: TN Plate Status
show_header_toggle: false
entities:
  - entity: sensor.tn_plate_123abcd
    name: Jeep
  - entity: sensor.tn_plate_abc1234
    name: Truck
```

## Summary Markdown Card

```yaml
type: markdown
title: TN Plate Summary
content: |
  {% set plates = states.sensor
    | selectattr('entity_id', 'search', '^sensor\\.tn_plate_')
    | list %}
  **Current:** {{ plates | selectattr('state', 'eq', 'Current') | list | count }}
  **Expiring:** {{ plates | selectattr('state', 'eq', 'Expiring') | list | count }}
  **Pending:** {{ plates | selectattr('state', 'eq', 'Pending') | list | count }}
  **Late:** {{ plates | selectattr('state', 'eq', 'Late') | list | count }}
  **Error:** {{ plates | selectattr('state', 'eq', 'Error') | list | count }}
```

## Action Needed (Built-In, No HACS)

This shows only non-`Current` plates and hides when no plates need attention.

```yaml
type: entity-filter
show_empty: false
entities:
  - sensor.tn_plate_123abcd
  - sensor.tn_plate_abc1234
conditions:
  - condition: or
    conditions:
      - condition: state
        entity_id: sensor.tn_plate_123abcd
        state_not: "Current"
      - condition: state
        entity_id: sensor.tn_plate_abc1234
        state_not: "Current"
card:
  type: entities
  title: TN Plate Action Needed
  show_header_toggle: false
```

## Action Needed (Auto-Discovery via HACS)

Requires the `auto-entities` Lovelace card from HACS frontend.

```yaml
type: custom:auto-entities
card:
  type: entities
  title: TN Plate Action Needed
  show_header_toggle: false
show_empty: false
filter:
  include:
    - entity_id: sensor.tn_plate_*
  exclude:
    - state: "Current"
sort:
  method: state
```
