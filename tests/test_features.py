"""The shared feature schema, checked against existing data. See docs/features.md."""
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import features  # noqa: E402

SCHEMA = json.loads((ROOT / "schema" / "feature.schema.json").read_text(encoding="utf-8"))
CATEGORIES = json.loads((ROOT / "schema" / "feature-categories.json").read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)
DATA = features.load(ROOT)
ALL = list(features.visitor_centers(DATA)) + list(features.trail_routes(DATA))


def test_schema_is_valid():
    Draft202012Validator.check_schema(SCHEMA)


def test_existing_data_fits():
    codes = {p[0] for p in DATA["parks.json"]["parks"]}
    for f in ALL:
        VALIDATOR.validate(f)
        category = f["properties"]["category"]
        assert f["geometry"]["type"] in CATEGORIES[category], f["id"]
        assert set(f["properties"]["unitCodes"]) <= codes, f["id"]
        assert f["id"].startswith("%s:%s:" % (category, f["properties"]["unitCodes"][0]))


def test_nothing_is_lost_and_ids_are_unique():
    rows = sum(len(v) for v in DATA["parks.json"]["vc"].values())
    routes = len(DATA.get("trails.json", {}).get("features", []))
    assert len(ALL) == rows + routes
    ids = [f["id"] for f in ALL]
    assert len(ids) == len(set(ids)), "two features share an id"


def test_planned_categories_are_registered():
    assert {"trail", "trailhead", "campground", "visitor-center", "overlook",
            "attraction", "picnic-area"} <= set(CATEGORIES)


def test_incomplete_feature_is_rejected():
    # A copy of a real record with its source removed
    broken = json.loads(json.dumps(ALL[0]))
    del broken["properties"]["source"]
    assert not VALIDATOR.is_valid(broken)


def test_validator_rejects_bad_features():
    codes = {p["code"] for p in features.park_records(DATA)}
    good = ALL[0]
    assert not any(features.problems(f, codes) for f in ALL)

    def changed(**parts):
        return dict(json.loads(json.dumps(good)), **parts)

    lng, lat = good["geometry"]["coordinates"]
    assert features.problems(changed(geometry={"type": "Point", "coordinates": [lng, 95]}), codes)
    assert features.problems(changed(geometry={"type": "Point", "coordinates": [[lng, lat]]}), codes)
    assert features.problems(changed(id="trail:ABCD:x"), codes)
    assert features.problems(good, set())
