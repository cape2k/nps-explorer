#!/usr/bin/env python3
"""Validate the park records in index.html against schema/park.schema.json.

    python3 validate_parks.py [--root FOLDER]

Every problem is listed, with the record, the field and what to change. The data is only read: nothing is
corrected, reordered or dropped, so a bad record stays in the page until you fix it yourself.
`python3 check.py` runs this validation too. Standard library only. See docs/park-schema.md.

What it checks
- Required fields, field types and value limits. These rules are read from schema/park.schema.json, so the
  schema stays the only copy. A schema keyword this file does not implement raises SchemaError instead of
  being skipped quietly.
- Unit codes are unique, also ignoring case and spacing.
- Text values are not blank and have no stray whitespace or invisible characters. Numbers are finite.
- Geographic references: state names are real states or territories, otherStates does not repeat state,
  every state has a bounding box in parks.json.sb, the map point lies near its states' boxes, and the
  visitor centers (parks.json.vc) and photos (parks.json.info) belong to real units.
"""
import argparse
import difflib
import json
import math
import re
import sys
import unicodedata
from typing import NamedTuple, Optional, Union

import features
import report

# The 50 states, the District of Columbia and the five inhabited territories, spelled as the data spells them.
PLACES = (
    "Alabama", "Alaska", "American Samoa", "Arizona", "Arkansas", "California", "Colorado", "Connecticut",
    "Delaware", "District of Columbia", "Florida", "Georgia", "Guam", "Hawaii", "Idaho", "Illinois", "Indiana",
    "Iowa", "Kansas", "Kentucky", "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota",
    "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico",
    "New York", "North Carolina", "North Dakota", "Northern Mariana Islands", "Ohio", "Oklahoma", "Oregon",
    "Pennsylvania", "Puerto Rico", "Rhode Island", "South Carolina", "South Dakota", "Tennessee", "Texas",
    "U.S. Virgin Islands", "Utah", "Vermont", "Virginia", "Washington", "West Virginia", "Wisconsin", "Wyoming",
)

# parks.json.sb names two places differently from the park rows. app.js makes the same link when it loads.
SB_ALIASES = {
    "U.S. Virgin Islands": "United States Virgin Islands",
    "Northern Mariana Islands": "Commonwealth of the Northern Mariana Islands",
}

# How far (degrees, about 25 km) a map point may lie outside the bounding boxes of its states. The boxes are
# rough and some units sit on the coast. The worst unit in the data is 0.013 degrees out. A point in the wrong
# state, or with lng and lat swapped, is hundreds of kilometres out.
BOX_TOLERANCE = 0.25

_ANNOTATIONS = {"$schema", "$id", "title", "description"}
_KEYWORDS = {
    "type", "enum", "pattern", "minLength", "maxLength", "minimum", "maximum", "exclusiveMinimum",
    "exclusiveMaximum", "minItems", "maxItems", "uniqueItems", "items", "properties", "required",
    "additionalProperties",
}


class SchemaError(ValueError):
    """The schema uses something this validator does not implement, or its slot map is broken."""


class Issue(NamedTuple):
    """One problem. `where` points into parks.json, such as parks[17] (the 18th row) or sb["Maine"]."""
    where: str
    code: Optional[str]
    name: Optional[str]
    field: Optional[str]
    slot: Union[int, str, None]
    message: str

    def __str__(self):
        head = self.where
        if self.code:
            head += " " + self.code
        if self.name:
            head += ' "%s"' % self.name
        if self.field:
            head += ", field %s" % self.field + (" (slot %s)" % self.slot if self.slot is not None else "")
        return "%s: %s" % (head, self.message)


# ---------- the schema ----------

