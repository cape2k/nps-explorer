#!/usr/bin/env python3
"""Check that the datasets agree about parks: boundaries, visitor information, visitor centers, trails and
shared geographic features, all joined on the NPS unit code.

    python validate_links.py [--root FOLDER] [--warnings]
    python validate_links.py --features FILE [FILE...]     # shared geographic features from a file

Errors are broken references in the data the app uses and make the exit code 1. Warnings are unmatched or
doubtful records that need a person to decide. Nothing is deleted or corrected: files are only read.
Standard library only. See docs/identifiers.md.

Kinds of problem
    orphaned            a record points to a unit that is not in parks.json
    missing-reference   a record names no unit at all
    invalid-reference   the value is not a unit code (schema/park.schema.json), or cannot be read
    duplicate           one identifier or relationship is used twice
    conflict            two sources disagree about which unit a record belongs to, or where it is
    unmatched           a unit has no related record, or a source file and the page differ
"""
import argparse
import json
import re
import sys
from pathlib import Path
from typing import NamedTuple

import features
import report
import validate_parks
from inline_data import inline_spans, read_text

ERROR, WARNING = "error", "warning"
APP_TABLES = ("TRL", "TRLBL", "NST", "NGT", "ZM")  # tables in app.js keyed by unit code


class Issue(NamedTuple):
    severity: str
    kind: str
    dataset: str
    where: str     # position in the dataset
    code: str      # the unit code concerned, or ""
    message: str   # what is wrong; records with the same text are summarised together

    def __str__(self):
        unit = " %s" % self.code if self.code else ""
        return "[%s] %s %s%s: %s" % (self.kind, self.dataset, self.where, unit, self.message)


def _dict(value):
    return value if isinstance(value, dict) else {}


def _list(value):
    return value if isinstance(value, list) else []


class Parks:
    """The unit records every reference is checked against."""

    def __init__(self, data):
        schema = features.read_schema("park.schema.json")
        self.pattern = schema["properties"]["code"]["pattern"]
        self.rows = {}
        self.issues = []
        seen = {}
        for i, row in enumerate(_list(_dict(data.get("parks.json")).get("parks"))):
            code = row[0] if isinstance(row, list) and row else None
            where = "parks[%d]" % i
            if code is None or code == "":
                self.add(ERROR, "missing-reference", "parks", where, "", "unit record has no code")
                continue
            if not self.well_formed(code):
                self.add(ERROR, "invalid-reference", "parks", where, "", "%r is not a unit code" % (code,))
            if isinstance(code, str):
                seen.setdefault(code.strip().upper(), []).append(where)
                self.rows.setdefault(code, row)
        for code, places in seen.items():
            if len(places) > 1:
                self.add(ERROR, "duplicate", "parks", ", ".join(places), code, "unit code is used by more than one record")
        if not self.rows:
            self.add(ERROR, "invalid-reference", "parks", "parks.json.parks", "", "no unit records to check against")

    def add(self, severity, kind, dataset, where, code, message):
        self.issues.append(Issue(severity, kind, dataset, where, code, message))

    def well_formed(self, code):
        return isinstance(code, str) and re.fullmatch(self.pattern, code) is not None

    def name(self, code):
        row = self.rows.get(code) or []
        return row[1] if len(row) > 1 else None

    def by_name(self, name):
        return [c for c in self.rows if isinstance(name, str) and self.name(c) == name]

    def reference(self, code, dataset, where, severity=ERROR):
        """True when `code` points to a unit. Otherwise report why. The value is never normalised."""
        if code is None or code == "":
            self.add(severity, "missing-reference", dataset, where, "", "record names no unit")
        elif code in self.rows and self.well_formed(code):
            return True
        elif not self.well_formed(code):
            near = code.strip().upper() if isinstance(code, str) else None
            hint = " (did you mean %s? Not changed)" % near if near in self.rows else ""
            self.add(severity, "invalid-reference", dataset, where, "", "%r is not a unit code%s" % (code, hint))
        else:
            self.add(severity, "orphaned", dataset, where, code, "no unit has this code")
        return False

    def unmatched(self, dataset, linked, message, among=None):
        for code in sorted(set(self.rows if among is None else among) - set(linked)):
            self.add(WARNING, "unmatched", dataset, "parks.json", code, message)


