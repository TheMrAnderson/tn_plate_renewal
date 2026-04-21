# Changelog

All notable changes to this project will be documented in this file.

## [1.0.2] - 2026-04-21

### Fixed
- Prevented stale accepted transactions from prior renewal cycles from forcing a plate back to `Current`.
- Kept sensor state evaluation aligned with the shared status policy during coordinator updates.

## [1.0.0] - 2026-03-04

### Added
- Stable config/options flow for plate management.
- Explicit `sensor.tn_plate_<plate>` entity naming and registry cleanup for legacy IDs.
- `tn_plate_renewal.refresh_now` action to re-check non-current plates on demand.
- UI docs split for better usability:
  - `LOVELACE_CARDS.md`
  - `DEVELOPMENT.md`
- Project guardrails:
  - `Makefile` commands (`setup`, `lint`, `test`, `ci`)
  - `ruff` lint config and CI lint step
  - Non-blocking startup regression test

### Changed
- Status model improved: `Current`, `Expiring`, `Pending`, `Late`, `Error`.
- Renewal logic:
  - `Expiring` begins month-before expiration and continues through expiration month.
  - `Late` starts after expiration month ends.
- State persistence improved (`last_status`, `last_accepted`, inferred expiration month).
- Startup path kept non-blocking while background refresh remains available via action.

### Fixed
- Options-flow loading failures in Home Assistant.
- Duplicate/stale entity behavior when editing/removing plates.
- Service callback bug where `refresh_now` could return without executing refresh.
- Edge cases causing false `Late`/`Pending` states across restarts.
