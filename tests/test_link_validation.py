"""Cross-dataset integrity: consistent and deliberately broken examples. See docs/identifiers.md."""
import copy
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import features  # noqa: E402
import validate_links as vl  # noqa: E402

APP = 'var NST={APPA:1},NGT={IAFL:1},ZM={YOSE:8};var TRL={"APPA":5,"IAFL":5.5},TRLBL={"APPA":"Appalachian Trail"};'


def area(x, y):
    return {"type": "Polygon", "coordinates": [[[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]]]}


def boundary(code, name, x, y):
    return {"type": "Feature", "properties": {"c": code, "n": name}, "geometry": area(x, y)}


def route(code):
    return {"type": "Feature", "properties": {"c": code},
            "geometry": {"type": "LineString", "coordinates": [[-84.0, 35.0], [-83.0, 36.0]]}}


def center(name="Valley Visitor Center", lng=-119.5, lat=37.5):
    return [name, lng, lat, "Yosemite", "", 0, {}]


def dataset():
    """A small page's data in which every relationship holds."""
    return {
        "parks.json": {
            "parks": [["YOSE", "Yosemite", -119.5, 37.5, 1, 0, "California"],
                      ["APPA", "Appalachian Trail", -83.5, 35.5, None, 4, "Tennessee"],
                      ["IAFL", "Ice Age Floods", -83.5, 35.5, None, 4, "Tennessee"]],
            "vc": {"YOSE": [center()]},
            "info": {"YOSE": ["x"]},
            "sb": {"California": [[-125, 32], [-114, 42]], "Tennessee": [[-91, 34], [-81, 37]]},
        },
        "visit.json": {"asof": "2026-01-01", "parks": {"YOSE": {}}},
        "ne.json": {"parks": [boundary("YOSE", "Yosemite", -120, 37)]},
        "trails.json": {"type": "FeatureCollection", "features": [route("APPA")]},
    }


def found(data, app=APP, severity=vl.ERROR):
    return [str(i) for i in vl.validate(data, app) if i.severity == severity]


def assert_found(messages, *fragments):
    assert any(all(f in m for f in fragments) for m in messages), messages


def test_consistent_data_has_no_errors():
    assert found(dataset()) == []


def test_units_without_related_records_are_reported_as_unmatched():
    warnings = found(dataset(), severity=vl.WARNING)
    assert_found(warnings, "[unmatched] boundaries", "APPA", "no boundary")
    assert_found(warnings, "[unmatched] visitor-centers", "APPA")
    assert_found(warnings, "[unmatched] visitor-information", "IAFL")
    assert_found(warnings, "[unmatched] trail-routes", "IAFL", "no route")
    assert not any("YOSE" in w for w in warnings)


PLACES = {
    "boundaries": lambda d, code: d["ne.json"]["parks"].append(boundary(code, "x", -120, 37)),
    "visitor-information": lambda d, code: d["visit.json"]["parks"].update({code: {}}),
    "visitor-centers": lambda d, code: d["parks.json"]["vc"].update({code: [center("Other")]}),
    "photos": lambda d, code: d["parks.json"]["info"].update({code: []}),
    "trail-routes": lambda d, code: d["trails.json"]["features"].append(route(code)),
}


@pytest.mark.parametrize("name", PLACES)
@pytest.mark.parametrize("code, kind", [("ZZZZ", "[orphaned]"), ("yose", "[invalid-reference]"), ("", "[missing-reference]")])
def test_bad_references_are_reported_in_every_dataset(name, code, kind):
    data = dataset()
    PLACES[name](data, code)
    assert_found(found(data), kind, name)


def test_a_near_miss_is_suggested_but_not_applied():
    data = dataset()
    data["visit.json"]["parks"] = {"yose": {}}
    before = copy.deepcopy(data)
    assert_found(found(data), "did you mean YOSE? Not changed")
    assert_found(found(data, severity=vl.WARNING), "visitor-information", "YOSE")  # still unmatched
    assert data == before


@pytest.mark.parametrize("change, fragments", [
    (lambda d: d["parks.json"]["parks"].append(list(d["parks.json"]["parks"][0])), ("[duplicate] parks", "YOSE")),
    (lambda d: d["ne.json"]["parks"].append(boundary("YOSE", "Yosemite", -120, 37)),
     ("[duplicate] boundaries", "features[0], features[1]")),
    (lambda d: d["trails.json"]["features"].append(route("APPA")), ("[duplicate] trail-routes", "APPA")),
    (lambda d: d["parks.json"]["vc"]["YOSE"].append(center()), ("[duplicate] visitor-centers", "vc['YOSE'][1]")),
    (lambda d: d["ne.json"]["parks"][0]["properties"].update(n="Ice Age Floods"),
     ("[conflict] boundaries", "unit IAFL")),
    (lambda d: d["trails.json"]["features"].append(route("YOSE")), ("[conflict] trail-routes", "not a trail")),
    (lambda d: d["parks.json"].update(vc=[]), ("[invalid-reference] visitor-centers",)),
])
def test_duplicates_and_conflicts(change, fragments):
    data = dataset()
    change(data)
    assert_found(found(data), *fragments)


