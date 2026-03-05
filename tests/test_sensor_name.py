from custom_components.tn_plate_renewal.sensor import TNPlateSensor
from homeassistant.core import HomeAssistant
from custom_components.tn_plate_renewal.const import DOMAIN


def test_sensor_name_from_metadata():
    """TNPlateSensor should use metadata 'name' as the entity display name."""
    # Prepare a fake hass and coordinator
    hass = HomeAssistant()
    # Put plates_meta under hass.data to mimic setup persistence
    hass.data[DOMAIN] = {
        "entry_1": {
            "plates_meta": {"ABC123": {"plate": "ABC123", "name": "Bob", "expires_month": 5}},
            "plate_state": {},
        }
    }

    class DummyCoordinator:
        pass

    coord = DummyCoordinator()
    coord.hass = hass
    # minimal data for the plate; parser can handle an empty string
    coord.data = {"ABC123": ""}

    sensor = TNPlateSensor(
        coord,
        "ABC123",
        {"plate": "ABC123", "name": "Bob", "expires_month": 5},
        {},
    )
    sensor._handle_coordinator_update()

    assert sensor._attr_name == "Bob"
    assert sensor._attr_entity_id == "sensor.tn_plate_abc123"
    assert sensor._attr_suggested_object_id == "tn_plate_abc123"
