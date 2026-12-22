"""The park validator (validate_parks.py) accepts the real data, and reports each kind of bad record precisely.

Rows come from the real dataset, changed one thing at a time. See docs/park-schema.md.
"""
import copy
import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import namedtuple
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import features  # noqa: E402
import validate_parks  # noqa: E402

DATA = features.load(ROOT)
PARKS = DATA["parks.json"]["parks"]
SB = DATA["parks.json"]["sb"]
FIELDS = list(features.read_schema("park.schema.json")["properties"])  # in slot order


def real_row(code):
    return copy.deepcopy(next(r for r in PARKS if r[0] == code))


def put(row, slot, value):
    """A copy of the row with one slot replaced."""
    row = list(row)
    row[slot] = value
    return row


def dataset(*rows, sb=SB, **tables):
    pk = {"parks": list(rows), "sb": sb, "vc": {}, "info": {}}
    pk.update(tables)
    return {"parks.json": pk}


def found(*rows, sb=SB, tables=None, **kw):
    return validate_parks.validate(dataset(*rows, sb=sb, **(tables or {})), **kw)


def text(issues):
    return [str(i) for i in issues]


# ---------- valid data ----------

def test_the_real_dataset_is_valid():
    assert len(PARKS) > 400
    assert validate_parks.validate(DATA) == []


VALID = {
    "seven slots, no otherStates": lambda: real_row("YOSE"),
    "other states": lambda: real_row("ASIS"),
    "acres not listed (null)": lambda: next(copy.deepcopy(r) for r in PARKS if r[4] is None),
    "acres 0": lambda: next(copy.deepcopy(r) for r in PARKS if r[4] == 0),
    "latitude stored as an integer": lambda: real_row("ALAG"),
    "whole number stored as a float": lambda: put(real_row("YOSE"), 4, 761748.0),
    "territory named differently in sb": lambda: real_row("VIIS"),
    "point just outside its state box": lambda: real_row("CAHA"),
}


@pytest.mark.parametrize("make", VALID.values(), ids=VALID.keys())
def test_valid_rows_pass(make):
    assert text(validate_parks.validate(dataset(make()))) == []


def test_tolerance_is_what_admits_a_coastal_point():
    row = real_row("CAHA")
    assert found(row) == []
    (issue,) = found(row, tolerance=0)
    assert issue.field == "lng, lat" and "North Carolina" in issue.message


def test_territory_aliases_resolve_and_a_missing_box_is_reported():
    row = real_row("VIIS")
    assert row[6] == "U.S. Virgin Islands" and row[6] not in SB  # stored under another name
    assert found(row) == []
    sb = {k: v for k, v in SB.items() if k != "United States Virgin Islands"}
    (issue,) = found(row, sb=sb)
    assert issue.where == 'sb["U.S. Virgin Islands"]' and "VIIS" in issue.message


# ---------- invalid rows ----------

Case = namedtuple("Case", "id base change fields needle n kind")


def case(id, base, change, fields, needle, n=1, kind="schema"):
    """kind: "schema" = the JSON schema rejects it too; "extra" = only this validator does; "shape" = not a record."""
    return Case(id, base, change, fields, needle, n, kind)