def test_one_center_shared_by_two_units_is_allowed():
    data = dataset()
    data["parks.json"]["vc"]["APPA"] = [center("Shared", -83.5, 35.5)]
    data["parks.json"]["vc"]["IAFL"] = [center("Shared", -83.5, 35.5)]
    assert found(data) == []


def test_locations_that_disagree_with_the_unit_are_warnings():
    data = dataset()
    data["parks.json"]["vc"]["YOSE"] = [center(lng=-83.5, lat=35.5)]  # in Tennessee
    data["ne.json"]["parks"][0]["geometry"] = area(-100, 40)
    warnings = found(data, severity=vl.WARNING)
    assert_found(warnings, "[conflict] visitor-centers", "outside the states")
    assert_found(warnings, "[conflict] boundaries", "map point")
    assert found(data) == []


@pytest.mark.parametrize("app, fragments", [
    (APP.replace('"APPA":5,', '"APPA":5,"ZZZZ":5,'), ("[orphaned] app.js TRL", "ZZZZ")),
    (APP.replace("NGT={IAFL:1}", "NGT={APPA:1}"), ("[conflict]", "both scenic and geologic")),
    (APP.replace("NST={APPA:1}", "NST={YOSE:1}"), ("[conflict]", "not a trail in TRL")),
    (APP.replace("ZM={YOSE:8}", "ZM={YOSE:8,YOSE:9}"), ("[duplicate] app.js ZM",)),
    ("", ("table cannot be read",)),
])
def test_app_tables(app, fragments):
    assert_found(found(dataset(), app), *fragments)


def shared(code="YOSE", **changes):
    item = features.feature("trailhead", [code], "north", "North", {"type": "Point", "coordinates": [-119.5, 37.5]},
                            {"name": "National Park Service"})
    item.update(changes)
    return item


@pytest.mark.parametrize("items, fragments", [
    ([shared("ZZZZ")], ("[orphaned]", "ZZZZ")),
    ([shared(properties={"unitCodes": []})], ("[missing-reference]",)),
    ([shared(), shared()], ("[duplicate]", "share one id")),
    ([shared(properties={"unitCodes": ["YOSE", "YOSE"]})], ("[duplicate]", "listed twice")),
    ([shared(properties={"unitCodes": ["APPA"]})], ("[conflict]", "id belongs to unit YOSE")),
])
def test_shared_feature_files(tmp_path, items, fragments):
    path = tmp_path / "f.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": items}))
    parks = vl.Parks(dataset())
    vl.validate_feature_file(path, parks)
    assert_found([str(i) for i in parks.issues], *fragments)


def test_a_key_written_twice_is_reported():
    html = 'var INLINE={"visit.json":{"parks":{"YOSE":{"a":1},"YOSE":{}}}};'
    (issue,) = vl.duplicate_keys(html)
    assert issue.code == "YOSE" and issue.where == "visit.json['parks']"


def test_source_files_are_compared_with_the_page(tmp_path):
    data = dataset()
    (tmp_path / "index.html").write_text("<script>var INLINE=%s;</script>" % json.dumps(data))
    (tmp_path / "app.js").write_text(APP)
    source = [{"type": "Feature", "properties": {"UNIT_CODE": "ZZZZ", "UNIT_NAME": "Yosemite"}, "geometry": None}]
    (tmp_path / "nps-boundary.json").write_text(json.dumps({"features": source}))
    (tmp_path / "routes").mkdir()
    wrong = dict(route("APPA"), properties={"UNITCODE": "IAFL"})
    (tmp_path / "routes" / "APPA.geojson").write_text(json.dumps({"features": [wrong]}))
    (tmp_path / "routes" / "QQQQ.geojson").write_text(json.dumps({"features": []}))
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    text = [str(i) for i in vl.validate_repository(tmp_path)[0]]
    assert_found(text, "[orphaned] nps-boundary.json", "ZZZZ")
    assert_found(text, "[conflict] nps-boundary.json", "unit YOSE")
    assert_found(text, "[unmatched] nps-boundary.json", "page boundary is not in the source")
    assert_found(text, "[conflict] routes", "properties.UNITCODE")
    assert_found(text, "[orphaned] routes", "QQQQ.geojson")
    assert {p: p.read_bytes() for p in before} == before


def test_repository_has_no_errors_and_is_not_modified(capsys):
    paths = [ROOT / n for n in ("index.html", "app.js", "nps-boundary.json")] + sorted((ROOT / "routes").glob("*"))
    before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    assert vl.main(["--root", str(ROOT)]) == 0, capsys.readouterr().out
    assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths] == before


def test_check_py_fails_on_a_broken_link(tmp_path):
    for name in ("index.html", "app.js", "styles.css"):
        shutil.copy(ROOT / name, tmp_path / name)
    shutil.copytree(ROOT / "data", tmp_path / "data")
    app = (tmp_path / "app.js").read_bytes().replace(b"var TRL={", b'var TRL={"ZZZZ":5,', 1)
    (tmp_path / "app.js").write_bytes(app)
    result = subprocess.run([sys.executable, str(ROOT / "check.py"), "--root", str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert "cross-dataset: [orphaned] app.js TRL ZZZZ" in result.stderr
