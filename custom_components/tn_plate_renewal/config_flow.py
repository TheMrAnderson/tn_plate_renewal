from __future__ import annotations

"""Config flow and options flow for TN License Plate Renewal Reminder."""

import logging
from typing import Any
import voluptuous as vol

from homeassistant import config_entries

from .const import CONF_PLATES, DOMAIN
from .utils import normalize_plate

MONTH_CHOICES = [str(i) for i in range(1, 13)]

ACTION_SETTINGS = "settings"
ACTION_MANAGE = "manage_plates"
ACTION_DONE = "done"

PLATE_ADD = "add"
PLATE_EDIT = "edit"
PLATE_REMOVE = "remove"
PLATE_BACK = "back"

_LOGGER = logging.getLogger(__name__)

MAIN_MENU_LABELS = {
    "Manage Plates": ACTION_MANAGE,
    "Global Settings": ACTION_SETTINGS,
    "Save And Exit": ACTION_DONE,
}
DEFAULT_MAIN_ACTION = "Manage Plates"
SAVE_AND_EXIT_ACTION = "Save And Exit"

PLATE_MENU_BASE_LABELS = {
    "Add Plate": PLATE_ADD,
    "Back": PLATE_BACK,
}

PLATE_MENU_FULL_LABELS = {
    "Add Plate": PLATE_ADD,
    "Edit Plate": PLATE_EDIT,
    "Remove Plate": PLATE_REMOVE,
    "Back": PLATE_BACK,
}


class TNPlateRenewalFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle initial setup flow."""

    VERSION = 1

    def __init__(self) -> None:
        super().__init__()
        self._plates_temp: list[dict[str, Any]] = []

    async def async_step_user(self, user_input: dict | None = None) -> dict[str, Any]:
        """Initial step for adding the integration.

        UX choice: jump directly to adding plates instead of asking for
        an integration name first.
        """
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        return await self.async_step_add_plate(user_input)

    async def async_step_add_plate(self, user_input: dict | None = None) -> dict[str, Any]:
        """Collect one or more plates during initial setup."""
        errors: dict[str, str] = {}
        if user_input is None:
            return self.async_show_form(
                step_id="add_plate",
                data_schema=self._build_add_plate_schema(),
                description_placeholders={"example_plate": "ABC1234"},
            )

        plate = normalize_plate(user_input.get("plate"))
        if not plate:
            errors["plate"] = "invalid_plate"
            return self.async_show_form(
                step_id="add_plate",
                data_schema=self._build_add_plate_schema(user_input),
                errors=errors,
                description_placeholders={"example_plate": "ABC1234"},
            )

        plate_entry: dict[str, Any] = {
            "plate": plate,
            "expires_month": int(user_input["expires_month"]),
        }
        name = (user_input.get("name") or "").strip()
        if name:
            plate_entry["name"] = name
        self._plates_temp.append(plate_entry)

        if user_input.get("add_another"):
            return await self.async_step_add_plate()

        data: dict[str, Any] = {}
        if self._plates_temp:
            data[CONF_PLATES] = self._plates_temp
        return self.async_create_entry(title="TN License Plate Renewal Reminder", data=data)

    @staticmethod
    def async_get_options_flow(config_entry):
        """Return options flow handler."""
        return TNPlateRenewalOptionsFlow(config_entry)

    @staticmethod
    def _build_add_plate_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
        defaults = defaults or {}
        return vol.Schema(
            {
                vol.Required("plate", default=defaults.get("plate", "")): str,
                vol.Optional("name", default=defaults.get("name", "")): str,
                vol.Required(
                    "expires_month",
                    default=str(defaults.get("expires_month", "1")),
                ): vol.In(MONTH_CHOICES),
                vol.Optional(
                    "add_another", default=bool(defaults.get("add_another", True))
                ): bool,
            }
        )


class TNPlateRenewalOptionsFlow(config_entries.OptionsFlow):
    """Options flow with guided settings + plate management."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry
        self._options: dict[str, Any] = dict(config_entry.options or {})
        self._plates: list[dict[str, Any]] = self._get_initial_plates()
        self._selected_plate_index: int | None = None
        self._selected_action: str | None = None
        self._main_menu_default_action: str = DEFAULT_MAIN_ACTION

    def _get_initial_plates(self) -> list[dict[str, Any]]:
        options = self._entry.options or {}
        data = self._entry.data or {}
        if CONF_PLATES in options:
            raw_value = options.get(CONF_PLATES)
        else:
            raw_value = data.get(CONF_PLATES)

        if raw_value is None:
            raw_plates: list[Any] = []
        elif isinstance(raw_value, list):
            raw_plates = raw_value
        elif isinstance(raw_value, tuple):
            raw_plates = list(raw_value)
        else:
            # tolerate legacy/single-value formats without blowing up options flow
            raw_plates = [raw_value]

        normalized: list[dict[str, Any]] = []
        for raw in raw_plates:
            if isinstance(raw, dict):
                plate = normalize_plate(raw.get("plate") or raw.get("plate_number") or raw.get("id"))
                if not plate:
                    continue
                try:
                    month = int(raw.get("expires_month"))
                    if not (1 <= month <= 12):
                        continue
                except Exception:
                    continue

                item: dict[str, Any] = {"plate": plate, "expires_month": month}
                if raw.get("name"):
                    item["name"] = str(raw.get("name"))
                normalized.append(item)
            else:
                # Legacy raw-string plate formats are ignored because
                # expires_month is required.
                continue
        return normalized

    @staticmethod
    def _safe_int(value: Any, fallback: int) -> int:
        try:
            return int(value)
        except Exception:
            return fallback

    def _persist_payload(self) -> dict[str, Any]:
        payload = dict(self._options)
        payload[CONF_PLATES] = self._plates
        return payload

    def _plate_display_items(self) -> list[str]:
        items: list[str] = []
        for idx, plate in enumerate(self._plates):
            plate_id = str(plate.get("plate") or "").upper()
            name = str(plate.get("name") or "Unnamed")
            month = plate.get("expires_month") or "?"
            items.append(f"{idx + 1}. {plate_id} ({name}, exp {month})")
        return items

    def _plate_choice_map(self) -> dict[str, int]:
        """Return user-facing label -> index mapping for plate selection."""
        choices: dict[str, int] = {}
        for idx, plate in enumerate(self._plates):
            plate_id = (plate.get("plate") or "").upper() or "UNKNOWN"
            name = plate.get("name") or "Unnamed"
            month = plate.get("expires_month") or "?"
            label = f"{plate_id} ({name}, exp {month})"
            if label in choices:
                label = f"{label} #{idx + 1}"
            choices[label] = idx
        return choices

    async def async_step_init(self, user_input: dict | None = None) -> dict[str, Any]:
        """Top-level options menu."""
        try:
            if user_input is not None:
                action_label = user_input.get("action")
                action = MAIN_MENU_LABELS.get(action_label, ACTION_DONE)
                if action == ACTION_SETTINGS:
                    return await self.async_step_global_settings()
                if action == ACTION_MANAGE:
                    return await self.async_step_manage_plates()
                return self.async_create_entry(title="options", data=self._persist_payload())

            plates_desc = "\n".join(self._plate_display_items()) or "No plates configured"
            schema = vol.Schema(
                {
                    vol.Required("action", default=self._main_menu_default_action): vol.In(
                        list(MAIN_MENU_LABELS.keys())
                    )
                }
            )
            return self.async_show_form(
                step_id="init",
                data_schema=schema,
                description_placeholders={"plates_list": plates_desc},
            )
        except Exception:
            _LOGGER.exception(
                "Failed to load TN License Plate Renewal Reminder options flow for entry_id=%s",
                getattr(self._entry, "entry_id", "<unknown>"),
            )
            fallback_schema = vol.Schema(
                {
                    vol.Required("action", default="Save And Exit"): vol.In(
                        list(MAIN_MENU_LABELS.keys())
                    )
                }
            )
            return self.async_show_form(
                step_id="init",
                data_schema=fallback_schema,
                errors={"base": "unexpected_error"},
                description_placeholders={
                    "plates_list": "Could not load plate details from saved options."
                },
            )

    async def async_step_global_settings(self, user_input: dict | None = None) -> dict[str, Any]:
        """Edit polling/scheduling settings."""
        if user_input is not None:
            self._options.update(user_input)
            return await self.async_step_init()

        schema = vol.Schema(
            {
                vol.Optional(
                    "rate_delay_minutes",
                    default=self._safe_int(self._options.get("rate_delay_minutes", 5), 5),
                ): int,
                vol.Optional(
                    "retry_days",
                    default=self._safe_int(self._options.get("retry_days", 15), 15),
                ): int,
                vol.Optional(
                    "precheck_months",
                    default=self._safe_int(self._options.get("precheck_months", 3), 3),
                ): int,
                vol.Optional(
                    "monthly_check_day",
                    default=self._safe_int(self._options.get("monthly_check_day", 10), 10),
                ): int,
            }
        )
        return self.async_show_form(step_id="global_settings", data_schema=schema)

    async def async_step_manage_plates(self, user_input: dict | None = None) -> dict[str, Any]:
        """Plate management menu."""
        action_labels = PLATE_MENU_BASE_LABELS
        if self._plates:
            action_labels = PLATE_MENU_FULL_LABELS

        if user_input is not None:
            action_label = user_input.get("action")
            action = action_labels.get(action_label, PLATE_BACK)
            if action == PLATE_ADD:
                return await self.async_step_add_plate()
            if action == PLATE_EDIT:
                self._selected_action = PLATE_EDIT
                if len(self._plates) == 1:
                    self._selected_plate_index = 0
                    return await self.async_step_edit_plate()
                return await self.async_step_select_plate()
            if action == PLATE_REMOVE:
                self._selected_action = PLATE_REMOVE
                return await self.async_step_select_plate()
            return await self.async_step_init()

        plates_desc = "\n".join(self._plate_display_items()) or "No plates configured"
        schema = vol.Schema(
            {
                vol.Required("action", default="Add Plate"): vol.In(
                    list(action_labels.keys())
                )
            }
        )
        return self.async_show_form(
            step_id="manage_plates",
            data_schema=schema,
            description_placeholders={"plates_list": plates_desc},
        )

    async def async_step_select_plate(self, user_input: dict | None = None) -> dict[str, Any]:
        """Choose which plate to edit/remove."""
        choice_map = self._plate_choice_map()
        if not choice_map:
            return await self.async_step_manage_plates()

        if user_input is not None:
            chosen_label = user_input.get("plate_key")
            self._selected_plate_index = choice_map.get(chosen_label)
            if self._selected_action == PLATE_EDIT:
                return await self.async_step_edit_plate()
            if self._selected_action == PLATE_REMOVE:
                return await self.async_step_remove_plate()
            return await self.async_step_manage_plates()

        schema = vol.Schema(
            {
                vol.Required("plate_key", default=next(iter(choice_map.keys()))): vol.In(
                    list(choice_map.keys())
                )
            }
        )
        return self.async_show_form(step_id="select_plate", data_schema=schema)

    async def async_step_add_plate(self, user_input: dict | None = None) -> dict[str, Any]:
        """Add a plate from options flow."""
        errors: dict[str, str] = {}
        if user_input is not None:
            plate = normalize_plate(user_input.get("plate"))
            if not plate:
                errors["plate"] = "invalid_plate"
                return self.async_show_form(
                    step_id="add_plate",
                    data_schema=self._build_plate_form_schema(user_input),
                    errors=errors,
                    description_placeholders={"example_plate": "ABC1234"},
                )
            entry: dict[str, Any] = {
                "plate": plate,
                "expires_month": int(user_input["expires_month"]),
            }
            name = (user_input.get("name") or "").strip()
            if name:
                entry["name"] = name

            # Replace existing plate if same ID, otherwise append.
            replaced = False
            for idx, existing in enumerate(self._plates):
                if normalize_plate(existing.get("plate")) == plate:
                    self._plates[idx] = entry
                    replaced = True
                    break
            if not replaced:
                self._plates.append(entry)

            if user_input.get("add_another"):
                return await self.async_step_add_plate()
            self._main_menu_default_action = SAVE_AND_EXIT_ACTION
            return await self.async_step_init()

        return self.async_show_form(
            step_id="add_plate",
            data_schema=self._build_plate_form_schema(),
            description_placeholders={"example_plate": "ABC1234"},
        )

    async def async_step_edit_plate(self, user_input: dict | None = None) -> dict[str, Any]:
        """Edit selected plate."""
        idx = self._selected_plate_index
        if idx is None or idx < 0 or idx >= len(self._plates):
            return await self.async_step_manage_plates()

        current = self._plates[idx]
        if user_input is not None:
            plate = normalize_plate(user_input.get("plate"))
            if not plate:
                return self.async_show_form(
                    step_id="edit_plate",
                    data_schema=self._build_plate_form_schema(
                        {
                            "plate": user_input.get("plate", ""),
                            "name": user_input.get("name", ""),
                            "expires_month": user_input.get("expires_month", "1"),
                        },
                        include_add_another=False,
                    ),
                    errors={"plate": "invalid_plate"},
                )
            updated: dict[str, Any] = {
                "plate": plate,
                "expires_month": int(user_input["expires_month"]),
            }
            name = (user_input.get("name") or "").strip()
            if name:
                updated["name"] = name
            self._plates[idx] = updated
            self._main_menu_default_action = SAVE_AND_EXIT_ACTION
            return await self.async_step_init()

        return self.async_show_form(
            step_id="edit_plate",
            data_schema=self._build_plate_form_schema(current, include_add_another=False),
        )

    async def async_step_remove_plate(self, user_input: dict | None = None) -> dict[str, Any]:
        """Confirm and remove selected plate."""
        idx = self._selected_plate_index
        if idx is None or idx < 0 or idx >= len(self._plates):
            return await self.async_step_manage_plates()

        selected = self._plates[idx]
        plate_label = selected.get("plate", "UNKNOWN")
        if user_input is not None:
            if user_input.get("confirm_remove") == "Yes":
                self._plates.pop(idx)
            self._main_menu_default_action = SAVE_AND_EXIT_ACTION
            return await self.async_step_init()

        schema = vol.Schema(
            {vol.Required("confirm_remove", default="No"): vol.In(["No", "Yes"])}
        )
        return self.async_show_form(
            step_id="remove_plate",
            data_schema=schema,
            description_placeholders={"plate_label": plate_label},
        )

    @staticmethod
    def _build_plate_form_schema(
        defaults: dict[str, Any] | None = None,
        *,
        include_add_another: bool = True,
    ) -> vol.Schema:
        defaults = defaults or {}
        fields: dict[Any, Any] = {
            vol.Required("plate", default=defaults.get("plate", "")): str,
            vol.Optional("name", default=defaults.get("name", "")): str,
            vol.Required(
                "expires_month",
                default=str(defaults.get("expires_month", "1")),
            ): vol.In(MONTH_CHOICES),
        }
        if include_add_another:
            fields[
                vol.Optional(
                    "add_another", default=bool(defaults.get("add_another", False))
                )
            ] = bool
        return vol.Schema(fields)