def check_schema(schema, path="schema"):
    """Raise SchemaError if the schema uses a keyword this validator would silently ignore."""
    if not isinstance(schema, dict):
        raise SchemaError("%s must be a JSON object" % path)
    for key in schema:
        if key not in _ANNOTATIONS and key not in _KEYWORDS and not key.startswith("x-"):
            raise SchemaError("%s uses the keyword %r, which validate_parks.py does not check. Add support for it "
                              "in validate_parks.py, or that rule would be skipped quietly." % (path, key))
    if schema.get("additionalProperties", False) is not False:
        raise SchemaError("%s: only \"additionalProperties\": false is supported" % path)
    for name, sub in (schema.get("properties") or {}).items():
        check_schema(sub, "%s.properties.%s" % (path, name))
    if "items" in schema:
        check_schema(schema["items"], path + ".items")


def slot_fields(schema):
    """{slot index: field name}, from x-legacyIndex. The stored rows are positional arrays."""
    slots = {}
    for name, sub in (schema.get("properties") or {}).items():
        i = sub.get("x-legacyIndex")
        if not isinstance(i, int) or isinstance(i, bool) or i < 0:
            raise SchemaError("property %r needs a whole-number x-legacyIndex of 0 or more" % name)
        if i in slots:
            raise SchemaError("properties %r and %r share x-legacyIndex %d" % (slots[i], name, i))
        slots[i] = name
    if sorted(slots) != list(range(len(slots))):
        raise SchemaError("x-legacyIndex values must run 0 to %d with no gaps" % (len(slots) - 1))
    return slots


# ---------- one value against its field's schema ----------

def _kind(value):
    for t, name in ((bool, "a boolean"), (int, "an integer"), (float, "a number"), (str, "a string"),
                    (list, "an array"), (dict, "an object")):
        if isinstance(value, t):
            return name
    return "null" if value is None else type(value).__name__


def _show(value, limit=50):
    text = repr(value)
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _describe(value):
    return "null" if value is None else "%s %s" % (_kind(value), _show(value))


def _type_ok(value, name):
    if name == "string":
        return isinstance(value, str)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "null":
        return value is None
    if name == "array":
        return isinstance(value, list)
    if name == "object":
        return isinstance(value, dict)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "integer":  # as in JSON Schema, 5.0 counts as a whole number; True does not
        return (isinstance(value, int) and not isinstance(value, bool)) or (isinstance(value, float) and value.is_integer())
    raise SchemaError("unknown type %r in the schema" % name)


def _either(names):
    words = {"integer": "an integer", "array": "an array", "object": "an object", "null": "null"}
    return " or ".join(words.get(n, "a " + n) for n in names)


def _same(a, b):  # equal, and not a bool standing in for a number
    return isinstance(a, bool) == isinstance(b, bool) and a == b


def _text_problems(text):
    """Text that passes the schema but is still malformed."""
    if not text.strip():
        return ["is blank (only whitespace). Enter the real value"]
    found = []
    if text != text.strip():
        found.append("has leading or trailing whitespace, %s. Remove the extra space" % _show(text))
    hidden = sorted({"U+%04X" % ord(c) for c in text if unicodedata.category(c) in ("Cc", "Cf")})
    if hidden:
        found.append("contains invisible control characters (%s). Retype the value" % ", ".join(hidden))
    return found


