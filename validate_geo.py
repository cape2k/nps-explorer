#!/usr/bin/env python3
"""Validate the geographic datasets: park boundaries, trail routes and shared geographic features.

    python validate_geo.py [--root FOLDER] [--warnings]     # the page's data and the source files
    python validate_geo.py --as trail-source FILE [FILE...] # any file, before importing it

Errors make the exit code 1. Warnings are things the import scripts already repair or that are documented
limitations; they are summarised, and listed in full with --warnings. Files are only read, never changed.
Standard library only. See docs/geography.md.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import NamedTuple

import features
import report
import validate_parks
from geometry import MIN_RING_AREA, signed_area

ERROR, WARNING = "error", "warning"

# How many array levels sit above a position, per geometry type.
DEPTH = {"Point": 0, "LineString": 1, "MultiLineString": 2, "Polygon": 2, "MultiPolygon": 3}
AREAS, LINES = ("Polygon", "MultiPolygon"), ("LineString", "MultiLineString")
WGS84_NAMES = {"EPSG:4326", "urn:ogc:def:crs:EPSG::4326", "urn:ogc:def:crs:OGC:1.3:CRS84", "urn:ogc:def:crs:OGC::CRS84"}


class Profile(NamedTuple):
    container: str     # "list" or "FeatureCollection"
    types: tuple       # geometry types this dataset may hold
    source: bool       # downloaded input, which the import scripts clean up


PROFILES = {
    "boundaries": Profile("list", AREAS, False),                 # INLINE["ne.json"]["parks"]
    "trails": Profile("FeatureCollection", LINES, False),        # INLINE["trails.json"]
    "boundary-source": Profile("FeatureCollection", AREAS, True),  # nps-boundary.json
    "trail-source": Profile("FeatureCollection", LINES, True),     # routes/*.geojson
    "features": Profile("FeatureCollection", tuple(DEPTH), False),  # schema/feature.schema.json
}


class Issue(NamedTuple):
    severity: str
    dataset: str
    where: str      # position in the dataset, such as features[12]
    feature: str    # identifier of the affected feature, or ""
    message: str

    def __str__(self):
        label = " (%s)" % self.feature if self.feature else ""
        return "%s %s%s: %s" % (self.dataset, self.where, label, self.message)


def _number(value):
    if isinstance(value, float):
        return math.isfinite(value)
    return isinstance(value, int) and not isinstance(value, bool)


def _in_nps_area(lng, lat):
    """Every NPS unit, from American Samoa to Alaska, Guam and the Virgin Islands, lies in this area."""
    return -20 <= lat <= 75 and (-180 <= lng <= -60 or 130 <= lng <= 180)


def _position_problem(p, source):
    """Why `p` is not a usable [longitude, latitude] position, or None."""
    sizes = (2, 3) if source else (2,)  # only downloaded files may carry elevation
    if not isinstance(p, list) or len(p) not in sizes or not all(_number(v) for v in p):
        return "is not a [longitude, latitude] pair of finite numbers: %s" % validate_parks._show(p)
    lng, lat = p[0], p[1]
    if _in_nps_area(lng, lat):
        return None
    if _in_nps_area(lat, lng):
        return "[%s, %s] is in latitude, longitude order; write longitude first: [%s, %s]" % (lng, lat, lat, lng)
    if not (-180 <= lng <= 180 and -90 <= lat <= 90):
        return "[%s, %s] is outside the longitude -180..180 and latitude -90..90 ranges (projected data? " \
               "export as WGS84)" % (lng, lat)
    return "[%s, %s] is outside the area that holds NPS units; check the values and their order" % (lng, lat)


def _at(path):
    return "coordinates" + "".join("[%d]" % i for i in path)


def geometry_problems(geometry, types, source=False):
    """[(severity, message)] for one geometry. Repeats of one kind of problem are counted, not listed."""
    if geometry is None:
        return [(ERROR, "geometry is missing or null. Leave the whole feature out if there is no shape")]
    if not isinstance(geometry, dict):
        return [(ERROR, "geometry must be an object, but is %s" % validate_parks._describe(geometry))]
    kind = geometry.get("type")
    if not isinstance(kind, str) or kind not in types:
        return [(ERROR, "unsupported geometry type %r; this dataset allows %s" % (kind, ", ".join(types)))]
    coordinates = geometry.get("coordinates")
    if not isinstance(coordinates, list) or not coordinates:
        return [(ERROR, "geometry has missing or empty coordinates")]

    found = {}  # problem kind -> [severity, first message, count]

    def add(key, severity, path, message):
        entry = found.setdefault(key, [severity, "%s %s" % (_at(path), message), 0])
        entry[2] += 1

    def check_path(points, path, ring, outer):
        """One line or ring: a list of positions."""
        good = True
        for i, p in enumerate(points):
            problem = _position_problem(p, source)
            if problem:
                good = False
                add("position", ERROR, path + [i], problem)
        need = 4 if ring else 2
        if len(points) < need:
            add("short", ERROR, path, "has %d position(s); a %s needs at least %d"
                % (len(points), "polygon ring" if ring else "line", need))
            return
        if not good:
            return  # closure and winding mean nothing until the positions are right
        if any(a == b for a, b in zip(points, points[1:])):
            add("repeat", WARNING, path, "repeats a position back to back")
        if not ring:
            if all(p == points[0] for p in points):
                add("flat-line", WARNING, path, "is a line with no length")
            return
        if points[0] != points[-1]:
            add("open", ERROR, path, "is a ring that is not closed (first and last positions differ)")
            return
        area = signed_area([p[:2] for p in points])
        if abs(area) < MIN_RING_AREA:
            add("flat", WARNING if source else ERROR, path, "is a ring with no area")
        elif (area < 0) == outer:
            add("winding", WARNING if source else ERROR, path, "is wound the wrong way (RFC 7946: outer rings "
                "counterclockwise, holes clockwise)")

    def walk(node, depth, path):
        if depth == 0:
            problem = _position_problem(node, source)
            if problem:
                add("position", ERROR, path, problem)
            return
        if not isinstance(node, list) or not node:
            add("nesting", ERROR, path, "must be a non-empty array for a %s" % kind)
            return
        if depth == 1:
            if not all(isinstance(p, list) and p and not isinstance(p[0], list) for p in node):
                add("nesting", ERROR, path, "is nested wrongly for a %s" % kind)
                return
            ring = kind in AREAS
            check_path(node, path, ring, ring and path[-1] == 0)
            return
        for i, child in enumerate(node):
            walk(child, depth - 1, path + [i])

    walk(coordinates, DEPTH[kind], [])
    return [(severity, message + (" (and %d more like this)" % (count - 1) if count > 1 else ""))
            for severity, message, count in found.values()]


# ---------- shared feature schema ----------

def _schema_problems(value, schema, path=""):
    """[(path, message)]. schema/feature.schema.json stays the only copy of the rules."""
    for key in schema:
        if key not in validate_parks._ANNOTATIONS | validate_parks._KEYWORDS | {"const"}:
            raise validate_parks.SchemaError("validate_geo.py does not check the schema keyword %r" % key)
    if "const" in schema:
        return [] if value == schema["const"] else [(path, "must be %r" % schema["const"])]
    if schema.get("type") != "object":
        leaf = {k: v for k, v in schema.items() if k not in ("items", "pattern")}
        out = [(path, m) for _, m in validate_parks.value_problems(value, leaf)]
        # JSON Schema patterns match anywhere in the text (^https?:// is only a prefix)
        if "pattern" in schema and isinstance(value, str) and not re.search(schema["pattern"], value):
            out.append((path, "%s does not match the required pattern %s" % (validate_parks._show(value), schema["pattern"])))
        if isinstance(value, list) and "items" in schema:
            for i, item in enumerate(value):
                out += _schema_problems(item, schema["items"], "%s[%d]" % (path, i))
        return out
    if not isinstance(value, dict):
        return [(path, "must be an object, but is %s" % validate_parks._describe(value))]
    out, known = [], schema.get("properties", {})
    prefix = path + "." if path else ""
    out += [(prefix + k, "is required but missing") for k in schema.get("required", []) if k not in value]
    for key, item in value.items():
        if key in known:
            out += _schema_problems(item, known[key], prefix + key)
        elif schema.get("additionalProperties") is False:
            out.append((prefix + key, "is not a field of the shared feature schema"))
    return out


def feature_problems(item, unit_codes):
    """[(severity, message)] for one shared geographic feature."""
    if not isinstance(item, dict):
        return [(ERROR, "feature must be an object")]
    schema = features.read_schema("feature.schema.json")
    # geometry has its own, more detailed checks
    found = [(ERROR, "%s %s" % (p or "feature", m))
             for p, m in _schema_problems(item, schema) if not (p == "geometry" or p.startswith("geometry."))]
    geometry = item.get("geometry")
    found += geometry_problems(geometry, PROFILES["features"].types)
    if isinstance(geometry, dict):
        found += [(ERROR, "geometry.%s is not allowed" % k) for k in geometry if k not in ("type", "coordinates")]

    properties = item.get("properties")
    if not isinstance(properties, dict):
        return found
    category, codes = properties.get("category"), properties.get("unitCodes")
    if isinstance(category, str):
        allowed = features.read_schema("feature-categories.json").get(category)
        kind = geometry.get("type") if isinstance(geometry, dict) else None
        if allowed is None:
            found.append((ERROR, "unregistered category %s" % category))
        elif isinstance(kind, str) and kind in DEPTH and kind not in allowed:
            found.append((ERROR, "%s cannot be a %s" % (category, kind)))
    if isinstance(codes, list) and codes and all(isinstance(c, str) for c in codes):
        found += [(ERROR, "unknown unit %s" % c) for c in codes if c not in unit_codes]
        if isinstance(category, str) and isinstance(item.get("id"), str) \
                and not item["id"].startswith("%s:%s:" % (category, codes[0])):
            found.append((ERROR, "id does not match category and first unit"))
    return found


# ---------- collections ----------

def _label(item):
    if not isinstance(item, dict):
        return ""
    props = item.get("properties") if isinstance(item.get("properties"), dict) else {}
    if isinstance(item.get("id"), str):
        return item["id"]
    parts = ["id=%s" % item["id"]] if "id" in item else []
    parts += ["%s=%s" % (k, props[k]) for k in ("c", "UNIT_CODE", "OBJECTID", "name", "n") if k in props]
    return ", ".join(parts[:3])


def _identifiers(item, profile):
    """(name, value) pairs that must be unique within the dataset."""
    if "id" in item and isinstance(item["id"], (str, int, float)) and not isinstance(item["id"], bool):
        yield "id", str(item["id"])
    props = item.get("properties")
    if not isinstance(props, dict):
        return
    keys = {"boundaries": ("c",), "trails": ("c",), "trail-source": ("GlobalID",)}.get(profile, ())
    for key in keys:  # boundary-source repeats UNIT_CODE on purpose: one unit can have several parts
        if isinstance(props.get(key), str):
            yield "properties." + key, props[key]


def _app_properties(props, profile, unit_names):
    """Boundaries hold exactly c and n; trail routes exactly c."""
    wanted = ("c", "n") if profile == "boundaries" else ("c",)
    out = []
    for key in wanted:
        value = props.get(key)
        if not isinstance(value, str) or not value.strip():
            out.append((ERROR, "properties.%s must be a non-empty string, but is %s"
                        % (key, "missing" if key not in props else validate_parks._describe(value))))
    out += [(ERROR, "properties.%s is not used by this dataset, whose features hold only %s" % (k, ", ".join(wanted)))
            for k in props if k not in wanted]
    code = props.get("c")
    if isinstance(code, str) and code.strip() and unit_names is not None:
        if code not in unit_names:
            out.append((ERROR, "properties.c %r is not a unit in parks.json" % code))
        elif "n" in wanted and isinstance(props.get("n"), str) and props["n"] != unit_names[code]:
            out.append((WARNING, "properties.n %r differs from the unit name %r" % (props["n"], unit_names[code])))
    return out


def _source_properties(props, profile):
    if profile != "boundary-source":
        return []
    return [(ERROR, "properties.%s must be a non-empty string" % k) for k in ("UNIT_CODE", "UNIT_NAME")
            if not (isinstance(props.get(k), str) and props[k].strip())]


def _consistency(items):
    """Downloaded files: every feature should carry the same fields, each with one type."""
    dicts = [(i, f) for i, f in items if isinstance(f.get("properties"), dict)]
    counts, types = {}, {}
    for _, f in dicts:
        for key, value in f["properties"].items():
            counts[key] = counts.get(key, 0) + 1
            if value is not None:
                name = "number" if _number(value) else type(value).__name__
                types.setdefault(key, {}).setdefault(name, 0)
                types[key][name] += 1
    common = {k for k, n in counts.items() if n * 2 > len(dicts)}
    for i, f in dicts:
        props = f["properties"]
        for key in sorted(common - set(props)):
            yield i, f, "properties.%s is missing, though most features have it" % key
        for key, value in props.items():
            seen = types.get(key, {})
            if value is None or len(seen) < 2:
                continue
            name = "number" if _number(value) else type(value).__name__
            usual = max(seen, key=seen.get)
            if name != usual:
                yield i, f, "properties.%s is %s, but most features have %s" % (key, name, usual)


def _detail_types(items):
    """Shared features: a field in details keeps one type within a category."""
    seen = {}
    for i, f in items:
        props = f.get("properties")
        if not isinstance(props, dict) or not isinstance(props.get("details"), dict):
            continue
        for key, value in props["details"].items():
            name = "number" if _number(value) else type(value).__name__
            first = seen.setdefault((str(props.get("category")), key), (name, i))
            if name != first[0]:
                yield i, f, "properties.details.%s is %s, but features[%d] in the same category has %s" \
                    % (key, name, first[1], first[0])


def validate_collection(doc, profile, dataset=None, unit_names=None):
    """Every problem in one dataset, as a list of Issue. `unit_names` is {unit code: name}. Nothing is changed."""
    rules, dataset = PROFILES[profile], dataset or profile
    issues = []

    def add(severity, i, item, message):
        where = "features[%d]" % i if i is not None else "(whole dataset)"
        issues.append(Issue(severity, dataset, where, _label(item), message))

    rows = doc
    if rules.container == "FeatureCollection":
        # shared features have no stored file, so a plain list of them is accepted too
        if not (profile == "features" and isinstance(doc, list)):
            if not isinstance(doc, dict) or doc.get("type") != "FeatureCollection":
                add(ERROR, None, None, "must be a GeoJSON object with \"type\": \"FeatureCollection\"")
                return issues
            crs = doc.get("crs")
            if crs is not None:
                try:
                    name = crs["properties"]["name"]
                except (KeyError, TypeError):
                    name = None
                if name not in WGS84_NAMES:
                    add(ERROR, None, None, "declares a coordinate system other than WGS84: %s" % validate_parks._show(crs))
            rows = doc.get("features")
    if not isinstance(rows, list) or not rows:
        add(ERROR, None, None, "needs a non-empty array of features")
        return issues
    report.count(dataset, len(rows))

    items, seen = [], {}
    for i, item in enumerate(rows):
        if not isinstance(item, dict) or item.get("type") != "Feature":
            add(ERROR, i, item, "is not a GeoJSON Feature (\"type\": \"Feature\")")
            continue
        items.append((i, item))
        if "id" in item and (isinstance(item["id"], bool) or not isinstance(item["id"], (str, int, float))):
            add(ERROR, i, item, "id must be a string or a number")
        for key in _identifiers(item, profile):
            seen.setdefault(key, []).append((i, item))

        if profile == "features":
            found = feature_problems(item, unit_names or {})
        else:
            found = (geometry_problems(item["geometry"], rules.types, rules.source) if "geometry" in item
                     else [(ERROR, "has no geometry member")])
            props = item.get("properties")
            if not isinstance(props, dict):
                found.append((ERROR, "properties must be an object"))
            elif rules.source:
                found += _source_properties(props, profile)
            else:
                found += _app_properties(props, profile, unit_names)
        for severity, message in found:
            add(severity, i, item, message)

    for (name, value), where in seen.items():
        if len(where) > 1:
            places = ", ".join("features[%d]" % i for i, _ in where[:5]) + (", ..." if len(where) > 5 else "")
            for i, item in where:
                add(ERROR, i, item, "duplicate %s %r, shared by %s" % (name, value, places))

    if rules.source:
        for i, item, message in _consistency(items):
            add(WARNING, i, item, message)
    elif profile == "features":
        for i, item, message in _detail_types(items):
            add(ERROR, i, item, message)
    return issues


# ---------- the repository's datasets ----------

def _unit_names(data):
    rows = (data.get("parks.json") or {}).get("parks") or []
    return {r[0]: r[1] for r in rows if isinstance(r, list) and len(r) > 1 and isinstance(r[0], str)}


def validate_page(data):
    """The data the app uses (already parsed from index.html): boundaries, trail routes and shared features."""
    names = _unit_names(data)
    ne = data.get("ne.json")
    issues = validate_collection(ne.get("parks") if isinstance(ne, dict) else None, "boundaries", unit_names=names)
    if "trails.json" in data:
        issues += validate_collection(data["trails.json"], "trails", unit_names=names)
    shared = []
    for label, read in (("visitor centers", features.visitor_centers), ("trail routes", features.trail_routes)):
        try:
            shared += list(read(data))
        except (KeyError, TypeError, ValueError, AttributeError, IndexError) as e:
            issues.append(Issue(ERROR, "features", "(whole dataset)", "",
                                "cannot read the %s as shared features: %r" % (label, e)))
    if shared:
        issues += validate_collection(shared, "features", unit_names=names)
    return issues


def validate_file(path, profile, unit_names=None):
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        return [Issue(ERROR, Path(path).name, "(whole dataset)", "", "cannot be read as JSON: %s" % e)]
    return validate_collection(doc, profile, Path(path).name, unit_names)


def source_files(root):
    root = Path(root)
    if (root / "nps-boundary.json").is_file():
        yield root / "nps-boundary.json", "boundary-source"
    for path in sorted((root / "routes").glob("*.*json")):
        yield path, "trail-source"


def _report(issues, list_warnings, limit=50):
    errors = [i for i in issues if i.severity == ERROR]
    warnings = [i for i in issues if i.severity == WARNING]
    for issue in errors[:limit]:
        print("ERROR   %s" % str(issue))
    if len(errors) > limit:
        print("... and %d more errors" % (len(errors) - limit))
    if list_warnings:
        for issue in warnings:
            print("WARNING %s" % str(issue))
    else:
        kinds = {}
        for i in warnings:  # group messages that differ only in positions and values
            text = re.sub(r"^coordinates(\[\d+\])* | \(and \d+ more like this\)$|'[^']*'", "", i.message)
            kinds.setdefault((i.dataset, text), []).append(i)
        for (dataset, text), found in kinds.items():
            print("WARNING %s: %d feature(s): %s; first: %s %s" % (dataset, len(found), text.strip(),
                                                                  found[0].where, found[0].feature))
    print("%s: %d error(s), %d warning(s)" % ("FAIL" if errors else "OK", len(errors), len(warnings)))
    report.finish("validate_geo", errors, warnings, lambda i: (i.dataset, i.where, i.feature, "", i.message),
                  "fix the listed features (see docs/geography.md); source files are replaced with add_boundaries.py / add_trails.py, then rerun python3 validate_geo.py")
    return 1 if errors else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*", help="GeoJSON files to check instead of the repository's data")
    ap.add_argument("--as", dest="profile", choices=sorted(PROFILES), help="what the files hold")
    ap.add_argument("--root", default=str(features.ROOT), help="folder with index.html (default: this script's folder)")
    ap.add_argument("--warnings", action="store_true", help="list every warning")
    a = ap.parse_args(argv)
    if bool(a.files) != bool(a.profile):
        ap.error("give both FILE and --as, or neither")
    report.reset()
    data = features.load(a.root)
    names = _unit_names(data)
    if a.files:
        issues = [i for f in a.files for i in validate_file(f, a.profile, names)]
    else:
        issues = validate_page(data)
        for path, profile in source_files(a.root):
            issues += validate_file(path, profile, names)
    return _report(issues, a.warnings)


if __name__ == "__main__":
    sys.exit(main())