def _positions(node):
    if isinstance(node, list) and len(node) >= 2 and all(isinstance(v, (int, float)) for v in node[:2]):
        yield node
    else:
        for child in _list(node):
            yield from _positions(child)


# ---------- each relationship ----------

def _geojson_links(parks, items, dataset):
    """Boundaries and routes: {code: first feature that claims it}. One per unit."""
    linked = {}
    for i, item in enumerate(items):
        where = "features[%d]" % i
        props = _dict(_dict(item).get("properties"))
        code = props.get("c")
        if not parks.reference(code, dataset, where):
            continue
        if code in linked:
            parks.add(ERROR, "duplicate", dataset, "%s, %s" % (linked[code][0], where), code,
                      "the unit has more than one record")
        else:
            linked[code] = (where, item)
    return linked


def _boundaries(parks, data):
    linked = _geojson_links(parks, _list(_dict(data.get("ne.json")).get("parks")), "boundaries")
    for code, (where, item) in linked.items():
        name = _dict(item.get("properties")).get("n")
        others = [c for c in parks.by_name(name) if c != code]
        if others and name != parks.name(code):
            parks.add(ERROR, "conflict", "boundaries", where, code,
                      "boundary is named %r, which is unit %s" % (name, ", ".join(others)))
        row, points = parks.rows[code], list(_positions(_dict(item.get("geometry")).get("coordinates")))
        if points and len(row) > 3 and all(isinstance(v, (int, float)) for v in row[2:4]):
            box = [[min(p[0] for p in points), min(p[1] for p in points)],
                   [max(p[0] for p in points), max(p[1] for p in points)]]
            if validate_parks._gap(box, row[2], row[3]) > validate_parks.BOX_TOLERANCE:
                parks.add(WARNING, "conflict", "boundaries", where, code,
                          "the unit's map point lies outside the area of its boundary")
    parks.unmatched("boundaries", linked, "unit has no boundary")
    return linked


def _keyed(parks, data, entry, key, dataset):
    """Tables keyed by unit code, such as parks.json.vc. Returns {code: value} for the valid keys."""
    holder = _dict(data.get(entry))
    table = holder.get(key)
    if not isinstance(table, dict):
        if table is not None or entry == "parks.json":
            parks.add(ERROR, "invalid-reference", dataset, "%s.%s" % (entry, key), "", "is not an object keyed by unit code")
        return None
    return {code: value for code, value in table.items()
            if parks.reference(code, dataset, "%s.%s[%r]" % (entry, key, code))}


def _visitor_centers(parks, data):
    table = _keyed(parks, data, "parks.json", "vc", "visitor-centers")
    if table is None:
        return None
    boxes = _dict(_dict(data.get("parks.json")).get("sb"))
    for code, centers in table.items():
        row, seen = parks.rows[code], {}
        states = [s for s in row[6:7] + _list(row[7] if len(row) > 7 else None) if isinstance(s, str)]
        areas = [validate_parks._box(boxes, s) for s in states]
        for i, center in enumerate(_list(centers)):
            where = "vc[%r][%d]" % (code, i)
            if not (isinstance(center, list) and len(center) > 2 and isinstance(center[0], str)
                    and all(isinstance(v, (int, float)) for v in center[1:3])):
                parks.add(ERROR, "invalid-reference", "visitor-centers", where, code, "record cannot be read")
                continue
            name, lng, lat = center[:3]
            key = (features.slug(name), round(lng, 3), round(lat, 3))
            if key in seen:
                parks.add(ERROR, "duplicate", "visitor-centers", "%s, %s" % (seen[key], where), code,
                          "the same center (name and position) is listed twice")
            seen.setdefault(key, where)
            if areas and all(areas) and min(validate_parks._gap(a, lng, lat) for a in areas) > validate_parks.BOX_TOLERANCE:
                parks.add(WARNING, "conflict", "visitor-centers", where, code,
                          "center lies outside the states listed for its unit (%s)" % ", ".join(states))
    linked = [code for code, centers in table.items() if centers]
    parks.unmatched("visitor-centers", linked, "unit has no visitor center")
    return linked


