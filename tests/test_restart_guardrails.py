import asyncio

from custom_components.tn_plate_renewal.sensor import TNPlateSensor


def test_restart_restores_current_and_does_not_fall_back_to_pending():
    """Guardrail: restart should preserve last known state until next real update."""

    class DummyCoordinator:
        pass

    class _LastState:
        state = "Current"
        attributes = {
            "meta_state": {"last_status": "Current", "last_accepted": "2026-03-02"}
        }

    coord = DummyCoordinator()
    # No fresh payload yet right after startup.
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
    asyncio.run(sensor.async_added_to_hass())

    assert sensor.state == "Current"

    # Simulate coordinator tick with no plate payload yet.
    sensor._handle_coordinator_update()
    assert sensor.state == "Current"
