#!/usr/bin/env python3
"""Read existing visitor centers and trail routes as shared geographic features.

Nothing is written back. The app keeps reading its own data. See docs/features.md.
"""
import json
import re
import unicodedata
from pathlib import Path

from inline_data import inline_spans, page_data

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
    from validate_geo import ERROR, feature_problems  # imported here: validate_geo imports this module

    return [message for severity, message in feature_problems(item, unit_codes) if severity == ERROR]


def load(root=ROOT):
    html = (Path(root) / "index.html").read_text(encoding="utf-8")
    return page_data(html, str(root))
