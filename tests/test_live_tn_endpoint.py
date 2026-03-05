import os
import socket
from urllib.parse import urlencode
from urllib.error import URLError
from urllib.request import Request, urlopen

import pytest

from custom_components.tn_plate_renewal.sensor import parse_plate_html


@pytest.mark.external
def test_live_tn_status_endpoint_real_call():
    """Live smoke test against TN endpoint (opt-in via env var)."""
    plate = os.getenv("TN_LIVE_PLATE", "").strip()
    if not plate:
        pytest.skip("Set TN_LIVE_PLATE to run live endpoint test")

    payload = urlencode({"plateNumber": plate}).encode("utf-8")
    req = Request(
        "https://secure.tncountyclerk.com/status/status.php",
        data=payload,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urlopen(req, timeout=30) as resp:
            html = resp.read().decode("utf-8", errors="replace")
    except (URLError, TimeoutError, socket.gaierror) as err:
        pytest.skip(f"Live endpoint unavailable in this environment: {err}")

    assert html
    parsed = parse_plate_html(html)
    assert parsed.get("status") is not None

    expected_status = os.getenv("TN_LIVE_EXPECTED_STATUS", "").strip().lower()
    if expected_status:
        assert (parsed.get("status") or "").lower() == expected_status
