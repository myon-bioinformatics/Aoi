# Propositions, Counterexamples And Objections

> 異議あり。— Objection.

This document defines how PythDRagoras states an explanation as a proposition (命題), searches for counterexamples (判例), and decides a verdict.

It is the operational core of [validation.md](validation.md) and [hypothesis.md](hypothesis.md).
Every sub-project and every future cycle must use the same rules, so that verdicts stay comparable across pull requests.

If an implementation disagrees with this document, this document wins and the implementation is a bug.

---

# Why Propositions

An analysis usually ends with a sentence such as:

> Teams with a positive run differential finish in the upper half.

That sentence is an explanation.

Aoi asks a different question:

> Where does this sentence stop being true, and why?

To ask that question precisely, the explanation must be written as a proposition whose truth can be checked unit by unit.

---

# Units

A proposition is evaluated over **units**.

In cycle 1 a unit is one team-season (for example, Chunichi 2019).

A unit is a row of observed and derived values.
Every value used by a proposition must exist as a column. A missing column is an error, never a silent false.

---

# The Form Of A Proposition

```text
For every unit u in the scope:   A(u)  ⇒  B(u)
```

- `A` is the condition (前件), `B` is the consequence (後件).
- Both are conjunctions of simple comparisons: `column op value`, where `op` is one of `< <= > >= == !=`.
- Comparisons only use constants. A comparison between two columns is first computed as a derived column (for example `rank_gap = rank - rank_pythag`) so that every derived value is visible and documented.
- An empty `A` means "every unit in the scope". Such a proposition has no converse or inverse.
- `A` may also contain an *or*: `if_any = [[c1, c2], [c3]]` means `(c1 and c2) or c3`. Plain `if` conditions are joined to it with *and*. All four forms are evaluated as usual: the contrapositive of `(c1 ∧ c2) ∨ c3 ⇒ B` is `¬B ⇒ ¬(c1 ∧ c2) ∧ ¬c3`. A long `if_any` explains more units but is easier to fit to the data; the record shows the number of conditions so that this is visible.
- Combinations may be searched by `pythdragoras/pythlib/rule_search.py` (candidates fixed in a file before the search). A searched rule is material for a proposition, not a verdict: it is registered as a proposition made after seeing the data, and confirmed on other data.

Arbitrary code is never evaluated.

## Scope

The scope says which units the proposition talks about: `league`, `team`, `seasons`, and `where`.

`where` narrows the scope by conditions of the same form as `A` and `B` ("among teams that scored fifth or lower in the league, ..."). It is different from putting the conditions into `A`:

| Written as | Means | Converse |
|---|---|---|
| `where: S`, `A ⇒ B` | among units with S: A ⇒ B | among units with S: B ⇒ A |
| `A ∧ S ⇒ B` | for all units: (A and S) ⇒ B | B ⇒ (A and S), which also claims S |

Use `where` when S is the comparison condition, not part of the claim. A unit whose `where` value is missing is counted as undetermined (exit 5), never silently left outside the scope.

## Groups Defined By The Final Outcome

An inquiry that explains a final outcome (a final rank, a final class) is retrospective: it is made knowing how the season ended.
Groups used inside a proposition — "the teams that finished first or second", "the upper half" — are therefore defined by the **final** outcome, not by the standing on the day of each game.

This is a premise, not a flaw to be corrected:

- defining a group by the standing at the time of each game makes the data harder to use and the propositions harder to generate, without making them more honest
- the premise is stated with every proposition whose group depends on it. A proposition that groups opponents by the final rank can be partly linked to its own consequence by arithmetic (beating an upper opponent lowers that opponent and raises oneself); the `note` says so

## Identity

A sequential ID (`P31`) is a convenient name, but it says nothing about what is asked. Two IDs can ask the same question, and the same question can be investigated twice without anyone noticing. Every proposition therefore has three layers of identity.

| Layer | Example | Role |
|---|---|---|
| ID | `P31` | A name. Never reused. |
| Key | `[team=d, where:rank_rf>=5] * => bat_d_iso<0` | What is asked, in a readable form: `[scope] condition => consequence`. Generated from the definition; conditions are sorted. |
| Signature | first 16 hex digits of SHA-256 of the key | The same question has the same signature, whatever its wording, strength or notes. |

