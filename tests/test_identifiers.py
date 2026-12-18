"""Every dataset joins on the NPS unit code (four capital letters). See docs/identifiers.md."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from inline_data import page_data  # noqa: E402
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
DATA = page_data(HTML, ROOT)
APP = (ROOT / "app.js").read_text(encoding="utf-8")
CODES = [p[0] for p in DATA["parks.json"]["parks"]]
TABLES = ("TRL", "TRLBL", "NST", "NGT", "ZM")


def table_keys(name):
    body = re.search(r"\b%s=\{([^}]*)\}" % name, APP)
    assert body, "table %s not found in app.js" % name
    return re.findall(r'(?:^|,)\s*"?(\w+)"?\s*:', body.group(1))


def feature_codes(collection):
    return [f["properties"]["c"] for f in collection]


def test_unit_codes_are_well_formed_and_unique():
    assert not [c for c in CODES if not re.fullmatch("[A-Z]{4}", c)]
    assert len(CODES) == len(set(CODES))


def test_every_reference_points_to_a_unit():
    references = {
        "visitor centers": DATA["parks.json"]["vc"],
        "visitor information": DATA.get("visit.json", {}).get("parks", {}),
        "boundaries": feature_codes(DATA["ne.json"]["parks"]),
        "trail routes": feature_codes(DATA.get("trails.json", {}).get("features", [])),
    }
    for label, found in references.items():
        assert not sorted(set(found) - set(CODES)), label


def test_one_boundary_and_route_per_unit():
    for features in (DATA["ne.json"]["parks"], DATA.get("trails.json", {}).get("features", [])):
        codes = feature_codes(features)
        assert len(codes) == len(set(codes))


def test_app_tables_use_unit_codes():
    for name in TABLES:
        assert not sorted(set(table_keys(name)) - set(CODES)), name
    assert not re.search(r"\b(%s)\[[^\]]*toLowerCase" % "|".join(TABLES), APP)


def test_routes_belong_to_known_trails():
    trails = set(table_keys("TRL"))
    assert set(feature_codes(DATA.get("trails.json", {}).get("features", []))) <= trails
    for path in (ROOT / "routes").glob("*.*json"):
        assert re.match("[A-Za-z]+", path.name).group(0).upper() in trails, path.name
