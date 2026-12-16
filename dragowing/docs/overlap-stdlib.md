# Standard-library load_overlap

`dragowing.load_overlap(path, conds)` reads UTF-8 records through Ironmate’s locked `ironlib/json_structure.py` (`iter_jsonl`), validates the scalar columns, and delegates partitioning to the exact vendored PythDRagoras `finite_partition.py`. The low-level API accepts 0–8 conditions, the figure contract 2–8. Empty regions and original row indices are preserved. The native engine and its selection option are retired; unsupported input fails.

```python
from pathlib import Path
from dragowing import default_conditions, load_overlap, read_jsonl

results = Path("cycles/c001-chunichi/outputs")
conditions = default_conditions(read_jsonl(results / "propositions.jsonl"),
                                read_jsonl(results / "season.jsonl"))
result = load_overlap(results / "season.jsonl", conditions)
```

```sh
python -m dragowing cycles/c001-chunichi/outputs
```

The public path imports neither NumPy nor Polars, and does not change `sys.path` or substitute packages in `sys.modules`.

## Supported scope

- JSONL of non-empty JSON objects. Blank lines are skipped but count in parse diagnostics. Unicode line separators inside strings are retained. Row order, condition order, column order, region order, and unit_index are kept.
- Column values are bool / Int64 integers / finite floats / valid Unicode strings / null.
  A column has one type; only mixing int and float is allowed. A missing cell is the same as null.
- `< <= > >= == !=`. Only number-to-number, bool-to-bool, and string-to-string comparisons.
  Comparisons with null are false for every operator (`!= null` is false too).
- In Float64 comparisons, integers are limited to absolute value `2**53` or less. Integer-only comparisons cover the full Int64 range.
- Under the existing validated scalar schema contract, a new column or new non-null type
  appearing after the first 100 rows is rejected. Mixed heterogeneous types within 100 rows are rejected too.
- `team` is a string and `season` an integer. Other existing metadata (league, team_name, upper_half) is also required.

Empty input is rejected.
Duplicate JSON keys, surrogates, NaN/Infinity, list or object cells, huge integers,
and implicit conversion between bool and numbers/strings are explicitly rejected.

## Verification and historical measurement

`tests/test_overlap_stdlib.py` uses independent scalar and region expectations, including the fixed c001 input and historical exact output digest. Formal partition checks, isolated imports, negative inputs, CLI and installed distribution tests remain. The old comparison experiment is reproducible from the earlier code at [41f3eea](https://github.com/myon-bioinformatics/DRAgoWing/tree/41f3eea516592918ea34cb114501fdc0b4aaef70); its original measurements are not rewritten. The table below is historical, not a measurement of this removal.

Medians comparing 5 pairs of fresh processes and 7 warm calls each, on Linux / CPython 3.14.8, NumPy 2.5.4, Polars 2.0.0, with the same c001 input.
The canonical JSON SHA-256 of every sample is
`12037df38eb301300768e0ef172e2e16e8e956dc7669aa08fd355414b7619e35`.
Input SHAs and raw samples are in the [measurement JSON](evidence/overlap-stdlib-benchmark.json).

| Metric | native | stdlib |
|---|---:|---:|
| Process max RSS | 159.46 MiB | 63.03 MiB |
| Cold Python-tracked allocation peak | 30.03 MiB | 20.43 MiB |
| Whole fresh-process time | 1.256 s | 0.871 s |
| First call (tracemalloc on) | 0.802 s | 0.458 s |
| Warm call (tracemalloc off) | 34.75 ms | 52.92 ms |

RSS dropped by about 60%. In this environment the first startup was also shorter, but warm repeated computation is about 1.52× slower.
It is an option for reading small inputs with fewer dependencies and less memory, not a speedup for large-scale analysis.
RSS includes native memory, while tracemalloc covers only Python-tracked objects. This is one example including measurement overhead and
shared-environment load, not a guarantee across all OSes and input sizes.

```sh
python scripts/benchmark_overlap.py \
  --results /path/to/Aoi/cycles/c001-chunichi/outputs --repeats 5 --warm-repeats 7
```

The current command measures repeated fresh stdlib processes and checks their output equality; the native worker is not available in this revision.

The current benchmark delegates RSS acquisition and unit normalization to the locked `yourself.process_peak_rss()` provider. Linux/macOS return bytes; unsupported platforms and failed observations remain null with a reason, and any unmeasured sample leaves the RSS median null. The provider is loaded after the timed overlap calls; whole-process RSS includes its overhead. Historical measurements above are not rewritten or reinterpreted. The product's lightweight path itself has no OS-dependent processing.
HTML generation uses the vendored `markdown.py` (standard library only), and the registration-status display needs QueRyu.
`dragowing.py` itself is the single-file distribution (standard library only at import); Aoi no longer builds a separate minpy bundle for DRAgoWing.
Nothing is written to research inputs, holdout history, or research result files.
