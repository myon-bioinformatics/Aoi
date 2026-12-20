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
