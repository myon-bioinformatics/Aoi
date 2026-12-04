# Iterative accessible-name DOM traversal

The internal `_walk` uses an explicit stack of child iterators instead of nested
Python generators. DOM preorder and node identity remain unchanged; text children
are skipped. This removes traversal dependence on Python's recursion limit without
copying all siblings into a second stack. Extra iterator storage is O(depth).
Public report schema, naming approximation, `_text` depth limit and parsing behavior
are unchanged. `observe` still holds the DOM and node list; this is not streaming HTML.

```sh
python -S -m unittest discover -s tests -p test_blueprobe_observations.py -v
python -m pytest -q tests/test_fleet.py -k accessible_walk_evidence
```

Existing regression tests use 30 seeded mixed-depth documents to compare preorder
and full reports against an independent recursive reference **inside the test**.
The depth-limit negative case continues to verify `RecursionError` for that
reference and correct results from the canonical iterative `_walk`.
Those tests remain in `tests/test_blueprobe_observations.py`. The separate
recursive-vs-iterative **benchmark executable** was retired.

CPython 3.12.14/Linux, parsing excluded, one warmup and seven alternating timings:

| Nested depth | Recursive median | Iterative median | Traced temporary peak old / new |
|---:|---:|---:|---:|
| 16 | 3,836 ns | 4,077 ns | 4,672 / 1,768 B |
| 512 | 2,411,915 ns | 117,437 ns | 139,648 / 33,576 B |

Peak allocations are separate single traced runs; timing samples are untraced.
Raw evidence is in `accessible-walk-measurement.json`. Small trees may be slightly
slower. These results concern isolated traversal, not full parsing/observation,
build time or CI duration. No dependencies added.

## Current regression and historical evidence

`tests/test_blueprobe_observations.py` owns functional parity and deep-tree
negative coverage, including the public observation output. No old walker
is executed in production. `tests/test_fleet.py` verifies that the old
standalone benchmark file is absent while its JSON evidence is preserved.

The 2026 benchmark figures above remain historical results, not newly
measured CI numbers. The benchmark's special `python -O` subprocess guard
was removed along with that standalone executable. The normal CI test
suite continues to exercise the canonical iterative implementation.
