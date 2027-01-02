# SakAnalytics

🌐 [GitHub Pages](https://myon-bioinformatics.github.io/SakAnalytics/) · 🏠 [Portfolio](https://myon-bioinformatics.github.io/)

<p align="center">
  <img src="https://myon-bioinformatics.github.io/SakAnalytics/icon.png" alt="SakAnalytics icon" width="160" />
</p>

[Icon](https://myon-bioinformatics.github.io/SakAnalytics/icon.png) · [Favicon](https://myon-bioinformatics.github.io/SakAnalytics/favicon.png)

> The numbers speak, but they haven't said everything yet.
>
> Team-season metrics, remaining-game and clinch-magic simulation, and synthetic-league experiments for NPB baseball game records. Split out from Aoi's sakanalytics/ (git subtree).

![SakAnalytics](https://github.com/myon-bioinformatics/Aoi/raw/main/docs/images/sakanalytics.webp)

*Concept image (a figure for sharing the idea; not the actual data or HTML structure)*

## Role in Aoi

**Analysis of team and season trends.**

| Challenges | Approach | Outcomes & value |
|---|---|---|
| Match records are hard to analyze | 1. Compute metrics | Data-driven analysis |
| Numbers are hard to visualize and interpret | 2. Project the remaining games | A visible outlook |
| The analysis procedure is unclear | 3. Compute clinch numbers and simulate leagues | Easier comparison and discussion |

Topics: data analysis, sports, visualization

## Overview

Builds team × season metrics from observation datasets (one game per line: `key, date, home, away, hs, as`).
It only measures; it does not exclude or judge good and bad (that is the job of PythDRagoras and the analysis settings).

Team membership and display names are given explicitly in the analysis settings' `[teams]`. If an undefined team appears, it is an error rather than being silently dropped.

The main columns are listed at the top of `sakalib/team_season.py`. Rank (`rank`) is a value derived from winning percentage and
does not reproduce the official tie rules, so ties are marked `rank_tie = true`.

There are also the outlook for remaining games, CS probability, and clinch magic numbers (`sakalib/season_simulator.py`, [docs/season-simulator.md](docs/season-simulator.md)), annual stats auditing (`sakalib/annual_audit.py`), and synthetic league generation (`sakalib/synthetic_league.py`).

This repository was split out from the [Aoi](https://github.com/myon-bioinformatics/Aoi) subproject [`sakanalytics/`](https://github.com/myon-bioinformatics/Aoi/tree/main/sakanalytics) (see "Relationship with Aoi" below).

### Portable basic team-season SQL

[`sakalib/team_season.sql`](sakalib/team_season.sql) is the basic aggregation statement for SQLite and DuckDB-Wasm. Its input is a table named `team_games`, with the columns `season, team, team_name, league, rf, ra, is_home` produced by `to_team_games(read_games(...), teams)`. Keep the existing duplicate-key and unknown-team validation before passing rows to SQL. Missing scores count toward G but not W/L/T, and are reported separately. Undefined rates and their ranks are NULL; the legacy full Polars table retains its existing behavior.

Browser consumers can acquire the pinned `duckdb`, `duckdb-eh` and `flechette` assets through [MAKIMONO](https://github.com/myon-bioinformatics/MAKIMONO/blob/main/docs/browser-modules.md). After loading validated rows into `team_games` on a MAKIMONO connection, run `tableFromIPC(await queryIPC(connection, sql)).toArray()`, where `sql` is the contents of the statement above. Reuse the connection for subsequent queries; do not load the engine on pages that do not need it. There is no new loader or SQL engine here. The full Python season analysis still uses Polars: remove it only after the rest of its metrics and browser performance are verified.

## Installation and usage

### Public entry and generic metrics (`sakanalytics.py`, `sakalib/metrics.py`)

`sakanalytics.py` is the domain-independent public entry: standard library only, delegating to `sakalib/metrics.py`. Run from a checkout or install with `uv tool install .`; a standalone consumer of the calculation API can vendor `sakalib/metrics.py` directly. It has 📐 `check_eps` / `lift` (ε as a symbol: detect a value exactly on a boundary, lift it only when a caller passes ε), 📊 `describe`, ⚖️ `compare` / `boundary`, 📈 `scale` (`log_scale` / `linear_scale` / `adjust_narrow` / `round_score`), with comma-separated and CSV input for the numeric commands. `observed_proportion(numerator, denominator, total)` returns the observed fraction, exact counts and inconclusive count; a zero observed denominator returns `None`. It does not decide pass/fail or reinterpret unobserved units as failures. `paired_sample_summary(pairs)` accepts explicitly matched `(sample_id, baseline, candidate)` observations with `None` for missing values. It returns summaries of the matched sides and paired differences, nearest-rank empirical p25/p50/p75/p95/p99 and IQR, direction counts and rates, and missing sample IDs. It reuses `describe` and `observed_proportion`; it neither aligns environments nor invents thresholds, filters outliers, imputes missing observations, or decides acceptance. Small-sample percentiles are descriptive, not guarantees about a population. `conditional_observed_proportion` accepts `(sample_id, condition, outcome)` records with explicit true/false/unknown cells, reuses `observed_proportion` for each known condition stratum, and reports finite-sample lower/upper bounds for missing outcomes (unknown condition membership stays separate). `paired_sample_summary` also returns positive/negative difference magnitudes; `pythagorean_balance(favorable, adverse, exponent=...)` gives a scale-invariant power-ratio score of nonnegative same-unit magnitudes, with explicit exponent and undefined 0/0. For a smaller-is-better metric the negative difference mass is favorable. No calibrated probability, fitted exponent, threshold, confidence interval, or automated adoption decision is inferred. Use yourself for observed runtime conditions, xprobe for raw measurement and detection, PythDRagoras for explicit predicates, and the consuming domain for final selection. For paired performance observations, the caller retains the observation conditions (workload, unit, runtime, and runner), evaluates equality with PythDRagoras, and passes only verified comparable values to the paired statistic. Preserve excluded sample IDs as `(sample_id, None, None)`; `conditional_observed_proportion` can separately count known mismatches and unknown conditions, without treating them as regressions or dropping them from planned coverage. Team × season metrics, simulation and sequence convergence are in `sakalib/` (below).

`combination_space_size(n, min_order=1, max_order=k)` counts unordered subsets of
distinct items of inclusive sizes 1 through k (or from an explicit lower
bound), without enumerating them. It returns an exact integer; sizes above n
contribute zero and size zero counts the empty subset. Selection budgets,
observed cases, completeness policy and verdicts belong to the caller.

`weighted_observed_proportion(weights, observations)` extends this counting to a
declared population: `weights` maps stable unit IDs to finite nonnegative
numbers; `observations` maps those IDs to `True`, `False` or `None`. Missing IDs
and `None` remain inconclusive. An observation with an undeclared ID is an
error. Callers validate evidence and resolve retries or duplicate records
before creating these mappings; this function cannot recover duplicate keys
that a mapping already discarded.

The result reports `counts` (the existing `observed_proportion` contract),
`weighted` (successful, conclusive, total and inconclusive weight, plus the
successful/conclusive rate), `count_coverage` and `weight_coverage` (conclusive
units divided by the entire declared population). A single success with 99
units of unobserved weight can therefore have a weighted success rate of 1
and weight coverage of 0.01. Zero-weight units still count; empty or zero-weight
denominators produce `None`, never a substituted success. Weight sums and
ratios are floating-point values, while unit counts remain exact integers.
The caller owns role/proposition identity, weight selection and any acceptance
or scheduling policy; a high observed rate alone is no completeness claim.

`observed_density(count, exposure)` reports a nonnegative integer count per
finite nonnegative exposure, such as unique propositions per role or unique
detections per measured second. A density can exceed 1. The result keeps
`count`, `exposure`, `rate` and `none_reason`; unknown exposure (`None`) and
zero exposure yield a `None` rate with distinct reasons (`exposure_unknown`
and `zero_exposure`). Zero count with positive exposure has rate 0. Callers
specify units and observation windows and deduplicate before counting. An
unmeasured duration must not be replaced with zero or another timing estimate.

```bash
python sakanalytics.py 0 --lo 0 --eps 0.1             # boundary (the default command)
python sakanalytics.py describe 1 2 3
python sakanalytics.py scale 1 10 --anchor 10
python sakanalytics.py scale --linear --factor 0.97 3 4
uv tool install . && sakanalytics 0 --lo 0 --eps 0.1
# Or: uv tool install git+https://github.com/myon-bioinformatics/SakAnalytics.git
```

Omit `--eps` to detect a boundary without changing the value.

```bash
sakanalytics 0 --lo 0
# {"original": 0.0, "value": 0.0, "boundary": true}
sakanalytics 0 --lo 0 --eps 0.1
# {"original": 0.0, "value": 0.1, "boundary": true}
sakanalytics 0.5 --lo 0 --hi 1
# {"original": 0.5, "value": 0.5, "boundary": false}
sakanalytics 0 --lo 0 --eps -1  # invalid epsilon: exit 2
```

PCM WAV, FFT/STFT, filters and silence detection moved to [SciSeqInfSuites](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/main/ssislib/signal.py). Use its canonical `python -S -m ssislib.signal` CLI. No legacy alias is provided.

The rest of the repository needs Python 3.12+ (✅ 3.12 confirmed by SHA comparison / 🧪 built and tested on the newest 3.x / ⭐ recommended: the newest 3.x) and [uv](https://docs.astral.sh/uv/). 📦 There are no runtime dependencies: `sakanalytics.py` is standard library only. 🧮 polars is in the `dev` group, for the internal analyses in `sakalib/`. ortools is optional; exact solving (`sakalib/season_exact.py`) runs only when `npb/season-requirements.txt` is installed.

```bash
git clone https://github.com/myon-bioinformatics/SakAnalytics.git
cd SakAnalytics
uv sync
uv run python sakalib/team_season.py --help
uv run python sakalib/team_season.py --games <games.jsonl> --config <analysis.toml> --out <season.jsonl>
```

The input `--games` is an observation dataset (one game per line: `key, date, home, away, hs, as`, the form [QueRyu](https://github.com/myon-bioinformatics/QueRyu) builds), and `--config` is the analysis settings TOML including `[teams]`. If batting, fielding, or line score observations exist, `--batting`, `--fielding`, and `--linescore` add columns.

Zero handling: a "vs. the other teams of the league" column is null (not NaN, not 0) when there is no other team to compare with. Any NaN or ±inf that still reaches the output table is turned into null and counted. `--meta-out <run.json>` records that count per column, the polars version, and the named tolerances (`TOLERANCES`: the values that used to be written as bare literals such as `1e-9`; the values are unchanged, and they are a record of what was used, not recommended values). `--wave-eps EPS` is opt-in and described under [ε](#ε-epsilon); without it the output is unchanged.

#### Affine moments and variance bounds

`affine_moments(mean, variance, scale=a, offset=b)` reports the mean, population variance and population standard deviation of Y=aX+b.

$$
E[Y]=aE[X]+b,\quad \operatorname{Var}(Y)=a^2\operatorname{Var}(X)
$$

The offset cancels in Y−E[Y]. For example, variance 3 and scale 4 yield 48 regardless of offset. The sign of the scale does not make variance negative.

`population_variance_upper_bound(lo, hi)` returns (hi−lo)²/4, a population-variance upper bound (not a measured variance or sample-variance bound). It is sharp when the distribution is evenly split between both endpoints. Nonfinite inputs and inverted intervals are rejected. Floating-point results are ordinary numerical approximations, not outward-rounded interval arithmetic.

## Layout

Only the public entry `sakanalytics.py` (and `conftest.py`) sits at the top; generic metrics live in `sakalib/metrics.py`. Sub-feature modules live in the `sakalib/` package (`sakalib/*.py`, imported as `sakalib.*`), while non-code NPB season fixtures and optional OR-Tools requirements remain in `npb/`. Tests put `.` on `pythonpath` (`pyproject.toml`), and inside Aoi the path is set by Aoi (`aoi.py`).

| File | Contents |
|---|---|
| `sakanalytics.py`, `sakalib/metrics.py` | Public entry and canonical generic implementation, standard library only (see above). Includes 📈 `scale`, boundary and descriptive statistics |
| `sakalib/team_season.py` | CLI. Team × season metrics (main columns listed at the top) |
| `sakalib/season_simulator.py`, `sakalib/season_exact.py` | Outlook for remaining games (standard library) and optional OR-Tools clinch determination ([docs/season-simulator.md](docs/season-simulator.md), [historical pre-implementation plan](docs/season-simulator.md#historical-pre-implementation-plan)); sample TOON and optional `season-requirements.txt` remain in `npb/` |
| `sakalib/annual_audit.py` | Auditing annual team tables (integer fields and published digits) |
| `sakalib/synthetic_league.py`, `sakalib/league_laboratory.py` | Synthetic leagues with annual stats fixed first, and experiments on them |
| `sakalib/neighbors.py` | Descriptive neighbors that don't use results |
| `sakalib/proposition_seed_audit.py`, `sakalib/synthetic_rule_discovery.py` | Seed sensitivity of propositions, and tracking on synthetic data only (uses PythDRagoras) |
| `sakalib/moshimo_box.py` | Moshimo Box (もしもボックス) for proposition generation: dials for a proposition's converse, inverse and contrapositive rates. The original's rate has no dial; it is read out (optional readout uses PythDRagoras) |
| `sakalib/moshimo_pool.py` | Moshimo Pool (もしもプール; stdlib + locked PythDRagoras, no Polars): every formula a `rule_search` pool contains on its 2x2 table, a census by zero cells, and where the boundary formulas rank against the top-K cut. Stdlib + polars only (no numpy) |
| `tests/` | pytest, one file per module or feature (`test_<module>.py`; `test_sakanalytics.py` is the generic file, `test_neighbor_retention.py` pairs with [Nearest-candidate retention](#nearest-candidate-retention)). `test_fleet.py`: CI pins, vendor lock and dispatch, Node entries, the launcher and the benchmark `-O` guard, through the parent's shared checks (`vendor/fleet_check.py`, pinned in `vendor.lock.json`). `test_no_sibling_imports.py`: the Aoi boundary |

## Moshimo Box (もしもボックス)

A proposition "if A then B" and its converse, inverse and contrapositive all read the same 2x2 table of units. In proposition generation (`pythdragoras/rule_search.py`) a candidate rule is ranked by the Matthews correlation (MCC) of that table, counting its precision (the original's rate) and its recall (the converse's rate). Ranking by the original's own accuracy invites tuning toward it, so the box does the opposite: it never touches the original, turns the other three forms, and reads out what happens to the original's rate and to the ranking score (`mcc`). The box turns **three dials only: converse, inverse, contrapositive**. There is no dial for the original proposition: with the number of units fixed, the three rates fix the table, so the original's rate is a readout, never an input. Its odds are exactly the product of the dials' odds, `logit(original) = logit(converse) + logit(contrapositive) - logit(inverse)`: with the other two dials held, a higher converse or contrapositive raises the original, and a higher inverse lowers it.

```bash
uv run python sakalib/moshimo_box.py --converse 0.6 --inverse 0.7 --contrapositive 0.8 --n 168 --sweep converse=0.3,0.5,0.7,0.9
# read each table back through PythDRagoras' own evaluator (needs PYTHONPATH=<Aoi>/pythdragoras)
uv run python sakalib/moshimo_box.py --converse 0.6 --inverse 0.7 --contrapositive 0.8 --n 168 --readout usually
# start from a real proposition and turn its inverse (path is Aoi's cycles/c001-chunichi/outputs/propositions.jsonl)
uv run python sakalib/moshimo_box.py --ledger propositions.jsonl --id P1 --sweep inverse=0.6,0.8,0.9
```

Three ways to use the other forms without touching the original:

- **Start from a real proposition.** `--ledger propositions.jsonl --id P1` reads the proposition's own converse, inverse, contrapositive and n from its 2x2 table (`metrics`), so "what if its inverse were 0.9?" is asked of a real rule. The first row of an unswept run is the proposition's own table.
- **Room and break-even.** `--threshold 0.75` (taken from the proposition with `--ledger`) prints how far the original is above or below the threshold, one number in logit units, and for each dial the value that would put the original exactly on the threshold with the other two held. It is the point estimate meeting the threshold, not the verdict flipping: the verdict also asks the confidence interval to clear it (`--readout` shows the verdict).
- **The ranking score over the four forms.** The tables print `J` and `MK` next to `mcc`: informedness `J = converse + contrapositive - 1` and markedness `MK = original + inverse - 1` (`P(B|A) - P(B|not A)`). They share the numerator `ad - bc`, and `mcc^2 = J * MK` exactly. The original shows up only inside `MK`, paired with the inverse.

Mapping to classification metrics (A predicts, B is the target): original = precision, converse = recall, contrapositive = specificity, inverse = negative predictive value.

The units are synthetic model checks (no randomness, never NPB observations). A dial must be strictly between 0 and 1; at the boundary a cell is empty. By default the box stops there with a message instead of substituting a number. The same holds for real propositions: one with a form at exactly 0 or 1 (a zero cell) or with an empty row or column (the condition holds for every unit, or never holds, so a form has no unit) is refused. Giving an ε changes only the zero-cell case (see [ε](#ε-epsilon)).

## Moshimo Pool (もしもプール)

`pythdragoras/rule_search.py` tries every formula the candidate file allows, ranks them by MCC and keeps the top K; only those can be registered as propositions. Everything else never meets the converse, inverse and contrapositive a registered proposition is judged by, and it is where the zero cells are. A zero cell puts two forms on the boundary at once: `a = 0` makes the original and converse 0, `b = 0` makes the original and contrapositive 1 (no counterexample), `c = 0` makes the converse and inverse 1, `d = 0` makes the contrapositive and inverse 0. An empty row or column leaves a form with no unit (`rule_search` scores that table MCC 0.0 without saying so; `silent_zero_mcc` counts them). The Moshimo Box refuses an empty row or column always, and a zero cell unless an ε is given (`--eps`); the pool counts them ahead of time and substitutes nothing.

```bash
uv run python sakalib/moshimo_pool.py --season outputs/season.jsonl --config analysis.toml --candidates rule_candidates.toml --top 20 --list 10 --json pool.json
```

It reads the same inputs as `rule_search` (units with the config's `[[exclude]]` applied and empty values in used columns dropped, the same formulas, the same ordering key) and counts with Python integers as bit sets, so numpy is not needed (if a numpy-based step is ever needed in a lean environment, Aoi's `shrink/numpy_min.py` route applies). The census lists, per zero-cell pattern, the number of formulas, the number of different unit sets they pick (logically equivalent formulas pick the same units), the share, how many are in the top K, and which forms sit on the boundary; then the best-ranked boundary formulas with their rank by MCC (ties share a rank). A row without a boundary can be given to the box: `sakalib.moshimo_box.anchor(row)`.

Moshimo Pool's integer MCC and `synthetic_rule_discovery.score`'s integer classification metrics use the locked PythDRagoras [`classification_metrics`](vendor/pythdragoras.py) API. SakAnalytics retains the selected population, unit identities and report fields. A pool scan reuses at most 128 computed tables through a scan-local standard-library LRU cache; scans do not share that cache. The pool keeps its declared `rule_search` convention of ranking an undefined MCC as `0.0` while counting it in `silent_zero_mcc`; synthetic discovery preserves undefined metrics as `None`.

On Aoi's c001 pools the top 20 match `outputs/rules.jsonl` and `outputs/rules_r21.jsonl` exactly (a test checks this when Aoi is present). As of 2026-10-25, with the R11 and R21 candidate files, no boundary formula reaches the top 20 in either: 515 of 9,730 formulas (220 different unit sets) and 22,218 of 1,198,337 (3,207 different unit sets).

## ε (epsilon)

ε is a symbol here. Its value, and how a lifted result should be treated afterwards, are not decided, so nothing in this repository picks a number: `eps` is always passed in by the caller, `None` (the default everywhere) means "do not lift", and with `None` the output tables are what they were before (when this was added the default output was compared with the pre-ε code and was identical; tests check that no `wave_lifted` column appears and that a fit off the boundary does not move at all). The only addition in the default run is the `epsilon` record in `--meta-out`, which says `None`. The boundary is still detected and counted with `None`, so the places where ε would matter are visible without choosing it.

| Where | What is detected | What ε does (only when passed) |
|---|---|---|
| `sakalib/team_season.py --wave-eps EPS` (`season_trajectory(..., wave_eps=)`) | the undamped wave, λ = 0 (the fit's boundary rows) | replaces λ = 0 by ε in that row; a `wave_lifted` column says which fits were lifted; `--meta-out` records `epsilon` (the ε and how many fits sit on the boundary) |
| `sakalib/moshimo_box.py --ledger … --id … --eps EPS` (`table_of`, `anchor(record, eps)`) | a zero cell of a real proposition's 2x2 table (a rate exactly 0 or 1, its logit infinite) | the cell becomes ε units; the table is then exact (fractional cells: no unit list, no `--readout`); the lifted cells are printed and written to `--json` |

What is lifted is a boundary of a parameter or of a table, and only a value that is exactly on it. What is not:

- 0/0, an empty row or column of the table (including a condition that never holds). The quantity is undefined, not small; lifting `a` and `b` by the same ε would invent an original rate of 1/2. It stays null / refused.
- A true zero in the data, or a value that is correctly 0 (`sin(0) = 0` at the first point of a wave: the angle is not a boundary of anything).
- The denominator of a noisy ratio such as `k_eff = logit / log(RF/RA)`: lifting it drags the value toward a made-up number, so it stays null behind a named threshold (`K_EFF_MIN_LOG_RATIO`).

Measured behaviour, so that the value can be decided later:

- Wave fit: with λ = ε the end error and the rmse change linearly in ε, and the settling position grows like `x0 + ln(amp / WAVE_SETTLE) / ε` (it goes to infinity as ε → 0; the undamped wave never settles).
- Moshimo Box: the logit-based numbers (the original's logit, the headroom `gap`) move with `log(1/ε)` (about 6.91 logit units between ε = 1e-3 and 1e-6), while `mcc` is defined at a zero cell and moves only by about ε. On Aoi's proposition ledger as of 2026-10-25, 57 of 114 propositions can be anchored without ε, P62 and P63 are the two zero-cell ones (ε needed), and the other 55 have an empty row (refused with or without ε).
- ε too small for float64 (`50 / (50 + 1e-20)` is exactly 1) is refused with a message instead of silently staying on the boundary.

## Tests

Historical measurements: [Nearest-candidate retention](#nearest-candidate-retention).

Cycle data (`cycles/`) and [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) (`propositions`) stay in Aoi. They are not copied; Aoi's main is checked out and passed in. CI resolves that SHA at run time with `git ls-remote https://github.com/myon-bioinformatics/Aoi refs/heads/main`.

```bash
git clone https://github.com/myon-bioinformatics/Aoi.git .test-deps/aoi
git -C .test-deps/aoi checkout main
AOI_ROOT=$PWD/.test-deps/aoi uv run --locked pytest -q --junitxml=reports/junit.xml
```

- CLIs take paths such as `--cycle-dir` explicitly. Tests receive Aoi only through `AOI_ROOT` and ask Aoi's `aoi_paths.py` for data locations.
- If `AOI_ROOT` doesn't point to Aoi (no `cycles/`), pytest stops at the start and gives the reason.
- There are no runtime dependencies; polars (for `sakalib/`) is in the `dev` group. ortools is optional; exact solving runs only when `npb/season-requirements.txt` is installed, and otherwise those tests are skipped. CI installs it for the tests only (Python 3.14, ortools has no newer wheels yet).
- In addition, tests use Aoi at `AOI_ROOT`.
  - Cycle data in `cycles/`.
  - PythDRagoras's `propositions`: `sakalib/proposition_seed_audit.py` and `sakalib/synthetic_rule_discovery.py` (its directory comes from Aoi's `aoi.py`: `conftest.py` appends `aoi.environment()`'s import paths after this repository; SakAnalytics names no sibling directory).
  - `tests/test_no_sibling_imports.py` confirms that no other Aoi sibling subprojects or `scripts/` are used (`propositions` is the known exception).

CI (`.github/workflows/ci.yml`) does the same on the newest Python 3.x (older versions get the 3.12 SHA comparison only). The default ref is `refs/heads/main`, overridable via `aoi_ref` in `workflow_dispatch`. The resolved SHA is left in the job summary. pytest is `uv run pytest`. 🐺 That full run is wrapped by Err-o-RoadRunner's `erroroadrunner.py run --timeout 300` (300 seconds; exit code and `reports/junit.xml` unchanged): a hang is stopped before the 10-minute job limit with its last words kept. 🎭 The declared propositions `finishes` (`timed_out == false`), `not_hung` (`hung == false`) and, reported only, `keeps_talking` (`longest_silence_seconds < 60`) are then gated by NagoyAction's `role-report`, judged by the locked `vendor/conditions.py`; facts and the role report are kept as the `sentinel-py3.x` artifact.

In parallel, it resolves the parent [myon-bioinformatics](https://github.com/myon-bioinformatics/myon-bioinformatics)'s main with `git ls-remote` and the repository id, leaves that SHA in the summary, and then runs `pilot/vendor_dispatch.py` in verification mode against this repository's `vendor.lock.json` (without `--record`). Node is 24+, and that job's Python is 3.11+. Skipped rows are only reported; a mismatch with a recorded digest fails. This repository vendors no files from other repositories, so `files` in `vendor.lock.json` is empty.

### Nearest-candidate retention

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
unchanged input. The old `exec(git show ...)` benchmark and subprocess guard were removed. The [historical receipt](#neighbor-retention-measurement-toon) preserves the figures and claimed 30-subset parity; CI does not remeasure them.

CPython 3.12.14/Linux, one warmup plus three alternating timing repetitions:
median 25.401 ms baseline versus 25.819 ms current. Separate single-run traced
peak: 216288 versus 191770 bytes (about 11% lower, including report allocations).
Input construction excluded.
The small timing regression and single memory sample do not establish a general
speedup; this is a modest temporary-memory improvement. No build-time or CI
improvement is claimed. Full integration tests remain in CI.

#### Validation policy

`test_neighbor_retention.py` checks the current `sakalib.neighbors.discover`; `test_fleet.py` freezes the receipt and checks the retired executable is absent. Historical parity is not a current gate, including under CPython `-O`.

#### Neighbor retention measurement (TOON)

Original [JSON receipt](https://github.com/myon-bioinformatics/SakAnalytics/blob/1566912f13a2d626ae4af86d10a39cff2689825f/docs/neighbor-retention-measurement.json); historical values, frozen by CI SHA-256.

```toon
baseline_sha: 95cfacd4f8aeb29eda0696a61f503e25a8789fce
seed: 20261104
python: "3.12.14 (main, Aug 25 2026, 14:00:49) [Clang 22.1.3 ]"
rows: 200
samples_ns:
  baseline[3]: 25358391,26221972,25400885
  current[3]: 25819405,26692180,25405283
median_ns:
  baseline: 25400885
  current: 25819405
one_run_peak_bytes:
  baseline: 216288
  current: 191770
parity: complete report equality including 30 smaller subsets
```

## Relationship with Aoi

This repository was split out from the [Aoi](https://github.com/myon-bioinformatics/Aoi) subproject [`sakanalytics/`](https://github.com/myon-bioinformatics/Aoi/tree/main/sakanalytics).
The parent is Aoi (Aoi's parent is [myon-bioinformatics](https://github.com/myon-bioinformatics/myon-bioinformatics)). It is registered in Aoi's [`child-heads.json`](https://github.com/myon-bioinformatics/Aoi/blob/main/child-heads.json), and its tree equals Aoi's `sakanalytics/` at registration time (including `.github/`, `pyproject.toml`, `uv.lock`, `conftest.py`, `.gitignore`, and this README). It syncs with `git subtree` ("Syncing with Aoi" below; the full procedure is in Aoi's [docs/child-repositories.md](https://github.com/myon-bioinformatics/Aoi/blob/main/docs/child-repositories.md)).
This README starts from the same file as Aoi's `sakanalytics/README.md`. Links to documents and data inside Aoi are written as GitHub URLs so they open from either place.

### Source hashes

`aoi_paths.py` lives in only one place, Aoi's top level (not in this repository). CLIs take `--cycle-dir`, and tests take only `AOI_ROOT`.

Aoi owns the immutable experiment provenance: the historical source, input and artifact SHA-256 values are checked against pinned Git history in Aoi. SakAnalytics instead replays the saved observations and all 2,240 seed plans with the current checkout. Only the three source-identity fields may differ, and the replay's reported digests must match the files actually used. All other result fields and input/artifact digests remain exact. Pull requests, main and scheduled checks use the same replay policy; no baseline or declaration is rewritten.

NPB-specific assumptions (number of teams, rounding, and head-to-head columns in annual tables, the CS rules preset `npb_rules()`, and the 2022 verification `season_verify_2022.py`) live in Aoi's `aoi_npb.py` and `scripts/`, and are received here as `AuditRules` and `Rules`.

### Syncing with Aoi

This repository is a subtree of Aoi's `sakanalytics/`. No files are excluded, and the tree of Aoi's `sakanalytics/` equals this repository's tree. Inside Aoi, `sakanalytics/.github/` does not run (GitHub reads only the repository root's `.github/`), and `sakanalytics/conftest.py` checks `AOI_ROOT` the same way under Aoi's pytest.

- The history was split out, preserving history, from `sakanalytics/` in Aoi `0a1751a60ac64708d679f22950aa2b14cf688efd` (main, the merge commit of #57) (main `67c8781b0e606ab41f56f717c2a84efa67b98533`; the tree at split time, `a54fc414f1959f7619619c0ae9398ff2fe8fbcbb`, equals Aoi's `sakanalytics/`).
- This history is not connected to Aoi's history, so a join is added to Aoi once. A squash commit with this repository's main commit in `git-subtree-split:` (tree equal to this repository) becomes the second parent of a merge that doesn't change Aoi's tree. After the join, `git subtree` starts from it.
- The join must remain as the second parent. Aoi PRs containing a join are merged with a merge commit, not squashed (squashing drops the second parent and `git subtree pull` and `split` stop).
- The `git-subtree-split:` commit must be on this repository's main. When squash-merging a PR here changes main's sha, a join with the same tree is re-added in Aoi.

Child → Aoi (on a branch made from Aoi's main):

```bash
git subtree pull --prefix=sakanalytics https://github.com/myon-bioinformatics/SakAnalytics.git main --squash
test "$(git rev-parse HEAD:sakanalytics)" = "$(git rev-parse FETCH_HEAD^{tree})"   # when Aoi has no unsynced changes
```

Aoi → child (on Aoi's main):

```bash
git fetch https://github.com/myon-bioinformatics/SakAnalytics.git main   # bring the split's starting commit local
git subtree split --prefix=sakanalytics -b sync/sakanalytics
test "$(git rev-parse sync/sakanalytics^{tree})" = "$(git rev-parse HEAD:sakanalytics)"
git push https://github.com/myon-bioinformatics/SakAnalytics.git sync/sakanalytics:refs/heads/<new-branch>
```

- Open a PR to this repository from the pushed branch. After merging, do the "child → Aoi" pull in Aoi to reattach Aoi's starting point to this repository's main (squash merges don't keep the split commits on main).
- Aoi's `scripts/check_child_heads.py --fail-on-diff` compares the tree of the sha registered in Aoi's `child-heads.json` with Aoi's `sakanalytics/`.

## Related subprojects

Each subproject of the parent [Aoi](https://github.com/myon-bioinformatics/Aoi) is its own repository. They are listed with their location in Aoi (subtree). The list and registration details are in Aoi's [docs/child-repositories.md](https://github.com/myon-bioinformatics/Aoi/blob/main/docs/child-repositories.md).

| Repository | Location in Aoi | Role |
|---|---|---|
| [BlueProbe](https://github.com/myon-bioinformatics/BlueProbe) | [`blueprobe/`](https://github.com/myon-bioinformatics/Aoi/tree/main/blueprobe) | Observation and extraction (reads saved HTML/CSS/DOM and records what is there) |
| [QueRyu](https://github.com/myon-bioinformatics/QueRyu) | [`queryu/`](https://github.com/myon-bioinformatics/Aoi/tree/main/queryu) | Fetching and building observation datasets (caches with provenance) |
| **SakAnalytics** (this repository) | [`sakanalytics/`](https://github.com/myon-bioinformatics/Aoi/tree/main/sakanalytics) | Metrics and statistics from observation data (team × season metrics, outlook for remaining games) |
| [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) | [`pythdragoras/`](https://github.com/myon-bioinformatics/Aoi/tree/main/pythdragoras) | Verifying explanations (propositions, counterexamples, objections) |
| [NagoyAction](https://github.com/myon-bioinformatics/NagoyAction) | [`nagoyaction/`](https://github.com/myon-bioinformatics/Aoi/tree/main/nagoyaction) | Pipeline execution and automation (the same definition locally and on GitHub Actions) |
| [DRAgoWing](https://github.com/myon-bioinformatics/DRAgoWing) | [`dragowing/`](https://github.com/myon-bioinformatics/Aoi/tree/main/dragowing) | Figures and reports (Plotly.js HTML, the four-forms table) |

## License

MIT License ([LICENSE](LICENSE)). Same contents as Aoi's `LICENSE`.

---

# Research usage and column details (Chunichi / NPB)

The following covers usage in Aoi's research cycle (c001: Chunichi and NPB data) and details of the columns built from research. Paths in the command examples (`sakanalytics/…`, `cycles/…`, `data/…`) are locations from Aoi's root.

```bash
uv run python sakanalytics/sakalib/team_season.py --games data/observations/npb_calendar/games.jsonl \
  --config cycles/c001-chunichi/analysis.toml --out cycles/c001-chunichi/outputs/season.jsonl
```

## Advantages, errors, and columns built from research (R32–R34, R39)

All are values compared with other teams in the same year and league, per game. Columns for reading by amount rather than rank.
Upper and lower opponents are decided by **final standings** (an argument made knowing the results; Groups Defined By The Final Outcome in [docs/propositions.md](https://github.com/myon-bioinformatics/Aoi/blob/main/docs/propositions.md)).

| Column | Contents | Formula | Notes |
|---|---|---|---|
| `rf_adv` | Scoring advantage (more positive = scored more) | runs/game − mean runs/game of other teams | Same quantity as `rf_def_total` |
| `ra_adv` | Runs-allowed advantage (more positive = held down more) | mean runs allowed/game of other teams − runs allowed/game | |
| `run_balance` | Balance | `rf_adv + ra_adv` | If positive, the scoring shortfall was covered by runs allowed |
| `short_share` | Share (0–1) | shortfall ÷ (shortfall + advantage). shortfall = max(0, −`rf_adv`), advantage = `ra_adv` | Doesn't diverge near a zero divisor. 1 if it can't be offset, 0 if no shortfall and positive advantage, empty if neither |
| `rf_adv_z` / `ra_adv_z` | advantage ÷ standard deviation of advantages over all units | | The yardstick is the spread between teams. Moves slightly as years are added |
| `rf_zone` / `ra_zone` | 3 bins of the z above | z ≥ 1 → 1, z ≤ −1 → −1, between → 0 | Too wide in R33. The error-based bins (below) take precedence |
| `rf_sd_g` / `ra_sd_g` | Standard deviation of per-game runs scored/allowed | | Built from per-game values (at the measure stage) |
| `rf_adv_se` / `ra_adv_se` | Error of the advantage | √(own sd² ÷ games + Σ other teams' sd² ÷ games ÷ number of other teams²) | Each team's games are treated as independent |
| `rf_zone_se` / `ra_zone_se` | 3 bins by error | advantage ≥ error → 1, ≤ −error → −1, between → 0 | 0 means "indistinguishable from the mean" |
| `rf_adv_t` / `ra_adv_t` | How many times the error the advantage is (continuous) | `rf_adv / rf_adv_se`, `ra_adv / ra_adv_se` | `*_zone_se` is the same quantity cut at \|t\| ≥ 1 |
| `run_balance_t` | How many times the error the balance is | `run_balance / √(rf_adv_se² + ra_adv_se²)` | Errors of runs scored and allowed are treated as independent |
| `adv_shape_se` | Shape (9 possible strings) | `"<scoring bin>/<runs-allowed bin>"`, each `-1`, `0`, `+1` | e.g. `-1/+1` = clearly short on scoring, clearly ahead on runs allowed |
| `bat_routes` | Number of batting routes (0–2) | [`bat_d_bb_pa` ≥ 0] + [`bat_d_iso` ≥ 0] | One each if walks+HBP/PA or ISO is at or above other teams' mean. Empty if either is empty |
| `vs_top_minus_lower` | Winning pct vs upper opponents − winning pct vs lower opponents | `vs_top_wpct − vs_lower_wpct` | Upper = final 1st and 2nd, lower = 4th–6th. Decided by final standings, so it is partly arithmetically linked to whether a team is A |

## The A line (R46, R50)

| Column | Contents | Formula | Notes |
|---|---|---|---|
| `lg_lead_gap` / `lg_gap34` / `lg_rest_sd` | Winning pct gaps 1st − 2nd and 3rd − 4th, and std dev of winning pct excluding 1st | The k-th value of winning pct sorted descending | Not used for comparisons between leagues (user's policy) |
| `lg_line` | The A line for that year and league | (3rd's winning pct + 4th's winning pct) ÷ 2 | |
| `line_gap_pythag` | Distance of the run-differential expected winning pct from the A line | `pythag_fixed − lg_line` | Split by the identity winning pct − A line = `line_gap_pythag` + `resid_fixed` (wins beyond the run differential) |
| `lg_rank_at_500` | Which rank a .500 winning pct corresponds to (another way to draw the line) | Sort winning pct descending and linearly interpolate the rank between the 2 teams straddling .500 | Smaller than 3.5 means .500 sits toward the top. Empty if all teams are on one side of .500 |
| `lg_break_after` / `lg_break_gap` | The k where the largest gap in winning pct (where the data splits naturally) is "between k-th and (k+1)-th", and that gap | Maximum difference between neighbors in winning pct sorted descending | A line that doesn't use human-chosen cut points. On equal gaps, the upper side |
| `lg_tier` / `lg_tier_of_3rd` | Of the 3 clusters split by the 2 largest gaps (1, 2, 3 from the top), own cluster and 3rd place's cluster | 2 cut points in descending order of neighbor gaps | If in the same cluster as 3rd, the team was in a group close to 3rd in winning pct even if below the A line |
| `lg_bar` | The height to clear (R56) | The (teams ÷ 2)-th of the other teams' winning pct in the same year and league, sorted descending (3rd for 6 teams) | An external height determined by other teams only. Exceeding it puts a team in the upper half (ties excluded). The sign of winning pct − lg_bar agrees arithmetically with A/B |
| `lg_bar_pythag` / `pbar_gap` | That year's height to clear, seen from run differential (R73) | The (teams ÷ 2)-th of other teams' run-differential expected winning pct (`pythag_fixed`), sorted descending. `pbar_gap` = own run-differential expected winning pct − that | Not compared with a fixed .500 (the height changes between years with a runaway 1st and close years). Negative means it falls short at face value of the run differential |
| `mix_lo` / `mix_hi` / `mix_zone` | The band where A and B mix (R53), and whether the team is below, in, or above it (−1, 0, +1) | Over all units of other years, excluding own year (and years in the settings' `[[exclude]]`), the lowest A winning pct (mix_lo) and highest B winning pct (mix_hi) | Leave-one-year-out, so the line isn't set with that year's data. Leagues are pooled. Exactly at an edge is in (0). Empty if other years have no A or no B |
| `live_mix_lo` / `live_mix_hi` / `live_mix_zone` | The same band drawn with winning pct over only games that matter for A/B (`live_wpct`) (R58) | `add_mix_zone(col="live_wpct", prefix="live_mix")` | The band with games that don't matter (after it was decided) removed |
| `rf_mix_*` / `bal_mix_*` / `vsl_mix_*` / `sim_mix_*` (`_lo`, `_hi`, `_zone`) | The same band drawn with scoring advantage (`rf_adv`), balance (`run_balance`), winning pct vs lower opponents (`vs_lower_wpct`), and A probability from the distribution (`sim_p_upper`, R67) (R66) | `add_mix_zone(col=..., prefix=...)`, leave-one-year-out | Lines of metric values, not ranks. −1 is worse than any A in other years |
| `rf_adv_bgap` / `run_balance_bgap` / `vs_lower_wpct_bgap` and `rfg_mix_*` / `balg_mix_*` / `vslg_mix_*` | A metric's difference from that year's height (the last value of the other teams' upper half), and bands drawn with that difference (R74) | `add_bar_gaps` → `add_mix_zone` | Not compared with fixed 0 or .500. Carries the difference between runaway and close years |
| `rf_state2` / `ra_state2` | Two-line state of scoring advantage and runs-allowed advantage (`A`, `AB`, `B`, R67) | Sort the same year and league's values descending and split at the midpoint of 2nd and 3rd and of 4th and 5th (`add_state2`) | Lines of values, not ranks. Empty for league-years with a team lacking a value |
| `fld_fpct` / `fld_e_g` / `fld_dp_g` / `fld_pb_g` / `fld_a_po` and `fld_d_*` | Team fielding rates (`--fielding`): fielding pct, errors/game, double plays/game, passed balls/game, assists/putouts, and the difference from other teams' mean in the same year and league | `fielding_join`. Stops if games, chances, or fielding pct don't reconcile | Negative `fld_d_e_g` means fewer errors than other teams. Raw counts are not output |
| `ls_cov` / `ls_e_g` / `ls_opp_e_g` / `ls_e_net_g` / `ls_e_net_close` / `ls_e_net_win` / `ls_e_net_loss` / `ls_e_net_q4` | Errors from per-game line scores (`--linescore`): share of games with a line score, own and opponent errors/game, and (own − opponent)/game over all games, 1-run games, wins, losses, and the last segment | `linescore_join`. Joined by date and team; stops if R doesn't match the schedule's score | Filled only for fetched years (empty for years with `ls_cov` = 0). Negative means fewer errors than the opponent |
| `rank_fixed_x` / `rank_fixed_left` / `rank_fixed` | The position of the day the final rank became mathematically certain (0 = opening day, 1 = last day), games left that day, and that rank (R57) | The day the best and worst possible ranks agree, from upper/lower bounds on winning pct assuming all remaining games won/lost, at the end of each day | Conservative since it ignores head-to-head (may come late but never early). Empty if tied to the end |
| `live_g` / `live_wpct` / `live_rd_g` | Games that matter for A/B (up to and including the day it was decided whether the team is in or out): count, winning pct, and run differential per game (R57) | Cut at the `clinch_in_x` or `clinch_out_x` day. All games if never decided | The cut is the same conservative date as R26 |
| `dead_g` / `dead_wpct` / `dead_rd_g` | Games after the decided day (games that don't matter for A/B) | The rest of the above | If none, `dead_g` = 0 and the others are empty |
| `h2_live_g` / `h2_live_wpct` | Of the second half (the latter half of own games), the count and winning pct of games that matter for A/B (R63) | The boundary is games ÷ 2 rounded down. Games that matter use the same cut as `live_*` | Separates whether a second-half drop happened in games after it was decided |
| `h1_rd_g` / `h1_wl_vs_upper` / `h1_wl_vs_lower` and the same for `h2_live_*` | For the first half (all games) and only the second half's games that matter: run differential per game, and wins − losses vs the same league's upper half and lower half (R64) | Upper/lower by final winning pct (ties to the upper side) | Interleague opponents are not counted |
| `lock_g` / `lock_x` | In the standings, the games played (N) and the date position on the day the team's side (upper half or not) became the same as at the end and no longer changed (R60) | Ordering by winning pct at the end of each day. Upper side if (number of teams above in winning pct + 1) ≤ teams ÷ 2 (ties to the upper side) | Not mathematical certainty (`clinch_*`), but when the actual standings settled |
| `lg_set_lock_x` | The position of the day the league's upper-half membership became the same as at the end and no longer changed (R60) | Same as above | One value per league |
| `q_wl_1`–`q_wl_4` / `lone_down_n` | Wins − losses in each of 4 segments of own games in order played, and the number of segments where only this team in the league had a losing record (R60) | Boundaries are games × q ÷ 4 rounded down | A record of "only this team declined during a period". No meaning is sought in it by itself; it is material for propositions |
| `pre_lock_wpct` / `post_lock_g` / `post_lock_wpct` | Winning pct up to (and including) the day the team settled on its final side in the standings, and games and winning pct after (R61) | Cut at `lock_g` | Whether it kept fighting the same way after settling, or went back to even |
| `q4_g` / `q4_rd_g` / `q4_one_run_net` / `q4_wl_vs_upper` / `q4_wl_vs_lower` | For the 4th segment (the last 1/4 of own games, boundary games × 3 ÷ 4 rounded down): games, run differential per game, wins − losses in 1-run games, and wins − losses vs the same league's upper/lower half (R62) | Upper/lower by final standings (assumption) | Interleague opponents count as neither upper nor lower |

## Reference values for paths to B (R45)

`path_offense`, `path_defense`, `path_convert`, `path_collapse` (whether each applies), and `b_paths`, joining those that apply with `+` (e.g. `offense+convert`; `none` if none apply). These are **reference values not used for judgement (proposition exit codes)**, and the rules are fixed to those decided in prior research (not changed after seeing values). They are also attached to A units (read as: entered A despite matching a path).

| Path | Rule | Source |
|---|---|---|
| `offense` scoring shortfall | `rf_zone_se = −1` (scoring advantage negative beyond the error) | R35, R40 |
| `defense` worse runs allowed | `ra_zone_se = −1` | R40, R44 |
| `convert` can't turn run differential into wins | `wins_vs_pythag < −2` (wins) or `alloc_z_strat < −1` | R38, R44 |
| `collapse` second-half collapse | `course_fade ≥ 3` (rank places) and `course_rf_d < 0` and `course_ra_d > 0` and `half2_vs_pythag < −2` (wins) | R43, R44 |

If the source column is empty, that path is empty. If no path can be determined, `b_paths` is empty.

Every column only "measures" and does not judge good or bad. Which research created each and why is in `R31`–`R39` and `R45` under `cycles/c001-chunichi/from-cycle-001/research/` (research on the cycle-001/chunichi branch side; numbered separately from the canonical `research/`).

## Annual team tables and synthetic leagues

`sakalib/annual_audit.py` audits official annual stats for integer fields, published digits of rates, common columns between tables, and agreement with existing season tables.
`sakalib/synthetic_league.py` fixes the whole league's annual stats first, checks the head-to-head capacity with integer max flow, and then expands into game results.
The main target is 2013–2026. The default is 14 years of 3 conditions × 1 set each, and it passes if the annual stats and game totals match for all 14 years.
Covering past years or increasing the number generated is not required. Years before 2013 are kept for reference, separate from regular analysis, calibration, and pass judgement.
It can build examples with the same runs scored/allowed but different win/loss allocation. Generated examples are not added to measured counts.
Procedure, generation families, and completion conditions are in [c001's fetch and synthetic verification record](https://github.com/myon-bioinformatics/Aoi/blob/main/cycles/c001-chunichi/annual-history-synthetic.md).

## Experiments on conditional generation, ability budgets, and scoring scales

`sakalib/league_laboratory.py` runs an experiment that fixes runs scored/allowed and fills in hidden wins/losses, an experiment that allocates ability under the same point budget,
and an experiment that measures the same integer scores in 6 kinds of analysis units. It checks with annual stats first and expands only representative examples into games.
It keeps ungeneratable examples, pass/fail of recommended conditions, fixed/new FP/FN, and rank changes between scales as material for the next propositions.

```bash
python -S sakanalytics/sakalib/league_laboratory.py
```

Settings are in [league-laboratory.toml](https://github.com/myon-bioinformatics/Aoi/blob/main/cycles/c001-chunichi/league-laboratory.toml),
and observation and interpretation in [R29](https://github.com/myon-bioinformatics/Aoi/blob/main/cycles/c001-chunichi/research/R29-league-laboratory.md).
This is exploration under the synthetic model's assumptions; existing propositions, pass conditions, and measured scores are not changed.

## Common evaluation axes for all propositions and seed sensitivity

PythDRagoras attaches Precision / Recall / F1 / Accuracy /
Balanced Accuracy / MCC to every proposition and each evaluated form. Zero denominators, constant predictions, etc. are left as `None` with a reason and are not used for formal judgement.
Propositions without synthetic input also have seed evaluation fields, `None` when unevaluated. It is not limited to particular re-evaluation candidates.

```bash
python aoi.py sakanalytics/sakalib/proposition_seed_audit.py --cycle-dir cycles/c001-chunichi
# only when also regenerating the annual-stats evidence under the same conditions:
python aoi.py sakanalytics/sakalib/proposition_seed_audit.py --cycle-dir cycles/c001-chunichi --generate-plans
```

It uses the existing 3 series of synthetic annual stats, and ability budget seeds 0–9, 2023–2026, all 28 allocations, and decay 0/0.4.
The evidence is in `cycles/c001-chunichi/outputs/exploratory/proposition-evaluation/`.
The regular c001 pipeline also reads the diagnostics with `--seed-evaluation` and lists all propositions in `outputs/index.md`.
Seed variation is measured only within groups with the same year, proposition definition, and generation conditions, kept separate from the effects of changing conditions.
Synthetic input covers 13 propositions; propositions lacking needed columns or a mapping to real teams stay unevaluated.

## Node entry (Node 26+)

- `node vendor/py_launch.cjs --env-var SYNTHETIC_LEAGUE_PYTHON -- sakalib/synthetic_league.py <args>`
- `node vendor/py_launch.cjs --env-var ANNUAL_AUDIT_PYTHON -- sakalib/annual_audit.py <args>`

There are no per-tool `.cjs` wrappers: each command calls the vendored shared launcher `vendor/py_launch.cjs` (pinned in `vendor.lock.json`) directly, and `--env-var` names the interpreter override. A Node older than 26 exits 2.
Arguments, stdin/stdout/stderr and the exit code are passed through unchanged; Python runs with `-S`, including interpreter discovery.
The launcher is copied from the merged [Aoi #149](https://github.com/myon-bioinformatics/Aoi/pull/149)
commit `9e0147a17695ce63fa73daf75d8195a4f49095bb`, not directly from Aoi's parent.
SIGINT and SIGTERM continue to be forwarded while the Python child is alive, even after an earlier signal was handled or ignored.
Launcher failures (no Python 3.12+, spawn error, signal) exit 2. Set `PY_LAUNCH_ERROR_FORMAT=json` for a single structured error on stderr; signal failures report the signal that actually terminated the child.

Regression tests cover every thin entry with acknowledged repeated signals, text/JSON errors, and a hostile `sitecustomize` hook. They also test `noSite` and `isolated` discovery independently without changing the entries' `noSite: true` configuration or the Node 26+ floor.

### 単一ファイル版の利用例

Python 3.12 以上で、リポジトリの `sakanalytics.py` を実行するか、`uv tool install .` で入口と `sakalib` をインストールできます。

```sh
python sakanalytics.py describe 45 52 48 61 50
python sakanalytics.py compare --before 45 52 48 --after 40 44 46
python sakanalytics.py scale 1 10 --anchor 10
python sakanalytics.py scale --linear --factor 0.97 3 4
```

最初の例は件数 5、平均 51.2、中央値 50 をJSONで返します。`population_stddev` は母標準偏差です。比較元の平均がゼロなら増減率は `null` と理由で返します。数列の収束判定はこの軽量版にはまだ含まれません。

`uv tool install .`（または `uv tool install git+https://github.com/myon-bioinformatics/SakAnalytics.git`）で登録すると、`sakanalytics --help` から同じ機能を利用できます。Python 3.12 以降で動き、実行時に外部ライブラリは不要です。

PCM WAV・FFT・フィルタ・無音検出は [SciSeqInfSuites の ssislib.signal](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/main/ssislib/signal.py) に移管しました。旧コマンドは残しません。

### カンマ区切りとCSVの入力

```sh
# 引数にカンマ区切りをそのまま渡す
sakanalytics describe 45,52,48,61,50
sakanalytics compare --before 45,52,48 --after 40,44,46

# 標準入力は - で受け取る（カンマ・空白・改行区切り）
printf '45,52,48\n61,50\n' | sakanalytics describe -

# ファイル全体が数値のみなら --file で読み込む
sakanalytics describe --file numbers.csv

# ヘッダー付きCSVは対象列を指定
sakanalytics describe --file measurements.csv --column duration
printf 'duration,unit\n10,ms\n20,ms\n' | sakanalytics describe --file - --column duration
```

空欄・不正な値・NaN・無限大は黙って除外せず、エラーにします。ヘッダー付きファイルでは `--column` を指定してください。区切りのカンマを含む数値（例: 桁区切りの1,000）は２つの値として解釈されます。比較では各組に数値か `-` を指定でき、標準入力を使えるのは１組だけです。