CASES = [
    # required fields
    case("row cut short", "YOSE", lambda r: r[:3], ("lat", "acres", "group", "state"), "is missing", 4),
    case("empty row", "YOSE", lambda r: [], FIELDS[:7], "is missing", 7, "shape"),
    # code
    case("code lowercase", "YOSE", lambda r: put(r, 0, "yose"), ("code",), "pattern"),
    case("code too short", "YOSE", lambda r: put(r, 0, "YOS"), ("code",), "pattern"),
    case("code too long", "YOSE", lambda r: put(r, 0, "YOSEM"), ("code",), "pattern"),
    case("code with a digit", "YOSE", lambda r: put(r, 0, "YO5E"), ("code",), "pattern"),
    case("code with a trailing newline", "YOSE", lambda r: put(r, 0, "YOSE\n"), ("code",), "pattern", kind="extra"),
    case("code is a number", "YOSE", lambda r: put(r, 0, 1234), ("code",), "must be a string, but is an integer 1234"),
    case("code is null", "YOSE", lambda r: put(r, 0, None), ("code",), "must be a string, but is null"),
    # name
    case("name empty", "YOSE", lambda r: put(r, 1, ""), ("name",), "is empty"),
    case("name blank", "YOSE", lambda r: put(r, 1, "   "), ("name",), "is blank", kind="extra"),
    case("name padded", "YOSE", lambda r: put(r, 1, " Yosemite National Park"), ("name",), "leading or trailing whitespace", kind="extra"),
    case("name has a zero-width space", "YOSE", lambda r: put(r, 1, "Yose\u200bmite"), ("name",), "U+200B", kind="extra"),
    case("name is a number", "YOSE", lambda r: put(r, 1, 5), ("name",), "must be a string"),
    case("name is null", "YOSE", lambda r: put(r, 1, None), ("name",), "must be a string, but is null"),
    # coordinates
    case("lng is text", "YOSE", lambda r: put(r, 2, "-119.5358"), ("lng",), "must be a number, but is a string '-119.5358'"),
    case("lng is a boolean", "YOSE", lambda r: put(r, 2, True), ("lng",), "must be a number, but is a boolean"),
    case("lng too large", "YOSE", lambda r: put(r, 2, 181), ("lng",), "above the maximum 180"),
    case("lng too small", "YOSE", lambda r: put(r, 2, -180.5), ("lng",), "below the minimum -180"),
    case("lng is NaN", "YOSE", lambda r: put(r, 2, float("nan")), ("lng",), "not a valid number", kind="extra"),
    case("lat is infinite", "YOSE", lambda r: put(r, 3, float("inf")), ("lat",), "not a valid number"),
    case("lat too small", "YOSE", lambda r: put(r, 3, -95), ("lat",), "below the minimum -90"),
    case("lat too large", "YOSE", lambda r: put(r, 3, 90.1), ("lat",), "above the maximum 90"),
    case("lat is null", "YOSE", lambda r: put(r, 3, None), ("lat",), "must be a number, but is null"),
    # acres
    case("acres fractional", "YOSE", lambda r: put(r, 4, 12.5), ("acres",), "must be an integer or null"),
    case("acres is text", "YOSE", lambda r: put(r, 4, "100"), ("acres",), "must be an integer or null"),
    case("acres is a boolean", "YOSE", lambda r: put(r, 4, True), ("acres",), "must be an integer or null"),
    case("acres negative", "YOSE", lambda r: put(r, 4, -1), ("acres",), "below the minimum 0"),
    # designation group
    case("group not in 0-4", "YOSE", lambda r: put(r, 5, 5), ("group",), "5 is not one of 0, 1, 2, 3, 4"),
    case("group negative", "YOSE", lambda r: put(r, 5, -1), ("group",), "not one of 0, 1, 2, 3, 4"),
    case("group is text", "YOSE", lambda r: put(r, 5, "1"), ("group",), "must be an integer"),
    case("group is fractional", "YOSE", lambda r: put(r, 5, 1.5), ("group",), "must be an integer"),
    case("group is a boolean", "YOSE", lambda r: put(r, 5, True), ("group",), "must be an integer"),
    case("group is null", "YOSE", lambda r: put(r, 5, None), ("group",), "must be an integer, but is null"),
    # state and otherStates
    case("state empty", "YOSE", lambda r: put(r, 6, ""), ("state",), "is empty"),
    case("state is a number", "YOSE", lambda r: put(r, 6, 7), ("state",), "must be a string"),
    case("state is null", "YOSE", lambda r: put(r, 6, None), ("state",), "must be a string, but is null"),
    case("state padded", "YOSE", lambda r: put(r, 6, " California"), ("state",), "leading or trailing whitespace", kind="extra"),
    case("state misspelled", "YOSE", lambda r: put(r, 6, "Californa"), ("state",), "Did you mean 'California'?", kind="extra"),
    case("otherStates is text", "ASIS", lambda r: put(r, 7, "Virginia"), ("otherStates",), "must be an array"),
    case("otherStates is null", "ASIS", lambda r: put(r, 7, None), ("otherStates",), "must be an array, but is null"),
    case("otherStates item is a number", "ASIS", lambda r: put(r, 7, [1]), ("otherStates",), "item [0] must be a string"),
    case("otherStates item is empty", "ASIS", lambda r: put(r, 7, [""]), ("otherStates",), "item [0] is empty"),
    case("otherStates repeats an item", "ASIS", lambda r: put(r, 7, ["Virginia", "Virginia"]), ("otherStates",), "more than once"),
    case("otherStates is empty", "ASIS", lambda r: put(r, 7, []), ("otherStates",), "Leave the field out"),
    case("otherStates repeats state", "ASIS", lambda r: put(r, 7, ["Maryland"]), ("otherStates",), "repeats the primary state", kind="extra"),
    case("otherStates misspelled", "ASIS", lambda r: put(r, 7, ["Virgina"]), ("otherStates",), "Did you mean 'Virginia'?", kind="extra"),
    # geography
    case("lng and lat swapped", "ASIS", lambda r: put(put(r, 2, 38.0835), 3, -75.2085), ("lng, lat",), "look swapped", kind="extra"),
    case("point in the wrong state", "YOSE", lambda r: put(r, 6, "Maine"), ("lng, lat",), "inside the box for California", kind="extra"),
    case("point at 0, 0", "YOSE", lambda r: put(put(r, 2, 0), 3, 0), ("lng, lat",), "outside the bounding box of California", kind="extra"),
    # not a record
    case("row is an object", "YOSE", lambda r: {"code": "YOSE"}, (), "must be an array of 8 slots", kind="shape"),
    case("row is null", "YOSE", lambda r: None, (), "must be an array of 8 slots", kind="shape"),
    case("row is text", "YOSE", lambda r: "YOSE", (), "must be an array of 8 slots", kind="shape"),
    case("row has a ninth slot", "ASIS", lambda r: r + ["x"], (), "has 9 slots, but the schema defines 8", kind="shape"),
]


