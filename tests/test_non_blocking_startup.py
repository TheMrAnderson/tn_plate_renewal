import asyncio
import importlib
import types

from custom_components.tn_plate_renewal.const import CONF_PLATES

integration = importlib.import_module("custom_components.tn_plate_renewal.__init__")


class _SlowResponse:
    async def __aenter__(self):
        await asyncio.sleep(0.25)
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def text(self):
        await asyncio.sleep(0.25)
        return "<tr><td>2026-03-01</td><td>Wilson</td><td>Accepted</td></tr>"


class _SlowSession:
    def post(self, *_args, **_kwargs):
        return _SlowResponse()


class _FakeConfigEntries:
    def async_update_entry(self, entry, options=None):
        if options is not None:
            entry.options = options

    async def async_forward_entry_setups(self, _entry, _platforms):
        return True

    async def async_unload_platforms(self, _entry, _platforms):
        return True

    async def async_reload(self, _entry_id):
        return True


class _FakeEntry:
    def __init__(self, entry_id: str, data: dict, options: dict):
        self.entry_id = entry_id
        self.data = data
        self.options = options

    def add_update_listener(self, _listener):
        def _unsub():
            return None

        return _unsub


class _FakeHass:
    def __init__(self, *, is_running=True, bus=None):
        self.data = {}
        self.config_entries = _FakeConfigEntries()
        self.components = types.SimpleNamespace(persistent_notification=None)
        self._tasks = []
        self.is_running = is_running
        self.bus = bus

    def async_create_task(self, coro):
        task = asyncio.create_task(coro)
        self._tasks.append(task)
        return task


class _FakeBus:
    def __init__(self):
        self._callbacks = {}

    def async_listen_once(self, event_name, callback):
        self._callbacks[event_name] = callback

        def _unsub():
            self._callbacks.pop(event_name, None)

        return _unsub

    def fire_once(self, event_name):
        callback = self._callbacks.pop(event_name, None)
        if callback is not None:
            callback(None)


def test_async_setup_entry_returns_quickly_even_if_fetch_is_slow(monkeypatch):
    """Guardrail: setup should not block on remote fetch latency."""
    monkeypatch.setattr(
        integration.aiohttp_client,
        "async_get_clientsession",
        lambda _hass: _SlowSession(),
    )

    hass = _FakeHass()
    entry = _FakeEntry(
        "entry_non_blocking",
        data={CONF_PLATES: [{"plate": "TEST1234", "name": "Vehicle", "expires_month": 3}]},
        options={"rate_delay_minutes": 0, "precheck_months": 3, "retry_days": 5},
    )

    async def _scenario():
        assert await integration.async_setup(hass, {}) is True
        start = asyncio.get_running_loop().time()
        await asyncio.wait_for(integration.async_setup_entry(hass, entry), timeout=0.1)
        elapsed = asyncio.get_running_loop().time() - start
        assert elapsed < 0.1

        # Cleanup detached background tasks to avoid test leak noise.
        for task in hass._tasks:
            task.cancel()
        await asyncio.gather(*hass._tasks, return_exceptions=True)

    asyncio.run(_scenario())


def test_async_setup_entry_does_not_refresh_during_bootstrap(monkeypatch):
    """Guardrail: setup must not invoke coordinator refresh during bootstrap."""
    monkeypatch.setattr(
        integration.aiohttp_client,
        "async_get_clientsession",
        lambda _hass: _SlowSession(),
    )
    refresh_calls = 0
    original_async_refresh = integration.DataUpdateCoordinator.async_refresh

    async def _counting_async_refresh(self):
        nonlocal refresh_calls
        refresh_calls += 1
        await original_async_refresh(self)

    monkeypatch.setattr(
        integration.DataUpdateCoordinator,
        "async_refresh",
        _counting_async_refresh,
    )

    bus = _FakeBus()
    hass = _FakeHass(is_running=False, bus=bus)
    entry = _FakeEntry(
        "entry_bootstrap_deferral",
        data={CONF_PLATES: [{"plate": "TEST1234", "name": "Vehicle", "expires_month": 3}]},
        options={"rate_delay_minutes": 0, "precheck_months": 3, "retry_days": 5},
    )

    async def _scenario():
        assert await integration.async_setup(hass, {}) is True
        await asyncio.wait_for(integration.async_setup_entry(hass, entry), timeout=0.1)

        # No refresh task should run during bootstrap setup.
        assert len(hass._tasks) == 0
        assert refresh_calls == 0

        for task in hass._tasks:
            task.cancel()
        await asyncio.gather(*hass._tasks, return_exceptions=True)

    asyncio.run(_scenario())


def test_bootstrap_setup_leaves_no_pending_integration_tasks(monkeypatch):
    """Guardrail: bootstrap setup must not leave long-lived pending tasks."""
    monkeypatch.setattr(
        integration.aiohttp_client,
        "async_get_clientsession",
        lambda _hass: _SlowSession(),
    )

    bus = _FakeBus()
    hass = _FakeHass(is_running=False, bus=bus)
    entry = _FakeEntry(
        "entry_bootstrap_tasks",
        data={CONF_PLATES: [{"plate": "TEST1234", "name": "Vehicle", "expires_month": 3}]},
        options={"rate_delay_minutes": 0, "precheck_months": 3, "retry_days": 5},
    )

    async def _scenario():
        assert await integration.async_setup(hass, {}) is True
        start = asyncio.get_running_loop().time()
        await asyncio.wait_for(integration.async_setup_entry(hass, entry), timeout=0.1)
        elapsed = asyncio.get_running_loop().time() - start
        assert elapsed < 0.1

        # Give the loop a chance to schedule any follow-on tasks.
        await asyncio.sleep(0)

        # Integration must not leave pending bootstrap tasks (e.g. infinite loops).
        pending = [task for task in hass._tasks if not task.done()]
        assert pending == []

    asyncio.run(_scenario())
