"""Utility helpers for tn_plate_renewal."""
from __future__ import annotations

from datetime import date
from typing import Optional
import re


def normalize_plate(plate: object) -> str:
    """Normalize a plate identifier to a canonical string.

    Rules:
    - Convert to string, strip surrounding whitespace
    - Uppercase letters
    - Remove any non-alphanumeric characters
    Returns empty string if plate is None or normalization yields nothing.
    """
    if plate is None:
        return ""
    s = str(plate).strip().upper()
    # keep only A-Z and 0-9
    s = re.sub(r"[^A-Z0-9]", "", s)
    return s


def months_until_from_month(expires_month: int, today: date | None = None) -> Optional[int]:
    """Return months until the next occurrence of expires_month (1-12).

    Returns None if expires_month is invalid.
    If we are currently in expires_month, returns 0.
    """
    if today is None:
        today = date.today()
    try:
        m = int(expires_month)
        if not (1 <= m <= 12):
            return None
    except Exception:
        return None

    # If we're currently in the expiration month, return 0
    if today.month == m:
        return 0

    # Calculate months until next occurrence of this month
    if today.month < m:
        # Haven't reached it this year yet
        return m - today.month
    else:
        # Already passed it, wait until next year
        return (12 - today.month) + m


def should_check_plate(plate_state: dict, expires_month: Optional[int], precheck_months: int = 3) -> bool:
    """Decide if a plate should be checked now.

    Rules:
    - If expires_month is None: return True (default periodic check)
    - If months until expiration <= precheck_months: check
    - If expired (months until < 0) and we don't have last_accepted: check
    - Otherwise skip
    """
    from datetime import date

    if expires_month is None:
        return True

    months_until = months_until_from_month(expires_month, date.today())
    if months_until is None:
        return True

    last_accepted = plate_state.get("last_accepted") if plate_state else None

    if months_until <= precheck_months:
        return True

    # expired and not accepted
    if months_until < 0 and not last_accepted:
        return True

    return False
