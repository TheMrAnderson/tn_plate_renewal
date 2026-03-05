# Development Guide

## Setup

```bash
git clone https://github.com/themranderson/tncountyrenewalreminder.git
cd tncountyrenewalreminder
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
```

Or use the shortcut:

```bash
make setup
```

## Common Commands

```bash
make lint
make test
make test-light
make setup-ha
make test-ha
make ci
make test-external
```

## Run Tests

```bash
pytest
pytest -v
pytest --cov=custom_components.tn_plate_renewal --cov-report=html
```

Live endpoint test (real TN call, opt-in):

```bash
pytest -m external -q
```

Optional strict assertion:

```bash
TN_LIVE_EXPECTED_STATUS=accepted pytest -m external -q
```

Real HA startup guardrail test (catches bootstrap hangs/reboot-loop regressions):

```bash
make setup-ha
make test-ha
```

`make test` runs both `test-light` and `test-ha`.

Copy `.env.example` to `.env` for local test env vars (`pytest` auto-loads it).

## Lint And Syntax Checks

```bash
ruff check .
python -m py_compile custom_components/tn_plate_renewal/*.py
pylint custom_components/tn_plate_renewal/
```

## Local Home Assistant Dev Container

```bash
docker compose -f dev/docker-compose.yml up -d
```

See [`dev/HA_DEV_README.md`](dev/HA_DEV_README.md) for full container details.

## Manual Testing In Home Assistant

1. Copy integration into HA config:

```bash
scp -r custom_components/tn_plate_renewal/ user@homeassistant:/config/custom_components/
```

2. Restart Home Assistant.
3. Add integration: Settings -> Devices & Services -> Add Integration.
4. Configure plates in integration options.
5. Verify sensor entities `sensor.tn_plate_*` in Developer Tools -> States.
6. Import blueprints from `blueprints/` and validate automation behavior.

## Debug Logging

Add to `configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.tn_plate_renewal: debug
```

View logs in Settings -> System -> Logs.

## Project Structure

```text
tncountyrenewalreminder/
├── custom_components/tn_plate_renewal/
├── tests/
├── blueprints/
├── dev/
├── CONFIG_EXAMPLE.yaml
├── pytest.ini
└── requirements-dev.txt
```

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md).
