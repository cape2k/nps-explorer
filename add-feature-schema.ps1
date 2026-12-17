# Adds the shared geographic feature schema, adapters, tests and notes. No app data or code changes.
param([string]$Root = $PSScriptRoot)
$ErrorActionPreference = 'Stop'
$utf8 = New-Object System.Text.UTF8Encoding($false)
foreach ($name in 'index.html', 'inline_data.py', 'requirements-test.txt') {
    if (-not (Test-Path -LiteralPath (Join-Path $Root $name))) { throw "$name not found in $Root. Nothing was changed." }
}
$files = [ordered]@{}

$files['features.py'] = @'
#!/usr/bin/env python3
"""Read existing visitor centers and trail routes as shared geographic features.

Nothing is written back. The app keeps reading its own data. See docs/features.md.
"""
import json
import re
import unicodedata
from pathlib import Path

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


def load(root=ROOT):
    html = (Path(root) / "index.html").read_text(encoding="utf-8")
    return {key: json.loads(html[a:b]) for key, (a, b) in inline_spans(html).items()}
'@

$files['schema\feature.schema.json'] = @'
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "feature.schema.json",
  "title": "Geographic feature",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "type",
    "id",
    "geometry",
    "properties"
  ],
  "properties": {
    "type": {
      "const": "Feature"
    },
    "id": {
      "type": "string",
      "pattern": "^[a-z]+(-[a-z]+)*:[A-Z]{4}:[a-z0-9]+(-[a-z0-9]+)*$",
      "description": "category:UNIT:local-id"
    },
    "geometry": {
      "type": "object",
      "required": [
        "type",
        "coordinates"
      ],
      "additionalProperties": false,
      "properties": {
        "type": {
          "enum": [
            "Point",
            "LineString",
            "MultiLineString",
            "Polygon",
            "MultiPolygon"
          ]
        },
        "coordinates": {
          "type": "array",
          "minItems": 1
        }
      }
    },
    "properties": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "name",
        "category",
        "unitCodes",
        "source"
      ],
      "properties": {
        "name": {
          "type": "string",
          "minLength": 1
        },
        "category": {
          "type": "string",
          "minLength": 1,
          "pattern": "^[a-z]+(-[a-z]+)*$",
          "description": "A key of feature-categories.json"
        },
        "unitCodes": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {
            "type": "string",
            "pattern": "^[A-Z]{4}$"
          },
          "description": "Related units. The first is the one used in id."
        },
        "source": {
          "type": "object",
          "additionalProperties": false,
          "required": [
            "name"
          ],
          "properties": {
            "name": {
              "type": "string",
              "minLength": 1
            },
            "id": {
              "type": "string",
              "minLength": 1
            },
            "url": {
              "type": "string",
              "minLength": 1,
              "pattern": "^https?://"
            },
            "retrieved": {
              "type": "string",
              "minLength": 1,
              "pattern": "^\\d{4}-\\d{2}-\\d{2}$"
            }
          }
        },
        "description": {
          "type": "string",
          "minLength": 1
        },
        "url": {
          "type": "string",
          "minLength": 1,
          "pattern": "^https?://"
        },
        "details": {
          "type": "object",
          "description": "Category-specific fields."
        }
      }
    }
  }
}
'@

$files['schema\feature-categories.json'] = @'
{
  "trail": [
    "LineString",
    "MultiLineString"
  ],
  "trailhead": [
    "Point"
  ],
  "campground": [
    "Point",
    "Polygon",
    "MultiPolygon"
  ],
  "visitor-center": [
    "Point"
  ],
  "overlook": [
    "Point"
  ],
  "attraction": [
    "Point",
    "LineString",
    "MultiLineString",
    "Polygon",
    "MultiPolygon"
  ],
  "picnic-area": [
    "Point",
    "Polygon",
    "MultiPolygon"
  ]
}
'@

$files['tests\test_features.py'] = @'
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
'@

$files['docs\features.md'] = @'
# Shared geographic features

One GeoJSON Feature shape for places inside or along NPS units. The definition is
`schema/feature.schema.json`. Coordinate rules are in `geography.md`.

## Fields
| Field | Required | Meaning |
|---|---|---|
| `id` | yes | `category:UNIT:local-id`, unique across all features |
| `geometry` | yes | See the category table. No geometry means no feature. |
| `properties.name` | yes | Name as the source gives it |
| `properties.category` | yes | A key of `schema/feature-categories.json` |
| `properties.unitCodes` | yes | One or more unit codes; the first is used in `id` |
| `properties.source` | yes | `name`, plus `id`, `url`, `retrieved` when known |
| `properties.description`, `url` | no | |
| `properties.details` | no | Category-specific fields |

## Categories
| Category | Geometry |
|---|---|
| `trail` | LineString, MultiLineString |
| `trailhead`, `visitor-center`, `overlook` | Point |
| `campground`, `picnic-area` | Point, Polygon, MultiPolygon |
| `attraction` | any supported type |

To add a category, add one entry to `feature-categories.json`.

## Identifiers
Use the source's permanent ID as the local ID when it has one (lowercased, hyphenated), and record the
original in `source.id`. Do not invent records.

## Existing data
`features.py` reads visitor centers and trail routes into this shape without changing how they are stored.
- Visitor centers have no source ID, so the local ID comes from the name. **Renaming one changes its ID.**
  A test fails if two ever produce the same ID.
- Trail routes use the local ID `route`. These are national trail routes, not hiking trails within a park.
- The retrieval date of this data is not recorded, so `source.retrieved` is left out.
'@

foreach ($name in $files.Keys) {
    $path = Join-Path $Root $name
    New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
    [System.IO.File]::WriteAllText($path, $files[$name].Replace("`r`n", "`n") + "`n", $utf8)
    Write-Host "Wrote $name"
}

$path = Join-Path $Root 'requirements-test.txt'
$req = [System.IO.File]::ReadAllText($path, $utf8)
if (-not $req.Contains('jsonschema')) {
    $nl = "`n"
    if ($req.Contains("`r`n")) { $nl = "`r`n" }
    [System.IO.File]::WriteAllText($path, $req.TrimEnd() + $nl + 'jsonschema==4.26.0' + $nl, $utf8)
    Write-Host 'Updated requirements-test.txt'
}
