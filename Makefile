PYTHON ?= python3
VENV ?= .venv
PIP := $(VENV)/bin/pip
PYTEST := $(VENV)/bin/pytest
RUFF := $(VENV)/bin/ruff
PYTHONPATH ?= .

.PHONY: help setup setup-ha lint test test-light test-ha test-external ci clean-venv

help:
	@echo "Targets:"
	@echo "  make setup         Create venv and install dev dependencies"
	@echo "  make setup-ha      Install real Home Assistant test harness deps (already included in setup)"
	@echo "  make lint          Run ruff lint checks"
	@echo "  make test          Run full suite (light + real HA harness guardrail)"
	@echo "  make test-light    Run fast/stable unit test suite"
	@echo "  make test-ha       Run real Home Assistant startup guardrail test (optional)"
	@echo "  make test-external Run live endpoint tests (opt-in)"
	@echo "  make ci            Run lint + tests"
	@echo "  make clean-venv    Remove local venv"

setup:
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements-dev.txt
	$(PIP) install -r requirements-ha-test.txt

setup-ha:
	$(PIP) install -r requirements-ha-test.txt

lint:
	PYTHONPATH=$(PYTHONPATH) $(RUFF) check .

test:
	$(MAKE) test-light
	$(MAKE) test-ha

test-light:
	PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=$(PYTHONPATH) $(PYTEST) -q --ignore=tests/test_ha_startup_guardrail.py

test-ha:
	@$(VENV)/bin/python -c "import pytest_homeassistant_custom_component" >/dev/null 2>&1 || (echo "Missing real HA test harness. Run: make setup-ha" && exit 1)
	USE_REAL_HA_TESTS=1 PYTHONPATH=$(PYTHONPATH) $(PYTEST) -q -m ha \
		-o asyncio_mode=auto \
		-o asyncio_default_fixture_loop_scope=function \
		tests/test_ha_startup_guardrail.py

test-external:
	PYTHONPATH=$(PYTHONPATH) $(PYTEST) -m external -q

ci: lint test

clean-venv:
	rm -rf $(VENV)