def _app_tables(parks, app):
    """The trail, label and zoom tables in app.js. Returns the codes of the trail units."""
    keys = {}
    for name in APP_TABLES:
        body = re.search(r"\b%s=\{([^}]*)\}" % name, app)
        if not body:
            parks.add(ERROR, "invalid-reference", "app.js", name, "", "table cannot be read")
            continue
        found = re.findall(r'(?:^|,)\s*"?(\w+)"?\s*:', body.group(1))
        keys[name] = set(found)
        for code in sorted(set(found)):
            parks.reference(code, "app.js", name)
            if found.count(code) > 1:
                parks.add(ERROR, "duplicate", "app.js", name, code, "key appears more than once in the table")
    trails = keys.get("TRL", set())
    for name in ("NST", "NGT"):
        for code in sorted(keys.get(name, set()) - trails):
            parks.add(ERROR, "conflict", "app.js", name, code, "has a trail type but is not a trail in TRL")
    for code in sorted(keys.get("NST", set()) & keys.get("NGT", set())):
        parks.add(ERROR, "conflict", "app.js", "NST, NGT", code, "is typed both scenic and geologic")
    return trails


def _routes(parks, data, trails):
    collection = _dict(data.get("trails.json"))
    linked = _geojson_links(parks, _list(collection.get("features")), "trail-routes")
    for code, (where, _) in linked.items():
        if code not in trails:
            parks.add(ERROR, "conflict", "trail-routes", where, code, "has a route but is not a trail in app.js TRL")
    parks.unmatched("trail-routes", linked, "trail unit has no route", among=trails & set(parks.rows))
    return linked


def _derived_features(data, parks):
    """The existing data as shared features. Records of unknown units are already reported, so skip them."""
    pk = _dict(data.get("parks.json"))
    vc = {c: rows for c, rows in _dict(pk.get("vc")).items() if c in parks.rows}
    routes = [f for f in _list(_dict(data.get("trails.json")).get("features"))
              if isinstance(_dict(_dict(f).get("properties")).get("c"), str) and f["properties"]["c"] in parks.rows]
    safe = {"parks.json": {"vc": vc, "parks": list(parks.rows.values())}, "trails.json": {"features": routes}}
    out = []
    for read in (features.visitor_centers, features.trail_routes):
        try:
            out += list(read(safe))
        except (KeyError, TypeError, ValueError, AttributeError, IndexError) as e:
            parks.add(ERROR, "invalid-reference", "features", read.__name__, "", "records cannot be read: %r" % e)
    return out


def _feature_links(parks, items, dataset="features"):
    """Shared features (schema/feature.schema.json) against their parks."""
    seen = {}
    for i, item in enumerate(items):
        item = _dict(item)
        ident, props = item.get("id"), _dict(item.get("properties"))
        where = "features[%d]" % i + (" (%s)" % ident if isinstance(ident, str) else "")
        if isinstance(ident, str) and ident:
            seen.setdefault(ident, []).append(where)
        else:
            parks.add(ERROR, "invalid-reference", dataset, where, "", "feature has no id")
        codes = props.get("unitCodes")
        if not isinstance(codes, list) or not codes:
            parks.add(ERROR, "missing-reference", dataset, where, "", "unitCodes names no unit")
            continue
        for n, code in enumerate(codes):
            if code in codes[:n]:
                parks.add(ERROR, "duplicate", dataset, where, str(code), "unit is listed twice in unitCodes")
            else:
                parks.reference(code, dataset, where)
        parts = ident.split(":") if isinstance(ident, str) else []
        if len(parts) == 3 and parts[1] != codes[0]:
            parks.add(ERROR, "conflict", dataset, where, str(codes[0]),
                      "id belongs to unit %s but the first of unitCodes differs" % parts[1])
    for places in seen.values():
        if len(places) > 1:
            parks.add(ERROR, "duplicate", dataset, ", ".join(places), "", "features share one id")