@pytest.mark.parametrize("c", CASES, ids=[c.id for c in CASES])
def test_invalid_row_is_reported_precisely(c):
    row = c.change(real_row(c.base))
    issues = found(row)
    assert len(issues) == c.n, text(issues)  # one cause, one message
    assert {i.field for i in issues if i.field} == set(c.fields)
    assert any(c.needle in i.message for i in issues), text(issues)
    for issue in issues:
        line = str(issue)
        assert issue.where == "parks[0]" and line.startswith("parks[0]")
        if isinstance(row, list) and row and isinstance(row[0], str):
            assert issue.code == row[0] and row[0] in line
        if issue.field:
            assert "field " + issue.field in line and issue.slot is not None
    assert issues, "a bad record must never pass quietly"


def test_the_json_schema_agrees_where_it_has_a_rule():
    jsonschema = pytest.importorskip("jsonschema")
    validator = jsonschema.Draft202012Validator(features.read_schema("park.schema.json"))
    for c in CASES:
        row = c.change(real_row(c.base))
        if c.kind == "shape":
            continue
        accepted = validator.is_valid(dict(zip(FIELDS, row)))
        assert accepted == (c.kind == "extra"), "%s: the JSON schema %s it" % (c.id, "accepts" if accepted else "rejects")
    for make in VALID.values():
        assert validator.is_valid(dict(zip(FIELDS, make())))


# ---------- the whole table ----------

def test_duplicate_codes_name_every_record():
    issues = found(real_row("YOSE"), real_row("ASIS"), real_row("YOSE"))
    assert len(issues) == 2
    assert {i.where for i in issues} == {"parks[0]", "parks[2]"}
    assert all("parks[0], parks[2]" in i.message and i.field == "code" and i.slot == 0 for i in issues)