Two more rules follow from the key.

- **The same question is stopped at load time.** If a proposition has the same signature as an earlier one, loading fails, unless the earlier one is an ancestor through `parent`. A restatement that only changes the strength must say so with `parent` and `change`.
- **Siblings are shown.** Propositions with the same scope and consequence but different conditions (the same thing asked from different directions) share a *family* signature. The record lists them together, so that one is read against the other.

The key, signature and family are written to the results, so other agents can search for a question before adding it.

---

# Four Forms

For `A ⇒ B`, PythDRagoras evaluates four forms.

| Form | Japanese | Statement | Counterexample (判例) |
|---|---|---|---|
| original | 元の命題 | A ⇒ B | A and not B |
| contrapositive | 対偶 | not B ⇒ not A | A and not B |
| converse | 逆 | B ⇒ A | B and not A |
| inverse | 裏 | not A ⇒ not B | B and not A |

Two invariants follow from logic and are checked by the implementation every time:

- The original and its contrapositive have exactly the same counterexamples.
- The converse and the inverse have exactly the same counterexamples.

When the condition only selects a subject (for example "if the team is Chunichi"), the converse ("if expectations are met, the team is Chunichi") has no meaning.
Such a proposition may declare `skip_forms = ["converse", "inverse"]` with a `skip_reason`. The reason is printed with the result.
The original and the contrapositive can never be skipped.

A data-driven proposition is not a logical identity. The original may survive while its converse fails.
That difference is information: "positive run differential usually means the upper half" does not imply "the upper half usually has a positive run differential".

---

# Measures

For each form, with `X` as its condition and `Y` as its consequence:

| Measure | Meaning |
|---|---|
| `n` | units satisfying X |
| `hold` | units satisfying X and Y |
| `rate` | hold / n, the observed support |
| `ci_low`, `ci_high` | 95% Wilson interval of rate |
| `base_rate` | share of all units satisfying Y |
| `lift` | rate / base_rate |
| `fisher_p` | one-sided Fisher exact test: does X raise the chance of Y? |
| `sigma` | how many standard deviations `hold` lies above (+) or below (−) the strength threshold θ, under Bin(n, θ): (hold − nθ) / √(nθ(1 − θ)) |
| `sigma_band` | the band reached: ±1, ±2 or ±3 (σ), 0 inside ±1σ |
| `p_above`, `p_below` | exact one-sided binomial p-values P(X ≥ hold) and P(X ≤ hold) under Bin(n, θ) |
| `counterexamples` | units satisfying X and not Y |
| `undetermined` | units where X or Y cannot be decided because a value is missing. They are counted and shown, never silently dropped |

---

# Common Diagnostic Axes

Every proposition receives the same diagnostic fields, regardless of whether it
was supported, rejected, inconclusive, or considered underestimated. Each
evaluated form (including held-out when present) stores `metrics` with
`tp`, `fp`, `fn`, `tn`, `n`, `precision`, `recall`, `f1`, `accuracy`,
`balanced_accuracy`, and `mcc`. The proposition-level `metrics` describes the
original form. Its positive target is that form's declared consequence B;
conditions outside its scope are not negative examples.

These classification diagnostics treat A as a positive prediction and not-A as
a negative prediction. Low recall does not invalidate a useful sufficient
condition. None of these fields changes the declared strength, verdict,
counterexamples, definition fingerprint, or exit code.

Undefined values are Python `None` / JSON `null`, with per-field explanations
in `metrics.none_reasons`. A constant predicate or a constant target makes MCC
undefined; it does not make the proposition wrong. No observations, no positive
predictions, and no positive targets remain distinct from measured zero scores.
Required predicate columns still raise a data error when absent: an unavailable
optional diagnostic is not permission to silently reinterpret a proposition.

Every result also contains `seed_sensitivity`, initially with `groups=None`,
`seed_count=None`, and a reason. Optional synthetic seed evidence can be supplied
to `pythdragoras.py --seed-evaluation PATH`. It is validated against proposition
IDs and definition fingerprints. Counts are converted back to metrics; supplied
metric scores are not trusted. Duplicate/missing seeds and mixed designs fail.

