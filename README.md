# nps-explorer

An interactive map of the National Park Service. Search and filter parks, monuments, historic sites, recreation areas and national trails; zoom from the whole country down to a single unit; and open a card with its size, visitor centers, hours, fees and current alerts.

The page is `index.html`, with its styles in `styles.css` and `maplibre.css` and its script in `app.js`. The park dataset is the separate file `data/parks.json`, and the other data is embedded in `index.html`, so there is no build step and no backend.

## What it does

- **Map of 452 NPS units** filterable by designation (national parks, monuments, historic sites, recreation areas, other); all units currently use the same pin. Pins thin out when zoomed out, so the national parks stay visible and smaller units appear as you zoom in.
- **Search and filters** by name, designation and state, plus sorting by name, largest or smallest acreage, or nearest to you ("Near me" asks for your location).
- **Unit cards** with location, area, visitor centers (shown on the map), and a dated snapshot of hours, closures, entrance fees and alerts. The card warns when that snapshot is more than a week old.
- **National trails**: the designated route is drawn for the trails that have route data (see Known limitations).
- **Light, dark or automatic theme.**

## Running it

The page fetches `data/parks.json`, which browsers block for a page opened as a file, so serve the folder (opening `index.html` directly shows a message saying so):

```
python3 -m http.server 8000
```

then visit http://localhost:8000. "Near me" only works over https or on localhost.

The page also loads some things from the internet, so it needs a connection:

- MapLibre GL JS from cdnjs
- Google Fonts
- Map tiles and labels from OpenFreeMap
- Terrain tiles from the AWS Terrain Tiles dataset

## Deploying

See `docs/deployment.md` for publishing to GitHub Pages, caching and headers.

## Updating the data

The park dataset is `data/parks.json`. The rest lives in the `var INLINE={...}` block inside `index.html`, one entry per data file (`trails.json`, `visit.json`, and so on). Two scripts update an entry in place and leave the rest of the page untouched. They use only the Python standard library, and each can be re-run to refresh its data.

