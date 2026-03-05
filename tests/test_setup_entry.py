import asyncio
from datetime import date
import importlib
import sys
import types

integration = importlib.import_module("custom_components.tn_plate_renewal.__init__")


def _run(coro):
    return asyncio.run(coro)


def test_cleanup_orphan_entities_does_not_crash():
    """Regression: helper should not reference out-of-scope variables."""
    # Minimal fake entity registry module.
    er_mod = types.ModuleType("homeassistant.helpers.entity_registry")

    class _EntityEntry:
        def __init__(self, config_entry_id, unique_id):
            self.config_entry_id = config_entry_id
            self.unique_id = unique_id

    class _Registry:
        def __init__(self):
            keep_uid = f"{integration.DOMAIN}_KEEP"
            old_uid = f"{integration.DOMAIN}_OLD"
            self.entities = {
                "sensor.tn_plate_keep": _EntityEntry("entry_1", keep_uid),
                "sensor.tn_plate_remove": _EntityEntry("entry_1", old_uid),
            }
            self.removed = []
            self.renamed = []

        def async_remove(self, entity_id):
            self.removed.append(entity_id)
            self.entities.pop(entity_id, None)

        def async_update_entity(self, entity_id, *, new_entity_id):
            self.renamed.append((entity_id, new_entity_id))
            entry = self.entities.pop(entity_id, None)
            if entry is not None:
                self.entities[new_entity_id] = entry

    reg = _Registry()

    def _async_get(_hass):
        return reg

    er_mod.async_get = _async_get
    sys.modules["homeassistant.helpers.entity_registry"] = er_mod

    hass = types.SimpleNamespace()
    _run(
        integration._async_cleanup_orphan_entities(
            hass,
            "entry_1",
            expected_unique_ids={f"{integration.DOMAIN}_KEEP"},
            desired_entity_ids={f"{integration.DOMAIN}_KEEP": "sensor.tn_plate_keep"},
        )
    )

    assert "sensor.tn_plate_remove" in reg.removed


def test_cleanup_removes_legacy_entity_when_rename_fails():
    """If rename fails, helper should remove legacy entity for clean recreation."""
    er_mod = types.ModuleType("homeassistant.helpers.entity_registry")

    class _EntityEntry:
        def __init__(self, config_entry_id, unique_id):
            self.config_entry_id = config_entry_id
            self.unique_id = unique_id

    class _Registry:
        def __init__(self):
            self.entities = {
                "sensor.legacy_keep": _EntityEntry("entry_1", f"{integration.DOMAIN}_KEEP"),
            }
            self.removed = []
            self.renamed = []

        def async_remove(self, entity_id):
            self.removed.append(entity_id)
            self.entities.pop(entity_id, None)

        def async_update_entity(self, entity_id, *, new_entity_id):
            self.renamed.append((entity_id, new_entity_id))
            raise ValueError("rename blocked")

    reg = _Registry()

    def _async_get(_hass):
        return reg

    er_mod.async_get = _async_get
    sys.modules["homeassistant.helpers.entity_registry"] = er_mod

    hass = types.SimpleNamespace()
    _run(
        integration._async_cleanup_orphan_entities(
            hass,
            "entry_1",
            expected_unique_ids={f"{integration.DOMAIN}_KEEP"},
            desired_entity_ids={f"{integration.DOMAIN}_KEEP": "sensor.tn_plate_keep"},
        )
    )

    assert ("sensor.legacy_keep", "sensor.tn_plate_keep") in reg.renamed
    assert "sensor.legacy_keep" in reg.removed


def test_should_fetch_daily_in_expiring_window():
    assert integration._should_fetch_plate(
        expires_month=3,
        last_accepted_date=None,
        precheck_months=3,
        monthly_check_day=10,
        today=date(2026, 2, 5),
    )


def test_should_pause_after_accept_until_precheck_window():
    # Accepted in current cycle for March expiry; February checks should be skipped.
    assert not integration._should_fetch_plate(
        expires_month=3,
        last_accepted_date=date(2026, 2, 1),
        precheck_months=3,
        monthly_check_day=10,
        today=date(2026, 2, 10),
    )


