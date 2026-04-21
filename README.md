# TN License Plate Renewal Reminder

A Home Assistant custom integration that monitors Tennessee vehicle registration renewal status by checking license plates against the TN County Clerk website.

[![CI](https://github.com/TheMrAnderson/tn_plate_renewal/actions/workflows/ci.yml/badge.svg)](https://github.com/TheMrAnderson/tn_plate_renewal/actions/workflows/ci.yml)
![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg?logo=home-assistant&logoColor=white)
![Version](https://img.shields.io/badge/version-1.0.0-blue.svg)

## Quick Start

1. Install via HACS (or copy `custom_components/tn_plate_renewal` manually).
2. Restart Home Assistant.
3. Add **TN License Plate Renewal Reminder** in **Settings -> Devices & Services**.
4. Add your plates in the setup flow.
5. Use `tn_plate_renewal.refresh_now` once to trigger an immediate first check.
6. Add a dashboard card from [`LOVELACE_CARDS.md`](LOVELACE_CARDS.md).

## Features

- **Multi-plate monitoring** - Track unlimited license plates
- **Smart scheduling** - Only checks within 3 months of expiration (configurable)
- **Automatic retry** - Retries failed checks daily for 15 days (configurable)
- **Rate limiting** - Configurable delay between sequential plate checks
- **Per-plate metadata** - Track plate number, friendly name, and expiration month
- **Automation-ready** - Includes notification blueprints for upcoming and late renewals
- **Persistent state** - Remembers last successful renewal check to avoid redundant queries

## Installation

### HACS (Recommended)

1. Open HACS in Home Assistant
2. Go to "Integrations"
3. Click the three dots menu (top right) → "Custom repositories"
4. Add this repository URL with category "Integration"
5. Click "Install"
6. Restart Home Assistant

This repo is set up for HACS custom repository usage (`hacs.json` included).

### Manual Installation

1. Copy the `custom_components/tn_plate_renewal` folder to your Home Assistant `config/custom_components/` directory
2. Restart Home Assistant

## Release Notes

- Current release: **1.0.2**
- See [`CHANGELOG.md`](CHANGELOG.md) for details.

## Configuration

### Add Integration

1. Go to **Settings** → **Devices & Services**
2. Click **+ Add Integration**
3. Search for "TN License Plate Renewal Reminder"
4. Add one or more plates in the setup flow

### Configure Options

After adding the integration, click **Configure** to manage:

#### Global Settings

- **Rate Delay (minutes)**: Wait time between sequential plate checks (default: 5)
- **Retry Days**: How many days to retry failed checks (default: 15)
- **Precheck Months**: Start checking this many months before expiration (default: 3)
- **Monthly Check Day**: Day of month to run checks (default: 10)

#### Manage Plates

Use the **Manage Plates** flow to add/edit/remove individual plates:

- **Plate Number**: License plate (automatically uppercased)
- **Name**: Friendly name (e.g., "John's Truck")
- **Expiration Month**: Month (1-12) when registration expires

## Notes

- Plate setup is UI-based: **Settings -> Devices & Services -> TN License Plate Renewal Reminder -> Configure -> Manage Plates**.
- [`CONFIG_EXAMPLE.yaml`](CONFIG_EXAMPLE.yaml) is reference-only and not required for normal setup.

## Sensors

Each configured plate creates a sensor entity:

**Entity ID**: `sensor.tn_plate_<plate>`

**Attributes**:

- `plate`: License plate number
- `name`: Friendly name
- `expires_month`: Expiration month (1-12)
- `status`: Current renewal status (`accepted`, `rejected`, `unknown`)
- `last_checked`: Timestamp of last check
- `last_transaction`: Most recent transaction details (if available)
- `failures`: Count of consecutive failed checks
- `months_until_expiration`: Calculated months until expiration

**State**: One of:

- `Current` - Renewal found and accepted
- `Expiring` - One month before expiration and renewal not yet accepted
- `Pending` - Not yet in the active renewal window
- `Late` - Past expiration month without accepted renewal
- `Error` - Failed to check (network/parsing error)

## Lovelace Cards

Ready-to-use Lovelace examples are in [`LOVELACE_CARDS.md`](LOVELACE_CARDS.md):

- Full plate status list
- Summary markdown card
- "Action needed" cards that hide when all plates are `Current`

## Screenshots

Dashboard layout examples are provided as copy/paste card YAML in
[`LOVELACE_CARDS.md`](LOVELACE_CARDS.md).
If you publish screenshots later, add them in `docs/screenshots/` and link them here.

## Manual Refresh

To force an immediate check (without waiting for daily refresh), call:

```yaml
action: tn_plate_renewal.refresh_now
```

From Developer Tools -> Actions:

- **Search Term**: `tn_plate_renewal.refresh_now`

YAML Mode:

```yml
action: tn_plate_renewal.refresh_now
data: {}
```

What it does:
- Bypasses the normal schedule window once.
- Refreshes all plates that are not currently `Current`.
- Skips plates already marked `Current`.

Tip: With multiple plates, checks run sequentially and respect `rate_delay_minutes`.

## Automation Blueprints

Two blueprints are included in the `blueprints/` folder:

### 1. Upcoming Renewal Notification

Sends a notification when a renewal is due soon (within configured threshold).

**Import**:

```yaml
blueprint:
  name: TN Renewal - Upcoming Notification
  source_url: https://github.com/themranderson/tncountyrenewalreminder/blob/main/blueprints/notify_upcoming.yaml
```

### 2. Late Renewal Notification

Sends a notification when a plate is past expiration without renewal.

**Import**:

```yaml
blueprint:
  name: TN Renewal - Late Notification
  source_url: https://github.com/themranderson/tncountyrenewalreminder/blob/main/blueprints/notify_late.yaml
```

## How It Works

1. **Coordinator** runs daily.
2. **Conditional checking cadence**:
   - If expiration month is unknown: checks on `monthly_check_day` (default `10`).
   - If in the month before expiration: checks daily and state becomes `Expiring`.
   - If expired without accepted renewal: checks daily and state becomes `Late`.
   - If renewed (`Accepted`): state becomes `Current`, checks pause until `precheck_months` before the next due cycle.
3. **Rate limiting**: Waits `rate_delay_minutes` between sequential plate POSTs
4. **Retry logic**: On failure, retries daily for `retry_days`
5. **State persistence**: Stores `last_status`, `last_accepted`, inferred expiration month, and failure counters in `entry.options["plate_state"]`

## Development

Developer setup, testing, and local HA dev workflow are in
[`DEVELOPMENT.md`](DEVELOPMENT.md).
Quick commands: `make setup`, `make lint`, `make test`, `make ci`.

## HACS Publishing

For immediate use: install as a **custom repository** in HACS.

For inclusion in the default HACS store, publish through the
[`hacs/default` repository](https://github.com/hacs/default):

1. Ensure this repo has:
   - valid `manifest.json` with semantic version
   - `hacs.json` (present)
   - tagged release (`v1.0.2`)
2. Open a PR to add this repository to the integration list in `hacs/default`.
3. After merge, users can install without adding a custom repository.

## Troubleshooting

### Plate state did not change yet

- Run `tn_plate_renewal.refresh_now` to force a new query immediately.
- If `rate_delay_minutes` is non-zero, later plates update after earlier ones.

### Plate shows `Error`

- Usually a temporary TN site/network issue.
- The integration will retry on future runs; you can trigger another try with `refresh_now`.

### Expected `Late` but still `Expiring`

- `Late` starts only after the expiration month ends.
- Example: March expiration turns `Late` on April 1 if still not renewed.

### Entity IDs not grouped as `sensor.tn_plate_*`

- Reload the integration once; entity cleanup/migration runs at setup/reload.
- Remove stale orphaned entities from the entity registry if needed.

## Known Limitations

- Only supports Tennessee County Clerk renewal checks
- Requires plates to be configured with correct expiration month
- HTML parsing may break if the county clerk website changes structure
- No support for commercial vehicle or trailer registrations (untested)

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass (`pytest`)
5. Submit a pull request

## License

This project is licensed under the MIT License.
See [`LICENSE`](LICENSE).

## Acknowledgments

- Built for Home Assistant using the [DataUpdateCoordinator](https://developers.home-assistant.io/docs/integration_fetching_data#coordinated-single-api-poll-for-data-for-all-entities) pattern
- Parses data from [TN County Clerk Status Portal](https://secure.tncountyclerk.com/status/status.php)

## Support

- [Report Issues](https://github.com/themranderson/tncountyrenewalreminder/issues)
- [Discussions](https://github.com/themranderson/tncountyrenewalreminder/discussions)

---

**Disclaimer**: This integration is not affiliated with or endorsed by Tennessee County Clerk offices. Use at your own risk.
