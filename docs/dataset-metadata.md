# Dataset metadata

Each dataset in the page can carry a record of where it came from, when, and which version it is.
The records are one more `INLINE` entry, `meta.json`, in `index.html`. The `parks` dataset's data is in `data/parks.json` (its `inlineKey` is still `parks.json`). `app.js` does not read it, and no other
entry changes. The machine-readable definition is `schema/dataset-metadata.schema.json`. `metadata.py` holds the
code and the rules that a schema cannot express.

## Shape

```json
{"schemaVersion": 1,
 "datasets": {
   "visitor-info": {
     "name": "Visitor information: hours, fees, passes, alerts",
     "inlineKey": "visit.json", "path": ["parks"],
     "source": {"name": "National Park Service API", "url": "https://developer.nps.gov/api/v1"},
     "version": "2026.12.17",
     "retrievedAt": "2026-12-17T09:17:04Z",
     "lastUpdated": "2026-12-17T09:17:31Z",
     "sourceModified": "2026-12-16",
     "recordCount": 452,
     "sha256": "..."}}}
```

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | Dataset name |
| `inlineKey`, `path` | key yes, path no | Where the data is: `INLINE[inlineKey]`, then each key of `path`. `path` is left out when the dataset is the whole entry |
| `source.name`, `source.url` | name yes | Data source. `url` only where there is a public address |
| `version` | yes | `YYYY.MM.DD`, or `YYYY.MM.DD.N` for the second and later content change on one day. It changes only when the content changes |
| `retrievedAt` | yes, may be `null` | When this repository fetched the data from the source |
| `lastUpdated` | yes, may be `null` | Last successful run of the updater that wrote the dataset, even if the content came out identical |
| `sourceModified` | no | When the **source** says it published or changed the data. Left out when unknown |
| `recordCount` | no | Units, routes or boundaries in the dataset |
| `sha256` | yes | Hash of the dataset's canonical JSON (sorted keys, no spaces), so page formatting never changes it |

Times are UTC, `YYYY-MM-DD` or `YYYY-MM-DDTHH:MM:SSZ`. A date alone means the time of day is not known.
`null` means not recorded. Nothing is guessed: data that was in the page before metadata existed has `null`
times until it is next updated, or until you pass `--retrieved`.

### Retrieved, updated, published
Three different moments, kept apart:
- `sourceModified`: the source changed the data. It cannot be later than `retrievedAt`.
- `retrievedAt`: this repository fetched it. Saved API responses or a downloaded file keep the time they were
  fetched, not the time the script ran. `lastUpdated` cannot be earlier than `retrievedAt`.
- `lastUpdated`: the page was rewritten with it.

`visit.json.asof` stays exactly as it was, because the app shows it. It is the snapshot date, and agrees with the
date of `retrievedAt` for visitor information.

## Datasets and updaters

| Id | Data | Stamped by |
|---|---|---|
| `parks` | `parks.json.parks` | `python metadata.py stamp parks` (no updater) |
| `visitor-info` | `visit.json.parks` | `add_visitor_info.py` |
| `boundaries` | `ne.json.parks` | `add_boundaries.py` |
| `trails` | `trails.json.features` | `add_trails.py` |

- `add_visitor_info.py` records the current time as `retrievedAt` for a live fetch. With saved responses it records
  the `--asof` date, or `null` without it. `--source-modified DATE` records what the NPS states.
- `fetch_trails.py` now writes `retrievedAt` and `sourceUrl` into each `routes/CODE.geojson` as GeoJSON foreign
  members. `add_trails.py` records the oldest of them, or `null` if a file has none.
- `add_boundaries.py` and `add_trails.py` accept `--retrieved` and `--source-modified`.
- Basemap layers (`geo.json`, the other `ne.json` layers) are not described yet.

## Commands

```
python metadata.py init     # first time: add entries for datasets that have none (nothing is overwritten)
python metadata.py stamp parks [--retrieved T] [--source-modified T]
python metadata.py show
python metadata.py check
```

## Checks
`check.py` and `tests/test_dataset_metadata.py` fail on a malformed entry, an unknown field, times out of order or
in the future, a `recordCount` that does not match, or an entry that points at missing data. A page with no
`meta.json` still passes `check.py`, with a note. A dataset whose content no longer matches its `sha256` was edited
without re-stamping: `check.py` prints a note and the test fails; run `python metadata.py stamp ID`.

## Adding a dataset
Add it to `REGISTRY` in `metadata.py`, call `metadata.stamp_dataset()` from its updater after writing it, and add
the id to the table above.
