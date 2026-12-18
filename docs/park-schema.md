# Canonical park schema

The machine-readable definition is `schema/park.schema.json` (JSON Schema 2020-12).
It defines one National Park Service unit. The stored data is still positional arrays and the app does not read the
schema. `features.park_records()` maps the arrays to these records, and `tests/test_data_architecture.py` validates them all.

## Fields

| Field | Type | Required | Index in `parks.json.parks` | Notes |
|---|---|---|---|---|
| `code` | string | yes | 0 | Unique identifier, four capital letters |
| `name` | string | yes | 1 | Official unit name |
| `lng` | number | yes | 2 | WGS84, -180 to 180 |
| `lat` | number | yes | 3 | WGS84, -90 to 90 |
| `acres` | integer or null | yes | 4 | `null` means not listed |
| `group` | integer 0-4 | yes | 5 | Designation group |
| `state` | string | yes | 6 | Primary state or territory |
| `otherStates` | string[] | no | 7 | Additional states only |

## Identifier

`code` must be unique across all units. JSON Schema checks its format, not uniqueness across records.
The rows are stored in `data/parks.json` (see `docs/data-architecture.md`). It joins to `parks.json.vc`, `visit.json.parks`, and `properties.c` in boundaries and trail routes.

## Geography

`lng` and `lat` give one map point. `state` plus `otherStates` lists every state the unit is in.
Boundaries and trail routes stay in their own GeoJSON datasets, joined by `code`.

## NPS designation

| `group` | Filter label |
|---|---|
| 0 | National parks |
| 1 | Monuments |
| 2 | Historic sites |
| 3 | Recreation areas |
| 4 | Other |

The specific designation (for example "National Seashore") is not stored. `app.js` derives it from the end of
the name (`desig()`), and takes trail types from the `TRL`, `NST` and `NGT` tables (`kind()`).
It is left out of the schema so there is no second copy to keep in step.

## Validation

`python3 validate_parks.py` checks every row of `parks.json.parks` against this schema and reports every problem, not just the first.
`check.py` runs the same checks, so CI and the Monday refresh get them too. It never edits or drops a record; fixing the data is up to you.
It reads `schema/park.schema.json`, so changing a rule there changes the check.
A schema keyword it cannot check raises an error, so no rule is skipped silently.

- Each row has at most 8 slots, and every required field is present.
- Types and ranges follow the schema. Booleans are not numbers, a whole-number float is an integer, and `NaN` and `Infinity` are rejected.
- `code` matches `^[A-Z]{4}$` and is unique. Codes that differ only by case or spacing count as duplicates.
- `group` is one of 0 to 4.
- Text fields are not blank, have no leading or trailing space, and contain no control or zero-width characters.
- `state` and `otherStates` name a known place. A near miss gets a "Did you mean" hint, and `otherStates` must not repeat `state`.
- The map point lies inside the state's box in `parks.json.sb`, within 0.25 degrees. Swapped `lng` and `lat`, and a point that fits another state, get a hint. Each state needs a box.
- Keys of `parks.json.vc` and `parks.json.info` are codes of listed units.

Each message gives the row index, unit code and name, field, schema slot and the offending value, for example
`parks[17] YOSE "Yosemite National Park", field lat (slot 3): -95 is below the minimum -90`.
The designation is not checked against the name, because the schema does not store it (see above).
Tests are in `tests/test_park_validation.py`.

## Compatibility

Field order matches the existing arrays, so `x-legacyIndex` in the schema maps each field to its position.
An array of length 7 has no `otherStates`.