# ---------- source files ----------

def _read_json(parks, path, dataset):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        parks.add(ERROR, "invalid-reference", dataset, Path(path).name, "", "cannot be read as JSON: %s" % e)
        return None


def _boundary_source(parks, root, boundaries):
    path = Path(root) / "nps-boundary.json"
    if not path.is_file():
        return
    doc = _read_json(parks, path, path.name)
    if doc is None:
        return
    found = set()
    for i, item in enumerate(_list(_dict(doc).get("features"))):
        props = _dict(_dict(item).get("properties"))
        code, name, where = props.get("UNIT_CODE"), props.get("UNIT_NAME"), "features[%d]" % i
        others = [c for c in parks.by_name(name) if c != code]
        if others:  # several parts of one unit may differ in name, but not carry another unit's name
            parks.add(WARNING, "conflict", path.name, where, str(code),
                      "is named %r, which is unit %s. Not remapped" % (name, ", ".join(others)))
        if parks.reference(code, path.name, where, severity=WARNING):
            found.add(code)
    parks.unmatched(path.name, boundaries, "source has a boundary that the page does not", among=found)
    parks.unmatched(path.name, found, "page boundary is not in the source file", among=set(boundaries))


def _route_files(parks, root, routes, trails):
    files = {}
    for path in sorted((Path(root) / "routes").glob("*.*json")):
        stem = re.match(r"[A-Za-z]+", path.name)
        code = stem.group(0).upper() if stem else ""  # add_trails.py reads the code from the name, in any case
        doc = _read_json(parks, path, "routes")
        if doc is None:
            continue
        items = _list(_dict(doc).get("features"))
        named = {_dict(_dict(f).get("properties")).get("c") for f in items}
        if not parks.reference(code, "routes", path.name, severity=WARNING):
            continue
        if code not in trails:
            parks.add(WARNING, "conflict", "routes", path.name, code, "has a route file but is not a trail in app.js TRL")
        if code in files:
            parks.add(WARNING, "duplicate", "routes", "%s, %s" % (files[code], path.name), code,
                      "more than one route file; add_trails.py merges them")
        files.setdefault(code, path.name)
        for i, item in enumerate(items):
            props = _dict(_dict(item).get("properties"))
            for key in ("c", "UNITCODE"):
                value = props.get(key)
                if value not in (None, "") and value != code:
                    parks.add(ERROR, "conflict", "routes", "%s features[%d]" % (path.name, i), code,
                              "properties.%s is %r but the file name says %s" % (key, value, code))
        if None not in named:
            files.update((c, path.name) for c in named if c in parks.rows)
    if (Path(root) / "routes").is_dir():
        parks.unmatched("routes", routes, "route file has not been embedded in the page", among=set(files))
        parks.unmatched("routes", files, "page route has no file in routes/", among=set(routes))


# ---------- the whole repository ----------

def validate(data, app):
    """Every relationship in the page's data and app.js, as a list of Issue. Nothing is changed."""
    return _validate(data, app)[0].issues


def _validate(data, app):
    parks = Parks(data)
    trails = _app_tables(parks, app)
    linked = {"boundaries": _boundaries(parks, data), "visitor-centers": _visitor_centers(parks, data)}
    visit = _keyed(parks, data, "visit.json", "parks", "visitor-information") if "visit.json" in data else None
    if visit is not None:
        parks.unmatched("visitor-information", visit, "unit has no visitor information")
    linked["visitor-information"] = visit
    info = _keyed(parks, data, "parks.json", "info", "photos") if "info" in _dict(data.get("parks.json")) else None
    if info is not None:
        parks.unmatched("photos", info, "unit has no photo and description")
    linked["trail-routes"] = _routes(parks, data, trails) if "trails.json" in data else {}
    _feature_links(parks, _derived_features(data, parks))
    return parks, linked, trails


