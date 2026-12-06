# Formal verification of overlap partitions

DRAgoWing consumes the standalone PythDRagoras finite partition instead of
owning another grouping algorithm or mathematical proof. The exact source and
license are vendored in `vendor/pythdragoras/`; `vendor.lock.json` records the
provider commit, Git blob SHA and SHA-256, with source ref `main`.
The source is also included in the wheel and source distribution.

## Mathematical provider

The integrated provider is [PythDRagoras #124](https://github.com/myon-bioinformatics/PythDRagoras/pull/124),
commit `b539697a61639293e1dba2f5633139a4a1f41785`. Its
[`pythlib/finite_partition.py`](https://github.com/myon-bioinformatics/PythDRagoras/blob/b539697a61639293e1dba2f5633139a4a1f41785/pythlib/finite_partition.py)
accepts supplied Boolean signatures and returns `(pattern, row_indices)` pairs.
Both `load_overlap(..., backend="stdlib")` and the native adapter delegate the
partition to this source. DRAgoWing adds region labels and record fields.

The first condition remains the least significant signature bit. All regions,
including empty ones, are emitted in the original order; repeated rows and
repeated display labels remain distinct source indices. The low-level API
accepts widths 0 through 8, matching the existing figure maximum and bounding
the complete partition at 256 regions. The grid still requires 2–8 conditions.
Larger widths fail before input reading or native backend loading.

The transferred [Lean model](https://github.com/myon-bioinformatics/PythDRagoras/blob/b539697a61639293e1dba2f5633139a4a1f41785/formal/FinitePartition.lean)
uses arbitrary finite row and condition counts:

| Audited theorem in `PythDRagoras.FinitePartition` | Guarantee |
| --- | --- |
| `region_contains_exact_signature` | An index belongs to a region exactly when its signature equals that region's signature. |
| `every_row_once` | Every original index occurs exactly once across the concatenation of all regions. |

The provider's existing Lean workflow audits both declarations with the fixed
Lean toolchain and the parent's shared verifier. This consumer's duplicate
proof and Lean workflow were removed after provider CI and both theorem audits
succeeded. Missing Lean means unverified in the required provider lane; proof
failure, `sorryAx` and unexpected axiom dependencies fail that lane.

## Independent consumer connection tests

`tests/test_formal_overlap_partition.py` calls the actual stdlib `load_overlap()`
on temporary JSONL files. Fixtures supply expected truth vectors directly;
the oracle uses Cartesian Boolean products and a dictionary of row-index
lists. Neither backend, `condition_bits()`, nor the partition provider computes
the expected partition.

The tests enumerate every Boolean pattern for condition counts 0 through 8,
reverse input order, and repeat exact records. All display unit labels are the
same, so label-based joining or deduplication would fail. They compare region
order, each ordered index list, each row's signature, and a frequency table
requiring every original index once. Equal total counts alone could hide a
missing row and a repeated row.

The second fixture combines duplicate conditions, complementary conditions,
null and missing cells, and an always-false null comparison. Three condition
orders verify unreachable empty regions and column permutations. A separate
boundary check rejects width 9 before either backend or input is opened.
The provider also checks empty input, one-shot iterators, Boolean type and
shape validation with an independent oracle.

Existing `tests/test_overlap_stdlib.py` checks native/stdlib parity and scalar
schema boundaries; `tests/test_venn.py` checks figure specifications.
Both backends now share the partition provider, so parity alone cannot validate
partition correctness. The independent consumer oracle remains necessary.
`tests/test_distribution.py` exercises the provider from the installed wheel
outside the source checkout and verifies exact packaged source bytes.

```sh
python -S -m unittest discover -s tests -p test_formal_overlap_partition.py -v
```

## Limits and responsibilities

The mathematical model describes exact signature membership. The connection
between Boolean tuples, bit codes and Python's one-pass bucket algorithm is
tested; it is not a proof of all Python executions. Parsing, null semantics,
native schema boundaries and unsupported-input rejection remain in their
existing consumer adapters. In particular, the three-valued PythDRagoras
`compare_condition()` is not substituted for DRAgoWing's documented false-on-null
native-parity contract.

No statistical analysis, scientific truth or empirical validity follows from a
complete finite partition. PythDRagoras owns the generic operation and proof;
DRAgoWing owns labels and rendering. Plotly, browser appearance, XYZ coordinate
rendering and scientific interpretation are outside the model. The runtime
remains standard-library-only and imports no SakAnalytics analysis modules.
