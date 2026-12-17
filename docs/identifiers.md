# Identifiers

The primary identifier is the NPS unit code: four capital letters, such as `YOSE`.

| Dataset | Where the code is |
|---|---|
| Parks | `parks.json.parks[i][0]` |
| Visitor centers | key of `parks.json.vc` |
| Visitor information | key of `visit.json.parks` |
| Boundaries, trail routes | `properties.c` |
| Trail tables in `app.js` | object key |
| Route files | start of the file name in `routes/` |
| NPS sources | `parkCode` (API), `UNIT_CODE` (boundary layer) |

Public addresses use the lowercase form (`#yose`, `nps.gov/yose/`). Convert only when building or reading a URL.
`tests/test_identifiers.py` enforces the rules.

## Cross-dataset validation
`python validate_links.py` checks every relationship joined on the unit code. `check.py` runs it on the page's data.
It only reports; it never deletes, renames or remaps a record. A code is compared exactly as stored.

| Relationship | Errors (fail the check) | Warnings (need a person) |
|---|---|---|
| Boundaries | unknown unit, two per unit, named as another unit | unit has none; map point outside its area |
| Visitor information, photos | unknown unit, key written twice | unit has none |
| Visitor centers | unknown unit, same center listed twice under one unit | unit has none; center outside the unit's states |
| Trails | unknown unit, two routes, route without a `TRL` entry, conflicting trail types | trail unit has no route |
| Shared features | unknown or missing unit, repeated id, id and `unitCodes` disagree | |
| `nps-boundary.json`, `routes/` | a route file's own code disagrees with its name | orphaned or differing records |

A visitor center under several units is allowed, and the units may describe it differently.
Use `--features FILE` to check a new shared feature file, and `--warnings` to list every warning.

## Open items (not guessed)

These are as of when this file was written.

- Visitor centers have no identifier of their own. The repository holds no NPS ID for them, so none was invented.
- The visitor information has no record under 13 codes. The NPS API may list some under another code; this needs checking against the API.

- `FOCA` Fort Caroline National Memorial
- `JEFM` Thomas Jefferson Memorial
- `JODR` John D. Rockefeller Jr. Memorial Parkway
- `JOFK` John F. Kennedy Memorial Center for the Performing Arts
- `KICA` Kings Canyon National Park
- `LACH` Lake Chelan National Recreation Area
- `NCPC` National Mall and Memorial Parks
- `NCPE` National Capital Parks-East
- `OBRI` Obed Wild and Scenic River
- `PERL` Pearl Harbor National Memorial
- `PRPA` President's Park
- `ROLA` Ross Lake National Recreation Area
- `SEQU` Sequoia National Park

- 32 units have no boundary under their code.

- `ALEU` Aleutian Islands World War II National Historic Area
- `BUOV` Butterfield Overland National Historic Trail
- `CALI` California National Historic Trail
- `COLT` Coltsville National Historical Park
- `DSDS` Desert Shield and Desert Storm Memorial
- `ELCA` El Camino Real de Tierra Adentro National Historic Trail
- `ELTE` El Camino Real de los Tejas National Historic Trail
- `GLDE` Gloria Dei Church National Historic Site
- `IAFL` Ice Age Floods National Geologic Trail
- `JOFK` John F. Kennedy Memorial Center for the Performing Arts
- `JUBA` Juan Bautista de Anza National Historic Trail
- `KLSE` Klondike Gold Rush-Seattle Unit National Historical Park
- `LOEA` Lower East Side Tenement Museum National Historic Site
- `MAMC` Mary McLeod Bethune Council House National Historic Site
- `MOPI` Mormon Pioneer National Historic Trail
- `NATT` Natchez Trace National Scenic Trail
- `NCPC` National Mall and Memorial Parks
- `NCPE` National Capital Parks-East
- `OKCI` Oklahoma City National Memorial
- `OLSP` Old Spanish National Historic Trail
- `OREG` Oregon National Historic Trail
- `OVVI` Overmountain Victory National Historic Trail
- `PARA` Grand Canyon-Parashant National Monument
- `POEX` Pony Express National Historic Trail
- `POHE` Potomac Heritage National Scenic Trail
- `PRPA` President's Park
- `SAFE` Santa Fe National Historic Trail
- `STSP` Star-Spangled Banner National Historic Trail
- `THCO` Thomas Cole National Historic Site
- `TOSY` Touro Synagogue National Historic Site
- `TRTE` Trail of Tears National Historic Trail
- `WARO` Washington-Rochambeau Revolutionary Route National Historic Trail

- `nps-boundary.json` has codes that match no unit: COGA, CRMP, DELA, LOSA, MABE, MALL, NACA, PIMA, RRBH.
  They are left unmapped. Some look related to units above, but that has not been confirmed.
