# Nearest-candidate retention

`neighbors.discover` retains only the best opposite-group candidate for each row,
using the same (distance, sorted unit IDs) ordering as the original `min` call.
Equal keys keep the first encountered candidate. Candidate eligibility, distance
formula, scales, output sorting and descriptive limitations are unchanged.
This reduces temporary candidate retention, not O(N squared) distance computation.
No dependencies or public API changes.

```sh
python -S -m unittest discover -s tests -p test_neighbor_retention.py
python -m pytest -q tests/test_neighbor_retention.py tests/test_fleet.py -k neighbor_retention
```

The current regression tests exercise ties, exclusions, empty input, limit and
unchanged input. The previous benchmark compared against an old implementation
loaded with `exec(git show ...)`; that executable comparison and its dedicated
subprocess guard have been removed. Historical figures and the claimed 30-subset
comparison remain in `neighbor-retention-measurement.json` as prior evidence,
not as results remeasured by current CI.

CPython 3.12.14/Linux, one warmup plus three alternating timing repetitions:
median 25.401 ms baseline versus 25.819 ms current. Separate single-run traced
peak: 216288 versus 191770 bytes (about 11% lower, including report allocations).
Input construction excluded. Raw evidence is in neighbor-retention-measurement.json.
The small timing regression and single memory sample do not establish a general
speedup; this is a modest temporary-memory improvement. No build-time or CI
improvement is claimed. Full integration tests remain in CI.

## Validation policy

Current `sakalib.neighbors.discover` is checked directly by
`tests/test_neighbor_retention.py`. `tests/test_fleet.py` checks that the
historical measurement receipt is preserved while its obsolete executable
is absent. CPython `-O` does not require a separate re-execution of retired
implementations; historical parity is not used as a current pass/fail gate.