Seed groups keep years, generator parameters, target definition and allocation
grid fixed. For each metric they report mean, median, min/max, range, population
standard deviation, defined/undefined seed counts and an observed status.
`invariant_in_tested_seeds` only describes the tested seeds. A singleton is
`single_seed`, not evidence of invariance. MCC sign flips and seed-level cohort
sizes/covariates are recorded; changes may motivate further tests for random
variation or omitted conditions, but do not automatically prove either cause.
Different losses/profiles are separate groups, not seed effects. Synthetic
evidence never increases the count of real observations.

# Falsifier And Note

A proposition may declare:

- `falsifier`: what observation would make us revise it. Writing it down before the evaluation keeps the proposition honest.
- `note`: what the proposition can and cannot say. For example, a relation that is partly built into the arithmetic describes *how* a gap appeared, not *why*.

Neither changes the definition (they are not part of the pre-registration fingerprint), and both are printed with the result.

The output also shows the number of conditions, as a reminder of how many exceptions have been built into the proposition.

---

# Strength Is Declared In Words

A proposition declares how strong its claim is.
The words map to fixed thresholds, so the same wording always means the same criterion.

| `strength` | Wording | Kind | Threshold |
|---|---|---|---|
| `always` | 必ず | universal | no counterexample allowed |
| `almost_always` | ほとんど | statistical | 0.90 |
| `usually` | 概ね | statistical | 0.75 |
| `more_often_than_not` | 多くの場合 | statistical | 0.50 |

A threshold is never tuned to the data. If a claim needs another strength, it is a different claim.

Defaults: `min_n = 10`, `alpha = 0.05`, 95% intervals.

---

# Verdict

The verdict is decided by the first matching rule.

| Order | Condition | Verdict | Japanese |
|---|---|---|---|
| 1 | `n < min_n` | Inconclusive | 判断保留 |
| 2 | universal and no counterexample | Supported | 支持 |
| 3 | universal and at least one counterexample | Rejected | 棄却 |
| 4 | statistical and `ci_low >= threshold` | Supported | 支持 |
| 5 | statistical and `ci_low < threshold <= ci_high` | Inconclusive | 判断保留 |
| 6 | statistical and `ci_high < threshold` and `fisher_p < alpha` | Refined | 修正 |
| 7 | statistical and `ci_high < threshold` and `fisher_p >= alpha` | Rejected | 棄却 |

Refined means: a relationship exists, but it is weaker than the proposition claims. The proposition should be restated with a weaker strength or a narrower scope, under a new ID.

Split is not decided automatically. When counterexamples cluster (for example, one team or one period), a human splits the proposition into narrower propositions with new IDs. The original verdict is kept.

A verdict is about the proposition within its scope. It is not a statement about causes.

## Reading In Sigma

The 95% interval of the verdict corresponds to about ±2σ, two-sided. A rate that misses the threshold by a little is reported as Inconclusive, and the exit code says no more than that.

For that reason every form also reports `sigma`, the distance from the threshold in standard deviations, with exact one-sided binomial p-values. A reader can then say how far a result reached (for example, beyond 1σ but short of 2σ) instead of only that it did not cross the line.

`sigma` is a reading, not a second verdict. The verdict and the exit codes keep the rules above. Changing what counts as Supported is a change of this document, made deliberately and before the evaluation it applies to.

---

# Objection (異議あり)

An objection is raised whenever a form has at least one counterexample — **even when the verdict is Supported**.

A supported proposition with counterexamples is exactly where an explanation stops being sufficient.

Each objection lists its counterexamples (判例). Each counterexample records:

- the unit (for example, Chunichi 2019)
- the values of every column used by A and B
- declared context columns (for example run differential, Pythagorean rank, residual wins)
- a surprise score, taken from a declared column, used only for ordering
- a question generated from the counterexample: *Why does this unit satisfy A but not B?*
- linked hypotheses that could answer the question

Counterexamples are ordered by the absolute surprise score, largest first.
Units of the focus team are marked.

---

# Exclusions Must Not Hide Counterexamples

Some seasons are excluded from statistics by a human decision with a recorded reason (see `analysis.toml`).

