from custom_components.tn_plate_renewal.utils import months_until_from_month
from datetime import date


def test_months_until_from_month_basic():
    # Use a fixed date to avoid flakiness; assume today is 2025-10-17
    today = date(2025, 10, 17)
    assert months_until_from_month(10, today) == 0
    assert months_until_from_month(11, today) == 1
    assert months_until_from_month(6, today) == 8