def value_problems(value, schema):
    """[(path, message)] for one value. The path is "" or an array position such as "[1]"."""
    types = schema.get("type")
    if types is not None:
        names = [types] if isinstance(types, str) else list(types)
        if not any(_type_ok(value, n) for n in names):
            return [("", "must be %s, but is %s" % (_either(names), _describe(value)))]
    if isinstance(value, float) and not math.isfinite(value):
        return [("", "is %s, which is not a valid number. Enter a real value" % value)]
    if "enum" in schema and not any(_same(value, e) for e in schema["enum"]):
        return [("", "%s is not one of %s" % (_show(value), ", ".join(map(str, schema["enum"]))))]
    found = []
    if isinstance(value, str):
        if "pattern" in schema and not re.fullmatch(schema["pattern"], value):
            found.append("%s does not match the required pattern %s" % (_show(value), schema["pattern"]))
        if len(value) < schema.get("minLength", 0):
            found.append("is empty. It needs at least %d character(s)" % schema["minLength"])
        if len(value) > schema.get("maxLength", len(value)):
            found.append("is %d characters long. The most allowed is %d" % (len(value), schema["maxLength"]))
        return [("", m) for m in found or _text_problems(value)]
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        for key, fails, word in (("minimum", lambda v, k: v < k, "below the minimum"),
                                 ("maximum", lambda v, k: v > k, "above the maximum"),
                                 ("exclusiveMinimum", lambda v, k: v <= k, "not above"),
                                 ("exclusiveMaximum", lambda v, k: v >= k, "not below")):
            if key in schema and fails(value, schema[key]):
                found.append("%s is %s %s" % (_show(value), word, schema[key]))
        return [("", m) for m in found]
    if isinstance(value, list):
        out = []
        if len(value) < schema.get("minItems", 0):
            advice = ". Leave the field out instead of storing an empty list" if not value else ""
            out.append(("", "has %d item(s), but needs at least %d%s" % (len(value), schema["minItems"], advice)))
        if len(value) > schema.get("maxItems", len(value)):
            out.append(("", "has %d items, but the most allowed is %d" % (len(value), schema["maxItems"])))
        if schema.get("uniqueItems"):
            repeated = []
            for i, item in enumerate(value):
                if any(_same(item, v) for v in value[:i]) and not any(_same(item, r) for r in repeated):
                    repeated.append(item)
            if repeated:
                out.append(("", "lists %s more than once. Remove the repeats" % ", ".join(_show(r) for r in repeated)))
        for i, item in enumerate(value if "items" in schema else []):
            out += [("[%d]%s" % (i, p), m) for p, m in value_problems(item, schema["items"])]
        return out
    return []


# ---------- rows ----------

def _names(record):
    code, name = record.get("code"), record.get("name")
    return (code if isinstance(code, str) else None), (name if isinstance(name, str) else None)


def _row_issues(index, row, slots, schema):
    """(issues, record, names of the fields with problems) for one stored row."""
    where, props = "parks[%d]" % index, schema.get("properties") or {}
    if not isinstance(row, list):
        order = ", ".join(slots[i] for i in sorted(slots))
        return [Issue(where, None, None, None, None, "must be an array of %d slots (%s), but is %s. Replace it with a "
                      "complete row" % (len(slots), order, _describe(row)))], {}, set()
    record = {slots[i]: v for i, v in enumerate(row) if i in slots}
    code, name = _names(record)
    issues, bad = [], set()

    def add(field, message):
        bad.add(field)
        meaning = props[field].get("description")
        issues.append(Issue(where, code, name, field, props[field]["x-legacyIndex"],
                            message + (" (schema: %s)" % meaning if meaning else "")))

    if len(row) > len(slots):
        extra = ", ".join("slot %d = %s" % (i, _show(row[i])) for i in range(len(slots), len(row)))
        issues.append(Issue(where, code, name, None, None, "has %d slots, but the schema defines %d. app.js reads slots by "
                            "position, so add the field to schema/park.schema.json with x-legacyIndex %d, or remove the "
                            "extra value (%s)" % (len(row), len(slots), len(slots), extra)))
    for field in schema.get("required", []):
        if field not in record:
            add(field, "is missing: the row has only %d slots, and slot %d must hold this required value"
                % (len(row), props[field]["x-legacyIndex"]))
    for field, sub in props.items():
        for path, message in value_problems(record[field], sub) if field in record else []:
            add(field, ("item %s " % path if path else "") + message)
    return issues, record, bad


# ---------- geography ----------

def _box_ok(box):
    try:
        (west, south), (east, north) = box
    except (TypeError, ValueError):
        return False
    return (all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (west, south, east, north))
            and -180 <= west < east <= 180 and -90 <= south < north <= 90)


def _box(sb, state):
    for key in (state, SB_ALIASES.get(state)):
        if key in sb and _box_ok(sb[key]):
            return sb[key]
    return None


