# Batched result selection

`dragowing.select_items` builds a temporary ID index for batches of eight or more
lookups when record IDs are strings or absent/None. Smaller batches retain the
original scan path. Unusual record IDs retain equality-based scanning.
Duplicate records, duplicate requested IDs, input order within each ID, object
identity and the sequential missing-file/missing-ID errors are preserved.
No dependencies or public API changes.

The threshold is a conservative heuristic, not a universal crossover. Indexing
trades memory for fewer repeated scans: typical indexed work is O(rows + IDs +
output) rather than O(rows times IDs), using O(rows) temporary references.

```sh
python -S -m unittest discover -s tests -p test_records.py -v
```

The existing `tests/test_records.py` covers fixed-seed records, duplicates,
identity, empty selection, unusual IDs and error ordering. The retired
`scripts/benchmark_record_selection.py` used `exec(git show ... records.py)`
to re-run a superseded source. It is deleted; current tests do not depend on
git history or the old implementation. The benchmark below is **historical**:
CPython 3.12.14/Linux, 10000 synthetic records, seven alternating timing
samples after warmup and one separate traced-memory run. Its raw measurements
and baseline SHA remain unchanged in `record-selection-measurement.json`.

100 requested IDs: median 27.292 → 1.831 ms; temporary peak 8576 → 214056 bytes.
One/two-ID scans showed small timing variation (0.209/0.445 ms baseline versus
0.244/0.479 ms current), without indexing. No memory reduction, build-time benefit,
CI acceleration or general rendering speedup is claimed.
