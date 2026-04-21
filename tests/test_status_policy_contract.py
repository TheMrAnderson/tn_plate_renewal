from datetime import date

from custom_components.tn_plate_renewal.status_policy import (
    compute_plate_status,
    evaluate_cycle_state,
    should_mark_fetch_error,
    should_fetch_plate,
)


def test_contract_expiring_and_late_boundaries():
    # March expiration -> expiring in Feb and March, late from April 1.
    assert compute_plate_status(
        parsed_status="unknown",
        expires_month=3,
        last_accepted_date=None,
        today=date(2026, 2, 10),
    ) == "Expiring"
    assert compute_plate_status(
        parsed_status="unknown",
        expires_month=3,
        last_accepted_date=None,
        today=date(2026, 3, 10),
    ) == "Expiring"
    assert compute_plate_status(
        parsed_status="unknown",
        expires_month=3,
        last_accepted_date=None,
        today=date(2026, 4, 1),
    ) == "Late"


def test_contract_accepted_history_keeps_current_for_future_expiration():
    # If TN site reports accepted for a future-expiring plate, keep Current.
    assert compute_plate_status(
        parsed_status="accepted",
        expires_month=7,
        last_accepted_date=date(2025, 7, 8),
        today=date(2026, 3, 4),
    ) == "Current"


def test_contract_stale_accepted_history_does_not_hide_expiring_cycle():
    assert compute_plate_status(
        parsed_status="accepted",
        expires_month=5,
        last_accepted_date=date(2024, 5, 28),
        today=date(2026, 4, 21),
    ) == "Expiring"


def test_contract_no_expiry_month_uses_monthly_day_checks():
    assert should_fetch_plate(
        expires_month=None,
        last_accepted_date=None,
        precheck_months=3,
        monthly_check_day=10,
        today=date(2026, 3, 10),
    )
    assert not should_fetch_plate(
        expires_month=None,
        last_accepted_date=None,
        precheck_months=3,
        monthly_check_day=10,
        today=date(2026, 3, 9),
    )


def test_contract_monthly_check_day_31_uses_last_day_of_short_month():
    assert should_fetch_plate(
        expires_month=None,
        last_accepted_date=None,
        precheck_months=3,
        monthly_check_day=31,
        today=date(2026, 4, 30),
    )
    assert not should_fetch_plate(
        expires_month=None,
        last_accepted_date=None,
        precheck_months=3,
        monthly_check_day=31,
        today=date(2026, 4, 29),
    )


def test_contract_january_boundary():
    # January expiration means December + January are expiring, late from Feb 1.
    assert compute_plate_status(
        parsed_status="unknown",
        expires_month=1,
        last_accepted_date=None,
        today=date(2025, 12, 15),
    ) == "Expiring"
    assert compute_plate_status(
        parsed_status="unknown",
        expires_month=1,
        last_accepted_date=None,
        today=date(2026, 1, 31),
    ) == "Expiring"
    assert compute_plate_status(
        parsed_status="unknown",
        expires_month=1,
        last_accepted_date=None,
        today=date(2026, 2, 1),
    ) == "Late"


def test_contract_expiration_month_end_boundary():
    # Last day of expiration month is still expiring; next day is late.
    assert compute_plate_status(
        parsed_status="unknown",
        expires_month=7,
        last_accepted_date=None,
        today=date(2026, 7, 31),
    ) == "Expiring"
    assert compute_plate_status(
        parsed_status="unknown",
        expires_month=7,
        last_accepted_date=None,
        today=date(2026, 8, 1),
    ) == "Late"


def test_contract_cycle_flags():
    state = evaluate_cycle_state(
        expires_month=7,
        last_accepted_date=None,
        today=date(2026, 3, 4),
    )
    assert state.months_until == 4
    assert state.is_late is False
    assert state.is_expiring is False
    assert state.accepted_for_cycle is False


def test_contract_fetch_error_policy_within_two_months():
    assert should_mark_fetch_error(
        expires_month=5,
        last_accepted_date=None,
        today=date(2026, 3, 4),
    )


def test_contract_fetch_error_policy_outside_two_months():
    assert not should_mark_fetch_error(
        expires_month=7,
        last_accepted_date=None,
        today=date(2026, 3, 4),
    )