Exclusion changes the measures. It does not change the evidence.

Counterexamples found among excluded units are always listed separately as **excluded counterexamples (除外中の判例)**, with the exclusion reason.

---

# Pre-registration

Criteria are written before the results are seen.

- Propositions live in a file under version control (TOON for new files, see below; registered TOML files stay as written). Every evaluation records the SHA-256 of that file and the code version.
- Changing a threshold, scope or condition after seeing results creates a new proposition ID. The old proposition and its verdict stay in the record (archived), as required by [hypothesis.md](hypothesis.md): rejected hypotheses are valuable.


---

# Writing Propositions In TOON

📜 New proposition files are written in [TOON](https://github.com/toon-format/toon): `propositions.toon` (or `<topic>_propositions.toon`, `propositions_r<N>.toon`, named as the TOML files were). `pythlib/propositions.py` `load()` reads a `*.toon` file with Ironmate's `parse_toon` and applies exactly the same fields and checks as for TOML (unique `id`, `parent` before its child, the same-question stop, `validate`). The SHA-256 recorded for pre-registration is the SHA-256 of the TOON file's own bytes.

Files already registered in TOML stay TOML, byte for byte: their SHA-256 is recorded in results and prelock stamps. The research files that nothing reads any more are archived unchanged in [research/archives](../research/archives/README.md).

```toon
registration:
  round: 1
  written_at: "2026-12-24T14:30+09:00"
  seen_before: 単位も列もまだ作っていない。見ていたのは第1弾の式だけ
  notes[1]: 境の値 1e-9 は人が決めた仮置きで、結果に合わせて動かさない
proposition[2]:
  - id: X1
    statement: 開き具合が 1 の弁 1 本の槽は、残りが厳密である
    strength: always
    scope:
      where[1]{col,op,value}:
        oval,==,true
    if[1]{col,op,value}:
      full_open,==,true
    then[1]{col,op,value}:
      err_abs,<,1e-9
    surprise: err
    context[2]: h,opening
    falsifier: 1e-9 以上ずれる単位があれば、開き具合と刻みを書く
    note: 開き具合が 1 なら 2 つの方式は同じ計算になる
  - id: X2
    statement: X1 を刻みの条件つきで、ずれ 10 % 以内に弱めた
    strength: usually
    parent: X1
    change: "厳密さでなく、ずれの比で問う"
    if[2]{col,op,value}:
      full_open,==,false
      h,<=,0.03125
    then[1]{col,op,value}:
      oval_fit,<=,0.10
    falsifier: 外れる単位があれば、開き具合と刻みを書く
```

- 💬 **No comments.** TOON has no `#` lines, so what a TOML file kept in comments is written as fields: a top-level `registration` object (when it was written, what had been seen, declarations; free keys) and `note` on each proposition. Like comments, these fields are not part of the key, signature or definition fingerprint, and are kept with the file's SHA-256.
- 🔢 **Numbers as meant.** `1.0` is a float and `1` an integer, and the key (`ceil_ratio<=1.0`) and the definition fingerprint show which. Write the number as the claim means it. Do not generate a TOON file from a registered TOML file by machine: a JSON/TOON writer prints `1.0` as `1`, which changes the key of 12 of the 97 TOML files.
- 📏 **Declared lengths.** `proposition[2]`, `if[1]{col,op,value}` and `context[2]` declare how many items follow; a wrong count is a file error (exit 64), not a silent drop. Ironmate's `toon check --fix` repairs slips that have only one meaning and names the line.
- ✍️ **Quoting.** Quote a string that contains an ASCII `,` or `:` or looks like a number, `true`, `false` or `null` (as `change` above). Japanese punctuation (`、` `：`) needs no quotes.
- 🧩 **`if_any`.** A list of condition groups cannot use the `{col,op,value}` table inside a list item, so each condition is written out (`- [1]:` then `- col: …`, `op: …`, `value: …`). Prefer `where` and plain `if` when they say the same thing.
- 🔗 **Joined rounds.** The cycle scripts that join rounds by concatenating TOML text (c001 `kind_reask.py`, c002 `monthly_run.py`, c003 `outlet_judge.py`) take TOML only. A new round there in TOON first needs that script to join parsed lists.

---

# Exit Codes

A verdict is returned as a number. Words are only a rendering of that number (Japanese and English are provided).
Judgement logic and tests compare numbers, never display text.

| Code | Japanese | English | Meaning |
|---|---|---|---|
| 0 | 異議なし | No objection | every examined form has no counterexample |
| 1 | 異議あり（例外あり） | Objection! | counterexamples exist, within the declared strength (Supported) |
| 2 | 異議あり（主張が強すぎる） | Objection! | a relationship exists but is weaker than claimed (Refined) |
| 3 | 異議あり（不成立） | Objection! | not supported (Rejected) |
| 4 | 待った！判断保留 | Hold it! | too few units, or the interval straddles the threshold (Inconclusive) |
| 5 | 待った！判定できない単位がある | Hold it! | no counterexample, but some units could not be decided (missing values). Unknown is never 0 |
| 6 | 事前登録の違反の疑い | Pre-registration breach | the ledger holds more than one definition under the same ID |
| 64 | 命題ファイルの誤り | Invalid proposition file | |
| 65 | データの誤り | Data error | a referenced column does not exist |
| 66 | 入力がない | No input | |
| 70 | 実装の誤り | Internal error | a logical invariant failed (for example, original and contrapositive disagree) |

Codes 1 to 6 are results of the inquiry. Codes 64 and above are failures of the system.

The forms are examined in a fixed order, and examination stops at the first non-zero code:

```text
original → held-out (restated propositions only) → contrapositive
    all zero so far → provisional "no objection" (仮の異議なし)
→ converse → inverse
    all zero → confirmed "no objection" (異議なし)
```

When converse and inverse are skipped with a reason, the best possible stage is provisional.

```bash
python aoi.py -m pythlib.propositions judge outputs/propositions.jsonl              # stop at the first non-zero
python aoi.py -m pythlib.propositions judge outputs/propositions.jsonl --id P2       # one proposition
python aoi.py -m pythlib.propositions judge outputs/propositions.jsonl --keep-going --lang en
python aoi.py -m pythlib.propositions judge outputs/propositions.jsonl --report-only # objections do not fail; system errors do
```

---

# Restating A Proposition

An objection is not the end of a proposition. It is the reason to write the next one.

A restated proposition:

- has a new ID and declares `parent` (the proposition it restates)
- declares `change`: what was changed and why
- declares `motivated_by`: the counterexamples that led to the change (for example `d-2019`)

Adding conditions until no counterexample remains is always possible. A proposition tailored to its own counterexamples will always look correct.

For that reason a restated proposition is also evaluated **without the units that motivated it** (held-out evaluation). Its support is read from the held-out verdict. If other units object there, the restatement has not yet learned anything general; inspect those counterexamples next.

The same applies to a new proposition (one without `parent`) whose idea came from looking at specific units. It declares those units in `motivated_by` and is read from its held-out verdict in the same way.

The parent and its verdict stay in the record. The lineage of restatements is printed at the top of the output.

---

# Choosing Among Surviving Propositions

Passing every examination is the minimum before a conclusion is stated.
Making every proposition true is not the goal.

A proposition may survive while its converse objects. Saying "this indicator works as a sufficient condition but not as a necessary one" is progress.
A statistical proposition with exceptions within its declared strength has not failed.

Passing means: objections were examined without hiding them, and the claim is stated with the strength and scope the evidence supports.

When several propositions survive, prefer the one that:

- applies the same criterion to every unit it compares (the comparison baseline is explicit)
- holds beyond the counterexamples that motivated it (held-out evaluation)
- does not accumulate convenient exception conditions (number of conditions)
- explains more than its alternatives, and states what remains unexplained
- declares what would make us revise it (falsifier)

"Weak" or "strong" always needs a stated comparison: weak compared with whom, over which period, measured how.

---

## Reading The Original And The Converse Together

The original (`A ⇒ B`) asks whether A is enough for B. The converse (`B ⇒ A`) asks whether B needs A.
Reading the two verdicts side by side tells where to look next. It is a **reading**, not a verdict: it never changes an exit code.

| Reading | Original | Converse | What it says |
|---|---|---|---|
| 0 | supported | supported | close to equivalence; the counterexamples on either side are where A and B part |
| 1 | supported | refined or rejected | sufficient, not necessary: other units reach B without A |
| 2 | refined or rejected | supported | necessary, not sufficient: A alone does not reach B |
| 3 | neither supported, one refined | | a relationship weaker than claimed in both directions |
| 4 | rejected | rejected | neither direction holds |
| 5 | either inconclusive | | add units before reading |
| 6 | converse skipped | | one direction only |

"Supported" here means the form's exit code is 0 or 1. Exit code 5 means undetermined units remain; like code 4, it maps to reading 5 and must not strengthen the reading. The readings are numbers; words are only their rendering.

Each reading carries two lists of seeds, taken from the counterexamples:

- **narrow** — counterexamples of the original (A and not B): units where A was not enough. Candidates for a missing condition (*and*) or a narrower scope (`where`).
- **route** — counterexamples of the converse (B and not A): units that reached B without A. Candidates for another route (*or*).

For each list the most frequent unit group (one team, one season) is shown, as a hint for Split. Splitting stays a human decision.

A seed is material, not a verdict. A proposition written from seeds is a new proposition: it is pre-registered under a new ID, and the units it came from are declared in `motivated_by`, so that it is read from its held-out evaluation.

判定の終了コードは `aoi.py -m pythlib.propositions judge` を使う（サイクルの `pipeline.toml` の `judge` ステップと同じ）。元命題と逆の並べ読み用の `next` サブコマンドは、ルートの旧 `PythDRagoras/logic/` 側にだけ残っていたため、本 PR でそのディレクトリを削除する。並べ読みの手順は本文の Reading 節の説明に従う。

# Ledger

Every evaluation is appended to a ledger (`ledger.jsonl`), once per pair of proposition definition and data version.

From the ledger, each proposition reports:

| Measure | Meaning |
|---|---|
| evaluations | how many data versions it has been evaluated on |
| objections | how many of those had a counterexample to the original form (any form is counted separately) |
| no-objection streak | how many of the most recent evaluations had no counterexample to the original form |
| definitions | how many different definitions were recorded under the same ID |

More than one definition under the same ID means the proposition was changed in place. That breaks pre-registration and is flagged in the output.

The ledger answers the questions that matter over time: how often reality objected, where, and how long a proposition has survived without objection.

---

# External Claims

Claims from outside the pipeline (articles, reports, other AI systems) are recorded as **claims**, not observations, together with their source and date.

A claim states a number that the pipeline can reproduce (a sum, a mean, a count, or a ratio of sums such as a period-total win rate) and a tolerance.
When the claim leaves something unstated (the period, pooled or averaged), the assumption is written into the claim's statement.
The pipeline reports whether it reproduces the claim:

| Status | Meaning |
|---|---|
| reproduced | the computed value is within the tolerance |
| not reproduced | the computed value is outside the tolerance, or no unit meets the claim's own conditions |
| not measurable | the pipeline has no data in the claim's scope (for example, years outside the collected range) |
| interpretation | the claim is an interpretation, not a number; it is recorded as such |

The pipeline reports whether it reproduces the claim. Agreement does not make the claim an observation; disagreement is itself a contradiction worth investigating.

---

# Output

For every proposition the output contains:

```text
P2: Pythagorean upper half ⇒ actual upper half     (strength: usually = 0.75)
  scope: league=C, units=78, excluded: 2020 (6 units)
  original        n=40 hold=33 rate=0.83 [0.68, 0.91] lift=1.65 p=0.000  → Inconclusive
  contrapositive  n=38 ...                                               → ...
  converse        ...
  inverse         ...
  異議あり！ 判例 (original):
    Chunichi 2019 (focus): rank_pythag=2 → rank=5   wins_vs_pythag=-4.7
      Why does it satisfy "rank_pythag <= 3" but not "rank <= 3"?   → H3, H5
  除外中の判例:
    Chunichi 2020 (excluded: shortened season): ...
```

(The numbers above illustrate the format only.)

---

# Final Principle

A proposition is not written to be defended.

It is written so that reality can object to it.

When reality objects, the objection is recorded, the question is asked, and the next proposition begins.
