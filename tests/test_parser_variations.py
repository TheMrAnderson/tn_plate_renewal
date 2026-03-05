from custom_components.tn_plate_renewal.sensor import parse_plate_html


def test_parse_iso_dates():
    html = """
    <tr><td>2025-09-01</td><td>Fake County</td><td>accepted</td></tr>
    """
    parsed = parse_plate_html(html)
    assert parsed.get('transactions')[0]['date_parsed'].year == 2025


def test_parse_mmddyyyy():
    html = """
    <tr><td>08/25/2025</td><td>Fake County</td><td>Waiting</td></tr>
    """
    parsed = parse_plate_html(html)
    assert parsed.get('transactions')[0]['date_parsed'].year == 2025


def test_parse_504_response():
    html = "<html><head><title>504 Gateway Timeout</title></head><body>Gateway Timeout</body></html>"
    parsed = parse_plate_html(html)
    assert parsed.get('transactions') is None
