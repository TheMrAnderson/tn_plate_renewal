from custom_components.tn_plate_renewal.sensor import parse_plate_html


def test_parse_date_and_status():
    html = """
    Transaction Date: 08/25/2025<br>
    Status: Accepted
    """
    parsed = parse_plate_html(html)
    assert parsed["status"] == "accepted"
    assert "date" in parsed
    assert parsed.get("date_parsed") is not None
