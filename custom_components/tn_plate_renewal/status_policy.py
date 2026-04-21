"""Shared status and scheduling policy for TN plate renewal entities."""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date


def month_start(year: int, month: int) -> date:
    return date(year, month, 1)


def next_month_start(d: date) -> date:
    if d.month == 12:
        return date(d.year + 1, 1, 1)
    return date(d.year, d.month + 1, 1)


def months_until_next_occurrence(expires_month: int, today: date) -> int:
    if today.month == expires_month:
        return 0
    if today.month < expires_month:
        return expires_month - today.month
    return (12 - today.month) + expires_month


def effective_monthly_check_day(*, today: date, preferred_day: int) -> int:
    """Return the effective check day, clamped to the month's last day."""
    last_day = calendar.monthrange(today.year, today.month)[1]
    return min(max(1, int(preferred_day)), last_day)


@dataclass(frozen=True)
class CycleState:
    months_until: int | None
    accepted_for_cycle: bool
    is_expiring: bool
    is_late: bool


def evaluate_cycle_state(
    *, expires_month: int | None, last_accepted_date: date | None, today: date
) -> CycleState:
    """Compute cycle flags used by both sensor and coordinator."""
    try:
        if expires_month is None:
            raise ValueError("missing month")
        month = int(expires_month)
        if month < 1 or month > 12:
            raise ValueError("invalid month")
    except Exception:
        return CycleState(
            months_until=None,
            accepted_for_cycle=False,
            is_expiring=False,
            is_late=False,
        )

    renewal_month = 12 if month == 1 else month - 1
    exp_year = today.year
    if today.month == renewal_month:
        # In renewal month, evaluate against the upcoming expiration cycle.
        exp_year = today.year + 1 if month == 1 else today.year

    exp_start = month_start(exp_year, month)
    exp_end = next_month_start(exp_start)
    renewal_window_start = month_start(
        exp_start.year if exp_start.month > 1 else exp_start.year - 1,
        renewal_month,
    )
    accepted_for_cycle = (
        last_accepted_date is not None and last_accepted_date >= renewal_window_start
    )
    is_late = today >= exp_end and not accepted_for_cycle
    is_expiring = today >= renewal_window_start and today < exp_end and not accepted_for_cycle

    return CycleState(
        months_until=months_until_next_occurrence(month, today),
        accepted_for_cycle=accepted_for_cycle,
        is_expiring=is_expiring,
        is_late=is_late,
    )


def compute_plate_status(
    *,
    parsed_status: str,
    expires_month: int | None,
    last_accepted_date: date | None,
    today: date,
) -> str:
    """Compute user-facing plate status."""
    cycle = evaluate_cycle_state(
        expires_month=expires_month,
        last_accepted_date=last_accepted_date,
        today=today,
    )

    if parsed_status == "accepted" and not cycle.is_expiring and not cycle.is_late:
        return "Current"
    if cycle.accepted_for_cycle:
        return "Current"
    if cycle.is_late:
        return "Late"
    if cycle.is_expiring:
        return "Expiring"
    return "Pending"


def should_fetch_plate(
    *,
    expires_month: int | None,
    last_accepted_date: date | None,
    precheck_months: int,
    monthly_check_day: int,
    today: date,
) -> bool:
    """Decide whether this plate should be fetched on this run."""
    is_monthly_day = today.day == effective_monthly_check_day(
        today=today, preferred_day=monthly_check_day
    )
    cycle = evaluate_cycle_state(
        expires_month=expires_month,
        last_accepted_date=last_accepted_date,
        today=today,
    )

    if cycle.months_until is None:
        return is_monthly_day

    # Always check daily during renewal window and until accepted.
    if not cycle.accepted_for_cycle and (cycle.is_expiring or cycle.is_late):
        return True

    # Once accepted, pause checks until the precheck window opens again.
    if cycle.accepted_for_cycle:
        next_due = month_start(today.year + 1, int(expires_month))
        months_until_due = (next_due.year - today.year) * 12 + (next_due.month - today.month)
    else:
        months_until_due = cycle.months_until

    if months_until_due > precheck_months:
        return False
    if months_until_due <= 1:
        return True
    return is_monthly_day


def is_current_from_last_accepted(
    *, expires_month: int | None, last_accepted_date: date | None, today: date
) -> bool:
    """Return True when last accepted transaction belongs to current cycle."""
    cycle = evaluate_cycle_state(
        expires_month=expires_month,
        last_accepted_date=last_accepted_date,
        today=today,
    )
    return cycle.accepted_for_cycle


def should_mark_fetch_error(
    *, expires_month: int | None, last_accepted_date: date | None, today: date, threshold_months: int = 2
) -> bool:
    """Return True when a transient fetch failure should surface as Error."""
    cycle = evaluate_cycle_state(
        expires_month=expires_month,
        last_accepted_date=last_accepted_date,
        today=today,
    )
    return cycle.months_until is not None and cycle.months_until <= threshold_months
