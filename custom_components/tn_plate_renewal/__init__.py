"""TN License Plate Renewal Reminder integration for Home Assistant."""
from __future__ import annotations

import asyncio
import logging
from datetime import date, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import aiohttp_client
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    CONF_PLATES,
    DOMAIN,
    FETCH_ERROR_SENTINEL,
    SERVICE_REFRESH_NOW,
)
from .status_policy import (
    compute_plate_status,
    should_mark_fetch_error,
    should_fetch_plate,
)
from .utils import normalize_plate

_LOGGER = logging.getLogger(__name__)
STATUS_URL = "https://secure.tncountyclerk.com/status/status.php"
RELOAD_OPTION_KEYS = {
    CONF_PLATES,
    "rate_delay_minutes",
    "retry_days",
    "precheck_months",
    "monthly_check_day",
}

try:
    from homeassistant.core import callback
except Exception:
    def callback(func: Any) -> Any:
        return func


def _parse_iso_date(value: Any) -> date | None:
    """Parse an ISO date string and return a date object."""
    if not value or not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except Exception:
        return None


def _resolve_expires_month(meta: dict[str, Any], state: dict[str, Any]) -> int | None:
    """Return explicit or inferred expiration month for a plate."""
    raw = meta.get("expires_month")
    try:
        month = int(raw)
        if 1 <= month <= 12:
            return month
    except Exception:
        pass

    inferred_raw = state.get("inferred_expires_month")
    try:
        month = int(inferred_raw)
        if 1 <= month <= 12:
            return month
    except Exception:
        pass

    last_accepted = _parse_iso_date(state.get("last_accepted"))
    if last_accepted is None:
        return None

    # Heuristic for legacy/no-month entries: renewal accepted around month-before expiry.
    inferred = 1 if last_accepted.month == 12 else last_accepted.month + 1
    state["inferred_expires_month"] = inferred
    return inferred


def _compute_plate_status(
    *,
    parsed_status: str,
    expires_month: int | None,
    last_accepted_date: date | None,
    today: date,
) -> str:
    """Compatibility wrapper for tests; delegates to shared status policy."""
    return compute_plate_status(
        parsed_status=parsed_status,
        expires_month=expires_month,
        last_accepted_date=last_accepted_date,
        today=today,
    )


def _should_fetch_plate(
    *,
    expires_month: int | None,
    last_accepted_date: date | None,
    precheck_months: int,
    monthly_check_day: int,
    today: date,
) -> bool:
    """Compatibility wrapper for tests; delegates to shared status policy."""
    return should_fetch_plate(
        expires_month=expires_month,
        last_accepted_date=last_accepted_date,
        precheck_months=precheck_months,
        monthly_check_day=monthly_check_day,
        today=today,
    )


