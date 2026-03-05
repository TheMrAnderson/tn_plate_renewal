
# TN License Plate Renewal Reminder

Home Assistant custom integration (HACS friendly) to check Tennessee county plate renewal status.

Installation

- Place the `tn_plate_renewal` folder under `custom_components`.
- Restart Home Assistant.

Configuration

- Configure from the Home Assistant UI:
  - Settings -> Devices & Services
  - Add Integration -> "TN License Plate Renewal Reminder"
  - Configure -> Manage Plates
  - Use actions in order:
    - `Add Plate` to add one or more plates
    - `Edit Plate` to pick and edit an existing plate
    - `Remove Plate` to pick and remove an existing plate
    - `Back` and then `Save And Exit` to save and exit

- Optional `configuration.yaml` snippet (debug logging only):

```yaml
logger:
  default: info
  logs:
    custom_components.tn_plate_renewal: debug
```

Notes

- This integration posts the plate number to the TN County Clerk status page and parses the HTML response. It's tolerant but not perfect — if the website changes the response format the parser may need updating.
- [Site](https://secure.tncountyclerk.com/status/status.php)

Per-plate metadata

- plate: the license plate string to check
- name: optional friendly name for the plate
- expires_month: required numeric month (1-12) when the plate expires; used for scheduling and status boundaries
