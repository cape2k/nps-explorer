"""Geographic dataset validation, on valid and deliberately invalid examples. See docs/geography.md."""
import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import features  # noqa: E402
import add_boundaries  # noqa: E402
import remove_flat_rings  # noqa: E402
import validate_geo as vg  # noqa: E402

UNITS = {"YOSE": "Yosemite National Park", "SAFE": "Santa Fe National Historic Trail"}
# Counterclockwise outer ring and clockwise hole
OUTER = [[-120.0, 37.0], [-119.0, 37.0], [-119.0, 38.0], [-120.0, 38.0], [-120.0, 37.0]]
HOLE = [[-119.8, 37.2], [-119.8, 37.4], [-119.6, 37.4], [-119.6, 37.2], [-119.8, 37.2]]
LINE = [[-105.5, 35.4], [-105.6, 35.5]]
POLYGON = {"type": "Polygon", "coordinates": [OUTER, HOLE]}


def boundary(geometry=POLYGON, c="YOSE", n="Yosemite National Park"):
    return {"type": "Feature", "properties": {"c": c, "n": n}, "geometry": copy.deepcopy(geometry)}


def trail(geometry=None):
    geometry = geometry or {"type": "LineString", "coordinates": LINE}
    return {"type": "Feature", "properties": {"c": "SAFE"}, "geometry": copy.deepcopy(geometry)}


def shared(local_id="valley", **parts):
    item = features.feature("visitor-center", ["YOSE"], local_id, "Valley Visitor Center",
                            {"type": "Point", "coordinates": [-119.59, 37.75]}, {"name": "National Park Service"},
                            details={"city": "Yosemite"})
    item.update(parts)
    return item


def fc(*items):
    return {"type": "FeatureCollection", "features": list(items)}


def check(doc, profile):
    return vg.validate_collection(doc, profile, unit_names=UNITS)


def messages(issues, severity=vg.ERROR):
    return [str(i) for i in issues if i.severity == severity]


def assert_error(issues, *fragments):
    found = messages(issues)
    assert any(all(f in m for f in fragments) for m in found), found


def geom(kind, coordinates):
    return {"type": kind, "coordinates": coordinates}


@pytest.mark.parametrize("profile, doc", [
    ("boundaries", [boundary()]),
    ("boundaries", [boundary(geom("MultiPolygon", [[OUTER, HOLE]]))]),
    ("trails", fc(trail())),
    ("trails", fc(trail(geom("MultiLineString", [LINE, LINE])))),
    ("features", [shared()]),
    ("features", fc(shared())),
    # American Samoa, Guam and the western Aleutians are valid positions
    ("features", [shared(geometry=geom("Point", [-170.7, -14.3]))]),
    ("features", [shared(geometry=geom("Point", [144.7, 13.4]))]),
    ("features", [shared(geometry=geom("Point", [173.2, 52.9]))]),
])
def test_valid_examples(profile, doc):
    assert check(doc, profile) == []


@pytest.mark.parametrize("geometry, expected", [
    (None, "missing or null"),
    ("POINT(1 2)", "must be an object"),
    ({"type": "GeometryCollection", "geometries": []}, "unsupported geometry type"),
    ({"type": "Point", "coordinates": [-119, 37]}, "unsupported geometry type"),
    ({"type": ["Polygon"], "coordinates": [OUTER]}, "unsupported geometry type"),
    ({"type": "Polygon"}, "missing or empty coordinates"),
    (geom("Polygon", []), "missing or empty coordinates"),
    (geom("MultiPolygon", [[]]), "must be a non-empty array"),
    (geom("Polygon", OUTER), "nested wrongly"),
    (geom("MultiPolygon", [OUTER]), "nested wrongly"),
    (geom("Polygon", [OUTER[:3]]), "needs at least 4"),
    (geom("Polygon", [OUTER[:-1]]), "not closed"),
    (geom("Polygon", [OUTER[::-1]]), "wound the wrong way"),
    (geom("Polygon", [OUTER, HOLE[::-1]]), "coordinates[1] is wound the wrong way"),
    (geom("Polygon", [[[-120, "37"]] + OUTER[1:]]), "coordinates[0][0] is not a [longitude, latitude] pair"),
    (geom("Polygon", [[[-120, True]] + OUTER[1:]]), "pair of finite numbers"),
    (geom("Polygon", [[[-120, float("nan")]] + OUTER[1:]]), "pair of finite numbers"),
    (geom("Polygon", [[[-120, 37, 5]] + OUTER[1:]]), "pair of finite numbers"),
    (geom("Polygon", [[[-120, 95]] + OUTER[1:]]), "outside the longitude"),
    (geom("Polygon", [[[2.35, 48.85]] + OUTER[1:]]), "outside the area"),
    (geom("Polygon", [[[y, x] for x, y in OUTER]]), "latitude, longitude order"),
])
def test_invalid_boundary_geometry(geometry, expected):
    assert_error(check([boundary(geometry)], "boundaries"), "features[0]", "c=YOSE", expected)


