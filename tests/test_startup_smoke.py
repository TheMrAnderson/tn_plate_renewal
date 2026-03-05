import asyncio
import importlib
import os
import types

from custom_components.tn_plate_renewal.const import CONF_PLATES, DOMAIN

integration = importlib.import_module("custom_components.tn_plate_renewal.__init__")


def _run(coro):
    return asyncio.run(coro)


class _FakeResponse:
    def __init__(self, html: str):
        self._html = html

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def text(self):
        return self._html


class _FakeSession:
    def __init__(self, html: str):
        self._html = html
        self.posts = []

    def post(self, *_args, **kwargs):
        data = kwargs.get("data") or {}
        self.posts.append(data.get("plateNumber"))
        return _FakeResponse(self._html)


class _FakeConfigEntries:
    def __init__(self):
        self.forwarded = None

    def async_update_entry(self, entry, options=None):
        if options is not None:
            entry.options = options

    async def async_forward_entry_setups(self, entry, platforms):
        self.forwarded = (entry.entry_id, tuple(platforms))

    async def async_unload_platforms(self, _entry, _platforms):
        return True

    async def async_reload(self, _entry_id):
        return True


class _FakeEntry:
    def __init__(self, entry_id: str, data: dict, options: dict):
        self.entry_id = entry_id
        self.data = data
        self.options = options
        self._listener = None

    def add_update_listener(self, listener):
        self._listener = listener

        def _unsub():
            self._listener = None

        return _unsub


class _FakeHass:
    def __init__(self):
        self.data = {}
        self.config_entries = _FakeConfigEntries()
        self.components = types.SimpleNamespace(persistent_notification=None)
        self._tasks = []

    def async_create_task(self, coro):
        task = asyncio.create_task(coro)
        self._tasks.append(task)
        return task


def test_async_setup_entry_smoke_with_realistic_plate(monkeypatch):
    """Smoke test startup path with one realistic plate and mocked HTTP."""
    plate = os.getenv("TN_TEST_PLATE", "TEST1234")
    html = "<tr><td>2026-03-01</td><td>Fake County</td><td>Accepted</td></tr>"
    fake_session = _FakeSession(html)
    monkeypatch.setattr(
        integration.aiohttp_client,
        "async_get_clientsession",
        lambda _hass: fake_session,
    )

    hass = _FakeHass()
    entry = _FakeEntry(
        "entry_1",
        data={CONF_PLATES: [{"plate": plate, "name": "Test Vehicle", "expires_month": 3}]},
        options={"rate_delay_minutes": 0, "precheck_months": 3, "retry_days": 5},
    )

    async def _scenario():
        assert await integration.async_setup(hass, {}) is True
        assert await integration.async_setup_entry(hass, entry) is True
        if hass._tasks:
            await asyncio.gather(*hass._tasks)

        assert hass.config_entries.forwarded == ("entry_1", ("sensor",))
        assert "entry_1" in hass.data[DOMAIN]
        setup_data = hass.data[DOMAIN]["entry_1"]
        assert plate in setup_data["plates_meta"]
        assert setup_data.get("force_refresh_non_accepted") is None
        assert plate in (setup_data["coordinator"].data or {})
        assert (
            entry.options.get("plate_state", {}).get(plate, {}).get("last_accepted")
            == "2026-03-01"
        )
        assert entry.options.get("plate_state", {}).get(plate, {}).get("last_status") == "Current"

    _run(_scenario())


def test_refresh_now_forces_non_current_plate_fetch(monkeypatch):
    """refresh_now should bypass schedule for non-current plates."""
    from datetime import date as real_date

    class _FakeDate(real_date):
        @classmethod
        def today(cls):
            # Outside July precheck window for a July-expiration plate.
            return cls(2026, 3, 4)

    monkeypatch.setattr(integration, "date", _FakeDate)

    html = "<tr><td>2025-07-08</td><td>Wilson</td><td>Rejected</td></tr>"
    fake_session = _FakeSession(html)
    monkeypatch.setattr(
        integration.aiohttp_client,
        "async_get_clientsession",
        lambda _hass: fake_session,
    )

    hass = _FakeHass()
    plate = "879BGGX"
    entry = _FakeEntry(
        "entry_2",
        data={CONF_PLATES: [{"plate": plate, "name": "Patti's Car", "expires_month": 7}]},
        options={
            "rate_delay_minutes": 0,
            "precheck_months": 3,
            "retry_days": 5,
            "plate_state": {plate: {"last_status": "Error", "failures": 1}},
        },
    )

    async def _scenario():
        assert await integration.async_setup(hass, {}) is True
        assert await integration.async_setup_entry(hass, entry) is True
        if hass._tasks:
            await asyncio.gather(*hass._tasks)

        # Initial scheduled refresh should skip this out-of-window plate.
        assert plate not in (hass.data[DOMAIN]["entry_2"]["coordinator"].data or {})
        initial_posts = fake_session.posts.count(plate)

        await integration._async_handle_refresh_now_service(hass, None)
        if hass._tasks:
            await asyncio.gather(*hass._tasks)
        assert plate in (hass.data[DOMAIN]["entry_2"]["coordinator"].data or {})
        assert fake_session.posts.count(plate) >= initial_posts + 1

    _run(_scenario())