def _notify_failure(hass: HomeAssistant, plate_number: str, failures: int) -> None:
    """Send a persistent notification for repeated fetch failures."""
    pn = getattr(hass.components, "persistent_notification", None)
    if pn is None:
        return

    title = f"TN License Plate Renewal Reminder: plate {plate_number} fetch failures"
    message = (
        f"The integration has failed to fetch status for plate {plate_number} "
        f"for {failures} attempts. Please check connectivity or the website."
    )
    if hasattr(pn, "async_create"):
        hass.async_create_task(pn.async_create(message=message, title=title))
    elif hasattr(pn, "create"):
        pn.create(message=message, title=title)


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Set up the tn_plate_renewal domain."""
    hass.data.setdefault(DOMAIN, {})
    services = getattr(hass, "services", None)
    if services is not None and hasattr(services, "async_register"):
        async def _handle_refresh_now_service(call: Any) -> None:
            await _async_handle_refresh_now_service(hass, call)

        def _register_refresh_service(service_domain: str) -> None:
            has_service = (
                services.has_service(service_domain, SERVICE_REFRESH_NOW)
                if hasattr(services, "has_service")
                else False
            )
            if not has_service:
                services.async_register(
                    service_domain,
                    SERVICE_REFRESH_NOW,
                    _handle_refresh_now_service,
                )

        _register_refresh_service(DOMAIN)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a tn_plate_renewal config entry."""
    setup_started = asyncio.get_running_loop().time()
    _LOGGER.debug("setup_entry[%s] start", entry.entry_id)
    options = dict(entry.options)
    if CONF_PLATES in options:
        plates = options.get(CONF_PLATES, [])
    else:
        plates = entry.data.get(CONF_PLATES, [])
    plate_state: dict[str, dict[str, Any]] = options.get("plate_state", {})
    reload_options_snapshot = {
        key: options.get(key) for key in RELOAD_OPTION_KEYS if key in options
    }

    plates_meta: dict[str, dict[str, Any]] = {}
    for raw in plates:
        if isinstance(raw, dict):
            raw_plate = raw.get("plate") or raw.get("plate_number") or raw.get("id")
            plate_number = normalize_plate(raw_plate)
            if not plate_number:
                continue
            try:
                expires_month = int(raw.get("expires_month"))
                if not (1 <= expires_month <= 12):
                    continue
            except Exception:
                continue
            meta = dict(raw)
            meta["plate"] = plate_number
            meta["expires_month"] = expires_month
            plates_meta[plate_number] = meta
        else:
            # Legacy raw-string plate entries are ignored because expires_month
            # is required for predictable renewal scheduling.
            continue

    def _persist_plate_state() -> None:
        new_options = dict(entry.options)
        new_options["plate_state"] = plate_state
        hass.config_entries.async_update_entry(entry, options=new_options)
        if entry.entry_id in hass.data.get(DOMAIN, {}):
            hass.data[DOMAIN][entry.entry_id]["plate_state"] = plate_state

    async def async_fetch() -> dict[str, str]:
        fetch_started = asyncio.get_running_loop().time()
        results: dict[str, str] = {}
        session = aiohttp_client.async_get_clientsession(hass)
        entry_runtime = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
        force_refresh_non_accepted = bool(
            entry_runtime.pop("force_refresh_non_accepted", False)
        )

        options_local = dict(entry.options)
        rate_delay = max(0, int(options_local.get("rate_delay_minutes", 5)))
        retry_days = max(1, int(options_local.get("retry_days", 15)))
        precheck_months = max(0, int(options_local.get("precheck_months", 3)))
        monthly_check_day = min(31, max(1, int(options_local.get("monthly_check_day", 10))))

        today = date.today()
        plate_state_changed = False

        plate_items = list(plates_meta.items())
        for idx, (plate_number, meta) in enumerate(plate_items):
            state = plate_state.get(plate_number, {}) or {}
            expires_month = _resolve_expires_month(meta, state)
            last_accepted_date = _parse_iso_date(state.get("last_accepted"))
            if plate_state.get(plate_number) != state:
                plate_state[plate_number] = state
                plate_state_changed = True

            has_baseline_state = bool(state.get("last_status") or state.get("last_checked"))
            if force_refresh_non_accepted:
                should_fetch = str(state.get("last_status", "")).lower() != "current"
            elif not has_baseline_state:
                # Bootstrap: always fetch at least once so new/recovered plates
                # do not remain indefinitely Pending outside the precheck window.
                should_fetch = True
            else:
                should_fetch = should_fetch_plate(
                    expires_month=expires_month,
                    last_accepted_date=last_accepted_date,
                    precheck_months=precheck_months,
                    monthly_check_day=monthly_check_day,
                    today=today,
                )
            if not should_fetch:
                _LOGGER.debug(
                    "fetch_skip[%s] plate=%s status=%s last_checked=%s expires_month=%s",
                    entry.entry_id,
                    plate_number,
                    state.get("last_status"),
                    state.get("last_checked"),
                    expires_month,
                )
                continue

            await asyncio.sleep(0)

            try:
                async with session.post(
                    STATUS_URL,
                    data={"plateNumber": plate_number},
                    timeout=30,
                ) as resp:
                    results[plate_number] = await resp.text()
                    http_status = getattr(resp, "status", "unknown")
                    _LOGGER.debug(
                        "fetch_ok[%s] plate=%s http=%s",
                        entry.entry_id,
                        plate_number,
                        http_status,
                    )
            except Exception as err:
                state = plate_state.get(plate_number, {})
                failures = int(state.get("failures", 0)) + 1
                state["failures"] = failures
                state.setdefault("first_failure_date", today.isoformat())
                error_text = str(err) or repr(err)
                state["last_error"] = f"{type(err).__name__}: {error_text}"
                state["last_error_date"] = today.isoformat()
                plate_state[plate_number] = state
                plate_state_changed = True
                _LOGGER.warning(
                    "Fetch failed for plate %s (failure %s): %s: %r",
                    plate_number,
                    failures,
                    type(err).__name__,
                    err,
                )
                if failures >= retry_days:
                    try:
                        _notify_failure(hass, plate_number, failures)
                    except Exception:
                        _LOGGER.exception("Failed to create persistent notification")
                results[plate_number] = FETCH_ERROR_SENTINEL
                continue

            state = plate_state.get(plate_number, {})
            state_before = dict(state)
            if state.get("failures"):
                state["failures"] = 0
                state.pop("first_failure_date", None)
            state.pop("last_error", None)
            state.pop("last_error_date", None)
            if state != state_before:
                plate_state[plate_number] = state
                plate_state_changed = True

            if idx < len(plate_items) - 1 and rate_delay > 0:
                if not force_refresh_non_accepted:
                    await asyncio.sleep(rate_delay * 60)

        if plate_state_changed:
            _persist_plate_state()

        elapsed = asyncio.get_running_loop().time() - fetch_started
        _LOGGER.debug(
            "fetch_cycle[%s] plates=%s fetched=%s duration=%.3fs forced=%s",
            entry.entry_id,
            len(plate_items),
            len(results),
            elapsed,
            force_refresh_non_accepted,
        )

        return results

    async def _post_process_and_persist(results: dict[str, str]) -> None:
        from .sensor import parse_plate_html

        updated = False
        today = date.today()
        for plate_number, html in results.items():
            if html == FETCH_ERROR_SENTINEL:
                state = plate_state.get(plate_number, {}) or {}
                meta = plates_meta.get(plate_number, {})
                expires_month = _resolve_expires_month(meta, state)
                last_accepted_date = _parse_iso_date(state.get("last_accepted"))
                if should_mark_fetch_error(
                    expires_month=expires_month,
                    last_accepted_date=last_accepted_date,
                    today=today,
                ) and state.get("last_status") != "Error":
                    state["last_status"] = "Error"
                    plate_state[plate_number] = state
                    updated = True
                continue

            parsed = parse_plate_html(html)
            parsed_status = (parsed.get("status") or "").lower()
            last_accepted = parsed.get("last_accepted")
            state = plate_state.get(plate_number, {}) or {}
            meta = plates_meta.get(plate_number, {})

            if last_accepted and last_accepted.get("date_parsed"):
                iso = last_accepted["date_parsed"].isoformat()
                if state.get("last_accepted") != iso:
                    state["last_accepted"] = iso
                    updated = True

            expires_month = _resolve_expires_month(meta, state)
            last_accepted_date = _parse_iso_date(state.get("last_accepted"))
            computed_status = compute_plate_status(
                parsed_status=parsed_status,
                expires_month=expires_month,
                last_accepted_date=last_accepted_date,
                today=today,
            )

            if state.get("last_status") != computed_status:
                state["last_status"] = computed_status
                updated = True

            checked_iso = today.isoformat()
            if state.get("last_checked") != checked_iso:
                state["last_checked"] = checked_iso
                updated = True

            plate_state[plate_number] = state

        if updated:
            _persist_plate_state()

    async def async_update_wrapper() -> dict[str, str]:
        results = await async_fetch()
        await _post_process_and_persist(results)
        return results

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name=DOMAIN,
        update_method=async_update_wrapper,
        update_interval=timedelta(days=1),
    )
    coordinator.data = {}

    hass.data[DOMAIN][entry.entry_id] = {
        "coordinator": coordinator,
        "plates": plates,
        "plates_meta": plates_meta,
        "plate_state": plate_state,
        "force_refresh_non_accepted": False,
        "reload_options_snapshot": reload_options_snapshot,
        "unsub_options_update_listener": entry.add_update_listener(
            _async_update_listener
        ),
    }

    expected_unique_ids = {f"{DOMAIN}_{plate}" for plate in plates_meta.keys()}
    desired_entity_ids = {
        f"{DOMAIN}_{plate}": f"sensor.tn_plate_{plate.lower()}"
        for plate in plates_meta.keys()
    }

    await _async_cleanup_orphan_entities(
        hass,
        entry.entry_id,
        expected_unique_ids=expected_unique_ids,
        desired_entity_ids=desired_entity_ids,
    )

    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    # Run a second pass after sensor entities are created so first-time setup
    # also normalizes IDs to sensor.tn_plate_* immediately.
    await _async_cleanup_orphan_entities(
        hass,
        entry.entry_id,
        expected_unique_ids=expected_unique_ids,
        desired_entity_ids=desired_entity_ids,
    )

    async def _run_initial_refresh() -> None:
        try:
            await coordinator.async_refresh()
        except Exception as err:
            _LOGGER.warning("initial_refresh[%s] failed: %r", entry.entry_id, err)

    # Startup behavior: do not fetch during HA bootstrap.
    # Only run an immediate refresh when a user adds/reloads while HA is already running.
    hass_is_running = bool(getattr(hass, "is_running", True))
    if hass_is_running and not plate_state:
        hass.async_create_task(_run_initial_refresh())
        _LOGGER.debug(
            "setup_entry[%s] initial refresh queued (runtime setup with empty state)",
            entry.entry_id,
        )

    hass_bus = getattr(hass, "bus", None)
    if hass_bus is not None:
        try:
            from homeassistant.helpers.event import async_track_time_change

            @callback
            def _schedule_midnight_refresh(_now: Any) -> None:
                entry_data = hass.data.get(DOMAIN, {}).get(entry.entry_id)
                if not isinstance(entry_data, dict):
                    return
                active_coordinator = entry_data.get("coordinator")
                if active_coordinator is None:
                    return
                _LOGGER.debug("midnight_refresh[%s] triggered", entry.entry_id)
                hass.async_create_task(active_coordinator.async_refresh())

            unsub_midnight = async_track_time_change(
                hass,
                _schedule_midnight_refresh,
                hour=0,
                minute=0,
                second=0,
            )
            hass.data[DOMAIN][entry.entry_id]["unsub_midnight_listener"] = unsub_midnight
        except Exception:
            _LOGGER.debug(
                "setup_entry[%s] midnight scheduler unavailable in this environment",
                entry.entry_id,
            )

    elapsed = asyncio.get_running_loop().time() - setup_started
    _LOGGER.debug(
        "setup_entry[%s] complete plates=%s duration=%.3fs startup_refresh=%s midnight_scheduler=%s",
        entry.entry_id,
        len(plates_meta),
        elapsed,
        bool(hass_is_running and not plate_state),
        bool(hass_bus is not None),
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a tn_plate_renewal config entry."""
    entry_data = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    unsub = entry_data.get("unsub_options_update_listener")
    if unsub:
        unsub()
    unsub_midnight = entry_data.get("unsub_midnight_listener")
    if unsub_midnight:
        unsub_midnight()

    unload_ok = await hass.config_entries.async_unload_platforms(entry, ["sensor"])
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload integration when options change."""
    entry_data = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    previous = entry_data.get("reload_options_snapshot", {})
    current_options = dict(entry.options or {})
    current = {
        key: current_options.get(key)
        for key in RELOAD_OPTION_KEYS
        if key in current_options
    }

    # Ignore internal runtime-state writes (e.g. plate_state) to avoid reload loops.
    if current == previous:
        return

    await hass.config_entries.async_reload(entry.entry_id)
    # After Save And Exit in options flow, trigger a background re-check for any
    # non-current plates so users see updated states quickly.
    if hasattr(hass, "async_create_task"):
        hass.async_create_task(_async_handle_refresh_now_service(hass, None))


async def _async_cleanup_orphan_entities(
    hass: HomeAssistant,
    entry_id: str,
    expected_unique_ids: set[str],
    desired_entity_ids: dict[str, str] | None = None,
) -> None:
    """Remove stale entities and normalize IDs for configured plates."""
    try:
        from homeassistant.helpers import entity_registry as er
    except Exception:
        return

    entity_registry = er.async_get(hass)
    managed_entries: dict[str, Any] = {}
    for entity_id, entity_entry in list(entity_registry.entities.items()):
        if entity_entry.config_entry_id != entry_id:
            continue
        if entity_entry.unique_id is None:
            continue
        if not entity_entry.unique_id.startswith(f"{DOMAIN}_"):
            continue
        managed_entries[entity_id] = entity_entry

    # First pass: remove orphaned entries not represented by current config.
    for entity_id, entity_entry in list(managed_entries.items()):
        if entity_entry.unique_id in expected_unique_ids:
            continue
        entity_registry.async_remove(entity_id)
        managed_entries.pop(entity_id, None)

    if not desired_entity_ids:
        return

    def _find_entity_id_by_unique_id(unique_id: str) -> str | None:
        for eid, entry_obj in managed_entries.items():
            if entry_obj.unique_id == unique_id:
                return eid
        return None

    def _first_available(base_entity_id: str) -> str:
        if base_entity_id not in entity_registry.entities:
            return base_entity_id
        suffix = 2
        while True:
            candidate = f"{base_entity_id}_{suffix}"
            if candidate not in entity_registry.entities:
                return candidate
            suffix += 1

    # Second pass: normalize configured plate entity IDs to sensor.tn_plate_*.
    for unique_id, desired_base in desired_entity_ids.items():
        current_entity_id = _find_entity_id_by_unique_id(unique_id)
        if current_entity_id is None:
            continue
        if current_entity_id == desired_base:
            continue

        conflict = managed_entries.get(desired_base)
        if conflict and conflict.unique_id != unique_id:
            entity_registry.async_remove(desired_base)
            managed_entries.pop(desired_base, None)

        desired_entity_id = _first_available(desired_base)
        try:
            entity_registry.async_update_entity(
                current_entity_id, new_entity_id=desired_entity_id
            )
            entry_obj = managed_entries.pop(current_entity_id)
            managed_entries[desired_entity_id] = entry_obj
        except Exception:
            _LOGGER.debug(
                "Could not rename %s to %s for unique_id=%s; removing legacy entry so "
                "it will be recreated with prefixed ID",
                current_entity_id,
                desired_entity_id,
                unique_id,
            )
            try:
                entity_registry.async_remove(current_entity_id)
                managed_entries.pop(current_entity_id, None)
            except Exception:
                _LOGGER.debug("Could not remove legacy entity %s", current_entity_id)


async def _async_handle_refresh_now_service(hass: HomeAssistant, _call: Any) -> None:
    """Refresh all loaded tn_plate_renewal coordinators immediately."""
    service_started = asyncio.get_running_loop().time()
    entry_data_map: dict[str, Any] = hass.data.get(DOMAIN, {})
    for item in entry_data_map.values():
        if isinstance(item, dict):
            item["force_refresh_non_accepted"] = True

    coordinators = [
        item.get("coordinator")
        for item in entry_data_map.values()
        if isinstance(item, dict) and item.get("coordinator") is not None
    ]
    if not coordinators:
        return

    async def _refresh_with_logging(coordinator: Any) -> None:
        started = asyncio.get_running_loop().time()
        try:
            await coordinator.async_refresh()
            _LOGGER.debug(
                "refresh_now coordinator=%s duration=%.3fs",
                getattr(coordinator, "name", "unknown"),
                asyncio.get_running_loop().time() - started,
            )
        except Exception as err:
            _LOGGER.warning("refresh_now coordinator refresh failed: %s", err)

    # In Home Assistant runtime, schedule as background tasks so the service call
    # returns quickly and UI doesn't block waiting on network latency.
    if hasattr(hass, "async_create_task"):
        for coordinator in coordinators:
            hass.async_create_task(_refresh_with_logging(coordinator))
        _LOGGER.debug(
            "refresh_now queued coordinators=%s duration=%.3fs",
            len(coordinators),
            asyncio.get_running_loop().time() - service_started,
        )
        return

    # Fallback for test harnesses without async_create_task.
    await asyncio.gather(
        *(_refresh_with_logging(coordinator) for coordinator in coordinators),
        return_exceptions=True,
    )
    _LOGGER.debug(
        "refresh_now completed coordinators=%s duration=%.3fs",
        len(coordinators),
        asyncio.get_running_loop().time() - service_started,
    )
