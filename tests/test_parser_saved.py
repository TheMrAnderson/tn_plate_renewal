from custom_components.tn_plate_renewal.sensor import parse_plate_html
from pathlib import Path


def test_parse_saved_html():
    # Look only in tests/fixtures/ for anonymized HTML fixtures
    fixtures_dir = Path(__file__).parent / "fixtures"
    candidates = list(fixtures_dir.glob('*.html'))
    if not candidates:
        raise FileNotFoundError('No sample HTML fixture found in tests/fixtures')
    sample = candidates[0]
    html = sample.read_text()
    parsed = parse_plate_html(html)
    assert 'transactions' in parsed
    assert parsed.get('last_accepted') is not None
