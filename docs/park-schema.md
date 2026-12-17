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
It joins to `parks.json.vc`, `visit.json.parks`, and `properties.c` in boundaries and trail routes.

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

## Compatibility

Field order matches the existing arrays, so `x-legacyIndex` in the schema maps each field to its position.
An array of length 7 has no `otherStates`.
