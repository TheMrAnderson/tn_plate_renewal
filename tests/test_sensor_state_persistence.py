from custom_components.tn_plate_renewal.sensor import TNPlateSensor
from custom_components.tn_plate_renewal.const import FETCH_ERROR_SENTINEL


def test_sensor_keeps_state_when_plate_missing_from_refresh():
    class DummyCoordinator:
        pass

    coord = DummyCoordinator()
    coord.data = {"ABC123": "<tr><td>2026-03-01</td><td>Wilson</td><td>Accepted</td></tr>"}

    sensor = TNPlateSensor(
        coord,
        "ABC123",
        {"plate": "ABC123", "name": "Car", "expires_month": 3},
        {},
    )
    sensor._handle_coordinator_update()
    assert sensor.state == "Current"

    # Simulate a later coordinator cycle that did not fetch this plate.
    coord.data = {}
    sensor._handle_coordinator_update()
    assert sensor.state == "Current"


def test_sensor_restores_saved_status_from_plate_state():
    class DummyCoordinator:
        pass

    coord = DummyCoordinator()
    coord.data = {}

    sensor = TNPlateSensor(
        coord,
        "ABC123",
        {"plate": "ABC123", "name": "Car", "expires_month": 3},
        {"ABC123": {"last_status": "Current", "last_accepted": "2026-02-01"}},
    )

    assert sensor.state == "Current"


def test_sensor_infers_current_on_restore_from_last_accepted():
    class DummyCoordinator:
        pass

    coord = DummyCoordinator()
    coord.data = {}

    sensor = TNPlateSensor(
        coord,
        "ABC123",
        {"plate": "ABC123", "name": "Car", "expires_month": 3},
        {"ABC123": {"last_accepted": "2026-03-02"}},
    )

    assert sensor.state == "Current"


def test_sensor_error_keeps_current_when_not_near_expiration(monkeypatch):
    class DummyCoordinator:
        pass

    from datetime import date as real_date

    class _FakeDate(real_date):
        @classmethod
        def today(cls):
            return cls(2026, 3, 4)

    monkeypatch.setattr("custom_components.tn_plate_renewal.sensor.date", _FakeDate)

    coord = DummyCoordinator()
    coord.data = {"ABC123": FETCH_ERROR_SENTINEL}
    sensor = TNPlateSensor(
        coord,
        "ABC123",
        {"plate": "ABC123", "name": "Car", "expires_month": 7},
        {
            "ABC123": {
                "failures": 1,
                "first_failure_date": "2026-03-04",
                "last_status": "Current",
            }
        },
    )
    sensor._handle_coordinator_update()

    assert sensor.state == "Current"
    assert sensor.extra_state_attributes.get("months_until_expiration") == 4
    assert sensor.extra_state_attributes.get("is_late") is False


def test_sensor_error_sets_error_when_within_two_months(monkeypatch):
    class DummyCoordinator:
        pass

    from datetime import date as real_date

    class _FakeDate(real_date):
        @classmethod
        def today(cls):
            return cls(2026, 3, 4)

    monkeypatch.setattr("custom_components.tn_plate_renewal.sensor.date", _FakeDate)

    coord = DummyCoordinator()
    coord.data = {"ABC123": FETCH_ERROR_SENTINEL}
    sensor = TNPlateSensor(
        coord,
        "ABC123",
        {"plate": "ABC123", "name": "Car", "expires_month": 5},
        {
            "ABC123": {
                "failures": 1,
                "first_failure_date": "2026-03-04",
                "last_status": "Current",
            }
        },
    )
    sensor._handle_coordinator_update()

    assert sensor.state == "Error"
    assert sensor.extra_state_attributes.get("months_until_expiration") == 2


def test_sensor_stale_accepted_history_stays_expiring(monkeypatch):
    class DummyCoordinator:
        pass

    from datetime import date as real_date

    class _FakeDate(real_date):
        @classmethod
        def today(cls):
            return cls(2026, 4, 21)

    monkeypatch.setattr("custom_components.tn_plate_renewal.sensor.date", _FakeDate)

    coord = DummyCoordinator()
    coord.data = {"BPK3700": "<tr><td>2024-05-28</td><td>Wilson</td><td>Accepted</td></tr>"}
    sensor = TNPlateSensor(
        coord,
        "BPK3700",
        {"plate": "BPK3700", "name": "Jack's Honda", "expires_month": 5},
        {
            "BPK3700": {
                "last_status": "Expiring",
                "last_accepted": "2024-05-28",
                "last_checked": "2026-04-21",
            }
        },
    )
    sensor._handle_coordinator_update()

    assert sensor.state == "Expiring"
    assert sensor.extra_state_attributes.get("last_accepted") == "2024-05-28"
    assert sensor.extra_state_attributes.get("is_late") is False


def test_sensor_restores_last_state_when_plate_state_missing():
    class DummyCoordinator:
        pass

    class _LastState:
        state = "Current"
        attributes = {"meta_state": {"last_status": "Current"}}

    coord = DummyCoordinator()
    coord.data = {}
    sensor = TNPlateSensor(
        coord,
        "ABC123",
        {"plate": "ABC123", "name": "Car", "expires_month": 3},
        {},
    )

    async def _fake_get_last_state():
        return _LastState()

    sensor.async_get_last_state = _fake_get_last_state  # type: ignore[method-assign]

    import asyncio
    asyncio.run(sensor.async_added_to_hass())

    assert sensor.state == "Current"
    assert sensor.extra_state_attributes.get("meta_state", {}).get("last_status") == "Current"
