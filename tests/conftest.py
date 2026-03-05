import sys
import types
from pathlib import Path
import os


def _load_dotenv() -> None:
    """Load .env from repo root without external dependencies."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return
    for raw in env_path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        os.environ.setdefault(key, value.strip().strip('"').strip("'"))


_load_dotenv()

USE_REAL_HA_TESTS = os.getenv("USE_REAL_HA_TESTS", "").strip() == "1"

if not USE_REAL_HA_TESTS:
    # Create a package-like homeassistant module so imports in the integration succeed
    ha = types.ModuleType("homeassistant")
    # mark as package
    ha.__path__ = []

    # homeassistant.config_entries
    ha_config_entries = types.ModuleType("homeassistant.config_entries")
    class ConfigFlowBase:
        def __init_subclass__(cls, **kwargs):
            return super().__init_subclass__()
        async def async_set_unique_id(self, unique_id):
            self._unique_id = unique_id
            return unique_id
        def _abort_if_unique_id_configured(self):
            return
        def async_show_form(
            self,
            step_id: str,
            *,
            data_schema=None,
            description_placeholders=None,
            errors=None,
        ):
            return {
                "type": "form",
                "step_id": step_id,
                "data_schema": data_schema,
                "description_placeholders": description_placeholders,
                "errors": errors,
            }
        def async_create_entry(self, title: str, data: dict):
            return {"type": "create_entry", "title": title, "data": data}
    class OptionsFlowBase:
        def __init__(self, config_entry):
            self.config_entry = config_entry
        def async_show_form(
            self,
            step_id: str,
            *,
            data_schema=None,
            description_placeholders=None,
            errors=None,
        ):
            return {
                "type": "form",
                "step_id": step_id,
                "data_schema": data_schema,
                "description_placeholders": description_placeholders,
                "errors": errors,
            }
        def async_create_entry(self, title: str, data: dict):
            return {"type": "create_entry", "title": title, "data": data}
    class ConfigEntry:
        def __init__(self, entry_id: str = "", data=None, options=None):
            self.entry_id = entry_id
            self.data = data or {}
            self.options = options or {}
    ha_config_entries.ConfigFlow = ConfigFlowBase
    ha_config_entries.OptionsFlow = OptionsFlowBase
    ha_config_entries.ConfigEntry = ConfigEntry

    # homeassistant.const
    ha_const = types.ModuleType("homeassistant.const")
    ha_const.CONF_NAME = "name"
    ha_const.CONF_PLATES = "plates"

    # homeassistant.helpers package
    ha_helpers = types.ModuleType("homeassistant.helpers")
    ha_helpers.__path__ = []

    # helpers.entity
    ha_helpers_entity = types.ModuleType("homeassistant.helpers.entity")
    class Entity:
        pass
        async def async_added_to_hass(self):
            return
        def async_write_ha_state(self):
            # noop in tests
            return
    ha_helpers_entity.Entity = Entity

    # helpers.restore_state
    ha_helpers_restore_state = types.ModuleType("homeassistant.helpers.restore_state")
    class RestoreEntity(Entity):
        async def async_get_last_state(self):
            return None
    ha_helpers_restore_state.RestoreEntity = RestoreEntity

    # helpers.update_coordinator
    ha_helpers_update = types.ModuleType("homeassistant.helpers.update_coordinator")
    class UpdateFailed(Exception):
        pass
    class DataUpdateCoordinator:
        def __init__(
            self,
            hass=None,
            logger=None,
            *,
            name=None,
            update_method=None,
            update_interval=None,
        ):
            self.hass = hass
            self.logger = logger
            self.name = name
            self.update_method = update_method
            self.update_interval = update_interval
            self.data = None
        async def async_config_entry_first_refresh(self):
            return
        async def async_refresh(self):
            if callable(self.update_method):
                result = self.update_method()
                if hasattr(result, "__await__"):
                    self.data = await result
                else:
                    self.data = result
    class CoordinatorEntity(Entity):
        def __init__(self, coordinator=None):
            self.coordinator = coordinator
    ha_helpers_update.DataUpdateCoordinator = DataUpdateCoordinator
    ha_helpers_update.UpdateFailed = UpdateFailed
    ha_helpers_update.CoordinatorEntity = CoordinatorEntity

    # helpers.aiohttp_client
    ha_helpers_aiohttp = types.ModuleType("homeassistant.helpers.aiohttp_client")
    def async_get_clientsession(hass=None):
        raise RuntimeError("aiohttp_client not available in test environment")
    ha_helpers_aiohttp.async_get_clientsession = async_get_clientsession

    # homeassistant.core
    ha_core = types.ModuleType("homeassistant.core")
    class HomeAssistant:
        def __init__(self):
            self.data = {}
    ha_core.HomeAssistant = HomeAssistant

    # register modules
    sys.modules["homeassistant"] = ha
    sys.modules["homeassistant.config_entries"] = ha_config_entries
    sys.modules["homeassistant.const"] = ha_const
    sys.modules["homeassistant.helpers"] = ha_helpers
    sys.modules["homeassistant.helpers.entity"] = ha_helpers_entity
    sys.modules["homeassistant.helpers.restore_state"] = ha_helpers_restore_state
    sys.modules["homeassistant.helpers.update_coordinator"] = ha_helpers_update
    sys.modules["homeassistant.helpers.aiohttp_client"] = ha_helpers_aiohttp
    sys.modules["homeassistant.core"] = ha_core
