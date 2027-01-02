# Remaining games, CS probability, and title magic numbers

Standalone shared components of SakAnalytics. They do not depend on the analysis in research Draft PR #3.
This is the implementation of the [pre-implementation plan](#historical-pre-implementation-plan); it does not establish the cause of Chunichi's slump.

## Quick start

Python 3.12–3.14. Probability calculation alone runs on the standard library.
Mathematical clinch determination uses OR-Tools.

```sh
uv run --with-requirements npb/season-requirements.txt python sakalib/season_simulator.py npb/season-example.toon \
  --as-of 2022-01-01 --through 2022-01-04 --trials 10000 --seed 42 \
  --exact --output /tmp/season-forecast.json
AOI_ROOT=/path/to/Aoi uv run --with-requirements npb/season-requirements.txt pytest tests/test_season_simulator.py -q
```

The example is entirely fictional. A's magic number changes 2 → out → 1 → 0.
Omitting `--through` gives a single day. A date means after all that day's games, not the time a number lit during a game.
`--exact` adds clinch determination and magic numbers. `--solver-seconds` is the limit **per constraint solve**, not for the whole day.
With 6 teams and a CS, there are 24 solves per day. If each uses the default 10 seconds, one day takes about 240 seconds plus model-building time.

## Input and connection

📜 The input is a [TOON](https://github.com/toon-format/toon) document with the following 4 items, read with Ironmate's `parse_toon` (`vendor/json_structure.py`). See [npb/season-example.toon](../npb/season-example.toon) for an example; the games are one table, `games[N]{id,date,home,away,result}:`.

| Item | Contents |
|---|---|
| `teams` | All team IDs, including interleague opponents |
| `rules` | Target league members, previous-year order, tie rules, number of CS slots, rules name and source |
| `schedule_basis` | Origin of the schedule: the schedule known at the time, or the schedule as actually played, settled later |
| `games` | Unique `id`, ISO `date`, `home`, `away`, `result` (H/A/D/null) |
| `expected_total_games` | (Optional) Scheduled total games per team (an integer, or a dict of team name → integer). Validation errors if it doesn't match |

Even if future results are in the input, `snapshot()` removes `result` after the point in time.
Undecided games on past dates are an error. The caller updates postponed games.
The engine does not check schedule completeness externally, but specifying `expected_total_games` (`--expected-total-games` in the CLI) checks that every team's games played plus remaining games equals the scheduled total.

It can also read Aoi's existing `data/observations/npb_calendar/games.jsonl`.
Prepare a settings TOON without `games` and pass it as follows.

```sh
python sakanalytics/sakalib/season_simulator.py /tmp/season-config.toon \
  --calendar-jsonl data/observations/npb_calendar/games.jsonl --season 2022 \
  --as-of 2022-09-01 --through 2022-09-30 --trials 10000 --seed 42 \
  --output /tmp/september.json
```

Calendar input uses **observations filtered to official games only** on the fetching side.
It reads `key/date/home/away/hs/as` and does not copy the source text to the output.
In this mode the remaining schedule is retroactive use of the schedule as actually played.
Unless the schedule announced at the time was saved, this cannot be called a reproduction of strict real-time prediction.
Raw input, HTML, and game rows are not committed.

To use the API from other subprojects, add the `sakanalytics` directory to Python's search path and
`from sakalib.season_simulator import ...`. Sub-feature modules live under the `sakalib/` package (including `sakalib/team_season.py`), while the root `sakanalytics.py` delegates its generic API and CLI to `sakalib/metrics.py`.

## Probability and clinching are different outputs

- `forecast()`: jointly simulates the rest of the season and returns rank counts, title probability, CS probability, and Monte Carlo 95% intervals. The same game is not drawn separately for each team.
- `qualification()`: checks whether a consistent assignment of remaining results exists that puts the team in the top slots / outside them, and returns `open / clinched / eliminated / unknown`. `not_held` if there is no CS.
- `title_magic()`: finds each team's self-controlled title and guaranteed title wins, and returns `off / lit / clinched / unknown`.
- `crossing_events()`: records when probability fell below 5%, 1%, 0.1%, and when it rose above again afterwards. If below from the start of observation, it is `initial_below`, not called a first-reached date.
- `magic_events()`: records state changes: lit, out, relit, clinched.

The constraint solver assigns integer remaining wins, losses, and ties per matchup.
Feasible assignments are returned as witnesses and cross-checked against a separate rational-number standings calculation.
A timeout is `unknown`. In searches for a maximum, obtaining one feasible example is not accepted as the optimum.

## Definition of the magic number

In this implementation, `self_control` means "if the team wins all its remaining games, it wins the title however other matchups end".
`lit` is the state where exactly one team in the league satisfies that and the guaranteed wins are settled.
`guaranteed_wins_needed` is the minimum wins such that "winning at least this many remaining games wins the title regardless of other wins, losses, ties, or tie-break order".
Among assignments where the team does not win the title, it searches for the one with the most wins for the team, and adds 1.
0 if the team already wins the title under all assignments; null if it cannot be guaranteed within the remaining games.

`magic` is the guaranteed wins when lit, 0 when clinched, and null when out or undetermined.
Even if a self-controlled title is proven, the number is undetermined if the maximum-wins search is `FEASIBLE` (optimum not proven) or `UNKNOWN`.
In that case `self_control=true` is kept and the lit candidate's `status` is `unknown`. `magic_events()` also records the change from undetermined to lit.
Identity with newspapers' customary notation in all cases has not been verified.
It is not mixed with values from formulas that omit ties or tie rules, and the definition is recorded in the output.
It is recalculated per date, so decreases and going out from head-to-head results or other teams' losses are reflected.

## Standings rules

Winning percentage is W/(W+L). Ties are not in the denominator, and rational/integer comparisons are used.
Standard profiles are limited to the following confirmed rules.

| Profile | Priority when winning pct is equal | CS slots |
|---|---|---|
| NPB 2022 Central, 2025 Central | Wins, winning pct against the group, winning pct within the league, previous-year standing | 3 |
| NPB 2022 Pacific | Winning pct against the group, winning pct within the league, previous-year standing | 3 |

Sources: [2022 Central](https://npb.jp/games/2022/info_cscl.html), [2022 Pacific](https://npb.jp/games/2022/info_cspl.html), [2025 Central](https://npb.jp/games/2025/info_cscl.html).
The NPB presets in this table (`npb_rules()`) live in Aoi's `aoi_npb.py`. SakAnalytics only receives `Rules` and holds no league-specific rules. `npb_rules()` rejects unconfirmed years and leagues. For other years, pass a `Rules` with a confirmed source explicitly.
The previous-year standing is also supplied by the caller. 2020 is not automatically converted to the usual 3 slots.

The group is fixed as the whole group tied on winning pct (and on wins in the Central), and games against that group are aggregated.
When only part of a group of 3 or more teams remains tied, whether head-to-head is reapplied to that subgroup needs further confirmation in the official text. This implementation does not reapply it.
The engine defines the rate with 0 decided games as 0. Under conditions that aren't a normal finished season, such as all ties, results also depend on this convention.
It does not automatically apply qualification deadlines, cancellation of unplayed games, or special rulings in official documents.
The answer assumes all input games are played, so in such cases the caller settles the schedule subject to qualification.

## Bounds of the probability model and intervals

The default model uses winning pct smoothed with a prior of 20 games at .500 from wins/losses up to the time,
and a Log5-style matchup formula. The tie rate is estimated from all input teams' played games plus a prior of 20 games at 5%.
Home advantage, park factors, players, starting pitchers, and future changes in ability are not included.
Passing (home win, visitor win, tie) per game ID in the API's `probabilities` connects another model.

The output is the result of a conditional baseline model, and its predictive accuracy is uncalibrated.
Monte Carlo intervals represent only the finiteness of iterations and do not include model error or uncertainty in ability estimates.
Do not read 0 advancements as mathematical elimination. Read threshold crossings near the boundary together with the intervals.
Even with 1,100 team-days, days of the same team in the same season are not 1,100 independent examples.
Aggregates cut off at the point of low probability have selection bias, so aggregates over the whole season and up to the mathematical clinch date are also kept.

## Verification

The [native 2022 connection verification receipt](#historical-2022-validation-receipt-native-toon) at the end of this document contains only computed aggregates. Restore its exact historical JSON bytes without re-running observations, from SakAnalytics’s root:

```sh
python -S scripts/ci_checks.py restore-season-validation --output /tmp/archived-season-validation-2022.json
```
To rerun with local permitted input, use the following at Aoi's root (moved to Aoi's `scripts/` because it is NPB 2022-specific).

```sh
python scripts/season_verify_2022.py data/observations/npb_calendar/games.jsonl \
  --output /tmp/season-validation-2022.json
```

- With 20 synthetic league conditions × 3 teams, top 1 and 2 slots, self-controlled title, and maximum wins without the title were cross-checked between full enumeration of 27 cases and constraint satisfaction.
- Verified the coupling of remaining head-to-head games, Central and Pacific tie order, 3-team ties, in-league records, previous-year standings, interleague play, ties, timeouts, not referring to future results, and the daily CLI.
- With 858 games of 2022 input, Chunichi could still advance through September 26 and was eliminated on the 27th, with 139 games played and 4 left.
- Yakult had a guaranteed magic number of 2 on September 24 and clinched the title on the 25th.
- The 2022 Central and Pacific final standings matched the [official Central standings](https://npb.jp/bis/2022/stats/std_c.html) and [official Pacific standings](https://npb.jp/bis/2022/stats/std_p.html). The Pacific's tie for first was also resolved.
- Chunichi's elimination date also matched the [September 27 report](https://www.nikkansports.com/baseball/news/202209270001523.html?mode=all). The report date was not used as input to the determination.

The source data for the connection verification is the 2022 portion of the existing inning input (SHA-256 `0e98d6ce001eaca565378814a551d8b694e66dff7f4ef856d4e636e39bb87beb`) aggregated into final scores.
If row order or extra columns of the observations differ on rerun, the file fingerprint changes. `canonical_games_sha256` and per-date fingerprints allow separate comparison of the games and snapshots used.
The dedicated CI runs on synthetic input only, and does not fetch or publish raw data.
On each of Python 3.12–3.14, it runs separately with and without OR-Tools.
When it is not installed, only tests that use the solver are skipped; tests for standings, probabilities, thresholds, input, the CLI, and undetermined states run.
The CLI is also verified from a working directory outside the repository, and the probability-only path disables external packages with `python -S`.

## Remaining work

Confirming other years' rules, schedule snapshots from the time, probability calibration split by year, examples of thresholds re-emerging, and further comparison with newspapers' magic number notation.
(The option to check against a specified scheduled total, `--expected-total-games` / `expected_total_games`, is implemented.)
These are recorded separately from operational verification of the shared engine. Calculations for new research propositions come after a research plan.

## Wilson interval ownership

The Monte Carlo confidence bounds use the locked, standard-library-only [PythDRagoras `wilson_interval`](https://github.com/myon-bioinformatics/PythDRagoras/blob/7b79e84672bf9898f8ca22351abdbef064b889ff/pythdragoras.py). SakAnalytics retains the unrounded interval and its JSON list representation; the seasonal simulation and uncertainty interpretation remain here. No second statistical calculator or compatibility alias is maintained.

When no games remain, or the supplied H/A/D distributions have exactly one
outcome of probability 1 for **every** remaining game, the forecast ranks the
single possible final table once. The reported counts equal the requested
number of identical trials; the output schema is unchanged. This is certainty
only conditional on the recorded schedule and the supplied distributions.
Any mixed distribution, however close to certainty, retains the ordinary
seeded sampling path.

## Historical pre-implementation plan

The following 2026-10-04 plan is retained as historical planning context, not a new implementation request or current Draft PR status. [Original standalone document at its immutable revision](https://github.com/myon-bioinformatics/SakAnalytics/blob/662358c086e0c185fc6173ea17a6f698acbc371c/docs/season-simulator-plan.md).

### Shared components for remaining games, standings, and magic numbers (pre-implementation plan)

2026-10-04. Independent of research Draft PR #3; added to main.

#### What to build

- Separate wins/losses up to the input point (including ties) from the remaining schedule, which contains no results.
- Winning percentage excludes ties from the denominator, and standings are decided by a rules object with explicit tie rules.
- Assign each remaining game consistently to both teams, and determine by constraint satisfaction whether top k is possible or clinched.
- Determine whether a team can fail to win the title depending on other teams' results even if it wins all its games, and track magic numbers lighting and going out from whether the team controls its own fate.
- Compute the required wins as a guarantee: "win at least this many and you win the title regardless of other results". Because of ties and tie rules, agreement with newspapers' customary magic number display is not assumed.
- Provide a baseline model that builds matchup probabilities from smoothed winning percentages at the time, and a simulator that accepts explicit matchup probabilities. Distinguish a probability of 0/1 from mathematical certainty.
- Provide an API/CLI that can save per-date recalculation, threshold crossings and re-emergence, and magic numbers lighting and going out.

#### Boundaries

- This time is implementation verification of the shared engine. It does not claim a causal explanation of Chunichi's slump or support for new propositions.
- Provide profiles with confirmed official rules for NPB 2022 Central and Pacific, and 2025 Central. Do not implicitly reuse them for other years. Differences such as the 2020 CS format need separate settings.
- Head-to-head winning percentage for a tied group aggregates games against that whole group. The engine defines the rate for zero decisions as 0, and documents the difference from a normal completed season.
- The calculation is conditional on all input games being played. Games past the CS qualification deadline, postponements, and cancellations are not inferred automatically.
- Simulation intervals are error from finite iterations and do not include model error or future changes in ability.
- Raw game records are not committed. Only synthetic examples, code, and summaries of verification results are added.

#### Conditions for adopting the implementation

1. Possible/clinched, self-controlled title, and guaranteed wins agree with full enumeration of small leagues.
2. Covers ties, head-to-head, ties of 3 or more teams, interleague play, previous-year standings, and lit → out → relit.
3. If the constraint solver times out, report unknown; do not read it as clinched.
4. Reproducible with a fixed seed, and rewriting future results does not change past dates' probabilities.
5. Confirm the connection with local NPB 2022 input, recording dates, input fingerprints, and settings. Newspaper dates are verification material.
6. Merge the shared-components PR into main after the dedicated CI succeeds. Keep Draft PR #3.

## Historical 2022 validation receipt (native TOON)

```toon
schema: ironmate-typed-json/1
value:
  calendar_input_sha256: 98c3c1a51ac24a8f8bf432a59d2cbf7bee638406609fca310fc07d9e0426a41e
  canonical_games_sha256: 777ed74ebbe4b95a289b79ce183c9c3aebd427ad21b7bed274ab083c4f5e10ff
  games: 858
  schedule_basis: retrospective actual played schedule; not an archived as-of schedule
  rules:
    CL:
      members[6]: s,t,g,c,d,db
      previous_order[6]: s,t,g,c,d,db
      wins_before_h2h: true
      cs_slots: 3
      label: NPB-2022-CL
      source: "https://npb.jp/games/2022/info_cscl.html"
      league_pct_tiebreak: true
    PL:
      members[6]: b,m,e,h,f,l
      previous_order[6]: b,m,e,h,f,l
      wins_before_h2h: false
      cs_slots: 3
      label: NPB-2022-PL
      source: "https://npb.jp/games/2022/info_cspl.html"
      league_pct_tiebreak: true
  checks[5]:
    - date: 2022-09-24
      snapshot_sha256: 2d4de394fdb381c9d214b18d035a9ea16375e3b3a6923ed844b510c86b9215e3
      chunichi_cs_status: open
      chunichi_remaining: 6
      yakult_title_clinched: false
      chunichi_cs_baseline_probability: 0.0015
      chunichi_cs_mc95[2]: 0.0009092618255931228,0.002473584549971443
      forecast_model: smoothed-WL-log5-pooled-draw-v1
      trials: 10000
      seed: 20221004
      model_parameters:
        prior_games: 20
        draw_prior: 0.05
      python: 3.12.14
      solver: ortools-9.15.6755
      yakult_guarantee_magic: 2
    - date: 2022-09-25
      snapshot_sha256: d0c8b6bf5dc71be9c4b913ef44d59ac7ea86d0775f068cced0499067b1c075a8
      chunichi_cs_status: open
      chunichi_remaining: 5
      yakult_title_clinched: true
      chunichi_cs_baseline_probability: 0.0024
      chunichi_cs_mc95[2]: 0.0016133788093978356,0.0035687763690995114
      forecast_model: smoothed-WL-log5-pooled-draw-v1
      trials: 10000
      seed: 20221004
      model_parameters:
        prior_games: 20
        draw_prior: 0.05
      python: 3.12.14
      solver: ortools-9.15.6755
      yakult_guarantee_magic: 0
    - date: 2022-09-26
      snapshot_sha256: a9ace3d2727ab8f3548fdc48037308c7450edbca12d6e919f46aa6bbf96f81b7
      chunichi_cs_status: open
      chunichi_remaining: 5
      yakult_title_clinched: true
      chunichi_cs_baseline_probability: 0.0023
      chunichi_cs_mc95[2]: 0.001533154495882851,0.0034490774822886323
      forecast_model: smoothed-WL-log5-pooled-draw-v1
      trials: 10000
      seed: 20221004
      model_parameters:
        prior_games: 20
        draw_prior: 0.05
      python: 3.12.14
      solver: ortools-9.15.6755
    - date: 2022-09-27
      snapshot_sha256: 6568e5139b2d0b10dca2d7d89a77daaf00c9d767b3d2be15cfc7477639eabb07
      chunichi_cs_status: eliminated
      chunichi_remaining: 4
      yakult_title_clinched: true
      chunichi_cs_baseline_probability: 0
      chunichi_cs_mc95[2]: 0,0.00038399837067659573
      forecast_model: smoothed-WL-log5-pooled-draw-v1
      trials: 10000
      seed: 20221004
      model_parameters:
        prior_games: 20
        draw_prior: 0.05
      python: 3.12.14
      solver: ortools-9.15.6755
    - date: 2022-10-03
      snapshot_sha256: 01bc0c625ce36d8e46b1e0155a9d559eac91a4ee8e36683386b074752a96f49b
      chunichi_cs_status: eliminated
      chunichi_remaining: 0
      yakult_title_clinched: true
      chunichi_cs_baseline_probability: 0
      chunichi_cs_mc95[2]: 0,0.00038399837067659573
      forecast_model: smoothed-WL-log5-pooled-draw-v1
      trials: 10000
      seed: 20221004
      model_parameters:
        prior_games: 20
        draw_prior: 0.05
      python: 3.12.14
      solver: ortools-9.15.6755
      final_orders_match_official: true
  passed: true
number_tokens[9]:
  - path[4]: checks,0,model_parameters,prior_games
    token: "20.0"
  - path[4]: checks,1,model_parameters,prior_games
    token: "20.0"
  - path[4]: checks,2,model_parameters,prior_games
    token: "20.0"
  - path[3]: checks,3,chunichi_cs_baseline_probability
    token: "0.0"
  - path[4]: checks,3,chunichi_cs_mc95,0
    token: "0.0"
  - path[4]: checks,3,model_parameters,prior_games
    token: "20.0"
  - path[3]: checks,4,chunichi_cs_baseline_probability
    token: "0.0"
  - path[4]: checks,4,chunichi_cs_mc95,0
    token: "0.0"
  - path[4]: checks,4,model_parameters,prior_games
    token: "20.0"
lexical_sha256: bf11797d3147bfba2a4ef61fbd3bb8ac363bf00f516096d590903280efdae61e
source_sha256: 231ab7a9649c0dc892a822baca7abeaffd011a91a655c6f0ad7f343ff44b71fb
```