def test_codes_that_differ_only_by_case_or_spacing_are_duplicates():
    issues = found(real_row("YOSE"), put(real_row("ZION"), 0, "yose "))
    assert sum("is used by 2 records" in i.message for i in issues) == 2
    assert any("pattern" in i.message for i in issues)  # and the second code is malformed in its own right


def test_every_bad_record_is_reported_not_just_the_first():
    rows = [put(real_row("YOSE"), 3, -95), real_row("ASIS"), put(real_row("ZION"), 5, 9), put(real_row("YELL"), 6, "Wyomin")]
    issues = found(*rows)
    assert {i.where for i in issues} == {"parks[0]", "parks[2]", "parks[3]"}


def test_nothing_is_modified_or_discarded():
    rows = [put(real_row("YOSE"), 3, -95), None, real_row("ASIS") + ["x"], real_row("YOSE")]
    data = dataset(*rows)
    data["parks.json"]["vc"] = {"NOPE": []}
    before = copy.deepcopy(data)
    assert validate_parks.validate(data)
    assert data == before and len(data["parks.json"]["parks"]) == 4


def test_the_whole_dataset_is_left_alone():
    before = copy.deepcopy(DATA)
    validate_parks.validate(DATA)
    assert DATA == before


def test_missing_or_empty_park_table():
    assert text(validate_parks.validate({})) == ["parks.json: is missing from the page's INLINE data, or is not an object"]
    (issue,) = validate_parks.validate({"parks.json": {"parks": []}})
    assert issue.field == "parks" and "at least one unit row" in issue.message


def test_state_boxes_are_checked():
    (issue,) = found(real_row("YOSE"), sb=dict(SB, Maine=[[0, 0], [0, 0]]))
    assert issue.where == 'sb["Maine"]' and "west < east" in issue.message
    issues = found(real_row("ABLI"), sb={})  # Kentucky has no box here
    assert [i.where for i in issues] == ['sb["Kentucky"]'] and "ABLI" in issues[0].message
    (issue,) = validate_parks.validate({"parks.json": {"parks": [real_row("YOSE")]}})
    assert issue.field == "sb"


def test_visitor_centers_and_photos_must_belong_to_units():
    issues = found(real_row("YOSE"), tables={"vc": {"YOSE": [], "ZZZZ": []}, "info": {"QQQQ": []}})
    assert [i.where for i in issues] == ['vc["ZZZZ"]', 'info["QQQQ"]']
    assert all("Nothing is removed" in i.message for i in issues)
    (issue,) = found(real_row("YOSE"), tables={"vc": []})
    assert issue.field == "vc" and "must be an object" in issue.message


def test_issue_text_names_record_field_and_slot():
    (issue,) = found(put(real_row("YOSE"), 3, -95))
    assert str(issue).startswith('parks[0] YOSE "Yosemite National Park", field lat (slot 3): -95 is below the minimum -90')
    assert "WGS84 latitude" in issue.message  # the schema's own description says what the field is


# ---------- the schema drives the rules ----------

def test_the_real_schema_uses_only_supported_keywords():
    validate_parks.check_schema(features.read_schema("park.schema.json"))
    assert validate_parks.slot_fields(features.read_schema("park.schema.json")) == dict(enumerate(FIELDS))


def test_changing_the_schema_changes_the_result():
    schema = features.read_schema("park.schema.json")
    schema["properties"]["group"]["enum"] = [0, 1]
    (issue,) = validate_parks.validate(dataset(real_row("ABLI")), schema=schema)  # ABLI is group 2
    assert issue.field == "group" and "0, 1" in issue.message
    assert validate_parks.validate(dataset(real_row("ABLI"))) == []


