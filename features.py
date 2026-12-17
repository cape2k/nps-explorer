#!/usr/bin/env python3
"""Read existing visitor centers and trail routes as shared geographic features.

Nothing is written back. The app keeps reading its own data. See docs/features.md.
"""
import json
import re
import unicodedata
from pathlib import Path

from geometry import signed_area
from inline_data import inline_spans

ROOT = Path(__file__).resolve().parent
SOURCE = "National Park Service"


def slug(text):
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def feature(category, codes, local_id, name, geometry, source, **optional):
    """Build one feature. Empty optional values are left out."""
    properties = {"name": name, "category": category, "unitCodes": list(codes), "source": source}
    properties.update({k: v for k, v in optional.items() if v not in (None, "", [], {})})
    return {"type": "Feature", "id": "%s:%s:%s" % (category, codes[0], local_id),
            "geometry": geometry, "properties": properties}


def visitor_centers(data):
    fields = {"r": "directions", "p": "phone", "e": "email", "a": "amenities", "s": "stampNote"}
    for code, rows in data["parks.json"]["vc"].items():
        for name, lng, lat, city, hours, stamp, extra in rows:
            details = {new: extra[old] for old, new in fields.items() if extra.get(old)}
            details.update({k: v for k, v in (("city", city), ("hoursText", hours)) if v})
            details["passportStamp"] = bool(stamp)
            url = extra.get("u", "")
            yield feature("visitor-center", [code], slug(name), name,
                          {"type": "Point", "coordinates": [lng, lat]}, {"name": SOURCE},
                          description=extra.get("d"), url=url if re.match("https?://", url) else None,
                          details=details)


def trail_routes(data):
    names = {p[0]: p[1] for p in data["parks.json"]["parks"]}
    for f in data.get("trails.json", {}).get("features", []):
        code = f["properties"]["c"]
        yield feature("trail", [code], "route", names[code], f["geometry"], {"name": SOURCE})


def read_schema(name):
    return json.loads((ROOT / "schema" / name).read_text(encoding="utf-8"))


def park_records(data):
    """Parks as canonical records (schema/park.schema.json), mapped from the positional arrays."""
    fields = {v["x-legacyIndex"]: k for k, v in read_schema("park.schema.json")["properties"].items()}
    for row in data["parks.json"]["parks"]:
        yield {fields[i]: value for i, value in enumerate(row)}


def problems(item, unit_codes):
    """Every reason a feature does not fit the shared conventions. An empty list means it does."""
    from jsonschema import Draft202012Validator  # a test dependency, so imported only when validating

    found = [e.message for e in Draft202012Validator(read_schema("feature.schema.json")).iter_errors(item)]
    if found:
        return found
    properties, geometry = item["properties"], item["geometry"]
    category, codes = properties["category"], properties["unitCodes"]
    allowed = read_schema("feature-categories.json").get(category)
    if allowed is None:
        found.append("unregistered category " + category)
    elif geometry["type"] not in allowed:
        found.append("%s cannot be a %s" % (category, geometry["type"]))
    found += ["unknown unit " + c for c in codes if c not in unit_codes]
    if not item["id"].startswith("%s:%s:" % (category, codes[0])):
        found.append("id does not match category and first unit")
    c = geometry["coordinates"]
    polygons = {"Polygon": [c], "MultiPolygon": c}.get(geometry["type"], [])
    for polygon in polygons:
        for i, ring in enumerate(polygon):
            area = signed_area(ring)
            if ring[0] != ring[-1]:
                found.append("ring is not closed")
            elif (area < 0) if i == 0 else (area > 0):
                found.append("ring is wound the wrong way")
    return found


def load(root=ROOT):
    html = (Path(root) / "index.html").read_text(encoding="utf-8")
    return {key: json.loads(html[a:b]) for key, (a, b) in inline_spans(html).items()}