@pytest.mark.parametrize("geometry, expected", [
    (geom("LineString", LINE[:1]), "needs at least 2"),
    (geom("LineString", [LINE]), "nested wrongly"),
    (geom("MultiLineString", [LINE, LINE[:1]]), "coordinates[1] has 1 position(s)"),
    (geom("LineString", [[35.4, -105.5], [35.5, -105.6]]), "latitude, longitude order"),
    (geom("LineString", [[500000.0, 4100000.0], LINE[1]]), "projected data"),
    (geom("Polygon", [OUTER]), "unsupported geometry type"),
])
def test_invalid_trail_geometry(geometry, expected):
    assert_error(check(fc(trail(geometry)), "trails"), "c=SAFE", expected)


def test_repeated_problems_are_counted_once_per_feature():
    swapped = [[y, x] for x, y in OUTER]
    found = messages(check([boundary(geom("Polygon", [swapped]))], "boundaries"))
    assert len(found) == 1 and "and 4 more like this" in found[0]


@pytest.mark.parametrize("doc, profile, expected", [
    ([], "trails", "FeatureCollection"),
    ({"type": "FeatureCollection"}, "trails", "non-empty array"),
    (fc(), "trails", "non-empty array"),
    (fc(trail()), "boundaries", "non-empty array"),  # boundaries are stored as a list
    (None, "boundaries", "non-empty array"),
    (fc(trail()["geometry"]), "trails", "not a GeoJSON Feature"),
    (fc("x"), "trails", "not a GeoJSON Feature"),
    (dict(fc(trail()), crs={"type": "name", "properties": {"name": "EPSG:3857"}}), "trails", "other than WGS84"),
    (fc({"type": "Feature", "properties": {"c": "SAFE"}}), "trails", "no geometry member"),
])
def test_invalid_structure(doc, profile, expected):
    assert_error(check(doc, profile), expected)


def test_duplicate_identifiers_name_every_affected_feature():
    for profile, doc in (("boundaries", [boundary(), boundary()]), ("trails", fc(trail(), trail())),
                         ("features", [shared(), shared()])):
        found = [m for m in messages(check(doc, profile)) if "duplicate" in m]
        assert len(found) == 2 and "features[0]" in found[0] and "features[1]" in found[1]
        assert "shared by features[0], features[1]" in found[0]


def test_source_ids_must_be_unique_but_boundary_parts_may_repeat_a_unit():
    first, second = dict(trail(), id=1), dict(trail(), id="1")
    assert_error(check(fc(first, second), "trail-source"), "duplicate id '1'")
    first, second = trail(), trail()
    first["properties"] = second["properties"] = {"GlobalID": "abc"}
    assert_error(check(fc(first, second), "trail-source"), "duplicate properties.GlobalID")
    part = dict(boundary(), properties={"UNIT_CODE": "DENA", "UNIT_NAME": "Denali"})
    assert check(fc(part, part), "boundary-source") == []


@pytest.mark.parametrize("profile, properties, expected", [
    ("boundaries", {"c": "YOSE"}, "properties.n must be a non-empty string"),
    ("boundaries", {"c": "ZZZZ", "n": "x"}, "not a unit"),
    ("boundaries", {"c": 5, "n": "x"}, "properties.c must be"),
    ("boundaries", {"c": "YOSE", "n": UNITS["YOSE"], "color": "red"}, "properties.color is not used"),
    ("boundaries", None, "properties must be an object"),
    ("trails", {}, "properties.c must be"),
])
def test_invalid_app_properties(profile, properties, expected):
    if profile == "boundaries":
        doc = [dict(boundary(), properties=properties)]
    else:
        doc = fc(dict(trail(), properties=properties))
    assert_error(check(doc, profile), "features[0]", expected)


