# C003: parallel execution × evaluation reuse (2026-12-21 JST)

## Provenance and result

- [PR #523](https://github.com/myon-bioinformatics/Aoi/pull/523), measurement head `e76b5cc0cc3b6f34dd29a25366f7bda574cf9716`, base `e1054a4a38b158cacdb4cd847f338ea55dc2f1b6`; actual checked-out PR merge SHA `f27459c61070c69f4aa3088e4f746f461343c8bd` has both parents and the same tree as the measurement head.
- [Run 50640905066, heavy job](https://github.com/myon-bioinformatics/Aoi/actions/runs/50640905066/job/156260763078) completed successfully. [Artifact 17371464984](https://github.com/myon-bioinformatics/Aoi/actions/runs/50640905066/artifacts/17371464984) downloaded and all 40 JSONL records compared exactly with parsed job-log records. The main pytest lane [failed independently](https://github.com/myon-bioinformatics/Aoi/actions/runs/50640905066/job/156260763088) on the workflow step-count contract (15 versus 12); the temporary measurement steps were removed in the follow-up commit rather than weakening that contract. The first cleanup head then failed the [third-party inventory freshness check](https://github.com/myon-bioinformatics/Aoi/actions/runs/50643086810/job/156267607297) because the added regression used one more `pytest.raises`; the inventory snapshot is refreshed from the exact CI-generated diff, and the check is retained.
- Raw immutable observations: [3.12](c003-performance-20261221-3.12.jsonl) (SHA-256 `fe8c8a3ed4799204e5cfe276b338a65d6f726834f6461d9b8985a095defb6ccb`), [3.15](c003-performance-20261221-3.15.jsonl) (SHA-256 `8e52fb37e6de9d58217317a3bb1ffc8183505df102994fbb996e9bf8f5f7eb98`). Both contexts report identical input/source file SHA-256 maps. The experiment ran on Ubuntu 26.04, 4 usable vCPUs, uv 0.14.0, CPython 3.12.16/3.15.3, pytest 9.1.1, xdist 3.9.0, execnet 2.1.2, polars 2.0.0; 2 workers/thread limits 1, plugin autoload and pytest cache disabled. Three trials per arm/version (36 trials total); order rotated/reversed, sequential arms within one job, no new dependencies or workflow. Only the existing three read-only C003 cases are selected.
- All 36 trials completed, each with three identical named passing JUnit cases (108 total) and identical full-output digest `0fb606c7554d64784f26bb6117afea8f51d0ca7acda9e011dccdad1b0a45b332` (123 propositions). Evaluation receipts counted actual evaluations. NagoyAction uses `execute_dependencies` on 3.12 and `parallel_map(process)` on 3.15; reuse is worker-local, not cross-process.

## Medians (n=3 per row)

Wall shows min–max in parentheses; CPU is waited-child core-seconds, RSS is median of each trial's sampled simultaneous command-root and descendant RSS sum peak. J is NagoyAction's CPU-based estimate, not measured energy. Raw observations preserve spread for every metric.

| CPython | backend | fixture scope | evaluations | wall s (range) | CPU s | RSS MiB | estimated J |
|---|---|---|---:|---:|---:|---:|---:|
| 3.15.3 | serial | every test | 3 | 4.955 (4.889–4.974) | 4.987 | 460.2 | 21.24 |
| 3.15.3 | serial | worker-local reuse | 1 | 1.956 (1.934–1.976) | 1.948 | 445.0 | 8.30 |
| 3.15.3 | nagoya | every test | 3 | 3.814 (3.746–3.835) | 5.978 | 955.7 | 25.47 |
| 3.15.3 | nagoya | worker-local reuse | 2 | 2.355 (2.336–2.365) | 4.542 | 971.2 | 19.35 |
| 3.15.3 | xdist | every test | 3 | 3.919 (3.901–4.008) | 6.089 | 900.3 | 25.94 |
| 3.15.3 | xdist | worker-local reuse | 2 | 2.527 (2.510–2.553) | 4.577 | 912.3 | 19.50 |
| 3.12.16 | serial | every test | 3 | 4.726 (4.678–5.396) | 4.790 | 453.1 | 20.41 |
| 3.12.16 | serial | worker-local reuse | 1 | 1.826 (1.822–1.906) | 1.832 | 434.5 | 7.80 |
| 3.12.16 | nagoya | every test | 3 | 3.596 (3.590–3.639) | 5.555 | 862.2 | 23.66 |
| 3.12.16 | nagoya | worker-local reuse | 2 | 2.151 (2.150–2.225) | 4.105 | 858.9 | 17.49 |
| 3.12.16 | xdist | every test | 3 | 3.793 (3.765–3.823) | 5.787 | 881.0 | 24.65 |
| 3.12.16 | xdist | worker-local reuse | 2 | 2.366 (2.350–2.444) | 4.374 | 882.7 | 18.63 |

RSS sampling requests a 20 ms sleep between snapshots; on 3.12 2,205 of 2,212 snapshots were complete and usable; on 3.15 2,362 of 2,372. Partial snapshots were excluded. Shared pages are counted for each process, the observer is excluded, sampling can miss transient processes/peaks, and waited-child CPU is not whole-runner CPU. No real power measurement.

## Interpretation

For these three equal-input tests, **serial reuse wins**: versus serial re-evaluation, median wall falls 61.4% (3.12) / 60.5% (3.15), actual evaluations 3→1. Both parallel backends reduce wall against serial re-evaluation, but with reuse, their two worker-local evaluations and startup costs are slower than serial reuse and require much more aggregate RSS. NagoyAction reuse is faster than xdist reuse in this experiment; not a general backend ranking. Retain the existing module fixture default for these read-only tests; keep changed-input and output-producing tests independent. The opt-in experiment script can reproduce the observation locally using the locked environment. No automatic performance gate/repeat and no claim about whole-CI wall, runner billing, other tests, or the fleet.

## #524 follow-up: 1/2/4 workers and the whole suite with C004 (2026-12-22 JST)

### Provenance

- Measurement vehicle [PR #549](https://github.com/myon-bioinformatics/Aoi/pull/549) (base: a throwaway branch, so pushes to the main PR could not cancel it). Temporary branch-gated steps in the existing `test` job, removed before merge: Python 3.15.3 on the heavy runner, 3.12.16 on the main runner (Ubuntu 26.04, 4 usable vCPUs each). Script: `scripts/c003_performance.py --workers 1 2 4` (C003, 3 repetitions) and `--scope suite` (2 repetitions, rotated/reversed order, one arm at a time).
- Run 2 (primary, one `EPS_COEF_SEED=524` for every arm): [run 50932731945](https://github.com/myon-bioinformatics/Aoi/actions/runs/50932731945), source `5ea8417c`; jobs [3.15](https://github.com/myon-bioinformatics/Aoi/actions/runs/50932731945/job/157229163315), [3.12](https://github.com/myon-bioinformatics/Aoi/actions/runs/50932731945/job/157229163456); raw JUnit + C004 receipts of every arm in artifacts 17496424336 (3.15) and 17498062292 (3.12).
- Run 1 (same arms, suite seed still drawn per arm, so node IDs of the seeded epsilon cases differ): [run 50919794465](https://github.com/myon-bioinformatics/Aoi/actions/runs/50919794465), source `8d946923`; artifacts 17493332165 (3.15) and 17494468350 (3.12). Timing only; it is why run 2 fixes the seed.
- Raw records were parsed from the job logs (artifact download is not reachable from the analysing session): [3.15](scheduler-524-20261222-3.15.jsonl) (SHA-256 `913e30b8ebaf13c1cc2efc92f2dbff0c801a3578481ffd706c7a490478367f8e`), [3.12](scheduler-524-20261222-3.12.jsonl) (SHA-256 `8df8bb5a751542a4c83578fe858cb250e01235d61681d65537bf313a5c46b48a`), both runs, each `context` record carrying its own Actions identity. Medians/ranges below via SakAnalytics `describe`.

### Coverage, seeds and evidence (whole suite, run 2)

Every arm collected the same 2,977 node IDs in 137 modules and ended with 2,944 passed / 33 skipped, including the real C004 class and `NumericCacheIntegration`. 27 of 28 arms had a byte-identical sorted (classname, name, outcome) digest; one 3.12 `xdist -n 4` trial (repetition 1) had a different digest with the same counts. Its raw JUnit is in artifact 17498062292 (`raw-main/1-xdist-4/suite.xml`) and was not inspected here — treat as an open, xdist-only observation. Each arm used a fresh C004 evidence root from `ci_checks.c004_environment` (follow-main source pins); the existing `c004_evidence.verify` passed for all 28 arms, each with one producer receipt and the same receipt file set per case. Receipt bytes are identical across arms only for the two simulation hand-off cases; the other ten carry run-specific timing/identity fields by design. Random seeds drawn inside provider tests (`pythdragoras/tests/test_bitwise_surrogate.py`, `secrets`) cannot be fixed without patching the subtree and stay per-run in every arm.

### Whole suite medians (n=2 per row, run 2)

Wall shows min–max. NagoyAction = one serial pytest subprocess per module (137 launches) scheduled by `parallel_map(process)` (3.15) / `execute_dependencies` (3.12). CPU is waited-child core-seconds; RSS is the sampled concurrent command-tree sum (100 ms poll); PIDs are distinct sampled tree PIDs (test subprocesses included); J is NagoyAction's CPU estimate.

| CPython | backend | workers | wall s (range) | CPU s | RSS MiB | PIDs | estimated J |
|---|---|---:|---:|---:|---:|---:|---:|
| 3.15.3 | serial | 1 | 210.1 (209.3–210.8) | 279.1 | 624 | 742 | 1189 |
| 3.15.3 | xdist | 1 | 210.0 (208.4–211.6) | 282.1 | 692 | 726 | 1202 |
| 3.15.3 | nagoya | 1 | 232.2 (231.9–232.6) | 302.6 | 589 | 867 | 1289 |
| 3.15.3 | xdist | 2 | 142.0 (141.4–142.7) | 317.5 | 1113 | 721 | 1353 |
| 3.15.3 | nagoya | 2 | 166.8 (165.8–167.7) | 316.1 | 833 | 846 | 1347 |
| 3.15.3 | xdist | 4 | 123.7 (123.5–123.8) | 461.0 | 1772 | 751 | 1964 |
| 3.15.3 | nagoya | 4 | 137.4 (137.4–137.5) | 370.6 | 877 | 832 | 1579 |
| 3.12.16 | serial | 1 | 292.3 (290.3–294.2) | 379.1 | 618 | 847 | 1615 |
| 3.12.16 | xdist | 1 | 290.8 (290.1–291.6) | 380.4 | 662 | 791 | 1621 |
| 3.12.16 | nagoya | 1 | 319.9 (319.7–320.1) | 405.0 | 522 | 966 | 1725 |
| 3.12.16 | xdist | 2 | 196.9 (194.3–199.5) | 439.3 | 1064 | 822 | 1871 |
| 3.12.16 | nagoya | 2 | 183.5 (183.2–183.8) | 439.2 | 722 | 974 | 1871 |
| 3.12.16 | xdist | 4 | 178.7 (176.0–181.4) | 632.9 | 1657 | 818 | 2696 |
| 3.12.16 | nagoya | 4 | 155.7 (153.7–157.7) | 571.3 | 1030 | 1034 | 2434 |

Preparation (untimed warm-up collection and C004 source fetch) took 19.1 s (3.15) / 29.7 s (3.12); serial collection alone 14.4–14.5 s / 21.3–21.8 s per repetition. xdist workers and NagoyAction module shards each repeat collection/startup inside their wall. Run 1 (slower runners: serial 288 s / 366 s) shows the same ordering on 3.15 (xdist-4 172.6 s vs nagoya-4 185.0 s) and on 3.12 (nagoya-4 199.1 s vs xdist-4 237.0 s).

### C003 at 1/2/4 workers (n=3 per row, run 2, wall s median)

| CPython | reuse | serial | xdist 1 | nagoya 1 | xdist 2 | nagoya 2 | xdist 4 | nagoya 4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 3.15.3 | every test | 3.082 | 3.225 | 3.196 | 2.439 | 2.330 | 2.058 | 1.862 |
| 3.15.3 | worker-local | 1.229 | 1.363 | 1.320 | 1.511 | 1.428 | 2.056 | 1.877 |
| 3.12.16 | every test | 4.125 | 4.187 | 4.116 | 3.204 | 3.071 | 2.641 | 2.340 |
| 3.12.16 | worker-local | 1.563 | 1.762 | 1.654 | 1.950 | 1.809 | 2.607 | 2.343 |

All 84 C003 trials per run passed the three named cases with the identical evaluator digest; reuse evaluated once at 1 worker, twice at 2, three times at 4 (three cases, one per worker), so 4 workers erase the reuse gain. Serial reuse remains fastest, as in run #523.

### Decision for #524: keep pytest-xdist and execnet

The alternative is equivalent in coverage, outcomes and C004 receipts, but not equal-or-better in wall time under the budget the ordinary CI uses (Python 3.15, 4 workers): NagoyAction module sharding is 11% slower (137.4 vs 123.7 s; run 1: 7%). In exchange it uses 20% less waited CPU / estimated J and about half the sampled aggregate RSS at 4 workers, and on 3.12 it is faster at 2 and 4 workers. At 1 worker both parallel backends only add cost (NagoyAction +10% from 137 launches). So xdist stays for intra-pytest scheduling and NagoyAction stays for heavy module groups; no dependency is removed and no performance gate is added. Not claimed: whole-runner CPU, true physical RAM high-water mark (sampled RSS sum counts shared pages per process), billing, or other repositories.