def duplicate_keys(html):
    """Keys written twice in one object. json.loads would silently keep only the last one."""
    repeated = {}

    def collect(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                repeated.setdefault(id(out), (out, []))[1].append(key)
            out[key] = value
        return out

    decoder, issues = json.JSONDecoder(object_pairs_hook=collect), []
    for entry, (a, b) in inline_spans(html).items():
        repeated.clear()
        stack = [(entry, decoder.decode(html[a:b]))]
        while stack:
            path, value = stack.pop()
            for key in repeated.get(id(value), (None, []))[1]:
                code = key if re.fullmatch("[A-Z]{4}", key) else ""
                issues.append(Issue(ERROR, "duplicate", "index.html", path, code, "key %r is written twice" % key))
            children = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else []
            stack += [("%s[%r]" % (path, k), v) for k, v in children if isinstance(v, (dict, list))]
    return issues


def validate_repository(root):
    """(issues, coverage lines) for the page, app.js and the source files under `root`."""
    root = Path(root)
    report.reset()
    html = read_text(root / "index.html")
    parks, linked, trails = _validate(features.load(root), read_text(root / "app.js"))
    _boundary_source(parks, root, linked["boundaries"])
    _route_files(parks, root, linked["trail-routes"], trails)
    total = len(parks.rows)
    for name, found in linked.items():
        if found is not None:
            report.count(name, len(found))
    coverage = ["%s: %d of %d units" % (name, len(found), total)
                for name, found in linked.items() if found is not None and name != "trail-routes"]
    coverage.append("trail-routes: %d of %d trail units" % (len(linked["trail-routes"]), len(trails)))
    return duplicate_keys(html) + parks.issues, coverage


def validate_feature_file(path, parks):
    doc = _read_json(parks, path, Path(path).name)
    if doc is None:
        return
    items = doc.get("features") if isinstance(doc, dict) else doc
    if not isinstance(items, list) or not items:
        parks.add(ERROR, "invalid-reference", Path(path).name, "(file)", "", "holds no features")
        return
    _feature_links(parks, items, Path(path).name)


def _report(issues, coverage, list_warnings):
    errors = [i for i in issues if i.severity == ERROR]
    warnings = [i for i in issues if i.severity == WARNING]
    for line in coverage:
        print("linked  %s" % line)
    for issue in errors:
        print("ERROR   %s" % str(issue))
    if list_warnings:
        for issue in warnings:
            print("WARNING %s" % str(issue))
    else:
        groups = {}
        for i in warnings:
            text = re.sub(r"'[^']*'|\"[^\"]*\"| \([^)]*\)$", "...", i.message)
            groups.setdefault((i.kind, i.dataset, text), []).append(i.code or i.where)
        for (kind, dataset, text), who in groups.items():
            more = ", ... (--warnings lists all)" if len(who) > 8 else ""
            print("WARNING [%s] %s: %d x %s: %s%s" % (kind, dataset, len(who), text, ", ".join(who[:8]), more))
    print("%s: %d error(s), %d warning(s)" % ("FAIL" if errors else "OK", len(errors), len(warnings)))
    # records examined = records that linked + records with an error (a record that fails to link is not in `linked`)
    bad = {(i.dataset, i.where) for i in errors}
    report.finish("validate_links", errors, warnings, lambda i: (i.dataset, i.where, i.code, "", i.message),
                  "fix the listed records so their unit codes exist (see docs/identifiers.md), then rerun python3 validate_links.py",
                  checked=sum(report.CHECKED.values()) + len(bad))
    return 1 if errors else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(features.ROOT), help="folder with index.html (default: this script's folder)")
    ap.add_argument("--features", nargs="+", metavar="FILE", help="check these shared feature files against the parks")
    ap.add_argument("--warnings", action="store_true", help="list every warning")
    a = ap.parse_args(argv)
    if a.features:
        parks = Parks(features.load(a.root))
        for path in a.features:
            validate_feature_file(path, parks)
        return _report(parks.issues, [], a.warnings)
    issues, coverage = validate_repository(a.root)
    return _report(issues, coverage, a.warnings)


if __name__ == "__main__":
    sys.exit(main())
