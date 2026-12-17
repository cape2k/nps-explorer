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

## Validating
`features.problems(feature, unit_codes)` returns every problem found in one feature: schema, coordinate ranges and
order, registered category, geometry type, unit codes, ID prefix and ring winding. Standard library only.

To check a set, use `validate_geo.validate_collection(features, "features", unit_names=...)`. It also reports
duplicate IDs and `details` fields whose type differs within a category. `check.py` runs it on the existing data.

## Existing data
`features.py` reads visitor centers and trail routes into this shape without changing how they are stored.
- Visitor centers have no source ID, so the local ID comes from the name. **Renaming one changes its ID.**
  A test fails if two ever produce the same ID.
- Trail routes use the local ID `route`. These are national trail routes, not hiking trails within a park.
- The retrieval date of this data is not recorded, so `source.retrieved` is left out.
