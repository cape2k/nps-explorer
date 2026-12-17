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

## Known limitation
Some very small rings have zero area after rounding. They have no winding direction and are left as they are.