def test_source_files_warn_about_uneven_properties_and_winding():
    items = [trail() for _ in range(3)]
    for i, item in enumerate(items):
        item["properties"] = {"GlobalID": str(i), "MILES": 1.5, "STATE": "NM"}
    items[2]["properties"] = {"GlobalID": "2", "MILES": "far"}
    issues = check(fc(*items), "trail-source")
    assert not messages(issues)
    warnings = "\n".join(messages(issues, vg.WARNING))
    assert "properties.STATE is missing" in warnings and "properties.MILES is str" in warnings

    clockwise = dict(boundary(geom("Polygon", [OUTER[::-1]])), properties={"UNIT_CODE": "YOSE", "UNIT_NAME": "Yosemite"})
    issues = check(fc(clockwise), "boundary-source")
    assert not messages(issues) and "wound the wrong way" in messages(issues, vg.WARNING)[0]


@pytest.mark.parametrize("change, expected", [
    ({"id": "bad id"}, "id 'bad id' does not match"),
    ({"id": "visitor-center:SAFE:valley"}, "id does not match category"),
    ({"extra": 1}, "extra is not a field"),
    ({"properties": {}}, "properties.name is required"),
    ({"geometry": geom("LineString", LINE)}, "visitor-center cannot be a LineString"),
    ({"geometry": dict(geom("Point", [-119, 37]), bbox=[])}, "geometry.bbox is not allowed"),
])
def test_invalid_shared_feature(change, expected):
    assert_error(check([shared(**change)], "features"), "features[0]", expected)


@pytest.mark.parametrize("key, value, expected", [
    ("unitCodes", ["ZZZZ"], "unknown unit ZZZZ"),
    ("unitCodes", ["YOSE", "YOSE"], "more than once"),
    ("category", "volcano", "unregistered category"),
    ("source", {"name": "NPS", "url": "ftp://x"}, "properties.source.url"),
    ("name", "", "properties.name"),
])
def test_invalid_shared_properties(key, value, expected):
    item = shared()
    item["properties"][key] = value
    assert_error(check([item], "features"), expected)


def test_detail_fields_keep_one_type_per_category():
    other = shared("other")
    other["properties"]["details"] = {"city": 5}
    assert_error(check([shared(), other], "features"), "features[1]", "properties.details.city is number")


@pytest.mark.parametrize("change", [
    {}, {"id": "x"}, {"type": "Thing"}, {"extra": 1}, {"properties": []},
    {"properties": {"name": "A", "category": "trail", "unitCodes": [], "source": {}}},
])
def test_schema_checks_agree_with_jsonschema(change):
    """validate_geo reads the schema without jsonschema, so check.py needs only the standard library."""
    item = shared(**change)
    standard = Draft202012Validator(features.read_schema("feature.schema.json"))
    assert standard.is_valid(item) == (not vg._schema_problems(item, standard.schema))


def test_validation_does_not_modify_the_input():
    doc = [boundary(geom("Polygon", [OUTER[::-1]]))]
    before = copy.deepcopy(doc)
    check(doc, "boundaries")
    assert doc == before


def test_repository_data_has_no_errors_and_is_not_modified(capsys):
    paths = [ROOT / "index.html", *(p for p, _ in vg.source_files(ROOT))]

    def digests():
        return [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]

    before = digests()
    assert vg.main(["--root", str(ROOT)]) == 0, capsys.readouterr().out
    assert digests() == before


def test_command_line_reports_a_bad_file(tmp_path, capsys):
    bad = tmp_path / "SAFE.geojson"
    bad.write_text(json.dumps(fc(dict(trail(geom("LineString", [[35.4, -105.5], [35.5, -105.6]])), id=7))))
    assert vg.main(["--as", "trail-source", str(bad)]) == 1
    out = capsys.readouterr().out
    assert "SAFE.geojson features[0] (id=7" in out and "latitude, longitude order" in out

    bad.write_text("{not json")
    assert vg.main(["--as", "trail-source", str(bad)]) == 1
    assert "cannot be read as JSON" in capsys.readouterr().out


def test_zero_area_rings_are_errors_in_embedded_data_and_removed():
    real = [[0, 0], [1, 0], [1, 1], [0, 0]]
    line = [[-90, 40], [-90.0001, 40], [-90.0002, 40], [-90, 40]]
    polygon = {"type": "Polygon", "coordinates": [line]}
    for source, severity in ((False, "error"), (True, "warning")):
        found = vg.geometry_problems(polygon, ("Polygon",), source=source)
        assert any(s == severity and "no area" in m for s, m in found)
    parks = [{"properties": {"c": "X"}, "geometry": {"type": "MultiPolygon", "coordinates": [[real], [line]]}}]
    assert remove_flat_rings.remove_flat(parks) == [("X", 1)]
    assert parks[0]["geometry"]["coordinates"] == [[real]]
    assert add_boundaries.clean_ring(line) is None