def _gap(box, lng, lat):
    """Degrees from a point to a bounding box [[west, south], [east, north]]. Zero inside it."""
    (west, south), (east, north) = box
    return max(west - lng, lng - east, south - lat, lat - north, 0)


def _listed(record, bad):
    """The state and further states of a record, when those fields are well-formed."""
    state = record.get("state") if "state" not in bad else None
    others = record.get("otherStates") if "otherStates" not in bad else None
    return (state if isinstance(state, str) else None), (others if isinstance(others, list) else [])


def _geography(index, record, bad, sb, tolerance, slot_of):
    code, name = _names(record)
    out = []

    def add(field, slot, message):
        out.append(Issue("parks[%d]" % index, code, name, field, slot, message))

    state, others = _listed(record, bad)
    for field, value in [("state", state)] + [("otherStates", o) for o in others]:
        if value is not None and value not in PLACES:
            close = difflib.get_close_matches(value, PLACES, n=1, cutoff=0.6)
            add(field, slot_of.get(field), "%s is not a recognised state or territory.%s Use the full name, as listed in PLACES "
                "in validate_parks.py" % (_show(value), " Did you mean %r?" % close[0] if close else ""))
    if state is not None and state in others:
        add("otherStates", slot_of.get("otherStates"), "repeats the primary state %r. List only the further states, so remove it "
            "from otherStates" % state)
    lng, lat = record.get("lng"), record.get("lat")
    numbers = not ({"lng", "lat"} & bad) and all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (lng, lat))
    listed = ([state] if state else []) + others
    boxes = [(s, _box(sb, s)) for s in listed]
    if not numbers or state is None or any(s not in PLACES or b is None for s, b in boxes):
        return out  # a field problem above, or a missing box (reported once for the whole table)
    if min(_gap(b, lng, lat) for _, b in boxes) <= tolerance:
        return out
    swapped = any(_gap(b, lat, lng) <= tolerance for _, b in boxes)
    inside = [k for k, b in sb.items() if _box_ok(b) and _gap(b, lng, lat) == 0][:3]
    hint = (" lng and lat look swapped, since (%s, %s) would fit." % (lat, lng) if swapped else
            " The point is inside the box for %s, so the state may be wrong." % ", ".join(inside) if inside else "")
    add("lng, lat", "%d, %d" % (slot_of.get("lng"), slot_of.get("lat")),
        "map point (%s, %s) is more than %s degrees outside the bounding box of %s.%s Check the coordinates (longitude "
        "first, then latitude) and the state" % (lng, lat, tolerance, ", ".join(s for s, _ in boxes), hint))
    return out


# ---------- the whole dataset ----------

def _key(table, key):
    return "%s[%s]" % (table, json.dumps(key, ensure_ascii=False))


# Designations whose group is never in doubt: (pattern found in the unit name, required group).
DESIGNATION_GROUPS = (
    (r"National Park$", 0),
    (r"National Monument\b", 1),
    (r"National Historical Park\b", 2),
    (r"National Historic Site\b", 2),
)


def _designation(index, record, bad, slot_of):
    name, group = record.get("name"), record.get("group")
    if "name" in bad or "group" in bad or not isinstance(name, str):
        return []
    for pattern, want in DESIGNATION_GROUPS:
        if re.search(pattern, name):
            if group == want:
                return []
            code, _ = _names(record)
            return [Issue("parks[%d]" % index, code, name, "group", slot_of.get("group"),
                          "is %r, but a unit with this designation belongs in group %d" % (group, want))]
    return []


