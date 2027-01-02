# BlueProbe

🌐 [GitHub Pages](https://myon-bioinformatics.github.io/BlueProbe/) · 🏠 [Portfolio](https://myon-bioinformatics.github.io/)

<p align="center">
  <img src="https://myon-bioinformatics.github.io/BlueProbe/icon.png" alt="BlueProbe icon" width="160" />
</p>

[Icon](https://myon-bioinformatics.github.io/BlueProbe/icon.png) · [Favicon](https://myon-bioinformatics.github.io/BlueProbe/favicon.png)

> Observe first, interpret later.
>
> Generic HTML/CSS/DOM structure observation and extraction; optional NPB sources remain separate.

![BlueProbe](docs/images/blueprobe.webp)

*Concept image (a figure for sharing the idea; not the actual data or HTML structure)*

## Role in Aoi

**Observation and detection.**

| Challenges | Approach | Outcomes & value |
|---|---|---|
| Researching information on the web is inefficient | 1. Make discovery a regular routine | Find the information you need |
| The whole picture of an analysis target is hard to see | 2. Read the fetched sources | A more efficient research process |
| Unknown information is hard to find | 3. Shape the findings into reports | Leads toward the unknown |

Topics: web crawling, information gathering, research support

## Overview

BlueProbe is an observation and extraction tool that reads fetched web pages (HTML/CSS/DOM) and records **what is there**. It does not judge wins, losses, or causes.

- Everything independent of the source lives in `blueprobe.py` (standard library only; the emoji grammar is the vendored `vendor/xprobe.py`): notation normalization, the report contract, offline reparsing that reads only the cache, the generic `html_source`, and the observation tools below.
- How to read each NPB source is in `probelib/` (`probelib/<name>.py`); writing `pages()` and `parse()` is enough to use it (see "Adding a source" below).
- It returns not only what was accepted, but also counts of what wasn't, and the source text that matched no category (`unknown`).
- Reparsing does not access the network. Fetching is handled by [QueRyu](https://github.com/myon-bioinformatics/QueRyu); BlueProbe reads its saved bodies.

| 🧰 | `python blueprobe.py …` | Python |
|---|---|---|
| 🔎 | `URL` · `--classify HTML` [--format toon] · `--source NAME --cache DIR` | `classify_document()`, `inspect()` |
| 🏷️ | `names PAGE [--format json\|toon]` | `blueprobe.names.observe()` |
| 🧭 | `headings PAGE [--format json\|toon]` | `blueprobe.headings.observe()` |
| 🔗 | `references PAGE [--format json\|toon] [--strict]` | `blueprobe.references.observe()` |
| 🔍 | `structure BEFORE AFTER [--format json\|toon] [--strict]` | `blueprobe.structure.compare()` |
| 🔗 | `assets PAGE --url URL [--manifest FILE] [--format json\|toon] [--strict]` | `blueprobe.assets.observe()` |
| 📜 | `scripts PAGE [--format json\|toon]` | `blueprobe.scripts.observe()` |
| 📖 | `content PAGE [--selector CSS] [--format json\|toon] [--strict]` | `blueprobe.content.observe()` |
| 💠 | `marks PAGE [--format json\|toon]` | `blueprobe.marks.observe()` |
| 😀 | `emoji PAGE [--url URL] [--format json\|toon]` | `blueprobe.emoji.observe()` |
| 🌐 | `web DIR [--source-root DIR] [--format toon]` | `blueprobe.web.observe()` |
| 🧼 | `hygiene PAGE [--part css\|html\|scripts] [--against BEFORE] [--format toon]` | `observe_css_hygiene()` · `observe_html_hygiene()` · `observe_inline_scripts()` · `compare_hygiene()` |

The entry point for organizing coordinates and interaction history of saved web screens without a browser is
[`python blueprobe.py web`](docs/web-portability.md). It can also build a hash list of Dart/Kotlin/Swift sources and
build settings. Parsing saved observations is kept distinct from verifying execution of the current implementation.

📜 TOON: every JSON report above also prints as TOON (`--format toon`), and a hand-fed capture (`PAGE.json` or `PAGE.toon`) or `--manifest` may be JSON or TOON. Ironmate's vendored `vendor/ironlib/json_structure.py` (`dump_toon`, `parse_json_or_toon`) is the only reader and writer.

```sh
python blueprobe.py headings capture.toon --format toon
```

This repository was split out from the [Aoi](https://github.com/myon-bioinformatics/Aoi) subproject [`blueprobe/`](https://github.com/myon-bioinformatics/Aoi/tree/main/blueprobe) (see "Relationship with Aoi" below).

## Installation and usage

### Observe a URL

`blueprobe.py` can fetch one HTTP(S) page with `curl` and print a JSON structural classification. It uses Python's standard library and a separate `curl` executable; JavaScript is not executed.

```bash
python blueprobe.py https://openai.com --out observation.json
```

The JSON contains the URL, content SHA-256, byte count and structural classification. `--out` is optional; the report is also printed to stdout. For an interoperable QueRyu cache, provide `--cache` and run BlueProbe from Aoi: Aoi's `aoi.py` puts `queryu/` on the import path (`python aoi.py blueprobe …`, `import aoi`, or `eval "$(python aoi.py)"` for one shell). BlueProbe does not look for QueRyu itself; outside Aoi, put a QueRyu checkout on `PYTHONPATH`:

```bash
python /path/to/Aoi/aoi.py blueprobe https://openai.com --cache ./cache --out observation.json
```

The same applies to re-reading a QueRyu cache with `--source ... --cache ...`. BlueProbe never reads a neighbouring `../queryu`. When QueRyu cannot be found, the command exits with code 2 and names `aoi.py`.

Only UTF-8 HTTP 200 responses up to 10 MiB are accepted. The URL mode currently does not record response headers, perform conditional requests, or reuse cached content; QueRyu's acquisition API remains responsible for those capabilities. An unavailable cache component is reported before fetching.

To install the single-file URL/classification tool with uv from a checkout:

```bash
uv tool install .   # or: uv tool install git+https://github.com/myon-bioinformatics/BlueProbe.git
blueprobe https://openai.com --out observation.json
blueprobe names page.html
```

The installed tool uses the canonical `blueprobe.py` source and has no third-party runtime dependencies. NPB sources (`probelib/`) and QueRyu's canonical `queryu.py` (`Cache`) must be supplied separately for operations that need them.

Uses Python 3.12+ (✅ 3.12 confirmed by SHA comparison / 🧪 built and tested on the newest 3.x / ⭐ recommended: the newest 3.x) and [uv](https://docs.astral.sh/uv/). There are no runtime dependencies (`pyproject.toml`). `selectolax` is only for cross-checking during development, comparing the standard library's HTML tree with Lexbor's results.

```bash
git clone https://github.com/myon-bioinformatics/BlueProbe.git
cd BlueProbe
uv sync
uv run python blueprobe.py --source <source module name> --cache <QueRyu cache> --out observed.md
```

For focused work on saved-screen, heading, emoji, and accessible-name observations,
[the optional observation-test environment](docs/nano-observation-tests.md) runs the existing
49 selected tests without installing the unrelated Lexbor oracle. Keep the full development
environment and CI for parser parity and cross-repository integration.

It reads only the cache and does not access the network. If there are unknown notations, it shows the count (exit code 1 with `--strict`).

## Read saved content

```python
from blueprobe import content

observed = content.observe(saved_html, url=source_url, max_records=1000)
```

`python blueprobe.py content page.html --format json` uses the same offline API.
It also accepts existing `html-snapshot/1` and `btk-browser-dom/1` capture files;
the latter's HTML hash is checked. QueRyu remains responsible for validating
acquisition snapshots. No URL, image, stylesheet, script, audio or video is fetched.

The default scope is the outermost visible `article` elements, then `main` or
`role=main`, then `body`, then the document fragment. An explicit `selector`
uses the existing `HtmlTree.css` subset and may select UI text. Hidden and
`aria-hidden=true` subtrees, script/style/template/noscript content are omitted;
navigation, sidebars, footers and controls are also omitted by default. This
is a saved-source approximation, without external CSS or browser execution.

The `blueprobe-content/1` report records the exact UTF-8 source SHA-256 and
ordered observations. Each record has an element preorder `node` index and a
`scope` index (the document root is `-1`; page metadata has `scope=null`).
Inline text is joined in source order and block boundaries are retained,
without counting parents and children twice or applying NFKC. ASCII whitespace
is collapsed outside `pre`; negation, numbers and Unicode characters remain.

| Record kind | What was observed |
|---|---|
| `text` | Text from the selected HTML body scopes |
| `image_alt` | An image's textual `alt` attribute, not its pixels |
| `metadata` | A title, description or Open Graph declaration, not body text |
| `media` | Image/audio/video/track/source/embed declarations, not decoded media or a transcript |

`complete=true` means every selected scope supplied nonempty body text and all
candidate static records were retained. It does **not** certify that media was
viewed/heard, that CSS-visible content was fully observed, or that the URL was
fetched. Empty scopes, a missing selector, metadata/alt-only input and output
truncation remain incomplete. `counts` includes all candidate records by kind;
`omitted_records` and `empty_scopes` expose missing output. The shared limits
are 2 MiB of HTML, `max_records` in `1..100000` (default `1000`), and 4 MiB for
the compact ASCII-escaped JSON records array. Records stop at a deterministic
prefix. `--strict` exits with code 1 for incomplete observations; invalid input
exits with code 2.

Acquisition and cache identity remain with QueRyu; media decoding, OCR,
transcription, compression and interpretation stay with their providers and
consumers. This adds no SNS-specific parser or second HTML tree.

## Layout

| File | Role |
|---|---|
| `blueprobe.py` | Source-independent parts: normalization, the report contract, offline reparsing (`inspect`), the DOM pattern table (`--list-patterns`), document classification (`classify_document` / `--classify`), and the `html.parser` HTML tree. Details in [docs/dom-patterns.md](docs/dom-patterns.md) |
| `blueprobe.py` (cont.) | The generic source `HtmlSource` (`--source html_source`), the saved-body supplier contract (`SnapshotSupplier`, `QueRyuCacheSource`), and the tools `names` / `headings` / `emoji` / `web` / `github` |
| `probelib/` | Sub-feature modules: NPB sources (`probelib.npb_calendar` … `probelib.npb_schedule_current`) and optional NPB presets (`probelib.npb_patterns`); `probelib.npb_calendar.compare_calendar()` compares saved HTML with NPB observations. Loaded by dotted module name (`--source probelib.npb_calendar`) with the repository root on the import path |
| `docs/contract/v1/` | Contracts for reports and snapshot records (additions stay in v1; breaking changes go to v2) |
| `docs/boundaries.md` | Boundaries of responsibility between BlueProbe / QueRyu / web-ui (proposal) |
| `docs/antipatterns.md` | Failures likely to recur, and the commitments against them |
| `tests/cases/*.jsonl` | Corpus of notation variants (same id / category / value / reason format as xprobe) |
| `tests/test_*.py` | One file per purpose: `test_blueprobe.py` (core, CLI), `_dom`, `_observations` (the `observation-test` group), `_npb_<source>` (one per `probelib/` source), `_html_source` / `_html_compare` / `_html_parity` (saved-HTML supplier, NPB comparison, Lexbor oracle). `test_fleet.py` (vendor lock, parent pins, benchmark `-O` guard) calls the parent's shared checks and keeps the name its sibling repositories use |
| `vendor/ironlib/json_structure.py` · `vendor/toon_format/` | 📜 Ironmate's JSON/TOON reader and writer and its pinned codec (toon-format/toon-python), byte for byte at the commits in `vendor.lock.json`; loaded only for TOON |
| `vendor/fleet_check.py` | The parent's shared contract checks, byte for byte at the commit in `vendor.lock.json` (test-only; `test_fleet.py` loads it by file path) |

Sources for NPB (Nippon Professional Baseball) are collected in "NPB (professional baseball) sources" later on.

## Adding a source

Write the following two in `probelib/<name>.py` (or any module on the import path), and it can be used directly from QueRyu and `inspect`.

```python
def pages(scope) -> list[tuple[str, str, str]]: ...   # (key, url, group)
def parse(html: str, url: str) -> dict: ...          # return in the new_report() shape
def check(records) -> list[str]: ...                 # optional; check against known values
```

Write regexes narrowly, as full matches. When you find a new notation, add a case to the corpus before widening.

## Report contract

The result of reading one page returns not only what was accepted, but also what wasn't.

```text
records : accepted observations (source text and derived values side by side)
counts  : counts per category of what wasn't accepted (e.g. cancelled, non_regular)
unknown : what matched no category; keep the source text → suspect a notation change
```

## Tests

Historical measurements: [Iterative accessible-name DOM traversal](#iterative-accessible-name-dom-traversal).

Prepare independent Aoi and QueRyu checkouts for the local integration tests:

```bash
aoi="$(cd ../Aoi && pwd)"
queryu="$(cd ../QueRyu && pwd)"
AOI_ROOT="$aoi" QUERYU_ROOT="$queryu" PYTHONPATH="$queryu" uv run --locked pytest -q
```

The [CI workflow](.github/workflows/ci.yml) runs on main pushes, pull requests, and scheduled updates. For applicable product checks, it resolves the verified Aoi and QueRyu main SHAs with `gh_identity` and checks them out separately to `.test-deps/aoi` and `.test-deps/queryu`. MAKIMONO is checked out to `.test-deps/lab` at the fixed revision `8e929d953126378b6400f991f6281a03b1c4b7d6`; `verify-checkouts` checks the observed commits and canonical QueRyu source. Both Python 3.12 and 3.15 execute the locked test suite, including the required lab integration, and a separate job compares the CLI result across versions. For optional local lab setup see "Reproducing offline integration with MAKIMONO" below.

The parent shared Sentinel action fetches its providers under `.test-deps/sentinel` and watches the test process with a 180-second timeout. Its gate requires `timed_out == false` and `hung == false`; `longest_silence_seconds < 60` is reported rather than required. The gate preserves the facts and role report separately from the JUnit report. The JUnit output is `reports/junit.xml`, uploaded as `junit-py<python>` for 14 days and collected by the parent's reusable JUnit identity workflow.

The existing `vendor.lock.json` pins shared sources, with offline checks in `tests/test_fleet.py` and parent follow-main synchronization. There is no separate vendor-dispatch job. Syntax checking uses `compileall`; the runtime uses the standard library only, while the locked dev group contains test dependencies. Earlier CI configuration is [recorded at its historical revision](https://github.com/myon-bioinformatics/BlueProbe/blob/ee6217a946ac6e8bb1d018dfad566e5206e6dfb0/docs/ci/README.md), not the current operating contract.

### Iterative accessible-name DOM traversal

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
Raw evidence is in the [historical receipt](#accessible-walk-measurement-toon). Small trees may be slightly
slower. These results concern isolated traversal, not full parsing/observation,
build time or CI duration. No dependencies added.

#### Current regression and historical evidence

`tests/test_blueprobe_observations.py` owns functional parity and deep-tree
negative coverage, including the public observation output. No old walker
is executed in production. `tests/test_fleet.py` verifies that the old
standalone benchmark file is absent while its historical receipt is preserved.

The 2026 benchmark figures above remain historical results, not newly
measured CI numbers. The benchmark's special `python -O` subprocess guard
was removed along with that standalone executable. The normal CI test
suite continues to exercise the canonical iterative implementation.

#### Shared static visibility

Names and headings now share a one-pass inherited visibility observation along
with the existing node list and ID index. Each node contributes one byte of
retained flags (hidden and ARIA-hidden), and a temporary ancestor stack is
bounded by depth. Visibility propagation is linear in node count rather than
repeatedly walking the entire ancestor chain for each observation. The legacy
static approximation for closed details (only a direct summary bypasses its
immediate closed parent) is deliberately retained; this is not a browser
computed-style or accessibility claim. Seeded tree cases compare every flag
with an independent ancestor-walk oracle in the test, and deep DOM cases
exercise both visible and hidden ancestry. End-to-end timing and peak memory
have not been measured for this change.

#### Accessible walk measurement (TOON)

Original [JSON receipt](https://github.com/myon-bioinformatics/BlueProbe/blob/043bb135ca6d50b593d5a6ad31f18c8492720d29/docs/accessible-walk-measurement.json); historical values, frozen by CI SHA-256.

```toon
python: "3.12.14 (main, Aug 25 2026, 14:00:49) [Clang 22.1.3 ]"
records[2]:
  - depth: 16
    samples_ns:
      recursive[7]: 4517,4246,3986,3836,3576,3815,3785
      iterative[7]: 5419,4466,4076,4077,5779,3916,3866
    median_ns:
      recursive: 3836
      iterative: 4077
    one_run_peak_bytes:
      recursive: 4672
      iterative: 1768
  - depth: 512
    samples_ns:
      recursive[7]: 1584538,2411915,1724900,2531996,2194067,2573239,2567749
      iterative[7]: 109085,106520,114382,199531,117437,180612,122705
    median_ns:
      recursive: 2411915
      iterative: 117437
    one_run_peak_bytes:
      recursive: 139648
      iterative: 33576
```

## Relationship with Aoi

This repository was split out, preserving history, from the [Aoi](https://github.com/myon-bioinformatics/Aoi) subproject
[`blueprobe/`](https://github.com/myon-bioinformatics/Aoi/tree/main/blueprobe).
It keeps syncing with Aoi's `blueprobe/` via `git subtree` (a change made on either side is reflected to the other).
Like the other subtree children, it is registered in [`child-heads.json`](https://github.com/myon-bioinformatics/Aoi/blob/main/child-heads.json) at the top of [Aoi](https://github.com/myon-bioinformatics/Aoi). It is not registered in the parent [myon-bioinformatics](https://github.com/myon-bioinformatics/myon-bioinformatics)'s `child-heads.json`. No vendor lock is used between Aoi and BlueProbe (the list and procedure are in Aoi's [docs/child-repositories.md#blueprobe](https://github.com/myon-bioinformatics/Aoi/blob/main/docs/child-repositories.md#blueprobe)).

The purpose of splitting out is to gather here, across repositories, the know-how for observing and extracting by looking at HTML/CSS/DOM structure.
BlueProbe's runtime code does not depend on other repositories' implementations; needed information is handled by aligning references and contracts.
Each repository may refactor on its own side.

### Syncing

```bash
# BlueProbe → Aoi (at Aoi's root; brings the child's main into `blueprobe/`)
git subtree pull --prefix=blueprobe https://github.com/myon-bioinformatics/BlueProbe.git main
```

Aoi → BlueProbe and updating the registered `sha` follow the BlueProbe section of child-repositories above.

`pyproject.toml`, `conftest.py`, `docs/images/`, and `.github/` exist only on the standalone repository side.

## Related subprojects

Each subproject of the parent [Aoi](https://github.com/myon-bioinformatics/Aoi) is its own repository. They are listed with their location in Aoi (subtree). The list and registration details are in Aoi's [docs/child-repositories.md](https://github.com/myon-bioinformatics/Aoi/blob/main/docs/child-repositories.md).

| Repository | Location in Aoi | Role |
|---|---|---|
| **BlueProbe** (this repository) | [`blueprobe/`](https://github.com/myon-bioinformatics/Aoi/tree/main/blueprobe) | Observation and extraction (reads saved HTML/CSS/DOM and records what is there) |
| [QueRyu](https://github.com/myon-bioinformatics/QueRyu) | [`queryu/`](https://github.com/myon-bioinformatics/Aoi/tree/main/queryu) | Fetching and building observation datasets (caches with provenance) |
| [SakAnalytics](https://github.com/myon-bioinformatics/SakAnalytics) | [`sakanalytics/`](https://github.com/myon-bioinformatics/Aoi/tree/main/sakanalytics) | Metrics and statistics from observation data (team × season metrics, outlook for remaining games) |
| [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) | [`pythdragoras/`](https://github.com/myon-bioinformatics/Aoi/tree/main/pythdragoras) | Verifying explanations (propositions, counterexamples, objections) |
| [NagoyAction](https://github.com/myon-bioinformatics/NagoyAction) | [`nagoyaction/`](https://github.com/myon-bioinformatics/Aoi/tree/main/nagoyaction) | Pipeline execution and automation (the same definition locally and on GitHub Actions) |
| [DRAgoWing](https://github.com/myon-bioinformatics/DRAgoWing) | [`dragowing/`](https://github.com/myon-bioinformatics/Aoi/tree/main/dragowing) | Figures and reports (Plotly.js HTML, the four-forms table) |

## Related repositories referenced and aligned with

| Repository | Where to look | Contents |
|---|---|---|
| [MAKIMONO](https://github.com/myon-bioinformatics/MAKIMONO) | `makimono.py` (`extract`, `extract_snapshot`, CSS inspection), `docs/source-access.md` | Offline extraction of saved HTML, CSS inspection, source access (canonical source fetched by a fixed SHA, connected optionally) |
| [BrowserTestKit](https://github.com/myon-bioinformatics/BrowserTestKit) | `btklib/page_text.py`, `examples/capture_browser_dom.py`, `docs/dom-capture.md`, `fixtures/page_text/` | Page body text extraction and browser DOM capture |
| [PySaiyanWeBoo](https://github.com/myon-bioinformatics/PySaiyanWeBoo) | `docs/local-dom-lab.md`, `tools/dom_lab.py`, `tests/integration/test_gradio_dom.py` | Local DOM lab and DOM evidence |
| [flutter_navigation_basic](https://github.com/myon-bioinformatics/flutter_navigation_basic) | `e2e/tests/*.spec.ts` | DOM observation of Flutter Web screens (Playwright) |

How to align: when you find a new extraction technique or failure in a referenced repository, first record it as an observation here in the corpus (`tests/cases/`) or `docs/antipatterns.md`, then align the implementation.

## License

MIT License ([LICENSE](LICENSE)). Same contents as Aoi's `LICENSE`.

## Future considerations

Other repositories might place only BlueProbe's core notation normalization and extraction functions as a minimal single-file module.
Even then, this whole repository will not be vendored. Undecided for now.

---

# Detailed usage and NPB-specific content

## Connecting to shared extraction of saved HTML

`html_source.HtmlSource(selector=..., extractor=...)` passes fetched HTML to a trusted
offline extraction function and converts the result into the existing `inspect()` report format.
Fetching, caching, and NPB-specific observation continue to be handled by the existing modules.
Structures that can't be extracted are kept as `extraction_failed` and `unknown` with source text.
Changing extraction conditions or rerunning on the same page makes no network requests, including for linked resources and CSS.

```python
from blueprobe import HtmlSource, inspect
from makimono import extract

source = HtmlSource(selector="main#calendar > .day", extractor=extract)
rows = inspect(source, saved_pages, records_out)
```

The above is an optional connection example using the extraction functions from the merged lab PRs [#110](https://github.com/myon-bioinformatics/MAKIMONO/pull/110) and
[#111](https://github.com/myon-bioinformatics/MAKIMONO/pull/111).
BlueProbe does not install that package automatically. Normal NPB parsing has no new dependencies.
`--source html_source` does generic extraction in environments where lab's extraction module is available.
The selector is a limited syntax of tags, `#id`, `.class`, child `>`, and descendants;
it does not imply CSS rendering, JavaScript execution, or HTML5 browser DOM reconstruction.
Support for all CSS syntax and Python execution on Pages are not guaranteed.

### Reusing snapshots from a verified cache

The supplier is replaceable (the contract is [snapshot contract](docs/contract/v1/README.md#suppliers-and-snapshot-records-v1)).
Any supplier uses `inspect_snapshots(source, supplier)`; QueRyu uses `inspect_queryu_cache`.

`inspect_queryu_cache(source, cache, entries=None, records_out=None)` reads QueRyu's verified
bodies. By default it uses the latest rows; specifying `entries` uses rows from the selected fetch points.
NPB parsers are passed the source HTML as is. A snapshot-aware `HtmlSource` is passed
the `Cache.snapshot()` envelope, which is verified and extracted with the existing
`makimono.extract_snapshot`.
No custom validator or HTML parser is added.
Reparsing here means extracting HTML structure and reading observed values. Aggregation and metric calculation are handled by
[SakAnalytics](https://github.com/myon-bioinformatics/SakAnalytics), and hypothesis evaluation by
[PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras).

```python
from blueprobe import HtmlSource, inspect_queryu_cache
from queryu import Cache

records = []
rows = inspect_queryu_cache(HtmlSource(selector=".calendar a"), Cache("data/raw/npb_calendar"),
                     records_out=records)
```

The `--source html_source --cache ...` CLI also uses this path.
`derived` keeps the conventional extraction result, `snapshot` keeps the attributes returned by shared verification,
and `cache_entry` keeps the original provenance. An optional injected function is
specified explicitly with `HtmlSource(snapshot_extractor=...)`. Its arguments are the snapshot dict and extraction conditions,
and its return value is a `snapshot` / `extraction` dict, the same as lab's.
The conventional `parse(html, url)` / `extractor=...` are kept for raw HTML,
and are not counted as having verified saved bytes.

QueRyu hash/length mismatches stop with an error before extraction, and missing past bodies are not fetched automatically.
lab checks schema, URL format, maximum size, and decoded content hash,
but does not verify the truth of the URL or fetch time, or the authenticity of the response. Unknown provenance stays unknown.
Execution management of source checkouts and CI runner identity is NagoyAction's responsibility;
no checkout verification or runner is added to the BlueProbe runtime.

### Reading CSS and comparing with existing NPB parsing

`HtmlSource(include_css=True, stylesheets={saved_url: saved_css}, extractor=extract)`
reads declarations from embedded, inline, and explicitly given saved CSS. Color values, CSS variables, important flags,
conditional rules, and matches between selectors and HTML elements are kept on the derived side.
External stylesheets and @import are not fetched and are kept as unread references. Per-CSS hashes are kept too.
Unsupported selectors are distinguished as unsupported, and no matches as unmatched.
Display colors, inheritance, specificity, variable resolution, and screen-size conditions are not computed; computed_styles is false.
Being able to read CSS is not treated as being able to reproduce the screen.

`probelib/npb_calendar.py`'s `compare_calendar()` compares the links read by selector from saved HTML with
the game URLs accepted by the existing `probelib.npb_calendar.parse()`.
It returns missing accepted games, duplicate links, and extraction failures. The source HTML is passed as is to the NPB parser, so
judgement of tournament headings, cancellations, and unknown notations stays with the existing processing.
`complete_for_adopted_games` means only coverage of the games the existing parser accepted;
it is not proof that the parser itself didn't miss unknown games.
The comparison uses the saved NPB fixture's 4 games, 1 cancellation, and 1 non-official game.
Reparsing the same source text any number of times makes no new GETs. Normal NPB tests without lab work as before.

### Reproducing offline integration with MAKIMONO

CI's `test` job runs the full suite on Python 3.12 and 3.15 with
`--require-blueprobe-lab-integration`. It checks out verified MAKIMONO commit `8e929d953126378b6400f991f6281a03b1c4b7d6`
into `.test-deps/lab` and adds the checkout root to `PYTHONPATH`. The checkout
check verifies the MAKIMONO commit; the fixtures check the public module and
underlying function origins. All calls use the canonical `makimono.py` public API.

MAKIMONO owns HTML/CSS extraction and snapshot validation. BlueProbe supplies
saved inputs, invokes those APIs, and checks observations. QueRyu supplies verified
cached bodies. No implementation is copied or installed automatically by BlueProbe.

Run from this repository's root. Checkouts are prepared before the offline tests.

```bash
mkdir -p .test-deps
git clone --branch main https://github.com/myon-bioinformatics/MAKIMONO.git .test-deps/lab
git -C .test-deps/lab checkout 8e929d953126378b6400f991f6281a03b1c4b7d6
git clone --branch main https://github.com/myon-bioinformatics/QueRyu.git .test-deps/queryu
export AOI_LAB_SOURCE_ROOT="$PWD/.test-deps/lab"
export PYTHONPATH="$PWD/.test-deps/queryu:$AOI_LAB_SOURCE_ROOT"
uv sync --locked
uv run --locked --python 3.15 python - <<'PY'
import os
from pathlib import Path
import makimono
root = Path(os.environ['AOI_LAB_SOURCE_ROOT']).resolve()
assert Path(makimono.__file__).resolve() == root / 'makimono.py'
for name, relative in {
    'extract': 'makimonolib/html_snapshot.py',
    'inspect_css': 'makimonolib/css_inspect.py',
    'extract_snapshot': 'makimonolib/source_access.py',
}.items():
    assert Path(getattr(makimono, name).__code__.co_filename).resolve() == root / relative
PY
uv run --locked --python 3.15 pytest -q --require-blueprobe-lab-integration \
  tests/test_blueprobe_html_source.py::test_optional_real_lab_extractor_reuses_all_calendar_rows \
  tests/test_blueprobe_html_compare.py::test_real_saved_npb_fixture_coverage_and_css \
  tests/test_blueprobe_html_compare.py::test_real_saved_stylesheet_relocation_and_stale_references \
  tests/test_blueprobe_html_source.py::test_verified_cache_real_lab_snapshot_replay \
  --junitxml=build/test-results/lab-integration-3.15.xml
# Full suite, including the real default extractor and cache CLI paths.
uv run --locked --python 3.15 pytest -q --require-blueprobe-lab-integration
# Normal suite without MAKIMONO in an environment where it is not installed.
unset AOI_LAB_SOURCE_ROOT
PYTHONPATH="$PWD/.test-deps/queryu" uv run --locked --python 3.15 pytest -q
```

`--require-blueprobe-lab-integration` requires all four named integration cases to
pass setup, call and teardown. Skips, missing imports and deselected cases fail the
gate. These tests block socket connections and check extraction of 31 rows, coverage
of 4 games in saved NPB HTML, duplicates, 1 cancellation and 1 non-official game,
saved external CSS, unsupported selectors, stylesheet relocation and identical reruns.
They also confirm that external CSS links and `@import` are not fetched automatically.
CI preserves both Python versions' JUnit reports even on failure.

The following is past local verification as of PR #15 (2026-10-09, Python 3.14.8, lab snapshot of past patterns, Aoi's locked dependencies):

- The 2 mandatory real-extractor tests: 2 passed / 0 skipped
- All tests with lab: 533 passed / 24 skipped
- All tests without lab: 531 passed / 26 skipped

The common 24 skips are due to missing optional season simulator dependencies, unrelated to this integration.
Without lab at that time, the 2 real-extractor tests were also skipped. The `284 passed` in the first PR body is
a past verification record and is not treated as the current total test count. Check CI results in
the latest run of [PR #15](https://github.com/myon-bioinformatics/Aoi/pull/15).

## NPB (professional baseball) sources

| File | Role |
|---|---|
| `probelib/npb_calendar.py` | Source: npb.jp's monthly official game calendar; `compare_calendar()` gives structural coverage of saved HTML against its observations (offline) |
| `docs/npb-calendar.md` | Source contracts for NPB calendar, team batting/fielding, game line scores and current schedule; observed and unconfirmed kept separate |
| `probelib/npb_team_annual.py` | Source: npb.jp's annual team tables (summaries from 1950, detailed tables from 2005) |
| `probelib/npb_team_batting.py` | Source: npb.jp's annual team batting stats ([npb_team_batting contract](docs/npb-calendar.md#npb_team_batting)) |
| `probelib/npb_team_fielding.py` | Source: npb.jp's annual team fielding stats ([npb_team_fielding contract](docs/npb-calendar.md#npb_team_fielding)) |
| `probelib/npb_game_linescore.py` | Source: npb.jp's game page line scores (R, H, E) ([npb_game_linescore contract](docs/npb-calendar.md#npb_game_linescore)) |
| `probelib/npb_schedule_current.py` | Source: npb.jp's current-season monthly schedule and results ([npb_schedule_current contract](docs/npb-calendar.md#npb_schedule_current)) |

```bash
uv run python blueprobe.py --source probelib.npb_calendar --cache data/raw/npb_calendar --out observed.md
```

### NPB annual team tables

`npb_team_annual.py` reads both leagues' annual summary tables from 1950, and detailed win/loss, batting, pitching, and fielding tables from 2005.
Individual tables are not extracted. Old items that weren't published are not filled with 0, and unknown columns are kept in `unknown`. Observation only; no recomputing rates or checking agreement between tables.

## Emoji observation in saved HTML (`blueprobe.py emoji`)

```sh
python blueprobe.py emoji page.html            # counts, forms, and locations per identity
python blueprobe.py emoji page.html --format json  # records (one row per occurrence) and summary; --json is shorthand
```

Emoji in the body, `<title>`, descriptive `<meta>`, and attributes (`aria-label`, `title`, `alt`, `placeholder`, etc.) are recorded
with the element's position (`html > body > nav > button`), 30 characters of source text before and after, whether it is inside a control, that control's label, and `aria-hidden`.
Contents of `script`, `style`, `template`, `noscript`, `svg` and input values (`value`) are not displayed text, so they aren't read.
Anything over the limit is kept in `unknown` (not silently discarded). No judgement of good or bad (e.g. emoji inside a button without a label are just counted as `unlabelled_control`).
`observe_snapshot()` accepts QueRyu's `html-snapshot/1` and carries `response_sha256` and `fetched_at` into each record.

Detection uses UTS #51 forms and Extended_Pictographic (Unicode 16.0), the same contract as xprobe's `emoji_sequences`.
No code from other repositories is imported; alignment is via `tests/cases/emoji_corpus.txt` and expected values built with xprobe
(📜 `emoji_corpus.expected.toon`, recording the xprobe commit). Naming is on QueRyu's 📜 `emoji_names.toon` side.

## Observing names of controls and images (`blueprobe.py names`)

```sh
python blueprobe.py names page.html                         # counts of names, origins, and categories
python blueprobe.py names tests/cases/pages/github-io-html-import.json   # btk-browser-dom/1: also checks against the aria snapshot
```

Names of buttons, links, inputs, tabs, images, etc. are recorded with their origin (`aria-labelledby` / `aria-label` / `label` / `value` / `alt` / body text / `title` / `placeholder`),
and `empty_name`, `emoji_only_name`, `aria_hidden_control`, `image_without_alt`, `placeholder_only`, and `ambiguous_link_name` (links with the same name but different destinations) are counted.
Name computation is an **approximation** of W3C accname (`ACCNAME_APPROXIMATION_AS_SPEC`), and CSS is not evaluated. 100% agreement is not the goal; discrepancies are added to the antipatterns as observations.

`tests/cases/pages/` holds DOM and aria snapshots of 5 real pages from github.io (`myon-bioinformatics.github.io`) and web-ui, served over local HTTP from each repository's commit,
rendered in Chromium, and captured with BrowserTestKit's `capture()` (`btk-browser-dom/1`).
Provenance (repository, commit, path, public URL, blocked external requests) is in each JSON's `provenance`. They are renders from commits rather than the public sites themselves,
so the same thing can be reproduced in environments that can't reach `*.github.io`. The check results are 49 matches, 6 CSS-derived differences, 0 mismatches (pinned in tests).


## Duplicate attributes in generated HTML

```python
from blueprobe import HtmlTree

tree = HtmlTree('<input autocomplete="off" autocomplete="off">')
assert tree.duplicate_attributes == [{
    "tag": "input", "attribute": "autocomplete", "values": ["off", "off"],
    "line": 1, "column": 0,
}]
```

`HtmlTree.duplicate_attributes` observes the existing `HTMLParser` attribute
list before dictionary conversion, including ordinary, void and self-closing
tags. Each repeated name produces one record, in element order then first
attribute occurrence order. Names are parser-normalized lowercase; values
keep occurrence order, decoded character references, and `None` for valueless
attributes. `line` is 1-based and `column` is the 0-based offset of the opening
tag, including for multiline tags. The existing node `attributes` dictionary
continues to keep the last value.

Consumers can reject `tree.duplicate_attributes` in their existing static
tests of actual generated HTML. This observation adds no parser or browser
execution, does not rewrite input, and does not certify HTML5 conformance or
runtime DOM behavior. Ironmate owns structured HTML generation and its input
validation; BlueProbe owns inspection of the generated source.


## Explicit DOM ID references in saved HTML

```bash
python blueprobe.py references page.html --format json
python blueprobe.py references capture.json --strict
```

The single-file observer reuses `HtmlTree`, without a browser or network.
It records duplicate/invalid ID declarations, and resolved, missing, ambiguous,
empty or malformed explicit references (selected ARIA IDREF attributes,
HTML label/output `for`, `list`, `form`, table `headers`, `popovertarget`).
It also observes explicit SVG fragment references in `href` / `xlink:href`
(on resource/animation elements) and single `url(...)` presentation attributes
such as `clip-path`, `mask`, `filter`, `fill`, `stroke`, and `marker-end`.
ID matching preserves case and Unicode; only ASCII whitespace separates lists.
Node indices are parsed-tree preorder, not source line numbers. Counts include
omitted observations when the record limit is reached; empty and truncated
reports are distinct. `--strict` requires at least one reference, complete
output and no static anomalies; exit 1 means the declared check did not pass,
not proof of a browser/runtime error. Input errors exit 2.

`references.observe(html, url=None, max_records=5000)` and
`references.observe_capture(capture)` return `blueprobe-dom-references/1`.
Saved DOM/HTML snapshot JSON is accepted; no acquisition or authenticity is
inferred. The scope excludes inert/template descendants (including declarative
shadow trees), counts these omissions separately, and does not evaluate JS,
CSS, navigation fragments, browser accessibility semantics or target element types.
SVG local fragments use the shared document ID index (UTF-8 percent decoding,
`href` takes precedence over `xlink:href`). External URLs, unsupported URL
expressions (including CSS fallbacks/escapes) and uncertain base resolution are
recorded separately, not assumed missing or resolved. Strict mode rejects
these unverified observations. This is a static HTML-parser approximation,
not XML namespace validation or proof of a rendered resource.
Use BrowserTestKit for live rendering and interaction. A static missing
reference may be created dynamically later. No public page is added.


The saved-DOM `references`, `structure` and `assets` observers retain a deterministic
prefix of records, bounded by `max_records` and a shared 4 MiB compact ASCII JSON
array budget (including brackets and separators). Counts still cover the entire
observation; omitted rows make the report incomplete and fail strict mode.
This budget covers the records array, not the entire pretty-printed report.

## Observe explicit asset URL declarations

```bash
python blueprobe.py assets page.html --url https://example.test/preview/index.html --manifest assets.json --format json --strict
```

The manifest is a JSON array of **declared absolute HTTP(S) URLs**, not a
filesystem listing or HTTP receipt. A saved DOM capture supplies its document
URL; an explicit conflicting URL is rejected. `assets.observe(html, url,
declared_urls=None, max_records=5000)` returns `blueprobe-dom-assets/1`.
The observer reuses the light-tree scope of `references`. It covers selected
HTML script, stylesheet, image, media, frame and object resource attributes,
and SVG image/use references outside local fragments. It ignores navigation
links and does not select responsive sources: `srcset` is explicitly unsupported.
Relative references with uncertain base resolution remain unverified.
Unicode/space encoding and query-sensitive URL identity use a conservative
stdlib URL subset, not a browser's entire URL algorithm.

`declared` means a matching inventory entry, not a fetched resource.
`not_declared` means a same-origin URL absent from the supplied set, not a
confirmed missing file; external and absent-inventory observations remain
unverified. The unreferenced declaration count is only a candidate inventory
difference, never proof of an unused asset. Strict mode requires a nonempty,
complete set of declared observations. Input errors exit 2. No network access,
CSS/JavaScript analysis, computed styles, or filesystem discovery is performed.
Use the existing BrowserTestKit browser receipts for live resource evidence.
[BrowserTestKit's URL evidence privacy contract](https://github.com/myon-bioinformatics/BrowserTestKit/blob/006d4b4cb595af3c8c0b78c2bd5a1e662dd5f9db/docs/rea-observation.md#url-evidence-privacy)
removes query values from saved network and resource URLs. BlueProbe preserves
query-sensitive asset identity (and discards fragments); therefore an equal
redacted path is not sufficient to match a query-bearing declaration to an
HTTP outcome. BrowserTestKit's `query_omitted` flag describes information loss,
not exact identity; its absence in earlier receipts is unknown. Neither
a missing browser observation nor an omitted static record proves a missing
resource. BlueProbe reports may themselves contain query values and should
only be shared after the caller reviews their sensitivity.

## Compare saved DOM structures

```bash
python blueprobe.py structure before.html after.html --format json
python blueprobe.py structure before.json after.json --strict
```

The stdlib-only `structure.compare(before, after, max_records=5000)` returns
`blueprobe-dom-structure/1` from the existing HtmlTree. Ordered subtree digests
retain parsed tags, attribute values, text and children; attribute order, quote
spelling, entity spelling and comments are not structural distinctions in this
parser. Source SHA-256 and structural SHA-256 remain separate. Unlike the live
light-tree ID reference check, this scope includes inert/template markup.

The comparison pairs IDs only when each input contains exactly one valid
declaration. It records added, removed, paired and ambiguous IDs, content digest
differences, direct parent anchor changes, and element-position changes under
the same identified parent. An unidentified parent yields an unknown relation.
A changed sibling position is not proof that the element itself was reordered.
The same ID in two snapshots is an observation key, not proof of identity.
For an added ID, an equivalent prior subtree (only its root ID omitted) and
retained equivalent anchors are candidates, not inferred copy or rename events.
No executable patch, historical lineage, HTML5 reconstruction, rendering or
accessibility claims are made. Reports are bounded and expose omitted records.
`--strict` fails for empty/truncated/ambiguous or invalid-ID observations,
not merely because content changed. No new published page is required.

## Observing heading hierarchy and landmark structure (`blueprobe.py headings`)

```sh
python blueprobe.py headings page.html                        # heading levels, landmarks, flag counts
python blueprobe.py headings tests/cases/pages/web-ui-examples-index.json --json
```

Observes headings (`<h1>`–`<h6>`) and landmark regions (`<main>`, `<nav>`, `<header>`, `<footer>`, `<aside>`, named `<section>`, and explicit ARIA roles) in HTML.
Besides level, text, DOM path, containing landmark, and hidden state, it records structural categories: `empty_heading`, `skipped_heading_level`, `multiple_h1`, `missing_main_landmark`, `unlabelled_landmark`, and `heading_outside_landmark`.
It does not access the network, and makes no judgements or changes.

This is static structural observation, not a reproduction of the browser's whole accessibility tree. `article` and unnamed `section` are not counted as landmarks, and `header` / `footer` inside `main` / `article` / `aside` / `nav` / `section` are not counted as page-wide landmarks ([HTML-AAM](https://www.w3.org/TR/html-aam-1.0/)). `aria-level` is used only when it is an integer of 1 or more; otherwise (empty, 0, negative, invalid) it falls back to the HTML heading level (h1–h6), or to the ARIA default of 2 for `role="heading"`. Tree structure and name computation are shared with `names` (the same file). `missing_main_landmark` is also kept as a page-level record (`type: "page"`).

## Saved GitHub audit evidence

[Err-o-RoadRunner](https://github.com/myon-bioinformatics/Err-o-RoadRunner#inspect-saved-github-ci-observations)
owns saved Issue/PR and CI observations from a `parent-audit/1` snapshot:

```bash
olnm erroroadrunner squad --parent-audit audit.json --repository Err-o-RoadRunner --offline --squads none --report-json diagnosis.json
```

The parent's `ci_status.py` remains the collector. EoRR preserves the raw
observations and unknown metadata; a saved CI status does not establish current
CI state. BlueProbe owns static HTML, DOM and URL observation.
The report follows EoRR's existing redaction rules. Exit status 0 means the report
was generated, including any unknown findings; it does not certify complete
collection or successful CI.

## Generic standalone boundary

`blueprobe.py` contains no NPB presets or automatic NPB path setup. Existing NPB source/data and historical observations remain in the repository. For optional NPB sources use `python blueprobe.py --source probelib.npb_calendar ...` with the repository root on the import path; QueRyu must also be available for cache operations. The preserved NPB DOM presets are available explicitly through `probelib.npb_patterns.get_pattern(key)` or `probelib.npb_patterns.html_source(key)`. These helpers never change the generic registry. They are not copied into the generic tool distribution.

Research and internal analysis stay outside the root entry: baseball-specific sources and comparisons in `probelib/`, benchmarks and observation experiments in `scripts/`, and historical evidence in `docs/`. The root `conftest.py` is pytest configuration, not a distributed module. Local-file classification and observation require neither curl nor sibling modules (only `vendor/xprobe.py`, for emoji); fetching a URL uses the existing optional curl subprocess.


## Responsibility-first module placement

The canonical `blueprobe.py` owns generic, source-independent observation and
HTML inspection. `probelib/` is the permanent home for optional NPB page
parsers and research presets: those modules load only after an explicit
`--source probelib.<name>` (or an explicit Python import). Even widespread use
of one NPB parser does not make its logic generic. A verified stored body comes
from QueRyu's `queryu.Cache`, not a duplicate BlueProbe cache; importing
BlueProbe's generic module requires neither QueRyu nor `probelib`.

Placement is based on the owner's responsibility and invocation contract, **not**
file length or call count; see the parent's
[responsibility-first policy](https://github.com/myon-bioinformatics/myon-bioinformatics/blob/main/docs/small-runtime-principles.md#responsibility-first-module-placement-rfp).
