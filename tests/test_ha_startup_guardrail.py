from __future__ import annotations

import asyncio

import pytest

pytestmark = pytest.mark.ha

pytest.importorskip("pytest_homeassistant_custom_component", exc_type=ImportError)
common = pytest.importorskip(
    "pytest_homeassistant_custom_component.common",
    exc_type=ImportError,
)

from custom_components.tn_plate_renewal.const import CONF_PLATES, DOMAIN

MockConfigEntry = common.MockConfigEntry


class _FastResponse:
    status = 200

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def text(self):
        return "<tr><td>2026-03-01</td><td>Wilson</td><td>Accepted</td></tr>"


class _FastSession:
    def post(self, *_args, **_kwargs):
        return _FastResponse()


@pytest.mark.usefixtures("enable_custom_integrations")
@pytest.mark.asyncio
@pytest.mark.no_fail_on_log_exception
async def test_real_ha_setup_does_not_leave_pending_startup_task(hass, monkeypatch):
    """Real-HA guardrail: setup completes promptly without bootstrap blocking."""
    integration_mod = __import__(
        "custom_components.tn_plate_renewal.__init__", fromlist=["*"]
    )
    monkeypatch.setattr(
        integration_mod.aiohttp_client,
        "async_get_clientsession",
        lambda _hass: _FastSession(),
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_PLATES: [{"plate": "TEST1234", "name": "Guardrail", "expires_month": 3}]},
        options={"rate_delay_minutes": 0, "retry_days": 15, "precheck_months": 3},
    )
    entry.add_to_hass(hass)

    start = hass.loop.time()
    result = await asyncio.wait_for(
        hass.config_entries.async_setup(entry.entry_id),
        timeout=2.0,
    )
    await hass.async_block_till_done()
    elapsed = hass.loop.time() - start

    assert result is True
    assert elapsed < 2.0
