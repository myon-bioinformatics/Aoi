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

## #524 run 3: fixed seed and semantic C004 receipt parity (2026-12-22 JST)

The #549 review found that run 1's suite parity differences were four `tests/test_epsilon_generality.py` case IDs drawn from a per-arm seed, and that `summary.parity` compared receipt **paths** and accepted exit 1. Run 2 already fixed the seed but kept that weaker parity. [PR #550](https://github.com/myon-bioinformatics/Aoi/pull/550) changes only the comparison in `scripts/c003_performance.py` and measures again:

- 🎲 Seed: `bench_env()` gives every measured subprocess (warm-up, collection, serial, xdist, NagoyAction dispatch and its module shards) the same explicit `EPS_COEF_SEED=524`; the context records it and every suite row lists the JUnit cases that carry it (`…[524]`, 4 per arm). Research tests keep their own randomness; no test changed.
- ✅ Parity per arm = exit 0, `c004_evidence.verify` passed, no failure/error outcome, the same sorted (classname, name, outcome) list as the first arm, **and** the same per-case semantic receipt digest. Failed arms would be recorded with `parity: false`, never dropped.
- 🧾 Semantic receipt digest: every receipt file of a case, JSON/JSONL parsed and key-sorted, after removing run-local metadata only — evidence/provider roots, `started`/`ended`, `*_zlib_bytes`, unittest `N.NNNs` timing, and the identities of 32/64-hex tokens (uuid4 `execution_id` and the run/frame ids, file digests and packet digests derived from it), which become first-seen ordinals so that *which* ids and digests are equal is still compared. Energies, frames, verdicts and every other value must match. Producer receipts (environment facts) are counted, not compared. Locally (3.15.3) two independent C004 runs gave equal digests for all 12 cases, and a one-ulp energy edit or a moved frame id changed only the edited case.

### Provenance (run 3)

- [Run 50957364267](https://github.com/myon-bioinformatics/Aoi/actions/runs/50957364267), PR head `3f1fc4fe`, actual checkout (PR merge) `b34011f4`; jobs [3.15 heavy](https://github.com/myon-bioinformatics/Aoi/actions/runs/50957364267/job/157311399606), [3.12 main](https://github.com/myon-bioinformatics/Aoi/actions/runs/50957364267/job/157311399737); same temporary branch-gated steps as runs 1–2 (removed before merge), Ubuntu 26.04, 4 usable vCPUs, pytest 9.1.1, xdist 3.9.0, execnet 2.1.2. Artifacts `perf524-heavy` 17507994142 (`sha256:0ef27351…`) and `perf524-main` 17508127906 (`sha256:bf30f96a…`) hold every arm's raw JUnit and C004 receipts.
- Raw records parsed from the job logs (artifact download is not reachable from the analysing session): [3.15](scheduler-524-20261222-fixed-seed-3.15.jsonl) (SHA-256 `ef358b894310a88f1470ac626f748628d36bb1041bb6d3ded02dee14943e6094`), [3.12](scheduler-524-20261222-fixed-seed-3.12.jsonl) (SHA-256 `98bdaa66399a6aff37cd71ff782ba33b52fa80282f34953f5556d7fb7c7adebf`). Runs 1–2 files above are unchanged.

### Result: parity holds with the stricter definition

`summary.parity=true` on both Pythons. All 28 suite arms exited 0 with 2,947 passed / 33 skipped of the same 2,980 node IDs in 137 modules, one identical case digest (`3e2637f4…`) — including both 3.12 `xdist -n 4` trials, so run 2's single differing xdist-4 digest did not recur (its raw JUnit remains uninspected) — `c004_evidence.verify` passed with one producer receipt each, and one identical semantic receipt digest set across all 28 arms (byte-identical only for the two simulation hand-off cases, as in run 2). All 84 C003 trials passed with the same evaluator digest.

### Whole suite medians (n=2 per row, run 3)

Same columns as run 2. The 3.15 heavy runner was slower than in run 2 (serial 305 vs 210 s) and the 3.12 runner faster (249 vs 292 s), so compare arms within a row group, not across runs. 4,333 of 34,483 (3.15) and 4,691 of 26,141 (3.12) RSS snapshots were partial and excluded.

| CPython | backend | workers | wall s (range) | CPU s | RSS MiB | PIDs | estimated J |
|---|---|---:|---:|---:|---:|---:|---:|
| 3.15.3 | serial | 1 | 304.6 (302.7–306.6) | 408.6 | 622 | 888 | 1741 |
| 3.15.3 | xdist | 1 | 305.8 (305.5–306.0) | 411.9 | 699 | 876 | 1755 |
| 3.15.3 | nagoya | 1 | 344.8 (343.6–346.1) | 450.2 | 567 | 1024 | 1918 |
| 3.15.3 | xdist | 2 | 202.3 (201.7–202.9) | 465.7 | 1112 | 897 | 1984 |
| 3.15.3 | nagoya | 2 | 247.0 (244.1–250.0) | 470.1 | 841 | 1030 | 2002 |
| 3.15.3 | xdist | 4 | 195.1 (193.6–196.7) | 724.0 | 1729 | 929 | 3084 |
| 3.15.3 | nagoya | 4 | 210.1 (208.5–211.6) | 562.4 | 887 | 1014 | 2396 |
| 3.12.16 | serial | 1 | 249.3 (232.9–265.7) | 334.5 | 613 | 794 | 1425 |
| 3.12.16 | xdist | 1 | 243.6 (239.8–247.5) | 325.8 | 675 | 792 | 1388 |
| 3.12.16 | nagoya | 1 | 267.5 (264.7–270.3) | 342.0 | 538 | 945 | 1457 |
| 3.12.16 | xdist | 2 | 176.4 (168.6–184.1) | 402.9 | 1065 | 826 | 1716 |
| 3.12.16 | nagoya | 2 | 158.3 (143.7–172.9) | 389.4 | 703 | 947 | 1659 |
| 3.12.16 | xdist | 4 | 156.7 (153.0–160.5) | 570.9 | 1662 | 857 | 2432 |
| 3.12.16 | nagoya | 4 | 129.0 (123.7–134.3) | 473.0 | 1043 | 962 | 2015 |

C003 (n=3, wall s median; serial / xdist 1 / nagoya 1 / xdist 2 / nagoya 2 / xdist 4 / nagoya 4): 3.15 every test 4.560 / 4.920 / 4.660 / 3.616 / 3.472 / 3.073 / 2.820, worker-local 1.803 / 2.051 / 1.941 / 2.244 / 2.138 / 3.042 / 2.788; 3.12 every test 3.327 / 3.458 / 3.384 / 2.734 / 2.543 / 2.239 / 1.974, worker-local 1.385 / 1.458 / 1.399 / 1.670 / 1.582 / 2.210 / 1.964. Serial reuse remains fastest.

### Decision for #524 stands: keep pytest-xdist and execnet

With a fixed seed and semantic receipt parity, NagoyAction module sharding is now *shown* equivalent in coverage, outcomes and C004 receipt content, and the timing pattern repeats run 2: at the ordinary CI budget (3.15, 4 workers) it is 7.7% slower than xdist (210.1 vs 195.1 s; run 2: 11%) for 22% less waited CPU / estimated J and about half the sampled RSS; on 3.12 it is faster at 2 and 4 workers; at 1 worker it only adds cost. No dependency removed, no performance gate added; same non-claims as above.
