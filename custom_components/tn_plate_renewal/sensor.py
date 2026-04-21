"""Sensor platform for TN License Plate Renewal Reminder."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any
import re

from homeassistant.core import HomeAssistant
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_PLATES, DOMAIN, FETCH_ERROR_SENTINEL
from .status_policy import (
    compute_plate_status,
    evaluate_cycle_state,
    is_current_from_last_accepted,
    should_mark_fetch_error,
)
from .utils import normalize_plate


def parse_plate_html(html: str) -> dict[str, Any]:
    """Parse the HTML response for a plate and return extracted fields."""
    data: dict[str, Any] = {"raw": html, "status": "unknown"}

    if "Accepted" in html or "accepted" in html:
        data["status"] = "accepted"
    elif "Rejected" in html or "rejected" in html:
        data["status"] = "rejected"

    if re.search(r"no online transactions were found", html, re.IGNORECASE) or re.search(
        r"no transactions found", html, re.IGNORECASE
    ):
        data["status"] = "no_transactions"

    date_match = re.search(r"Transaction\s+Date[:\s]+(\d{1,2}/\d{1,2}/\d{4})", html, re.IGNORECASE)
    if date_match:
        date_text = date_match.group(1)
        data["date"] = date_text
        try:
            data["date_parsed"] = datetime.strptime(date_text, "%m/%d/%Y").date()
        except Exception:
            pass

    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S | re.IGNORECASE)
    transactions: list[dict[str, Any]] = []
    for row in rows:
        cols = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.IGNORECASE)
        if len(cols) < 3:
            continue
        date_text = re.sub(r"<.*?>", "", cols[0]).strip()
        county = re.sub(r"<.*?>", "", cols[1]).strip()
        status = re.sub(r"<.*?>", "", cols[2]).strip()
        parsed_date = None
        try:
            parsed_date = datetime.strptime(date_text, "%Y-%m-%d").date()
        except Exception:
            try:
                parsed_date = datetime.strptime(date_text, "%m/%d/%Y").date()
            except Exception:
                parsed_date = None
        transactions.append(
            {"date": date_text, "date_parsed": parsed_date, "county": county, "status": status}
        )

    if transactions:
        data["transactions"] = transactions
        data["last_transaction"] = transactions[0]
        tx_status = (transactions[0].get("status") or "").strip().lower()
        if tx_status.startswith("accept"):
            data["status"] = "accepted"
        elif tx_status.startswith("reject"):
            data["status"] = "rejected"
        for tx in transactions:
            if tx.get("status", "").lower().startswith("accept"):
                data["last_accepted"] = tx
                break

    expiration_match = re.search(r"Expiration[:\s]*?(\d{4})", html, re.IGNORECASE)
    if expiration_match:
        data["expiration_year"] = expiration_match.group(1)

    return data


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities):
    """Set up TN renewal sensors from a config entry."""
    entry_data = hass.data[DOMAIN][entry.entry_id]
    coordinator = entry_data["coordinator"]
    plates_meta = entry_data.get("plates_meta", {})
    plate_state = entry_data.get("plate_state", {})

    entities: list[TNPlateSensor] = []
    if plates_meta:
        for plate, meta in plates_meta.items():
            normalized = normalize_plate(plate)
            if not normalized:
                continue
            entities.append(TNPlateSensor(coordinator, normalized, meta, plate_state))
    else:
        for raw in entry.data.get(CONF_PLATES, []):
            if isinstance(raw, dict):
                normalized = normalize_plate(raw.get("plate"))
                meta = dict(raw)
            else:
                continue
            if not normalized:
                continue
            try:
                expires_month = int(meta.get("expires_month"))
                if not (1 <= expires_month <= 12):
                    continue
            except Exception:
                continue
            meta["plate"] = normalized
            meta["expires_month"] = expires_month
            entities.append(TNPlateSensor(coordinator, normalized, meta, plate_state))

    async_add_entities(entities, update_before_add=False)


class TNPlateSensor(CoordinatorEntity, RestoreEntity):
    """Sensor representing one Tennessee plate."""

    def __init__(
        self,
        coordinator,
        plate: str,
        meta: dict[str, Any] | None,
        plate_state_map: dict[str, Any] | None,
    ) -> None:
        super().__init__(coordinator)
        self.plate = normalize_plate(plate)
        self._meta = dict(meta or {})
        self._plate_state_map = plate_state_map or {}
        self._attr_name = self._meta.get("name") or self.plate
        # Force predictable entity IDs for easier discovery/grouping.
        self._attr_entity_id = f"sensor.tn_plate_{self.plate.lower()}"
        self._attr_suggested_object_id = f"tn_plate_{self.plate.lower()}"
        saved_state = None
        saved_meta_state = {}
        if isinstance(self._plate_state_map, dict):
            saved_meta_state = self._plate_state_map.get(self.plate) or {}
            saved_state = saved_meta_state.get("last_status")
            last_accepted_iso = saved_meta_state.get("last_accepted")
            last_accepted_date = (
                date.fromisoformat(last_accepted_iso) if last_accepted_iso else None
            )
            if saved_state is None and is_current_from_last_accepted(
                expires_month=self._meta.get("expires_month")
                or saved_meta_state.get("inferred_expires_month"),
                last_accepted_date=last_accepted_date,
                today=date.today(),
            ):
                saved_state = "Current"
        self._state: str | None = saved_state or "Pending"
        self._attrs: dict[str, Any] = {
            "friendly_name": self._attr_name,
            "meta": self._meta,
            "meta_state": saved_meta_state,
        }

    @property
    def unique_id(self) -> str:
        return f"{DOMAIN}_{self.plate}"

    @property
    def state(self):
        return self._state

    @property
    def extra_state_attributes(self):
        return self._attrs

    async def async_added_to_hass(self) -> None:
        """Restore last known state to avoid Pending flicker on restart."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state is None:
            return

        restored = False
        known_states = {"Current", "Expiring", "Pending", "Late", "Error"}
        if self._state in (None, "Pending") and last_state.state in known_states:
            self._state = last_state.state
            restored = True

        if not self._attrs:
            self._attrs = {}
        current_meta_state = self._attrs.get("meta_state", {})
        if not isinstance(current_meta_state, dict) or not current_meta_state:
            restored_meta_state = (last_state.attributes or {}).get("meta_state", {})
            if isinstance(restored_meta_state, dict) and restored_meta_state:
                self._attrs["meta_state"] = restored_meta_state
                restored = True

        if restored:
            self.async_write_ha_state()

    def _handle_coordinator_update(self) -> None:
        data = self.coordinator.data or {}
        if self.plate not in data:
            # No fresh fetch result for this plate in this coordinator cycle.
            # Keep the prior state/attributes instead of reverting to Pending.
            self._attr_name = self._meta.get("name") or self.plate
            self.async_write_ha_state()
            return

        html = data.get(self.plate, "")
        had_fetch_error = html == FETCH_ERROR_SENTINEL
        parsed = parse_plate_html(html) if not had_fetch_error else {"status": "error"}
        parsed.pop("raw", None)

        meta_state = {}
        if isinstance(self._plate_state_map, dict):
            meta_state = self._plate_state_map.get(self.plate, {}) or {}

        expires_month = self._meta.get("expires_month") or meta_state.get("inferred_expires_month")
        last_accepted_iso = meta_state.get("last_accepted")
        last_accepted_date = (
            date.fromisoformat(last_accepted_iso) if last_accepted_iso else None
        )
        cycle = evaluate_cycle_state(
            expires_month=expires_month,
            last_accepted_date=last_accepted_date,
            today=date.today(),
        )
        months_until = cycle.months_until
        is_late = cycle.is_late

        recent_renewal = False
        parsed_date = parsed.get("date_parsed")
        if isinstance(parsed_date, date):
            recent_renewal = (date.today() - parsed_date).days <= 60

        half_month_warning = False
        try:
            if expires_month and date.today().month == int(expires_month):
                half_month_warning = date.today().day > 15 and not recent_renewal
        except Exception:
            half_month_warning = False

        friendly = self._meta.get("name") or self.plate
        self._attr_name = friendly

        last_accepted = parsed.get("last_accepted")
        parsed_last_accepted_date = None
        last_accepted_iso = None
        if last_accepted and last_accepted.get("date_parsed"):
            parsed_last_accepted_date = last_accepted["date_parsed"]
            last_accepted_iso = parsed_last_accepted_date.isoformat()

        effective_last_accepted_date = parsed_last_accepted_date or last_accepted_date

        self._attrs = parsed
        self._attrs.update(
            {
                "friendly_name": friendly,
                "meta": self._meta,
                "meta_state": meta_state,
                "months_until_expiration": months_until,
                "is_late": is_late,
                "recent_renewal": recent_renewal,
                "half_month_warning": half_month_warning,
                "last_transaction": parsed.get("last_transaction"),
                "last_accepted": last_accepted_iso,
            }
        )

        parsed_status = (parsed.get("status") or "").lower()
        if had_fetch_error:
            prior_state = str(self._state or "Pending")
            if should_mark_fetch_error(
                expires_month=expires_month,
                last_accepted_date=last_accepted_date,
                today=date.today(),
            ):
                self._state = "Error"
            else:
                self._state = "Current" if prior_state == "Current" else prior_state
        else:
            self._state = compute_plate_status(
                parsed_status=parsed_status,
                expires_month=expires_month,
                last_accepted_date=effective_last_accepted_date,
                today=date.today(),
            )
        self.async_write_ha_state()
