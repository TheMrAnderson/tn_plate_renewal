import asyncio

import pytest

voluptuous_serialize = pytest.importorskip("voluptuous_serialize")
from custom_components.tn_plate_renewal import config_flow


def _run(coro):
    return asyncio.run(coro)


def test_initial_user_form_serializable():
    """Ensure the initial user form schema is serializable for the UI."""
    flow = config_flow.TNPlateRenewalFlowHandler()
    res = _run(flow.async_step_user(None))
    assert isinstance(res, dict)
    assert res.get("type") == "form"
    schema = res.get("data_schema")
    # Should be convertible by voluptuous_serialize (what HA uses to build UI JSON)
    voluptuous_serialize.convert(schema, custom_serializer=None)


def test_add_plate_form_serializable():
    """Ensure the add-plate step schema is serializable."""
    flow = config_flow.TNPlateRenewalFlowHandler()
    res = _run(flow.async_step_add_plate(None))
    assert isinstance(res, dict)
    assert res.get("type") == "form"
    schema = res.get("data_schema")
    voluptuous_serialize.convert(schema, custom_serializer=None)


def test_options_init_form_serializable():
    """Ensure options init menu schema is serializable."""
    entry = type("Entry", (), {"data": {}, "options": {}})()
    flow = config_flow.TNPlateRenewalOptionsFlow(entry)
    res = _run(flow.async_step_init(None))
    assert res.get("type") == "form"
    voluptuous_serialize.convert(res.get("data_schema"), custom_serializer=None)


def test_options_manage_plates_form_serializable():
    """Ensure manage_plates form schema is serializable."""
    entry = type("Entry", (), {"data": {}, "options": {}})()
    flow = config_flow.TNPlateRenewalOptionsFlow(entry)
    res = _run(flow.async_step_manage_plates(None))
    assert res.get("type") == "form"
    voluptuous_serialize.convert(res.get("data_schema"), custom_serializer=None)


def test_options_init_handles_malformed_plate_options():
    """Options flow should not crash when legacy options store non-list plates."""
    entry = type(
        "Entry",
        (),
        {"data": {}, "options": {"plates": 123, "rate_delay_minutes": "bad"}},
    )()
    flow = config_flow.TNPlateRenewalOptionsFlow(entry)
    res = _run(flow.async_step_init(None))
    assert res.get("type") == "form"
    voluptuous_serialize.convert(res.get("data_schema"), custom_serializer=None)


def test_options_ignores_plates_without_valid_expires_month():
    entry = type(
        "Entry",
        (),
        {
            "data": {},
            "options": {
                "plates": [
                    {"plate": "ABC123", "name": "NoMonth"},
                    {"plate": "XYZ789", "name": "BadMonth", "expires_month": 99},
                    {"plate": "GOOD123", "name": "Good", "expires_month": 7},
                    "LEGACYRAW",
                ]
            },
        },
    )()
    flow = config_flow.TNPlateRenewalOptionsFlow(entry)
    assert flow._plates == [{"plate": "GOOD123", "name": "Good", "expires_month": 7}]
