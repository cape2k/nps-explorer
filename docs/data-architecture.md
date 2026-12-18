# Data architecture

This describes what the repository does now.

## Where data lives
The park dataset is the file `data/parks.json`. All other app data is in `var INLINE={...}` in `index.html`.

`parks.json` is the only entry stored outside the page (`EXTERNAL` in `inline_data.py`). `page_data(html, root)` returns every entry parsed, from the page or from that file, so the validators, scripts and tests do not care where an entry lives. An entry embedded in the page wins over the file.

| Data | Stored as | Built by |
|---|---|---|
| Units | `data/parks.json`, key `parks`, positional arrays | no script |
| State bounding boxes | `data/parks.json`, key `sb` | no script |
| Visitor centers | `data/parks.json`, `vc[CODE]`, positional arrays | no script |
| Hours, fees, passes, alerts | `visit.json` with `asof` date | `add_visitor_info.py` |
| Boundaries | `ne.json.parks`, list of GeoJSON Features | `add_boundaries.py` |
| Basemap layers | the rest of `ne.json`, and `geo.json` | boundaries script leaves them as they are |
| Trail routes | `trails.json`, FeatureCollection | `fetch_trails.py`, `add_trails.py` |
| Trail types, labels, zoom | `TRL`, `TRLBL`, `NST`, `NGT`, `ZM` in `app.js` | edited by hand |

## The park data file
`data/parks.json` is one JSON object: `parks` (list, one unit per line), `vc` and `sb` (objects, one entry per line)
and `info` (object). The rows and fields are the ones in `docs/park-schema.md`; moving them changed nothing in them.
Edit it with any text editor, then run `python3 verify.py`. If you update it by script, write it with
`inline_data.dumps_external()` so the one-record-per-line layout (and readable git diffs) stays.

`app.js` loads it with `fetch("data/parks.json")` when the page starts. The other entries are read from the page
as before. The page therefore has to be served over http(s) (`python3 -m http.server`); a page opened as a file
shows "The park data cannot load when the page is opened as a file...". When loading fails the app shows a message
and a Try again button on the loading panel, and the list says it could not be loaded. The messages are: could not
be downloaded (network), could not be loaded (error 404 etc.), could not be read (not valid JSON), and incomplete
(no units, `vc` or `sb`). The map, filters, search, sorting and shared links all start from this one load.

An older `index.html` that still embeds `parks.json` can be converted with `python3 separate_parks.py` (it is
safe to re-run and checks the file reads back identically).

## Dataset metadata
Source, retrieval time, version and record count for each dataset are in `INLINE["meta.json"]`. See
`docs/dataset-metadata.md`. The app ignores it.

## Canonical park records
See `docs/park-schema.md`. Required: `code`, `name`, `lng`, `lat`, `acres` (may be `null`), `group`, `state`.
Optional: `otherStates`. It is a view of the stored arrays, not a second copy.

## Geographic features
See `docs/features.md`. Required: `type`, `id`, `geometry`, and in `properties`: `name`, `category`, `unitCodes`,
`source`. Optional: `description`, `url`, `details`. Only visitor centers and trail routes can be read into this
shape today. Nothing in the app reads it, and no other category has data.

## Relationships and identifiers
The unit code (four capital letters) joins everything. See `docs/identifiers.md`.

- One unit has zero or more visitor centers.
- One unit has at most one visitor information record, one boundary and one trail route.
- A shared feature lists one or more units in `unitCodes`.

Park records use `code`, shared features use `unitCodes`, and boundaries and routes use `properties.c`.
All hold the same values. Visitor center and route feature IDs are generated when read, not stored.

## Coordinates and geometry
WGS84, longitude then latitude. See `docs/geography.md`. A missing boundary or route means no feature.

## Compatibility
- `app.js` reads arrays by position. Do not reorder or remove slots; add new ones at the end and update the schema.
- Keep unit codes stable. They appear in public addresses in lowercase, such as `#yose`.
- Boundaries and routes keep `properties.c`.
- Renaming a visitor center changes its generated feature ID.

## Adding a dataset
1. Use the shared feature shape, and add a category to `schema/feature-categories.json` if none fits.
2. Use real source records, with `source` filled in. Do not invent IDs, places or coordinates.
3. Join on unit codes that already exist.
4. Add a test that runs `features.problems()` on every record and checks that IDs are unique.
5. Store it under its own `INLINE` key using `set_inline()` in `inline_data.py`, or, for a large dataset, as a file under `data/` listed in `EXTERNAL` in `inline_data.py`. The app ignores a new key until
   code is written to read it.

## Checks
- `pytest tests` covers schemas, identifiers, geometry and the app. The Check workflow runs it on pushes and pull requests.
- `python validate_parks.py` checks every park record against `schema/park.schema.json` (types, ranges, unique codes, states, map points) and lists each problem by record and field. `check.py` runs it. See `docs/park-schema.md`.
- `python validate_geo.py` checks boundaries, trail routes, shared features and the source files. `check.py` runs it on
  the app data. See `docs/geography.md`.
- `python validate_links.py` checks that records in different datasets point to the same, existing units. `check.py`
  runs it. See `docs/identifiers.md`.
- `python check.py` is a lighter data check. The Monday refresh workflow runs only this, not the tests.
