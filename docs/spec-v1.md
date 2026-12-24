# Column passport, version 1

A passport records what is known about one column of a table. It lives in the custom metadata of the Arrow field, so it travels in Arrow IPC and in the Arrow schema that Parquet writers embed. This page is the whole format. An implementation needs nothing from the colpass package.

## Encoding

The metadata key is the ASCII string `colpass`. The value is a UTF-8 JSON object.

```json
{"v":1,"unit":"kg","source":["rotterdam.parquet"],"description":"gross weight"}
```

| Field | Type | Meaning |
|---|---|---|
| `v` | integer, required | Format version, 1 for this page. |
| `unit` | string | Unit of every value in the column. |
| `source` | array of strings | Where the values came from, oldest first, without repeats. |
| `description` | string | Prose for people. Software must not act on it. |
| `rates` | array of strings | Exchange rates applied so far, such as `1 USD = 16000 IDR on 2026-12-01`. |

A missing `unit` means nobody has said what the unit is. A ratio or a count says so with `"unit":"1"`. The two states are different, and a tool that shows them should show them differently.

## Unit strings

A unit is a product of names or symbols joined with `*` and `/`, with integer or decimal powers written `**`. Examples are `kg`, `m/s**2`, `kWh`, `°C` and `USD/kg`. Case matters. Names are those of the default pint registry, plus the ISO 4217 codes, where each currency is a dimension of its own. A difference between two temperatures is `Δ°C`, which is not the same unit as `°C`. A string never contains a number that scales the unit, so `70 kg` is invalid.

## Rules for readers and writers

A reader that meets a higher `v`, malformed JSON, or a field of the wrong type must report it and must not treat the column as untagged. Fields it does not recognise are kept when the column is copied unchanged. Metadata under other keys belongs to someone else and is left alone.

A writer that changes the values must update the passport or remove it. When a result combines a column with a unit and one without, its unit is left out. A tool may not infer a unit from the column name or from the values.

Put file names in `source`, not full paths, since a path tends to contain somebody's user name.

## Relation to other formats

UnitArrow drafts an Arrow extension type for quantities with its own registry and grammar. It covers far more, including temporal semantics and signed provenance. A field can carry both, as the keys do not collide.