@pytest.mark.parametrize("edit, needle", [
    (lambda s: s["properties"]["code"].update(format="uri"), "keyword 'format'"),
    (lambda s: s["properties"]["acres"].update(oneOf=[]), "keyword 'oneOf'"),
    (lambda s: s["properties"]["otherStates"]["items"].update({"$ref": "#"}), "keyword '$ref'"),
    (lambda s: s["properties"]["lat"].update({"x-legacyIndex": 9}), "no gaps"),
    (lambda s: s["properties"]["lat"].update({"x-legacyIndex": 2}), "share x-legacyIndex"),
    (lambda s: s["properties"]["lat"].pop("x-legacyIndex"), "x-legacyIndex"),
    (lambda s: s["properties"]["lat"].update(type="decimal"), "unknown type"),
])
def test_a_schema_rule_that_cannot_be_checked_is_an_error_not_a_skip(edit, needle):
    schema = copy.deepcopy(features.read_schema("park.schema.json"))
    edit(schema)
    with pytest.raises(validate_parks.SchemaError, match=re.escape(needle)):
        validate_parks.validate(dataset(real_row("YOSE")), schema=schema)


# ---------- the command line and check.py ----------

def small_root(tmp_path, *rows):
    (tmp_path / "index.html").write_text("<script>var INLINE=%s;</script>" % json.dumps(dataset(*rows)), encoding="utf-8")
    return tmp_path


def test_command_line_on_the_real_data():
    run = subprocess.run([sys.executable, str(ROOT / "validate_parks.py")], capture_output=True, text=True)
    assert run.returncode == 0 and run.stdout.startswith("OK: %d park records" % len(PARKS))


def test_command_line_lists_every_problem_and_changes_nothing(tmp_path):
    root = small_root(tmp_path, put(real_row("YOSE"), 3, -95), real_row("ASIS"), put(real_row("ZION"), 5, 9))
    page = root / "index.html"
    digest = hashlib.sha256(page.read_bytes()).hexdigest()
    run = subprocess.run([sys.executable, str(ROOT / "validate_parks.py"), "--root", str(root)], capture_output=True, text=True)
    assert run.returncode == 1
    assert run.stdout.startswith("FAIL: 2 problem(s)")
    assert 'parks[0] YOSE "Yosemite National Park", field lat (slot 3)' in run.stdout
    assert 'parks[2] ZION "Zion National Park", field group (slot 5)' in run.stdout
    assert hashlib.sha256(page.read_bytes()).hexdigest() == digest


def test_check_py_runs_the_validation(tmp_path):
    for name in ("index.html", "app.js", "styles.css"):
        shutil.copy(ROOT / name, tmp_path / name)
    shutil.copytree(ROOT / "data", tmp_path / "data")
    check = [sys.executable, str(ROOT / "check.py"), "--root", str(tmp_path)]
    clean = subprocess.run(check, capture_output=True, text=True)
    assert clean.returncode == 0, clean.stdout + clean.stderr
    page = tmp_path / "data" / "parks.json"  # the park records live in their own file
    html = page.read_text(encoding="utf-8")
    broken, count = re.subn(r'(\["YOSE","[^"]*",-?[\d.]+,)(-?[\d.]+)', r"\g<1>937.7406", html, count=1)
    assert count == 1
    page.write_text(broken, encoding="utf-8")
    digest = hashlib.sha256(page.read_bytes()).hexdigest()
    bad = subprocess.run(check, capture_output=True, text=True)
    assert bad.returncode == 1
    assert 'park records: parks[' in bad.stderr + bad.stdout and 'YOSE "Yosemite National Park", field lat (slot 3)' in bad.stderr + bad.stdout
    assert hashlib.sha256(page.read_bytes()).hexdigest() == digest  # check.py never rewrites the page


@pytest.mark.parametrize("name,right,wrong", [
    ("Example National Park", 0, 2),
    ("Example National Monument", 1, 2),
    ("Example National Historical Park", 2, 1),
    ("Example National Historic Site", 2, 4),
])
def test_group_must_match_the_designation(name, right, wrong):
    row = put(put(real_row("YOSE"), 1, name), 5, right)
    assert validate_parks.validate(dataset(row)) == []
    (issue,) = validate_parks.validate(dataset(put(row, 5, wrong)))
    assert "belongs in group %d" % right in str(issue)
