# Aoi

📘 [利用ガイド / Usage guide](https://myon-bioinformatics.github.io/Aoi/) (GitHub Pages)

## Experimental SSIS vacuum relaxation and 3D visualization

An **opt-in** `scripts/ssis_vacuum_relax.py` adapter uses PythDRagoras's
stdlib-only `minimize_gradient()` from the synced subtree and accepts
an explicit SSIS checkout and existing PDB/mmCIF coordinates with a complete
force-field JSON. Chemical forces remain in SSIS; Aoi records energy/position
changes, and the optional `--html` output delegates to **DRAgoWing** for
Plotly.js 3D rendering. No new dependencies or local chemistry duplicate.

This is only an experimental single-point-force-based **relaxation** from known
initial coordinates, not de novo sequence folding or a validated force field.
**NagoyAction** owns the executable two-step TOML pipeline (relaxation followed
by OnTautoLogy evidence inspection), with step receipts and stop-on-failure.
**QueRyu** is intentionally optional for offline fixed-input experiments;
external structure acquisition/caching is a separate future step.
[Usage and numerical/scientific limits](cycles/c004-vacuum/ssis-vacuum-relaxation.md) ·
[NagoyAction vacuum pipeline](cycles/c004-vacuum/README.md).

## Running the child projects from Aoi

Each child's file named after the project (`blueprobe/blueprobe.py`, `queryu/queryu.py`, …) is a generic single file and does not look for its siblings. `aoi.py` runs it from any working directory and passes `AOI_ROOT`, the cycle name, and only the sibling directories that child imports. Those directories are appended after the caller's `PYTHONPATH`, so an externally supplied BlueProbe stays ahead of Aoi's. Aoi's root is not placed on `PYTHONPATH`.

```bash
python aoi.py blueprobe --help
python aoi.py queryu --help
python aoi.py nagoyaction --help
python aoi.py sakanalytics --help
python aoi.py pythdragoras --help
python aoi.py dragowing --help
python aoi.py unitcalc "3 kW * 2 h -> kWh"   # a research tool by its name (research/unitcalc/unitcalc.py)
```

Nothing is saved. `eval "$(python aoi.py)"` prints POSIX `export` lines for the current shell only. Supported: Ubuntu/POSIX. Windows: not supported yet / untested. `import aoi` applies the same settings to the current Python process, appending the sibling directories after whatever is already first. `-I` and `-E` do not apply `PYTHONPATH`, so the child is started through a small bootstrap that inserts those directories into `sys.path` and sets `AOI_ROOT` from its arguments. Aoi also forwards the parent interpreter's startup bytecode-write suppression (`-B` or an effective `PYTHONDONTWRITEBYTECODE`); it does not force suppression for ordinary or deliberate cache tests. This does not prohibit reading existing `.pyc` files.

```bash
python aoi.py dragowing RESULTS
python aoi.py queryu --source probelib.npb_calendar --years 2024 --cache data/raw/npb_calendar --offline --plan
python aoi.py sakanalytics/sakalib/moshimo_box.py --ledger cycles/c001-chunichi/outputs/propositions.jsonl --id P1
```

These launchers use only the Python standard library, but are not self-contained copies of the children: the Aoi checkout and any dependencies required by the selected backend must exist. They do not install dependencies. The capabilities and arguments are those of the child version synced in Aoi, not unmerged child pull requests. They are not yet included in Aoi's uv tool distribution.

<p align="center">
  <img src="https://myon-bioinformatics.github.io/Aoi/icon.png" alt="Aoi icon" width="160" />
</p>

[Icon](https://myon-bioinformatics.github.io/Aoi/icon.png) · [Favicon](https://myon-bioinformatics.github.io/Aoi/favicon.png)

> Observe. Measure. Question.

Aoi is a hypothesis-driven research framework that explores situations where observed reality cannot be fully explained by existing analytical models.

The project began with a simple observation:

> Some outcomes repeatedly occurred even when existing explanations felt incomplete.

Although Aoi originated from the observation of long-term patterns in Japanese professional baseball, baseball is not the destination.

Baseball is the laboratory.

The actual subject of Aoi is explanation itself.

Aoi is also a working repository: a uv-managed Python project that holds the research cycles (data, configurations and findings) and the subprojects that observe, retrieve, measure, validate, visualize and automate them. Each subproject is also published as its own repository (see [Child Repositories](#child-repositories)).

## Role in Aoi

**Research framework.**

| Challenges | Approach | Outcomes & value |
|---|---|---|
| Observations are ambiguous and depend on who makes them | 1. Standardize observations and records | Tools that support observation |
| Repeated research is slow to carry out | 2. Analyze and explain | Efficient hypothesis testing |
| Results are hard to organize and reproduce | 3. Turn contradictions into hypotheses | A visible research process |

Topics: observation and analysis, research support, data organization

## Research Cycle and Roles

| Repository | Role |
|---|---|
| [BlueProbe](https://github.com/myon-bioinformatics/BlueProbe) | Observation and extraction |
| [QueRyu](https://github.com/myon-bioinformatics/QueRyu) | Fetching and observation datasets |
| [SakAnalytics](https://github.com/myon-bioinformatics/SakAnalytics) | Team and season analysis |
| [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) | Propositions, proofs and coordinate decomposition |
| [DRAgoWing](https://github.com/myon-bioinformatics/DRAgoWing) | Visualization and reports |
| [NagoyAction](https://github.com/myon-bioinformatics/NagoyAction) | Automation and orchestration |

## Getting Started

Requirements: Python 3.12 or newer (`.python-version` pins 3.14 for local work) and [uv](https://docs.astral.sh/uv/).
✅ Representative stdlib command output checked on Python 3.12–3.14 by SHA-256 comparison / 🧪 implementation and main pytest suite: the newest 3.x (3.15 today) / ⭐ recommended: the newest 3.x.

```bash
git clone https://github.com/myon-bioinformatics/Aoi.git
cd Aoi
uv sync
uv run --locked pytest -q
```

`uv sync` が終わった段階で用意できたのは依存環境です。次の pytest の出力で、成功・失敗・スキップを区別して記録してください。スキップされた検査や、このコマンドに含まれない研究サイクルを実行済みとは数えません。

Workspace dependencies (`pyproject.toml`, lower bounds only): polars, httpx, numpy, pytest, coverage, and selectolax (the BlueProbe HTML parity oracle). `uv sync` installs the locked local project and these test/research packages. Shared stdlib modules are tracked by `vendor.lock.json`.

NumPy is the real package everywhere (the stdlib `numpy_min` stand-in is retired); in a browser use Pyodide's official ESM, which loads NumPy.

Linux 以外（macOS、Windows）で速い経路を使えるようにする件は、あとで検討する。今は stdlib の経路で動く。 Figures are drawn in the browser with plotly.js; matplotlib and the Python plotly package are not used.

A research cycle is described once as a [NagoyAction](https://github.com/myon-bioinformatics/NagoyAction) pipeline. With [OLNM available](https://github.com/myon-bioinformatics/OneLaunchNumerousModules#呼び出し方の選び方), inspect the plan using the NagoyAction source in this checkout from the Aoi root:

```bash
export NAGOYACTION="$PWD/nagoyaction/nagoyaction.py"
olnm nagoyaction doctor cycles/c001-chunichi/pipeline.toml           # pre-flight check
olnm nagoyaction show   cycles/c001-chunichi/pipeline.toml --json    # inspect the declared plan
olnm nagoyaction run    cycles/c001-chunichi/pipeline.toml --dry-run # show what would run
```

OLNM forwards the pipeline arguments and exit status to that local source. Its single-file form, `python3 /path/to/olnm.py`, accepts the same arguments. CI checks this plan through a fixed OLNM revision and separately verifies the direct stdlib-only route; a dry run does not execute the research steps. For [research execution](cycles/c001-chunichi/README.md#実行), `aoi.py` supplies the sibling paths and cycle environment.

## Repository Layout

| Path | Contents |
|---|---|
| [`blueprobe/`](blueprobe/) | BlueProbe: observation and extraction from saved HTML/CSS/DOM. Also published as [BlueProbe](https://github.com/myon-bioinformatics/BlueProbe) |
| [`queryu/`](queryu/) | QueRyu: retrieval, provenance-tracked cache and observation datasets. Also published as [QueRyu](https://github.com/myon-bioinformatics/QueRyu) |
| [`sakanalytics/`](sakanalytics/) | SakAnalytics: team × season metrics and statistics; remaining-season forecasts. Also published as [SakAnalytics](https://github.com/myon-bioinformatics/SakAnalytics) |
| [`pythdragoras/`](pythdragoras/) | PythDRagoras: propositions, counterexamples and explanation validation. Also published as [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) |
| [`dragowing/`](dragowing/) | DRAgoWing: figures and reports (Plotly.js HTML, four-form tables). Also published as [DRAgoWing](https://github.com/myon-bioinformatics/DRAgoWing) |
| [`nagoyaction/`](nagoyaction/) | NagoyAction: pipelines and automation (same definition locally and on GitHub Actions). Also published as [NagoyAction](https://github.com/myon-bioinformatics/NagoyAction) |
| [`cycles/`](cycles/) | Research cycles: configuration, outputs and research records. The first cycle is [`cycles/c001-chunichi/`](cycles/c001-chunichi/README.md) (Chunichi Dragons, NPB) |
| [`research/`](research/) | Standalone research notes (for example [`research/gpt-r001-score-allocation/`](research/gpt-r001-score-allocation/README.md)) |
| [`research_loop/`](research_loop/README.md) | Automated exploration and HTML observation that connect several subprojects |
| [`scripts/`](scripts/) | Repository-level tools (child registry check, distribution build, c001 replay and publication) |
| [`shrink/`](shrink/) | Shared minimal Polars component and records of the historical c001 `load_overlap` experiment |
| [`mindeps/`](mindeps/LIMITS.md) | Opt-in minimal httpx and selectolax stand-ins with runners; [what they can and cannot replace](mindeps/LIMITS.md) |
| [Historical empty used-surface evidence](pkgmin/evidence/used-surface.json) | requests/tqdm/Bio had no observed project use; [retired experiment](https://github.com/myon-bioinformatics/Aoi/blob/dd864d0b66a841c67f1665782ca033e0377e4b15/pkgmin/LIMITS.md). The general inventory retains the import/declaration regression. |
| [`distributions/`](distributions/) | Small stdlib cores for the reusable min APIs, copied as files (no bundling); see [docs/distributions.md](docs/distributions.md) |
| [`vendor/`](vendor/), [`vendor.lock.json`](vendor.lock.json) | Pinned single-file copies from other repositories, verified by hash. Child repositories pin shared tools directly from their original providers |
| [`docs/`](docs/) | Philosophy, principles, method and specifications |
| [`tests/`](tests/) | Repository-level tests (each subproject keeps its own `tests/`) |
| [`child-heads.json`](child-heads.json) | Registered child repositories (ID and subtree prefix; the synced commit is derived from the child's history); see [docs/child-repositories.md](docs/child-repositories.md) |
| [`aoi_paths.py`](aoi_paths.py), [`aoi_npb.py`](aoi_npb.py) | Parent-owned paths and NPB settings passed to the child APIs; see [NPB commands](cycles/c001-chunichi/npb-configuration.md) |
| [`annual_scope.py`](annual_scope.py) | NPB-specific: copies only the primary years from an annual cache and keeps history as reference |

### 食品栄養ナレッジグラフ

[research/food-nutrition-graph](research/food-nutrition-graph/README.md) は、文部科学省の食品成分値を使い、
食材・調理後の食品・そう菜をカロリーとP/F/Cで比較する。保存済みの2,538食品をオフラインで検索し、
100gまたは同じカロリーで近い候補と必要量を返す。出典・原表記を保ったONTO形式のグラフと
Neo4j用Cypherを出力できる。Python標準ライブラリだけで動く。

## Child Repositories

Each subproject lives in Aoi as a directory and is also published as a standalone repository. Changes move between the two with `git subtree` (history is shared; see [docs/child-repositories.md](docs/child-repositories.md)). Each child README links back here and to its siblings.

| Project | Repository | Directory in Aoi | Registered in |
|---|---|---|---|
| BlueProbe | [myon-bioinformatics/BlueProbe](https://github.com/myon-bioinformatics/BlueProbe) | [`blueprobe/`](blueprobe/) | Aoi `child-heads.json` |
| QueRyu | [myon-bioinformatics/QueRyu](https://github.com/myon-bioinformatics/QueRyu) | [`queryu/`](queryu/) | Aoi `child-heads.json` |
| SakAnalytics | [myon-bioinformatics/SakAnalytics](https://github.com/myon-bioinformatics/SakAnalytics) | [`sakanalytics/`](sakanalytics/) | Aoi `child-heads.json` |
| PythDRagoras | [myon-bioinformatics/PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) | [`pythdragoras/`](pythdragoras/) | Aoi `child-heads.json` |
| DRAgoWing | [myon-bioinformatics/DRAgoWing](https://github.com/myon-bioinformatics/DRAgoWing) | [`dragowing/`](dragowing/) | Aoi `child-heads.json` |
| NagoyAction | [myon-bioinformatics/NagoyAction](https://github.com/myon-bioinformatics/NagoyAction) | [`nagoyaction/`](nagoyaction/) | Aoi `child-heads.json` |

The copy inside Aoi and the standalone repository can drift between syncs; the registered children are checked with `python -S scripts/check_child_heads.py --fail-on-diff`.

## 🎞️ Browser evidence

![The four gpt-r001 research reports (with a no-reload period switch) and DRAgoWing's rendered figures in Chromium](docs/evidence/browser.gif)

🗓️ 2026-11-07 · 🧭 Chromium 153 · 🐧 Linux · receipt [`docs/evidence/browser.json`](docs/evidence/browser.json) · covers DRAgoWing and BlueProbe too

| 🧪 Suite | ✅ | ⏭️ | 📝 |
| --- | ---: | ---: | --- |
| `pytest` (whole repository, `DRAGOWING_REQUIRE_CHROME=1`) | 3916 | 41 | Plotly.js from npm (jsDelivr unreachable here) |
| 🎞️ evidence GIF shots | 8 | | |

⏭️ The 41 skips are the existing opt-ins (season requirements, cross-repository integration, local-only expectations, network).

🔁 Re-record (`$PLOTLY` = a directory holding `plotly-3.6.0.min.js`, e.g. from `npm pack plotly.js-dist-min@3.6.0`):

```sh
uvx --from git+https://github.com/myon-bioinformatics/BrowserTestKit evidence-gif docs/evidence/browser.gif --serve . \
  --map "https://cdn.plot.ly=$PLOTLY" --force   # 🧾 plan: browser.json
```

## Tests

[Formal request-selection checks](formal/README.md) pair Lean proofs of the
stop/terminal-state selection rules with tests of the actual Python selector.
Lean runs in a separate CI lane; ordinary execution and tests do not require it.

```bash
uv run --locked pytest -q                         # Aoi tests and the explicit integration files in pyproject.toml
python -S nagoyaction/nagoyaction.py linkcheck     # Markdown links and images (tracked files, exact case)
python -S scripts/check_child_heads.py --fail-on-diff   # child repositories vs. their directories in Aoi
```

CI (`.github/workflows/ci.yml`) runs pytest on Python 3.15. Pull requests with explicitly mapped changes run the relevant suites. Shared changes, unmapped paths, pushes to main, and manual runs use the full suite. Full runs compare four stdlib command results from Python 3.12–3.14 against the same checkout's Python 3.15 results using temporary files and SHA-256. The Links workflow runs the link check on every change, including docs-only changes.
Provider repositories run their own unit suites. Aoi's `testpaths` retains its own tests and 36 child test files that exercise current Aoi research data, scripts, documents or multiple providers together. Provider-only unit tests are no longer collected here, and the test-module collision loader has been removed. The BlueProbe/MAKIMONO lab checks keep their separate dependency environment.

Raw JUnit is uploaded by each producer and a missing report fails that producer. The shared failure collector runs only after an observed job failure, including setup failures. Successful runs no longer download and re-import their reports or create the additional failure-identity/timing artifacts; their native CI result and raw JUnit remain available. Local vendor bytes and upstream source/install checks share one verified parent checkout.

## License

MIT License. See [LICENSE](LICENSE) (Copyright (c) 2026 myon). The child repositories carry the same MIT license text.

---

<!-- IMAGE 01:
Why Aoi Exists

A team keeps losing
↓
Current metrics explain part of reality
↓
The explanation still feels incomplete
↓
What is missing?
↓
Aoi
-->

![Aoi の始まり](docs/images/aoi-origin.webp)

*イメージ図（構想を共有するための図。実際のデータ・HTML構造ではない）*

## Why Aoi Exists

Aoi was not created to prove existing metrics wrong.

Aoi was created because existing explanations occasionally felt incomplete.

At first, the question was:

> Why does this team keep losing?

Over time, the question evolved:

> Why do existing metrics fail to fully explain the result?

And eventually:

> If reality repeatedly disagrees with an explanation, should the explanation itself be questioned?

That question became the origin of Aoi.

---

## Start Here

If you are new to Aoi, read these documents first.

### Core Documents

- [Documentation index](docs/README.md)
- [docs/GENESIS.md](docs/GENESIS.md)
- [docs/philosophy.md](docs/philosophy.md)
- [docs/principles.md](docs/principles.md)
- [Ecosystem: concept diagrams, responsibilities and handoffs](docs/ecosystem.md)

These documents explain:

- why Aoi exists
- how Aoi thinks
- how contributors should make decisions
- what assumptions should be challenged
- what assumptions should be preserved

---

<!-- IMAGE 02:
Research Cycle

Observation
↓
Analysis
↓
Explanation
↓
Contradiction
↓
Hypothesis
↓
Validation
↓
New Observation
-->


## Research Cycle

Most analytical systems stop after producing a conclusion.

Aoi intentionally continues beyond that point.

Observation leads to analysis.

Analysis leads to explanation.

Explanations eventually encounter contradictions.

Contradictions generate hypotheses.

Hypotheses generate new observations.

The cycle continues.

Within Aoi, residuals, counterexamples, and unexplained outcomes are treated as opportunities for discovery.

---

## Core Ideas

### Observation Before Interpretation

Separate:

- what happened
- why it happened

These are different questions.

### Residuals Matter

Unexplained outcomes are not automatically noise.

They may indicate:

- hidden variables
- missing assumptions
- model limitations
- new evaluation frameworks

### Unknown Is Better Than Silent Failure

If something cannot be classified, report it.

Do not silently discard evidence.

### Models Are Tools, Not Truth

All models are incomplete.

The purpose of Aoi is not to defend models.

The purpose of Aoi is to understand their limits.

---

<!-- IMAGE 03:
Aoi Ecosystem

Aoi
├─ QueRyu
├─ BlueProbe
├─ SakAnalytics
├─ DRAgoWing
├─ NagoyAction
└─ PythDRagoras
-->

![Aoi Ecosystem Map](docs/images/ecosystem.webp)

*イメージ図（構想を共有するための図。実際のデータ・HTML構造ではない）*

## Ecosystem

The Aoi ecosystem consists of multiple projects.

Each project focuses on a different stage of understanding reality.

| Project | Purpose | Repository | In Aoi |
|----------|----------|----------|----------|
| QueRyu | Query and execution | [QueRyu](https://github.com/myon-bioinformatics/QueRyu) | [`queryu/`](queryu/) |
| BlueProbe | Observation and discovery | [BlueProbe](https://github.com/myon-bioinformatics/BlueProbe) | [`blueprobe/`](blueprobe/) |
| SakAnalytics | Analysis and statistical methods | [SakAnalytics](https://github.com/myon-bioinformatics/SakAnalytics) | [`sakanalytics/`](sakanalytics/) |
| DRAgoWing | Visualization and reporting | [DRAgoWing](https://github.com/myon-bioinformatics/DRAgoWing) | [`dragowing/`](dragowing/) |
| NagoyAction | Automation and orchestration | [NagoyAction](https://github.com/myon-bioinformatics/NagoyAction) | [`nagoyaction/`](nagoyaction/) |
| PythDRagoras | Hypothesis generation and explanation validation | [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) | [`pythdragoras/`](pythdragoras/) |

The project concept diagrams are shown in each section below and collected with fuller explanations in [docs/ecosystem.md](docs/ecosystem.md):
[BlueProbe](docs/ecosystem.md#blueprobe), [QueRyu](docs/ecosystem.md#queryu),
[SakAnalytics](docs/ecosystem.md#sakanalytics), [DRAgoWing](docs/ecosystem.md#dragowing),
[NagoyAction](docs/ecosystem.md#nagoyaction), and [PythDRagoras](docs/ecosystem.md#pythdragoras).
They reuse the existing parent-owned images in `docs/images/` (which the child repositories also reference); they are concept illustrations, not research results or a list of implemented features.
For supported commands and formats, use the child documentation linked below.

Together they form a continuous research loop.

Observe.

Measure.

Analyze.

Visualize.

Question.

Repeat.

---

<!-- IMAGE 04:
Responsibilities

BlueProbe -> Observe
QueRyu -> Retrieve
SakAnalytics -> Analyze
DRAgoWing -> Visualize
NagoyAction -> Automate
PythDRagoras -> Challenge
-->


## Project Responsibilities

### QueRyu

![QueRyu](docs/images/queryu.webp)

*イメージ図（構想を共有するための図。実際のデータ・HTML構造ではない）*

Responsible for retrieval, querying, and execution.

Question:

> How do we obtain information reproducibly?

Repository: [QueRyu](https://github.com/myon-bioinformatics/QueRyu) (in Aoi: [`queryu/`](queryu/))

Documentation:

- [queryu/README.md](queryu/README.md)

---

### BlueProbe

![BlueProbe](blueprobe/docs/images/blueprobe.webp)

*イメージ図（構想を共有するための図。実際のデータ・HTML構造ではない）*

Responsible for observation, exploration, parsing, and discovery.

Question:

> What actually exists in the source?

Repository: [BlueProbe](https://github.com/myon-bioinformatics/BlueProbe) (in Aoi: [`blueprobe/`](blueprobe/))

Documentation:

- [docs/observation.md](docs/observation.md)
- [blueprobe/README.md](blueprobe/README.md)

---

### SakAnalytics

![SakAnalytics](docs/images/sakanalytics.webp)

*イメージ図（構想を共有するための図。実際のデータ・HTML構造ではない）*

Responsible for analytical methods and statistical reasoning.

Question:

> What patterns can be measured?

Repository: [SakAnalytics](https://github.com/myon-bioinformatics/SakAnalytics) (in Aoi: [`sakanalytics/`](sakanalytics/))

Documentation:

- [sakanalytics/README.md](sakanalytics/README.md)

---

### DRAgoWing

![DRAgoWing](docs/images/dragowing.webp)

*イメージ図（構想を共有するための図。実際のデータ・HTML構造ではない）*

Responsible for visual communication.

Question:

> How do hidden structures become visible?

Repository: [DRAgoWing](https://github.com/myon-bioinformatics/DRAgoWing) (in Aoi: [`dragowing/`](dragowing/))

Documentation:

- [dragowing/README.md](dragowing/README.md)
- 四つの形の 2×2 と条件の論理記号: [dragowing/docs/forms.md](dragowing/docs/forms.md)。軌跡・球団×年・条件の重なり・命題の一覧の HTML: [dragowing/docs/figures.md](dragowing/docs/figures.md)。構想図は [docs/images/dragowing.webp](docs/images/dragowing.webp)

---

### NagoyAction

![NagoyAction](docs/images/nagoyaction.webp)

*イメージ図（構想を共有するための図。実際のデータ・HTML構造ではない）*

Responsible for workflows and automation.

Question:

> How can research processes be repeated reliably?

Repository: [NagoyAction](https://github.com/myon-bioinformatics/NagoyAction) (in Aoi: [`nagoyaction/`](nagoyaction/))

Documentation:

- [nagoyaction/README.md](nagoyaction/README.md)

---

### PythDRagoras

Responsible for hypothesis generation and explanation validation.

Question:

> Are we sure this explanation is sufficient?

Unlike the rest of the ecosystem, PythDRagoras is not focused on producing answers.

Its purpose is to challenge assumptions, expose limitations, and generate better questions.

Repository: [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) (in Aoi: [`pythdragoras/`](pythdragoras/))

Documentation:

- [docs/PythDRagoras.md](docs/PythDRagoras.md)
- [docs/hypothesis.md](docs/hypothesis.md)
- [docs/validation.md](docs/validation.md)
- [pythdragoras/README.md](pythdragoras/README.md)

---

<!-- IMAGE 05:
PythDRagoras

Observation
↓
Explanation
↓
Residual
↓
New Hypothesis
↓
Validation
-->

![PythDRagoras](docs/images/pythdragoras.webp)

*イメージ図（構想を共有するための図。実際のデータ・HTML構造ではない）*

## PythDRagoras

PythDRagoras is the philosophical center of the ecosystem.

Most analytical systems optimize for answers.

PythDRagoras optimizes for better questions.

When explanations appear complete, it searches for boundaries.

When models appear successful, it searches for exceptions.

When assumptions appear safe, it searches for contradictions.

Its role is not to protect explanations.

Its role is to challenge them.

---

## Contributing

Before contributing code, metrics, models, or assumptions:

Read:

- [docs/GENESIS.md](docs/GENESIS.md)
- [docs/philosophy.md](docs/philosophy.md)
- [docs/principles.md](docs/principles.md)

The philosophy of Aoi is more important than any individual implementation.

A technically correct implementation may still be incompatible with Aoi if it:

- hides uncertainty
- discards observations
- removes contradictions
- assumes existing explanations are sufficient

---

## Long-Term Vision

Aoi begins with baseball.

Aoi does not end with baseball.

The long-term goal is understanding:

- how explanations emerge
- how assumptions form
- how models fail
- how hypotheses evolve
- how new evaluation frameworks are discovered

The objective is not merely analysis.

The objective is understanding how understanding itself improves.

---

## Final Principle

Most analytical projects are built to provide answers.

Aoi is built to discover which questions have not yet been asked.

The project began because one explanation felt insufficient.

Everything that follows exists to explore why.

For the complete origin story, read:

→ [docs/GENESIS.md](docs/GENESIS.md)

### Select a dependency-survey scope

The existing stdlib-only survey accepts repeated root-relative POSIX globs
(`*` also matches `/`). Includes are ORed; exclusions override includes.

```sh
python -S scripts/stdlib_min.py survey --match 'blueprobe/*' --match 'queryu/*' --exclude '*/tests/*' --list
python -S scripts/stdlib_min.py survey --match 'blueprobe/*' --json /tmp/blueprobe-survey.json
```

`--list` returns eligible paths as JSON without reading source/declaration
contents, and cannot be combined with `--json` or `--check`. A scoped survey
still uses declarations and local module names from the whole root, so an
excluded local module does not become a third-party dependency. JSON `selection`
records scope; `declared_without_imports` then means absent **within selected
sources**, not unused throughout Aoi. Empty filtered selections and invalid roots/patterns
exit 2; stale `--check` output exits 1. With no filters, the existing report and
committed-evidence checks are unchanged.

## Focused test discovery

See [standard-library discovery commands](docs/unittest-discovery.md) for
validated `python -S -m unittest discover` recipes, filename/name filtering,
and the boundary with the full pytest suite.