def validate(data, schema=None, tolerance=BOX_TOLERANCE):
    """Every problem in data["parks.json"], as a list of Issue. An empty list means the records are valid.
    The data is only read."""
    schema = features.read_schema("park.schema.json") if schema is None else schema
    check_schema(schema)
    slots = slot_fields(schema)
    slot_of = {name: i for i, name in slots.items()}
    pk = data.get("parks.json")
    if not isinstance(pk, dict):
        return [Issue("parks.json", None, None, None, None, "is missing from the page's INLINE data, or is not an object")]
    rows = pk.get("parks")
    if not isinstance(rows, list) or not rows:
        return [Issue("parks.json", None, None, "parks", None, "must be a list with at least one unit row, but is %s" % _describe(rows))]

    sb = pk.get("sb") if isinstance(pk.get("sb"), dict) else None
    issues, parsed = [], []
    for i, row in enumerate(rows):
        found, record, bad = _row_issues(i, row, slots, schema)
        issues += found
        issues += _geography(i, record, bad, sb, tolerance, slot_of) if sb is not None else []
        issues += _designation(i, record, bad, slot_of)
        parsed.append((record, bad))

    by_code = {}
    for i, (record, _) in enumerate(parsed):
        code = record.get("code")
        if isinstance(code, str) and code.strip():
            by_code.setdefault(code.strip().upper(), []).append(i)
    for same in by_code.values():
        if len(same) > 1:
            places = ", ".join("parks[%d]" % i for i in same)
            for i in same:
                code, name = _names(parsed[i][0])
                issues.append(Issue("parks[%d]" % i, code, name, "code", slot_of.get("code"),
                                    "is used by %d records (%s), but unit codes must be unique, ignoring case and spacing. "
                                    "Decide which record has the wrong code and correct it. None were removed" % (len(same), places)))

    if sb is None:
        issues.append(Issue("parks.json", None, None, "sb", None, "(state bounding boxes) is missing or is not an object, so state "
                            "names and map points cannot be checked, and the app cannot zoom to a state"))
    else:
        for state, box in sb.items():
            if not _box_ok(box):
                issues.append(Issue(_key("sb", state), None, None, None, None, "must be [[west, south], [east, north]] with west < east "
                                    "and south < north, inside -180..180 and -90..90, but is %s" % _show(box)))
        users = {}
        for record, bad in parsed:
            state, others = _listed(record, bad)
            for s in ([state] if state else []) + others:
                if s in PLACES and not _box(sb, s) and s not in sb and SB_ALIASES.get(s) not in sb:
                    users.setdefault(s, []).append(_names(record)[0] or "?")
        for s, units in users.items():
            shown = ", ".join(units[:5]) + ("…" if len(units) > 5 else "")
            issues.append(Issue(_key("sb", s), None, None, None, None, "has no bounding box, but %d unit(s) are in %s (%s). Add "
                                "[[west, south], [east, north]] for it to parks.json.sb" % (len(units), s, shown)))

    codes = {c for c in (_names(r)[0] for r, bad in parsed if "code" not in bad) if c}
    for key, what in (("vc", "visitor centers"), ("info", "photos and descriptions")):
        table = pk.get(key)
        if table is None:
            continue
        if not isinstance(table, dict):
            issues.append(Issue("parks.json", None, None, key, None, "(%s, keyed by unit code) must be an object, but is %s"
                                % (what, _describe(table))))
            continue
        for code in table:
            if code not in codes:
                issues.append(Issue(_key(key, code), code, None, "code", None, "holds %s for a unit that is not in parks.json parks. "
                                    "Correct the key, or add the unit. Nothing is removed automatically" % what))
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(features.ROOT), help="folder with index.html (default: this script's folder)")
    args = ap.parse_args(argv)
    data = features.load(args.root)
    report.reset()
    report.count("parks.json", len(data["parks.json"]["parks"]))
    issues = validate(data)
    locate = lambda i: ("parks.json", i.where, i.code or i.name or "", i.field or "", i.message)
    hint = "fix the listed rows in data/parks.json (see docs/park-schema.md), then rerun python3 validate_parks.py"
    if issues:
        print("FAIL: %d problem(s) in the park records" % len(issues))
        for issue in issues:
            print("  " + str(issue))
        report.finish("validate_parks", issues, [], locate, hint)
        return 1
    print("OK: %d park records match schema/park.schema.json" % len(data["parks.json"]["parks"]))
    report.finish("validate_parks", [], [], locate, hint)
    return 0


if __name__ == "__main__":
    sys.exit(main())
