# Geographic data conventions

## Coordinates
- WGS84 (EPSG:4326) longitude and latitude in degrees. MapLibre projects to Web Mercator when drawing.
- Order is always longitude, then latitude. Parks use slots 2 and 3, visitor centers slots 1 and 2.
- No elevation value. New boundaries and routes are rounded to 4 decimals (about 10 m).

## GeoJSON
- Structure follows RFC 7946: outer rings counterclockwise, holes clockwise, rings closed (4 points or more),
  lines with 2 points or more. Run `python geometry.py` to fix winding after importing data.
- Existing layouts are kept: `trails.json` and `geo.json.states` are FeatureCollections, `ne.json` layers are
  lists of Features, and some `geo.json` entries are bare geometries. `app.js` wraps them for MapLibre.

## Supported geometry
| Data | Types |
|---|---|
| Unit and visitor center locations | coordinate pairs in arrays (not GeoJSON) |
| Boundaries, lakes, states, nation, neighbors | Polygon, MultiPolygon |
| Trail routes, roads, rivers, borders, counties | LineString, MultiLineString |

## Identifiers
Boundaries and trail routes carry the unit code in `properties.c`. See `identifiers.md`.

## Missing geometry
- Every unit needs a location.
- A unit with no boundary or route has no feature at all. Do not store `null`, empty coordinates or a made-up shape.
- The map then shows the unit's point.

## Validation
`validate_geo.py` checks these rules and names each affected feature. It only reads.

| Profile | Data | Geometry | Unique | Properties |
|---|---|---|---|---|
| `boundaries` | `ne.json.parks` | Polygon, MultiPolygon | `c` | exactly `c`, `n` |
| `trails` | `trails.json` | LineString, MultiLineString | `c` | exactly `c` |
| `features` | shared features | per category | `id` | `schema/feature.schema.json` |
| `boundary-source` | `nps-boundary.json` | Polygon, MultiPolygon | `id` if present | `UNIT_CODE`, `UNIT_NAME` |
| `trail-source` | `routes/` | LineString, MultiLineString | `id`, `GlobalID` | consistent across the file |

- **Order:** a position must fall where NPS units are (latitude -20 to 75, longitude -180 to -60 or 130 to 180). One
  that only fits when swapped is reported as latitude, longitude order. A wrong point inside that area is not caught.
- **Errors** fail the check. **Warnings** do not: zero-area rings, repeated positions, zero-length lines, a boundary
  name that differs from the unit name, and, in source files only, ring winding (the import scripts repair it) and
  uneven properties. Source files may carry elevation; the app's data may not.
- The other basemap layers are not covered here; `tests/test_geography.py` checks them.

## Known limitation
Some very small rings have zero area after rounding. They have no winding direction and are left as they are.
