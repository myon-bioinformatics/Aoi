# BlueProbe contract v1

Status: **stable** (first release 1.0.0)

The compatibility surface between BlueProbe and its users (Aoi's QueRyu and SakAnalytics, and each repository).
How it is decided follows [PySaiyanWeBoo contract/v1](https://github.com/myon-bioinformatics/PySaiyanWeBoo/tree/main/contract/v1).

## Stability promise

- Within v1, stable items are **not removed and their meaning is not changed**
- Items may be added within v1 (readers ignore items they don't know)
- Removal, change of meaning, or making something required creates a new `docs/contract/v2/` as v2
- Patch numbers are not used as compatibility markers. The unit of compatibility is `v1` / `v2`

| Document | Covers |
|---|---|
| [Report v1](#report-v1) | The result of reading one page (records / counts / unknown) and summary rows |
| [Suppliers and snapshot records v1](#suppliers-and-snapshot-records-v1) | Suppliers of saved bodies and the `html-snapshot/1` record |

## Report v1

The shape returned by `new_report()`. It returns not only what was accepted but also what wasn't.

| Item | Type | Promise |
|---|---|---|
| `records` | list[dict] | Accepted observations. Each element has `key` and is unique by `key` (`merge` keeps the first) |
| `counts` | Counter[str, int] | Counts per category of what was not accepted (e.g. `cancelled`, `non_regular`, `extraction_failed`) |
| `unknown` | list[dict] | Things that matched no category. Each element has the source text `raw`. Never silently discarded |

### Elements of records

- Required: `key`
- Recommended: put the source text `raw` and derived values `derived` side by side in the same record (no interpretation)
- Optional (added by `HtmlSource.parse_snapshot`): `url`, `snapshot`, `cache_entry`

### Elements of unknown

- Required: `raw` (source text; may be an empty string when extraction failed)
- Optional: `url`, `reason`, `snapshot`

### Summary rows (return value of inspect / inspect_snapshots)

One row per group.

| Item | Promise |
|---|---|
| `group` | The supplier entry's group |
| `pages` / `empty_pages` | Pages read / pages whose body was empty (e.g. a 404 saved as empty) |
| `records` | Number of accepted records |
| `n_<category>` | Count for each category in counts (categories may be added) |
| `unknown` / `unknown_shapes` | Unknown count / shapes with digits masked as `#` (up to 5) |

## Suppliers and snapshot records v1

BlueProbe neither fetches nor caches. It receives saved bodies from a **supplier** and reads them.
QueRyu (the `Cache` in `Aoi/queryu`) is one supplier, wrapped by `QueRyuCacheSource`.
The implementation is the snapshot part of [`blueprobe.py`](../../../blueprobe.py) (`SNAPSHOT_SCHEMA`, `QueRyuCacheSource`).

### Supplier (SnapshotSupplier)

| Method | Promise |
|---|---|
| `entries()` | Rows read by default. Each entry has at least `key`, `url`, `group` |
| `body(entry)` | The verified body (str). If it can't be verified, stop with an exception |
| `snapshot(entry)` | The `html-snapshot/1` record below |

- Verification failures are **not hidden by refetching**. No network access
- Entries with an empty body are counted as "empty pages", and the parser isn't called

### html-snapshot/1 record

| Item | Required | Promise |
|---|---|---|
| `schema` | ○ | `"html-snapshot/1"` |
| `html` | ○ | The saved body (decoded) |
| `url` | ○ | The fetched URL. `null` if unknown (not filled in by guessing) |
| `encoding` | ○ | e.g. `"utf-8"` |
| `fetched_at` |  | Fetch time. `null` if unknown |
| `response_sha256` |  | SHA-256 of the saved original bytes |
| `content_sha256` |  | SHA-256 of `html` as UTF-8 |
| `cache_entry` |  | The supplier's provenance row itself (one manifest line in QueRyu) |

Shape validation matches MAKIMONO's `source_access.extract_snapshot`.
This record only shows that the saved bytes match; it doesn't guarantee the authenticity of the response or the truth of the URL or time.

### Entry points

```python
from blueprobe import inspect_snapshots, inspect_queryu_cache
rows = inspect_snapshots(source, supplier)            # any supplier
rows = inspect_queryu_cache(source, Cache(path))      # QueRyu
```

The canonical QueRyu adapter is `inspect_queryu_cache`; no backwards-compatibility alias is exported.