def test_compute_plate_status_expiring_and_current():
    assert integration._compute_plate_status(
        parsed_status="unknown",
        expires_month=3,
        last_accepted_date=None,
        today=date(2026, 2, 10),
    ) == "Expiring"
    assert integration._compute_plate_status(
        parsed_status="unknown",
        expires_month=3,
        last_accepted_date=None,
        today=date(2026, 3, 10),
    ) == "Expiring"
    assert integration._compute_plate_status(
        parsed_status="unknown",
        expires_month=3,
        last_accepted_date=None,
        today=date(2026, 4, 1),
    ) == "Late"
    assert integration._compute_plate_status(
        parsed_status="unknown",
        expires_month=3,
        last_accepted_date=date(2026, 2, 1),
        today=date(2026, 2, 10),
    ) == "Current"


def test_resolve_expires_month_infers_from_last_accepted():
    state = {"last_accepted": "2026-02-01"}
    month = integration._resolve_expires_month({}, state)
    assert month == 3
    assert state["inferred_expires_month"] == 3


def test_refresh_now_service_refreshes_all_coordinators():
    class _Coordinator:
        def __init__(self, entry_data):
            self.refresh_calls = 0
            self.entry_data = entry_data
            self.saw_force_flag = False

        async def async_refresh(self):
            self.refresh_calls += 1
            self.saw_force_flag = bool(
                self.entry_data.get("force_refresh_non_accepted", False)
            )

    entry_1 = {}
    entry_2 = {}
    coord_a = _Coordinator(entry_1)
    coord_b = _Coordinator(entry_2)
    entry_1["coordinator"] = coord_a
    entry_2["coordinator"] = coord_b
    hass = types.SimpleNamespace(
        data={
            integration.DOMAIN: {
                "entry_1": entry_1,
                "entry_2": entry_2,
            }
        }
    )

    _run(integration._async_handle_refresh_now_service(hass, None))

    assert coord_a.refresh_calls == 1
    assert coord_b.refresh_calls == 1
    assert coord_a.saw_force_flag is True
    assert coord_b.saw_force_flag is True


def test_async_setup_registers_refresh_now_service():
    class _Services:
        def __init__(self):
            self.registered = {}

        def has_service(self, domain, service):
            return (domain, service) in self.registered

        def async_register(self, domain, service, handler):
            self.registered[(domain, service)] = handler

    hass = types.SimpleNamespace(data={}, services=_Services())
    assert _run(integration.async_setup(hass, {})) is True
    assert (integration.DOMAIN, "refresh_now") in hass.services.registered


def test_registered_refresh_now_service_invokes_refresh():
    class _Coordinator:
        def __init__(self):
            self.refresh_calls = 0

        async def async_refresh(self):
            self.refresh_calls += 1

    class _Services:
        def __init__(self):
            self.registered = {}

        def has_service(self, domain, service):
            return (domain, service) in self.registered

        def async_register(self, domain, service, handler):
            self.registered[(domain, service)] = handler

    coord = _Coordinator()
    scheduled_tasks = []

    def _async_create_task(coro):
        task = asyncio.create_task(coro)
        scheduled_tasks.append(task)
        return task

    hass = types.SimpleNamespace(
        data={integration.DOMAIN: {"entry_1": {"coordinator": coord}}},
        services=_Services(),
        async_create_task=_async_create_task,
    )
    assert _run(integration.async_setup(hass, {})) is True

    handler = hass.services.registered[(integration.DOMAIN, "refresh_now")]
    async def _scenario():
        await handler(None)
        if scheduled_tasks:
            await asyncio.gather(*scheduled_tasks)
    _run(_scenario())

    assert coord.refresh_calls == 1


def test_update_listener_reloads_and_schedules_refresh():
    scheduled = []

    class _ConfigEntries:
        def __init__(self):
            self.reloaded = []

        async def async_reload(self, entry_id):
            self.reloaded.append(entry_id)
            return True

    def _async_create_task(coro):
        task = asyncio.create_task(coro)
        scheduled.append(task)
        return task

    entry_id = "entry_1"
    hass = types.SimpleNamespace(
        data={
            integration.DOMAIN: {
                entry_id: {
                    "reload_options_snapshot": {"plates": [{"plate": "ABC123"}]},
                    "coordinator": types.SimpleNamespace(async_refresh=lambda: asyncio.sleep(0)),
                }
            }
        },
        config_entries=_ConfigEntries(),
        async_create_task=_async_create_task,
    )
    entry = types.SimpleNamespace(
        entry_id=entry_id,
        options={"plates": [{"plate": "XYZ789"}]},
    )

    async def _scenario():
        await integration._async_update_listener(hass, entry)
        assert hass.config_entries.reloaded == [entry_id]
        if scheduled:
            await asyncio.gather(*scheduled)

    _run(_scenario())