**Visitor information** (hours, fees, closures, alerts) needs a free key from the [NPS developer site](https://www.nps.gov/subjects/developer/get-started.htm):

```
export NPS_API_KEY=your-key        # PowerShell: $env:NPS_API_KEY="your-key"
python3 add_visitor_info.py
```

A GitHub Action (`.github/workflows/refresh-visitor-info.yml`) runs this every Monday, checks the result with `check.py` and commits the refreshed snapshot. It needs a repository secret named `NPS_API_KEY` (Settings > Secrets and variables > Actions), and can also be run by hand from the Actions tab.

You can also feed it saved API responses with `--parks-json` and `--alerts-json`. The snapshot is stamped with today's date, or the date you pass with `--asof`.

**Trail routes** are two steps:

```
python3 fetch_trails.py    # downloads route GeoJSON into routes/
python3 add_trails.py      # simplifies it and embeds it in index.html
```

`fetch_trails.py` only knows a few trails. For any other trail, find its route layer on the [NPS Open Data site](https://public-nps.opendata.arcgis.com) and pass it as `--url CODE=URL`. The `CODE` is the unit code, such as `OREG`.

All three scripts take `--root FOLDER` if the page lives somewhere other than next to the scripts. `add_trails.py` and `add_visitor_info.py` also take `-o OUT` to write a copy instead of updating `index.html`.

**Park boundaries** come from the NPS Land Resources Division boundary layer (`nps_boundary`, FeatureServer layer 2). Save it as GeoJSON with `UNIT_CODE` and `UNIT_NAME` (a simplified download URL is in the docstring of `add_boundaries.py`), put it next to the page as `nps-boundary.json`, and run:

```
python3 add_boundaries.py             # add --dry-run to only see the report
```

Units split across several features are merged, and the report lists any shape whose area is far from the unit's listed acreage.

## Run all checks

```
python3 verify.py
```

One command for everything: the Python tests, JavaScript syntax, park schema, geographic data, dataset relationships and freshness of the visitor-information snapshot. It prints one line per check, shows details only for failures, and exits 1 if anything fails. `--skip-browser` leaves out the Playwright tests, `--fast` runs only the data checks. Install the dependencies first with `pip install -r requirements-check.txt` (pytest and jsonschema; `requirements-test.txt` adds Playwright). Stale (older than `--max-age` days, default 30), missing or unreadable visitor-information freshness is a warning; add `--strict-freshness` (or set `NPS_STRICT_FRESHNESS=1`) to make it an error.

A validator whose warning count rises above `validation-baseline.json` also fails, so new data problems are caught without cleaning up the existing warnings; lower the numbers in that file as warnings are fixed.

**CI.** `.github/workflows/check.yml` runs on pushes to `main`, on pull requests and by hand. The `verify` job runs `python3 verify.py --skip-browser` (Python tests, JavaScript syntax, `check.py`, park schema, geographic data, dataset relationships and freshness), and the `browser-tests` job runs the Playwright tests. Any data integrity failure fails the workflow; freshness only produces a warning annotation unless the repository variable `NPS_STRICT_FRESHNESS` is set to `1` (Settings > Secrets and variables > Actions > Variables).

## Checking the data

```
python3 check.py
```

Parses the embedded data, validates every park record against `schema/park.schema.json` (required fields, types, unique codes, `group` values, states and map points; run `python3 validate_parks.py` alone to see just those problems), checks that boundaries, visitor information, visitor centers, trails and shared features point to real units, checks that the two dark-theme color blocks in `styles.css` match, and (if Node is installed) checks the page's JavaScript for syntax errors. Run it after updating data.

It also validates the geographic data the app uses (boundaries, trail routes and shared features). To include the source files (`nps-boundary.json`, `routes/`) run:

```
python3 validate_geo.py               # add --warnings to list every warning
```

`python3 validate_links.py` lists the unmatched and doubtful records between datasets (units without a boundary, source records with no unit, and so on). It never changes data. See `docs/identifiers.md`.

Check a new download before importing it with `python3 validate_geo.py --as trail-source FILE` (or `boundary-source`). See `docs/geography.md`.

For a quick syntax-only check of the page's JavaScript (`app.js` and the scripts inside `index.html`), run `node check-js.mjs`.

## Files

| File | What it is |
| --- | --- |
| `index.html` | The page markup, with the map, trail and visitor data embedded |
| `data/parks.json` | The park dataset: units, visitor centers, state boxes (see `docs/data-architecture.md`) |
| `separate_parks.py` | One-time move of the park data out of an older `index.html` into `data/parks.json` |
| `styles.css` | App styles; color and font tokens are at the top |
| `maplibre.css` | MapLibre GL JS stylesheet |
| `app.js` | App script |
| `fetch_trails.py` | Downloads national trail routes from NPS ArcGIS services |
| `add_trails.py` | Embeds trail routes in the page |
| `add_boundaries.py` | Embeds park boundary polygons in the page (source: `nps-boundary.json`) |
| `add_visitor_info.py` | Embeds a snapshot of hours, fees and alerts in the page |
| `verify.py` | Runs all checks with one command (`python3 verify.py`) |
| `verify.py` | Runs every check below with one command (what CI runs) |
| `check.py` | Sanity-checks the embedded data and page script |
| `validate_parks.py` | Validates park records against `schema/park.schema.json` (run by `check.py`) |
| `validate_geo.py` | Validates boundaries, trail routes and shared features (run by `check.py`) |
| `validate_links.py` | Checks that the datasets agree about units (run by `check.py`) |
| `check-js.mjs` | Syntax-checks `app.js` and the scripts in `index.html` (`node check-js.mjs`) |
| `inline_data.py` | Shared helper that replaces one entry of the embedded data block |

## Developer documentation

Start with `docs/data-architecture.md`: records, identifiers, relationships and how to add a dataset.

## Known limitations

- Only 5 national trails (California, Santa Fe, Trail of Tears and the two El Caminos) have a route drawn. The rest show as a single pin.
- Some units have no listed acreage, and some have no boundary polygon or only a partial one. For those the map falls back to an approximate circle based on the listed acreage, or just a pin.
- The page is a single large file (about 10 MB) and relies on the external services listed above.
- "Today" on a unit card (hours, closures) is read in the unit's own time zone, which the page works out from the unit's state and map point. A unit that straddles a zone line, or follows its own local clock, may show the neighbouring zone.

## Data

Park information, visitor centers, photos, alerts and trail routes come from the National Park Service. Map tiles come from OpenFreeMap, which is built on OpenStreetMap data.

## Browser tests

```
pip install -r requirements-test.txt
playwright install chromium
pytest tests
```

The tests cover search, filters and shared links, the park card, the trail toggle and the phone layout. They run in CI on every push and pull request.
