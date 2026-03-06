PYTHON ?= python3
VENV ?= .venv
VENV_PYTHON := $(VENV)/bin/python
PIP := $(VENV_PYTHON) -m pip
PYTEST := $(VENV_PYTHON) -m pytest
RUFF := $(VENV_PYTHON) -m ruff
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
	@$(VENV_PYTHON) -m pip --version >/dev/null 2>&1 || ( \
		echo "venv Python is missing pip; bootstrapping with ensurepip..." ; \
		$(VENV_PYTHON) -m ensurepip --upgrade || ( \
			echo "Unable to install pip in this environment."; \
			echo "Please install system packages (for example: python3-pip) and rerun make setup."; \
			exit 1; \
		); \
	)
	$(VENV_PYTHON) -m ensurepip --upgrade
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
	@$(VENV_PYTHON) -c "import pytest_homeassistant_custom_component" >/dev/null 2>&1 || (echo "Missing real HA test harness. Run: make setup-ha" && exit 1)
	USE_REAL_HA_TESTS=1 PYTHONPATH=$(PYTHONPATH) $(PYTEST) -q -m ha \
		-o asyncio_mode=auto \
		-o asyncio_default_fixture_loop_scope=function \
		tests/test_ha_startup_guardrail.py

test-external:
	PYTHONPATH=$(PYTHONPATH) $(PYTEST) -m external -q

ci: lint test

clean-venv:
	rm -rf $(VENV)
