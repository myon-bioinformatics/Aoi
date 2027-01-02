# NagoyAction

📘 [利用ガイド / Usage guide](https://myon-bioinformatics.github.io/NagoyAction/) (GitHub Pages)

<p align="center">
  <img src="https://myon-bioinformatics.github.io/NagoyAction/icon.png" alt="NagoyAction icon" width="160" />
</p>

[Icon](https://myon-bioinformatics.github.io/NagoyAction/icon.png) · [Favicon](https://myon-bioinformatics.github.io/NagoyAction/favicon.png)

> Turning research into a system you can keep running.
>
> Define a research pipeline once in TOML and run it with the same stdlib-only command locally and on GitHub Actions, with run receipts, Markdown link checking and publication gates for Aoi's NPB baseball research (split out from Aoi/nagoyaction).

![NagoyAction](https://github.com/myon-bioinformatics/Aoi/raw/main/docs/images/nagoyaction.webp)

*Concept image (a figure for sharing the idea; not the actual data or HTML structure)*

## Project artwork

Artwork provenance: [docs/brand/manifest.toon](docs/brand/manifest.toon).

`icon.png` is cropped directly from the user-supplied project artwork sheet (2026-10-23), with its colors and light background preserved. `favicon.png` is `icon.png` resampled to 64x64 px (a multiple of 8) with the same background colour (#fafafa); it is not a redrawn or AI-generated replacement.

The root README previews the project icon and links to both PNG assets. A README cannot change GitHub’s browser-tab favicon.

♻️ The images themselves now live in [CaChereCyCle](https://github.com/myon-bioinformatics/CaChereCyCle) as `NagoyAction.icon` / `NagoyAction.favicon` (the same bytes; the sha256 here still match), and Pages publishes them as [`icon.png`](https://myon-bioinformatics.github.io/NagoyAction/icon.png) / [`favicon.png`](https://myon-bioinformatics.github.io/NagoyAction/favicon.png).

## Role in Aoi

**Automation and orchestration.**

| Challenges | Approach | Outcomes & value |
|---|---|---|
| Research is hard to automate and keep running | 1. Describe the flow once in TOML | Support for automating research |
| Local runs and GitHub need to stay in sync | 2. Run the same command everywhere | Easy reproduction and sharing |
| Data processing needs to run on a schedule | 3. Keep a receipt for every run | Continuous analysis |

Topics: GitHub Actions, automation, workflow

## Overview

Write a pipeline once in TOML and run it with **the same command locally and on GitHub Actions**.
For projects whose data can't leave the machine, just run the same definition locally.

- `doctor`: checks the Python version, required tools (e.g. git, uv), optional tools (e.g. gh), and whether the artifacts needed for offline runs exist. If anything is missing it exits 1 and stops before running. Warnings only give 0
- `show`: displays the pipeline structure (variables, steps, commands, outputs, network requirements) (`--format json` gives `nagoyaction-pipeline/1`)
- `run`: runs the steps in order after doctor and leaves a receipt (JSONL) at `--receipt`. Returns the failing step's exit code as-is
- Usage, TOML, pipeline definition, and file loading errors exit 2. With `--format json`, failures are `nagoyaction-error/1` on stderr. `error.code` is `doctor` / `step` / `pipeline` / `usage` / `toml` / `io`. A step that itself exits 2 is distinguished from a definition error by this `error.code`
- Flag descriptions and exit codes are in `python nagoyaction.py --help` and each `--help` of `doctor` / `show` / `run`. `--format json` works before or after the subcommand
- 📜 `--format toon`: the same documents as TOON — `doctor` / `show` / `run`, `linkcheck`, `ledger`, `relocation`, `role-report`, `actionlint --rfp`, `hub status|doctor|dial|api|… ls`. `role-report` also reads TOON plans and observations. Lazy: a lone `python -S nagoyaction.py` keeps JSON
  `python nagoyaction.py show pipeline.toml --format toon`
- `localci`: checks workflows and tests locally without waiting for GitHub Actions to finish ("Local CI" below)
- Steps run as argument arrays, not through a shell
- Standard library only (Python 3.12+). Copy this one file to use it in other repositories

A repository split out from the [Aoi](https://github.com/myon-bioinformatics/Aoi) subproject [`nagoyaction/`](https://github.com/myon-bioinformatics/Aoi/tree/main/nagoyaction) (see "Relationship with Aoi" below).

## Installation and usage

### Bounded local dependency execution (Python 3.12+) and parallel map (3.15+)

`nagoyalib/parallel.py` is the canonical stdlib-only optional source file for
reviewed independent workloads. It is not imported by the copyable root
`nagoyaction.py` or included in the single-module CLI wheel. Use it from a
checkout or distribute the one specialist file via the parent's existing
verified vendor mechanism after integration. The root's supported runtime
contract is unchanged.

```python
from nagoyalib.parallel import parallel_map, dependency_batches

results = parallel_map(abs, [-3, 1, -5], mode="interpreter", workers=4,
                       buffersize=8)
layers = dependency_batches({"collect": [], "verify": ["collect"]})
```

- `execute_dependencies(dependencies, run, accepts=..., on_blocked=...,
  on_error=..., workers=...)` (Python 3.12+) uses the same declared DAG validation
  as `dependency_batches`. It submits at most the requested number of jobs,
  releases successors after their actual prerequisites complete successfully,
  and propagates blocked prerequisites without running their descendants.
  The consumer retains result, hold and error evidence semantics; callbacks
  must not hide failure. This thread-only local API does not infer resource
  independence, impose timeouts, kill descendants or replace hosted scheduling.
  Use completion events rather than fixed sleeps or barriers between layers.
- Choose thread for reviewed independent I/O, interpreter for compatible
  serializable CPU work, process (spawn) for process isolation. No inferred
  dependency, automatic backend switch or retry. Native GitHub Actions
  remains responsible for its own matrices and `needs`.
- `worker_budget` uses the requested cap and CPU-mode process CPU count;
  optionally pass fresh `yourself.resource_facts()` for usable CPUs/quota,
  and an explicit reserved memory budget plus measured per-worker estimate.
  This is a planning cap, not a cgroup memory guarantee.
- `parallel_map` bounds in-flight native submissions, retains input order and
  propagates errors. It returns a list, so final output memory is not bounded.
  Timeout uses the executor's map-wide deadline; active threads cannot be
  forcibly stopped. Process-only `on_error="terminate"` or `"kill"` attempts
  worker shutdown and is opt-in; descendant cleanup is not guaranteed.
  Process recycling is opt-in. Callables and data must be compatible with the
  chosen backend; child processes need an importable main module.
- Keep domain execution, cli_args command execution, xprobe result checking,
  source identities, cache and Err-o-RoadRunner failure handoff with their
  owners. For simple tasks use stdlib directly; use this API when shared
  resource/cleanup/ordering policy matters. Do not silently replace ordered
  pipelines with parallel runs. Compare serial results and failures first.
- Existing CI tests the runtime boundary on 3.12 and the actual native modes
  on 3.15. No third-party runtime dependency or new workflow is added.


### Local forge (migration in progress)

The 🏠 hub section of `nagoyaction.py` provides the local Gitea/Forgejo management functions extracted from OneLaunchNumerousModules. It uses the existing `OLNM_HOME` and `DIAL_FILE` locations so that a local forge can be found during migration. It is standard library only and invoked as `nagoyaction hub …`; it does not implement GitHub Actions runners.

Install directly from a checkout with `uv tool install .`, or from GitHub with `uv tool install git+https://github.com/myon-bioinformatics/NagoyAction.git`. The root `pyproject.toml` packages the single module `nagoyaction` with no third-party runtime dependencies. The optional locked self-test environment remains under `tools/localci-env`; the complete suite still runs inside Aoi.

This installs the `nagoyaction` command only (`nagoyaction hub …` covers local forge operations; there is no `local-forge` command). Pipeline definitions and project-specific inputs remain separate files.

```bash
nagoyaction hub --help          # or: python nagoyaction.py hub --help
nagoyaction hub status
nagoyaction hub dial mirror     # 🎛️  → 🔁 mirror (2)
nagoyaction hub repo ls
```

`nagoyaction hub …` passes every argument to the hub section (`local_forge_main`; it replaced the former `local-forge …` command and `python local_forge.py …`). OneLaunchNumerousModules's `olnm hub …` forwards here. From Python, `nagoyaction.hub("dial", "local")` does the same and returns the exit code. `hub bundle DIR` copies `nagoyaction.py` next to the binary, so the carried directory needs nothing else (`python3 nagoyaction.py hub install --from DIR/…`).

The dial takes a name: `offline` (no network), `local` (local forge only), `mirror` (local forge that mirrors GitHub) or `github` (GitHub directly). Output shows the name first and the stored digit after it, for example `🔁 mirror (2)`. The dial file keeps the digit 0–3, so older readers of `DIAL_FILE` keep working, and `dial 2` is still accepted. A mistyped name is rejected with a suggestion (`maybe you meant 'mirror'?` on Python 3.14+) and leaves the dial unchanged.

OneLaunchNumerousModules forwards `olnm hub …` and `olnm dial …` here once its handover change is merged. The BlueProbe/QueRyu launchers are not yet migrated. Do not run both managers concurrently against the same forge.

A newly started forge must pass its health check before startup reports success. Failed startup stops only the child created by that invocation; if cleanup fails, its PID is retained for inspection. A dial change saves its new value only after applying the forge and repository changes. This is not a transaction: earlier process, remote, repository, or mirror changes are not automatically rolled back if a later operation fails. Inspect the forge and repository remotes before retrying; the retained previous dial does not prove every side effect was reverted.

CI's `real-local-forge` job downloads and checksum-verifies Gitea 1.27.3, starts it on localhost in temporary state, and exercises repository creation, push, issue, and pull request operations. The test has no dependency on a real GitHub account or a persistent user configuration. Forgejo remains covered by the fake-server tests only.

No installation needed. It runs on the Python 3.12+ standard library alone (✅ 3.12 confirmed by SHA comparison / 🧪 built and tested on the newest 3.x / ⭐ recommended: the newest 3.x).

```bash
python nagoyaction.py doctor <pipeline.toml>            # pre-run check
python nagoyaction.py show   <pipeline.toml>            # show pipeline structure
python nagoyaction.py show   <pipeline.toml> -v x=val   # show with a variable overridden
python nagoyaction.py run    <pipeline.toml>            # run
python nagoyaction.py run    <pipeline.toml> --offline  # don't fetch
python nagoyaction.py run    <pipeline.toml> --from a --until b  # run only the given range of steps
python nagoyaction.py run    <pipeline.toml> -v x=val   # override a variable from the command line
python nagoyaction.py run    <pipeline.toml> --dry-run  # only show what would be done
```

A pipeline TOML has `name`, `root`, `[requires]` (Python version, tools), and `[[step]]` (`name`, argument array `run`, `network`, `outputs`). Examples are `pipelines/research.toml` and `pipelines/inbox.toml`.

Steps inherit the runner's environment. NagoyAction never puts other projects on the import path itself: inside Aoi, start it with `python aoi.py nagoyaction run <pipeline.toml>` so that steps such as `queryu/queryu.py` and `nagoyalib/inbox.py` find QueRyu, BlueProbe, SakAnalytics and Aoi's `aoi_npb` by name (`aoi.py` passes Aoi's pytest `pythonpath`). The same goes for `python aoi.py nagoyaction/nagoyalib/annual_history_report.py …`.

GitHub Actions workflows only call this command (e.g. `.github/workflows/cycle-c001.yml`).
Org-wide reusable workflows (actionlint, etc.) come from `myon-bioinformatics/myon-bioinformatics`.
To bring in shared modules from other repositories, use that repository's `vendor_sync.py` (SHA-pinned).

## Layout

| File | Contents |
|---|---|
| `nagoyaction.py` | 📄 The single file (stdlib only). Pipelines: `doctor` / `show` / `run`. 🔗 `linkcheck` ("Link checking" below). 🧪 `localci` and 🔍 `actionlint` ("Local CI" below; also the pytest plugin `-p nagoyaction`). 🧷 `uses` (pin policy of `uses:`, below). 🏠 `hub` (local Gitea / Forgejo). 🚦 `publication-gate` and 🪪 `ghi-execution` (`PUBLICATION.md`). Each former module is one section (`# …（旧 localci.py）` etc.), and every section stays callable by name from Python (`nagoyaction.localci_main([...])`, `nagoyaction.hub("status")`, `nagoyaction.decide(...)`) |
| `nagoyalib/research_digest.py`, `docs/research-digest.md` | 📚 Index of research records (R*.md) and proposition judgements (no network or LLM needed). The only polars user |
| `nagoyalib/annual_history_report.py` | 📅 Lists annual audit results and synthetic model verification results side by side, kept separate (reads SakAnalytics' `npb/` through `aoi.py`) |
| `pipelines/` | Pipeline definitions (`research.toml`, `inbox.toml`) |
| `nagoyalib/inbox.py`, `nagoyalib/worker.py`, `docs/inbox.md`, `docs/worker.md` | Question intake and opt-in offline research worker |
| `nagoyalib/llama.py`, `containers/llama.compose.yml` | Local LLM container (not connected. "Local LLM container" below) |
| `vendor/ironlib/json_structure.py`, `vendor/toon_format/` | 📜 Ironmate's TOON reader/writer and its pinned codec (`vendor.lock.json`), loaded only for `--format toon` / TOON input |
| `scripts/` | CI and measurement helpers (`collect_with_polars_min.py`, `real_forge_smoke.py`, `benchmark_link_case_index.py`) |
| `tests/` | pytest, one file per section or module (run inside Aoi. "Tests" below); stand-ins such as `fake_forgejo.py` in `tests/fixtures/` |

Aoi calls these by path: `links.yml` → `nagoyaction.py linkcheck`, `ci.yml` and `cycles/c001-chunichi/pipeline.toml` → `nagoyalib/research_digest.py`, `c001-replay-audit.yml` → `nagoyaction.py ghi-execution`, and `scripts/c001_publication_policy.py` imports `nagoyaction` for the gate. Aoi's pytest `pythonpath` has `nagoyaction`, which exposes `nagoyalib`.

## Local CI (`nagoyaction.py localci`)

Checks workflows and tests locally without waiting for GitHub Actions to finish.

`nagoyaction actionlint` runs the [jdx/arbitre](https://github.com/jdx/arbitre) workflow linter (pinned to v3.2.0, the same version as native CI) with its `correctness` profile and the `uses:` pin checks on the current directory's `.github/workflows` (`--root` to choose another): no SHA resolution, no pytest, no Aoi checkout. It reports every failure in one pass, and `--strict` makes stale SHA pins fail. The arbitre binary and its record stay in `~/.cache/nagoyaction/localci/arbitre`, so linting another repository writes nothing into it. The public `actionlint` command names the workflow-lint capability; arbitre is its sole backend.

### Declarative CI / RFP inspection

GitHub Actions remains the actual hosted CI execution platform: native triggers, job dependencies, matrices, permissions and artifact transport are declared in GitHub workflows. NagoyAction is a peer capability for reusable command/pipeline execution, workflow inspection and local preflight; it is not an Actions runner or a mandatory wrapper around every native step. GitHub-backed checks require GitHub or explicitly verified cached evidence. Offline or unavailable observations must not be mistaken for a verified CI pass. Prefer existing native `uses` and direct canonical provider commands over another execution layer.

Both the shared collector's full repository reference and its same-repository `./.github/workflows/reusable-junit-identity.yml` reference must satisfy the same RFP checks. A collector dedicated to failed producers may use `!cancelled() && contains(needs.*.result, 'failure')`; gates that can suppress a real failure are rejected.

🧷 `nagoyaction uses` checks how `uses:` is written, the fleet policy: external actions are a 40-hex commit SHA with a trailing `# vX.Y.Z`; `./` and `docker://` stay as they are; the parent's reusable workflows are `.github/workflows/*.yml@<SHA>` or `@main`; the owner's own `myon-bioinformatics/*` may follow `@main`. `--check-hashes` also resolves each `# vX.Y.Z` through gh_identity's `tag_commit` and fails on a different SHA (`--warn` turns mismatches into warnings; an unresolvable tag still exits 2). `--nested` adds the subtree children one level down (Aoi). It scans `.github/workflows/*.yml|yaml` and `templates/*.workflow.yml` line by line, rejects flow-mapping `uses`, and ignores block-scalar text. Python: `nagoyaction.uses("--root", ".", "--check-hashes")`, `nagoyaction.uses_problems(Path("."))`.

```sh
python -S nagoyaction.py uses --root . --check-hashes
```

`nagoyaction actionlint --rfp --root <checkout> --xprobe-source <reviewed-xprobe.py>` runs the offline policy inspection using xprobe's existing YAML reader (Node 26 and the locked `tests/js` reader environment from xprobe). `--paths-file FILE` optionally selects newline-separated paths relative to the checkout; omit it to inspect all `.github/workflows/*.yml` and `.yaml` files. No workflow code is executed. The JSON result (`nagoyaction-rfp-workflow/1`) contains finding codes, paths and job/step locations. Exit 1 means findings or unavailable evidence; a missing parser or an empty selection is never a pass. Default `actionlint` and `--strict` retain their existing syntax and pin behavior; run those checks as well.

This check detects known primary CI naming variants, embedded scripts and compound shell commands outside a conservative direct-command subset, missing `producer-failed`, unsafe/unknown collector gates, non-read-only collector permissions, missing transitive dependencies and statically named JUnit producers. It inspects commands and artifact producers inside native `parallel` groups with their member locations, and applies the same command policy to background steps. Native `parallel`/`background`/`wait`/`wait-all`/`cancel` syntax, target validity and scheduling remain with arbitre and GitHub Actions. It does not prove semantic ownership, evaluate arbitrary GitHub expressions, infer all matrix-generated artifact names, verify pins, or replace workflow syntax validation. The direct-command subset accepts line continuations and an exact `set -euo pipefail` bootstrap; unusual commands require review and simplification. Only repositories actually invoking this check have mechanical RFP enforcement. The policy is in the [parent RFP](https://github.com/myon-bioinformatics/myon-bioinformatics/blob/main/docs/small-runtime-principles.md#mandatory-declarative-ci-rfp). Do not install parser dependencies in production just to use unrelated NagoyAction functions.

```sh
NODE_PATH=../xprobe/tests/js/node_modules python -S nagoyaction.py actionlint --rfp --root . --xprobe-source ../xprobe/xprobe.py
```

arbitre v3 is a Rust program with no Go fallback: localci downloads the prebuilt release binary and verifies its checksum and GitHub's digest. Where that is not possible (a closed network, a blocked or rate-limited GitHub API), `nagoyaction actionlint` works best effort instead of stopping:

| What it can reach | arbitre | `uses:` pins |
|---|---|---|
| GitHub | pinned v3.2.0 release, verified | compared with the latest release |
| no GitHub, an earlier run's download in `~/.cache/nagoyaction/localci` | that cached, verified version | `[skip]`: SHA pin or not is shown, staleness is not compared |
| no GitHub, `arbitre` on PATH (carried in) | that binary | `[skip]` as above |
| none of these | `[skip]`: not linted | `[skip]` as above |

A `[skip]` is not a failure: the exit code stays 0 and the summary ends with `⚠️ best effort: N 件は検査できず [skip]` (plus `何も確かめていない` when nothing could be checked). Real findings still fail with exit code 1. Once GitHub does not answer, the remaining checks do not ask again, so the run does not wait for one timeout per action. `--strict` turns best effort off: anything that cannot be checked fails, as does a stale pin. Inside GitHub Actions best effort is always off. Full CI uses the explicit `python nagoyaction.py localci run` command and still requires GitHub. From Python, `nagoyaction.actionlint("--strict")` returns the exit code. `nagoyaction localci lint` is the same check.

`python nagoyaction.py localci run` checks `.github/workflows` with arbitre's `correctness` profile, including native parallel and background steps. If shellcheck is on PATH, arbitre also uses it for `run:` blocks. NagoyAction pins arbitre v3.2.0 in source — the same version as native CI — and verifies the published checksums and GitHub's digest on every fetch. The resolved tag, asset name, and verified sha256 are left in the output and `.localci/refs.env`, and written next to the resolved referenced SHAs if `GITHUB_STEP_SUMMARY` exists. On GitHub Actions and under `--strict` it stops if fetching or verification fails; arbitre v3 has no Go fallback. In best-effort local runs a failed fetch falls back to a previously verified arbitre cache, then an `arbitre` binary on PATH, then `[skip]`. Previous jactionlint and rhysd/actionlint caches and PATH binaries are not reused; unsupported keys and runner labels are not ignored. At the same time it resolves the main SHA of referenced repositories with `git ls-remote` plus a GitHub API repository id check, and writes them to `.localci/refs.env`. Whether `uses:` pins match the commit of each action's latest release tag is only reported by default. Setup actions (`actions/setup-python`, `actions/setup-node`, `astral-sh/setup-uv`) use the release's 40-character SHA and `# vX.Y.Z`. Other `actions/*` use the moving major tag `vN`.

```bash
python nagoyaction.py localci run                       # one pass over all of Aoi's tests/ (one shard)
python nagoyaction.py localci run --repeat 10           # one pass over all of it split into 10 rounds
python nagoyaction.py localci run --repeat 10 --seed 7  # reproduce the same split and input substitutions
python nagoyaction.py localci run --repeat 10 --keep-going
python nagoyaction.py localci run --self-tests          # only tests/test_localci.py (no Aoi)
python nagoyaction.py localci run --strict              # fail on stale SHA pins; vN for non-setup actions/* is allowed
python nagoyaction.py localci resolve                   # only resolve SHAs; CI's resolve job uses this too
nagoyaction actionlint                                  # actionlint + uses: pins only (= nagoyaction localci lint)
nagoyaction localci run --strict --repeat 10            # full CI
```

`--repeat N` does not trace the same checks N times. It shuffles the check list (resolving references, actionlint, each `uses:`, the pytest tests) by seed and splits it into N nearly equal shards. Each round attempts only one shard. Checks assigned to a stopped round or omitted by pytest are not counted as run. It stops at a failing round and prints the round number, shard contents, and seed. `--keep-going` continues. After each round it prints the number of rounds passed and completed against N. A round is counted as passed only if it has checks and every check passed. Skips and unexecuted checks are shown separately and do not add to the passed count. A pytest session error can fail the round even when recorded individual test outcomes are preserved.

Checks that pass with fixed values are switched to other values from that round's seed with `substitute(name, value, draw)`. In pytest, `-p nagoyaction` does the same via monkeypatch. Rounds can also be chosen with the plugin alone.

```bash
uv run --with pytest pytest -p nagoyaction --localci-repeat 10 --localci-round 3 --localci-seed 7
```

Add `--localci-preserve-order` to keep pytest's collection order within the
same seeded shard. This keeps collected classes together when their setup is
expensive; the default still runs the shard in shuffled order. Shard membership
does not change. The option requires a positive `--localci-repeat`, a
`--localci-round` within that range and an integer `--localci-seed`; incomplete
or invalid arguments fail before collection.

```bash
python -m pytest -p nagoyaction --localci-repeat 4 --localci-round 1 --localci-seed 7 --localci-preserve-order --junitxml=reports/round-1.xml
```

Independent processes must use the same collected tests and seed, execute every
round from 1 through `repeat`, and write separate JUnit files. The plugin does
not launch processes or verify coverage across their reports. Pytest retains
its normal failure, collection-error and empty-shard exit codes.

The references resolved are Aoi, `myon-bioinformatics/myon-bioinformatics`, the vendored `markdown` and `web-ui`, and the repositories listed in the repository root's `vendor.lock.json`. SHAs are not written in source. The GitHub Actions resolve job calls `python nagoyaction.py localci resolve --github-output` and passes the job output `sha` (Aoi) to checkout. Reusable workflow `uses:` can't be expressions, so they stay as pins in the file and localci compares them with the latest release.

The pytest suite checks out the Aoi SHA resolved at run time into `.localci/aoi` and collects from there. After confirming HEAD is that SHA, it overlays this repository's tree on `nagoyaction/` and splits all of `tests/` into `--repeat` shards. Each shard's pytest runs in one process. When uv is missing, or to run only this repository's checks without fetching Aoi, use `--self-tests` (only `tests/test_localci.py`). `--pytest PATH` also doesn't check out Aoi. CI's local-ci job uses `--repeat 10 --strict`, uses `github.run_id` as the seed, and prints `localci seed=` at start. `--strict` fails stale SHA pins and `uses:` of setup actions or reusable workflows that are not SHAs. Major tags `vN` of non-setup `actions/*` such as checkout, upload-artifact, download-artifact, and cache are not failed.

For local `--pytest PATH` and `--self-tests` selections, `--strict` also fails with
exit 1 before execution when a requested path or pytest is missing, collection
fails (even if some nodes were found), or no tests were collected. Without
`--strict`, those collection limits remain report-only. `--skip-pytest` explicitly
omits test collection; a checkout without workflows and empty shards around a
valid test selection remain supported.

```bash
python nagoyaction.py localci run --self-tests
python nagoyaction.py localci run --pytest tests/test_localci.py
```

## Link checking (`nagoyaction.py linkcheck`)

Pinned tree observations reuse gh_identity, QueRyu, and optional private run-scoped CCCC caching.

```bash
python nagoyaction/nagoyaction.py linkcheck --help                                 # all flags and exit codes
python nagoyaction/nagoyaction.py linkcheck --root .                               # before push: match against git-tracked files, case-sensitive
python nagoyaction/nagoyaction.py linkcheck --remote OWNER/REPO --ref BRANCH       # after push: exists on that branch? (gh api)
python nagoyaction/nagoyaction.py linkcheck --external                             # also check http(s) (only 404/410 fail)
python nagoyaction/nagoyaction.py linkcheck --external --strict                    # unverified also fails (exit code 3)
python nagoyaction/nagoyaction.py linkcheck --format json                          # stdout is nagoyaction-linkcheck/1
```

`--root` is the base for git ls-files and Markdown loading (default: current directory). `--remote` requires `--ref`. `--external` checks http and https with HEAD. `--format json` writes `nagoyaction-linkcheck/1` (`counts` and `results`) to stdout when scanning succeeded, and `nagoyaction-error/1` to stderr when the exit code is nonzero. Failures before scanning (usage, git) use the same error object, with exit code 2.

Exit codes:

- `0` — nothing broken. Unverified (external timeouts or 403, gh api errors other than 404) does not fail
- `1` — one or more broken. Broken takes precedence even with `--strict`
- `2` — usage error, or `git ls-files` failed
- `3` — only with `--strict`: nothing broken, one or more unverified (`status` or `remote`)

By default unverified gives 0. Aoi's Links workflow runs local and `--remote` without `--strict`. Failing on unreachable external links or transient gh failures would break that job. Add `--strict` only to calls that should fail on unverified.

GitHub is case-sensitive, so something that opens locally can 404 on GitHub (e.g. `genesis.md` vs `GENESIS.md`).
Files you forgot to `git add` exist locally but not on GitHub, so they fail too. CI runs both local and `--remote`, without `--strict`.

## Local LLM container (not connected)

`nagoyalib/llama.py` and `containers/llama.compose.yml` restore the local LLM helper and compose definition (originally `NagoyAction/containers/`, removed in #48).
They use the official llama.cpp server image (digest-pinned) and a model verified by SHA-256, listening only on 127.0.0.1. Model acquisition/verification is delegated to MAKIMONO's canonical `prepare_model_file` (`vendor/makimonolib/model_prepare.py`, fixed SHA in `vendor.lock.json`, CCCC `verify_stream`); `nagoyalib/llama.py` keeps the consumer pins and delegates loopback readiness to MAKIMONO’s `LocalModelClient.wait_ready` (#138).
They are not called from the current `pipelines/inbox.toml` or `nagoyalib/inbox.py` (local LLM integration was left out of the first rollout to main).
Tests are in `tests/test_llama_container.py` (no network).

## Tests

[Historical performance evidence: Case-mismatch link lookup](#case-mismatch-link-lookup).

For the independent localci self-tests only, an [optional locked pytest-only environment](docs/ci-environments.md#optional-locked-localci-self-test-environment) avoids installing Aoi research dependencies. It does not replace the complete Aoi-integrated suite below.

Steps and tests use Aoi's top level (`cycles/`, `queryu/`, `sakanalytics/`, `blueprobe/`, `vendor/`, `scripts/`, `docs/`) by relative path. They are not tested standalone. On every run CI resolves main's SHA with `git ls-remote https://github.com/myon-bioinformatics/Aoi refs/heads/main`, checks it out, replaces its `nagoyaction/` with this repository's tree, and runs `nagoyaction/tests` with Aoi's settings. The resolved SHA is left in the job summary. With the same SHA, the bytes of `vendor/aoi/` are checked against Aoi's originals. A mismatch is a warning on pull requests and a failure on push to main and on schedule.

```sh
git clone https://github.com/myon-bioinformatics/Aoi.git ../Aoi
git -C ../Aoi checkout main
rm -rf ../Aoi/nagoyaction && mkdir ../Aoi/nagoyaction && git archive HEAD | tar -x -C ../Aoi/nagoyaction
git -C ../Aoi add -A nagoyaction
cd ../Aoi && uv run --locked pytest -q -c pyproject.toml nagoyaction/tests
```

CI does the same on the newest Python (older versions get the 3.12 SHA comparison only). Python is provisioned with `astral-sh/setup-uv` (not `actions/setup-python`); fixed lanes run on 3.15.

The existing real/minimal Polars comparison job uses a [smaller locked environment](docs/ci-environments.md#smaller-dependencies-for-the-existing-polars-comparison-job), while retaining the real baseline and byte-comparison gates. The full matrix above is unchanged.

## Relationship with Aoi

A repository split out from [Aoi](https://github.com/myon-bioinformatics/Aoi)'s [`nagoyaction/`](https://github.com/myon-bioinformatics/Aoi/tree/main/nagoyaction). Its direct parent is Aoi, and differences from `nagoyaction/` are checked on the Aoi side.
The first 49 commits are `nagoyaction/` from Aoi `0a1751a60ac64708d679f22950aa2b14cf688efd`, split out with its history using `git filter-branch --subdirectory-filter nagoyaction` (head `b35707b877a92fd088db06f15b87d0e72158fc27`, tree `1537879773093a5350a17ca657fbdf89f6a57e72`).
It is registered in Aoi's [`child-heads.json`](https://github.com/myon-bioinformatics/Aoi/blob/main/child-heads.json) (the full procedure is in Aoi's [docs/child-repositories.md](https://github.com/myon-bioinformatics/Aoi/blob/main/docs/child-repositories.md)).

- `min.py` is not kept here (Aoi provides it)
- Syncing with Aoi: Aoi does `git subtree add` once to connect the histories, and after that syncs via subtree. `vendor-consumers.json` is not used for subtree matching. The stdlib-shrink tools NagoyAction uses sit under `vendor/aoi/` in Aoi's layout and are rows of `vendor.lock.json` like every other copy: `scripts/shrink_module.py` and `scripts/shrink_polars.py` from Aoi, `shrink/polars_min.py` from the parent's `tools/stdlib_min/`. numpy and `fetch_module` are not used here.
- `nagoyaction/…` and `cycles/…` in this README's command examples refer to locations seen from Aoi's root (links to documents inside Aoi are written as GitHub URLs)

## Related subprojects

Each subproject of the parent [Aoi](https://github.com/myon-bioinformatics/Aoi) is its own repository. They are listed with their location in Aoi (subtree). The list and registration details are in Aoi's [docs/child-repositories.md](https://github.com/myon-bioinformatics/Aoi/blob/main/docs/child-repositories.md).

| Repository | Location in Aoi | Role |
|---|---|---|
| [BlueProbe](https://github.com/myon-bioinformatics/BlueProbe) | [`blueprobe/`](https://github.com/myon-bioinformatics/Aoi/tree/main/blueprobe) | Observation and extraction (reads saved HTML/CSS/DOM and records what is there) |
| [QueRyu](https://github.com/myon-bioinformatics/QueRyu) | [`queryu/`](https://github.com/myon-bioinformatics/Aoi/tree/main/queryu) | Fetching and building observation datasets (caches with provenance) |
| [SakAnalytics](https://github.com/myon-bioinformatics/SakAnalytics) | [`sakanalytics/`](https://github.com/myon-bioinformatics/Aoi/tree/main/sakanalytics) | Metrics and statistics from observation data (team × season metrics, outlook for remaining games) |
| [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) | [`pythdragoras/`](https://github.com/myon-bioinformatics/Aoi/tree/main/pythdragoras) | Verifying explanations (propositions, counterexamples, objections) |
| **NagoyAction** (this repository) | [`nagoyaction/`](https://github.com/myon-bioinformatics/Aoi/tree/main/nagoyaction) | Pipeline execution and automation (the same definition locally and on GitHub Actions) |
| [DRAgoWing](https://github.com/myon-bioinformatics/DRAgoWing) | [`dragowing/`](https://github.com/myon-bioinformatics/Aoi/tree/main/dragowing) | Figures and reports (Plotly.js HTML, the four-forms table) |

## License

MIT License ([LICENSE](LICENSE)). Same contents as Aoi's `LICENSE`.

---

# Usage in Aoi's research cycle (Chunichi / NPB)

An example of running the c001 (Chunichi) pipeline from Aoi's root.

```bash
python nagoyaction/nagoyaction.py doctor cycles/c001-chunichi/pipeline.toml            # pre-run check
python nagoyaction/nagoyaction.py show   cycles/c001-chunichi/pipeline.toml            # show structure
python nagoyaction/nagoyaction.py run    cycles/c001-chunichi/pipeline.toml            # run
python nagoyaction/nagoyaction.py run    cycles/c001-chunichi/pipeline.toml --offline  # don't fetch
python nagoyaction/nagoyaction.py run    cycles/c001-chunichi/pipeline.toml --dry-run  # only show what would be done
```

## Node entry (Node 26+)

`node vendor/py_launch.cjs --env-var NAGOYACTION_PYTHON -- nagoyaction.py <args>` runs `nagoyaction.py`
through the vendored shared launcher `vendor/py_launch.cjs` (there is no per-tool `.cjs` wrapper), taken byte-identical from the parent's `py_launch.cjs` and locked in `vendor.lock.json` (Aoi's `LICENSE` is kept as `vendor/aoi-LICENSE` for the Aoi shrink scripts). The parent's shared contract checks `vendor/fleet_check.py` (called by `tests/test_fleet.py`) come straight from `myon-bioinformatics/myon-bioinformatics` and are pinned in the same lock. Arguments, stdin/stdout/stderr and the
exit code are passed through unchanged; Python runs with `-S`, including interpreter discovery.
`NAGOYACTION_PYTHON` picks the interpreter (via `--env-var`). The launcher forwards repeated SIGINT/SIGTERM
until the Python child exits. Launcher failures (no Python 3.12+, spawn error, signal) exit 2, as does a Node older than 26;
set `PY_LAUNCH_ERROR_FORMAT=json` for a structured launcher error on stderr (independent of
the tool's `--format json` flag).

Own sources follow main (`ref: "main"`); `commit` records the bytes placed.

The launcher's CLI is `node vendor/py_launch.cjs [--env-var NAME] [--site] [--] SCRIPT.py [ARGS...]`.
It defaults to `-S`; `--site` explicitly enables site-packages, which this tool does not need.


## Responsibility-first placement

`nagoyaction.py` is the canonical, copyable stdlib-only pipeline executor;
it handles general TOML planning, validation, step execution and receipts
without activating optional specialized packages. `nagoyalib/` is the
**permanent specialist home** for Aoi inbox/research workers, NPB digests,
and local model helpers. Those operations are explicitly invoked from their
own modules, not imported into the generic pipeline at startup. This
separation follows the parent's
[responsibility-first policy](https://github.com/myon-bioinformatics/myon-bioinformatics/blob/main/docs/small-runtime-principles.md#responsibility-first-module-placement-rfp)
without imposing file-size or call-frequency thresholds.

The core import guard exercises `python -I -S` from an unrelated directory.
No compatibility alias, new dependency, or vendor SHA relaxation is needed.

## パイプライン宣言と実行証跡の構造図

`nagoyaction.pipeline_diagram_data(plan, records=None)`
は `show(..., json_output=True)` の JSON からカード図用データを作る。
同一実行として呼出側が検証した `run(..., records=...)` の記録または
受領 JSONL を任意で渡せる。図は宣言順と観測された終了コードを区別し、
記録のないステップを成功・失敗・未実行と断定しない。

```python
import json
from nagoyaction import load, show, pipeline_diagram_data
from ascii_artist import make_figure, figure_markdown

plan = json.loads(show(load("pipelines/research.toml"), json_output=True))
source = figure_markdown(make_figure("diagram", **pipeline_diagram_data(plan)))
```

呼出側が固定SHAの ascii_artist を用意する。図生成は実行・取得をせず、
引数・変数・パス・ログを表示しない（ステップ名自体は公開可否を確認）。
図の上限は64手順。超過時は呼出側で明示的に分割する。

`nagoyaction.pipeline_xray(jobs, graph_factory=onto.Graph, critical_path=critical_path)`
uses the caller's pinned ONTO provider (`from ontolib.graph_algorithms import critical_path`). ONTO owns CPM; NagoyAction only projects the job graph and the result schema, and rejects empty job inventories. Each
job is a resolved instance ID with `needs` and a model weight `duration_s`.
Omitted/`None` weights stay unknown; explicit zero is a valid weight. Unknown
weights propagate through dependent earliest finishes. `total_duration_s`
is the theoretical minimum under unlimited resources and the declared DAG;
when a weight is missing it, global `slack_s`, `critical_jobs`, `shadowed_jobs`,
`critical_edges` and `critical_path_count` are unknown (`None`, per job for
slack). Critical edges point from prerequisite to consumer and encode all
longest source-to-sink paths without enumerating them. Model arithmetic is
exact on the supplied decimal representations; returned seconds are floats.

Optional per-job `status` (`completed`, `failed`, `blocked`, `not_run`,
`skipped`, `outcome_unobserved`, `evidence_missing`), `observed_duration_s`,
`started_s`, `finished_s`, and `run_started_s`/`run_finished_s` (keyword
arguments) describe a single verified attempt and common timestamp clock.
Without observed run boundaries `observed_wall_time_s` is unknown. `wait_s`
is start minus the latest observed prerequisite finish (run start for roots);
it is a readiness gap, not a measured runner queue or theoretical slack.
If prerequisites lack finish evidence, wait is unknown. A job interval may
supply observed elapsed time if no explicit elapsed measurement is given;
otherwise the independent timestamp interval is kept as `observed_interval_s`.
Unexecuted jobs are explicit blocked/not-run/skipped states, not missing receipts.

For a collect pipeline, select one plan-matched `receipt_run` from
Err-o-RoadRunner's `observe_pipeline_receipts(..., plan=...)` result. Use
stringified declared step sequence numbers as job IDs and corresponding
prerequisite sequence IDs as `needs`. Its `elapsed_ms` supplies measured
boundary elapsed time, including failed attempts; it is not a model weight,
a command-success assertion, or a JUnit testcase-time sum. The projection
omits timestamps, so it alone cannot establish wait or run wall time.
The caller must verify attempt/plan identity, clock and measurement scope;
the X-ray does not verify provenance or infer missing events.
An optional per-job `runner` label and `cpu_s` add `estimated_joules` and
`energy_time_basis` to that job's observation (see Estimated CI energy);
without a runner or any time evidence both stay `None`. The X-ray describes
one attempt, so it has no retry-waste column; the retry ledger has one.

### Relocation acceptance checks (RFP)

```toml
entry = "scripts/tool.py"
args = ["@file:fixtures/input.txt"]
cwd = "empty"
timeout = 30  # seconds
[files]
"scripts/tool.py" = "talklib/tool.py"
"fixtures/input.txt" = "assets/input.txt"
```

```sh
python -S nagoyaction.py relocation relocation.toml --root . --xprobe-source /reviewed/xprobe.py --cli-args-source /reviewed/cli_args.py
```

The manifest names every staged file and selects the original name of the Python
entry. Each `@file:` argument resolves to the corresponding staged file.
Use explicitly reviewed, SHA-pinned provider sources containing
`xprobe.relocation_probe` and `cli_args.run_command_bytes` / `Command` /
`build_env`; older provider copies fail rather than silently falling back.
The observer uses -E -s -S, a fresh private HOME/TMP, a minimal environment,
a bounded checked byte capture, explicit cwd (empty/workspace/entry),
and identical stdin/arguments. Set `candidate_cwd` at the top level to change
only the candidate's cwd mode, e.g. `cwd = "entry"` and `candidate_cwd = "empty"`
with an identity file mapping to test a hidden relative-resource dependency.
When omitted, both executions use the declared `cwd` mode. The report records
both selected modes in `cwd_contract` and the mode of each attempted child;
a baseline failure has no candidate observation. Keep deletion trials at
the same cwd mode to avoid confounding the deletion with a cwd change.
For a cwd-invariant contract, use explicit `@file:` bindings rather than
depending on the invoking directory.
For a synthetic application environment use explicit top-level inline tables:
`environment = { RFP_PROBE_INPUT = "42" }` and
`candidate_environment = { RFP_PROBE_MOVED = "42" }`. The candidate table
replaces, rather than overlays, the baseline table; an omitted table keeps
the baseline and an explicit empty table removes all declared variables.
Only `RFP_PROBE_` names followed by 1–64 uppercase ASCII letters, digits or
underscores are supported (64 entries, 16 KiB total); ambient variables and
runner-controlled settings are not inherited or overridden. Use synthetic
values, not credentials. The report's `environment_contract` lists declared
names only. A name-only trial can expose hard-coded string lookups; combine
with explicitly coordinated Python NAME mutations to test known references
while leaving dynamic strings unchanged. A changed environment is not allowed
with deletion trials. This is not support for arbitrary OS or interpreter
environment mutation.
Exact stdout bytes are the default comparison
contract. Set `compare_stderr = true` at the top level of the TOML manifest
when stderr is also a deterministic part of the declared contract. The
observer frames stdout and stderr separately (an eight-byte big-endian stdout
length, followed by stdout and stderr) before delegating comparison to xprobe.
The report states `observation_contract` and includes separate stream digests;
raw output is never included. Single trials and factor suites both check the
declared path/content/removal counts and removal identities before accepting
a verdict. Missing or ineffective mutation counts are `insufficient_mutation`;
substituted removal identities are `invalid_evidence`. Root-only relocation
is valid as a root trial, not as evidence of a relative-path/name mutation. Timing and absolute paths must not be part of
compared output. A stdout-only pass does not certify unchanged diagnostics.
Exit 0 means pass; exit 1 means non-pass (including baseline failure); exit 2
means invalid or unavailable setup. The report keeps digests and exit codes,
not raw process output. The runner is for trusted code, not a security sandbox.
This initial integration targets Python file entry points, not every build
tool or all forms of environment isolation. Validate a checkout's normal
acceptance tests separately, then stage the declared subset.

#### Coordinated name mutations

The same TOML relocation manifest may include explicit Python name changes:

```toml
entry = "scripts/tool.py"

[files]
"scripts/tool.py" = "talklib/probe_entry.py"

[python_renames."scripts/tool.py"]
calculate = "probe_fn"
Worker = "ProbeClass"
instance = "probe_obj"
```

This delegates to xprobe's relocation probe with `python_renames`; it does
not implement another lexical rewrite engine. Use an accepted xprobe revision
that implements the option (xprobe #112). Declared paths and known Python NAME
references are changed only in the temporary copy; stale dynamic strings remain
detectable. This is lexical mutation, not scope-aware refactoring. A provider
without the requested capability fails rather than silently skipping it.


#### Deletion mutation acceptance

Use the same `relocation` command and the accepted xprobe deletion provider
(xprobe #113, `ec6b2019ddc62bf65ac8b0e949625e8a21e85d3e`). Declare an identity layout; all files exist
in the baseline, and only the candidate omits the listed files:

```toml
entry = "check.py"
cwd = "workspace"
delete_files = ["legacy.py"]

[files]
"check.py" = "check.py"
"canonical.py" = "canonical.py"
"legacy.py" = "legacy.py"
```

For a separate definition-deletion trial, omit `delete_files` and declare
`[python_deletions]` with e.g. `"canonical.py" = ["old_function"]`. For a
separate import-deletion trial, use `[python_import_deletions]` with e.g.
`"check.py" = ["old_binding"]` (the local binding, including an alias).
Use an accepted xprobe revision with `python_import_deletions`, such as
`2c69acb7a65141e92b45c0b2b462bc2b011d317d`. Its statement validation is
canonical; grouped, star, future and ambiguous imports are not supported.
Do not change the cwd or declared environment during deletion. The entry
and explicit `@file:` argument bindings must survive the trial. The
xprobe provider validates and stages the deletion and compares the observed
bytes. `deletion_failed` or `output_changed` exits 1, and a failed baseline
is inconclusive, not a detected dependency. The original checkout is never
edited. Use one removal per trial to attribute a dependency. Real subprocess
regressions in the existing RFP CI lane exercise stale file requirements and
dynamic function references, then the migrated canonical callers. These are
small synthetic fixtures modeled on Aoi/QueRyu, not a full Aoi replay.

#### Scope-selected local-name mutation

Use the accepted xprobe #114 provider (`984e42d3680a1ec27a23a2363500bfe331be7e04`) in the existing relocation command.
The `python_rename_scopes` table selects the unique top-level function in each listed file.

```toml
entry = "tool.py"
[files]
"tool.py" = "moved.py"
[python_renames."tool.py"]
value = "probe_local"
[python_rename_scopes]
"tool.py" = "calculate"
```

NagoyAction only forwards the declaration; xprobe validates lexical bindings and
performs the mutation. Only ordinary assigned locals of the selected function
are supported. Parameters, nested scopes, ambiguous bindings and unsupported
constructs reject the plan rather than silently proceeding. A stale dynamic
lookup in the selected scope can fail while same-spelled variables elsewhere
remain untouched. The existing real-provider CI lane tests Python 3.12/3.15,
positive and negative cases, invalid scopes, and source immutability.
A result covers only the declared manifest and observer.

### Verified single-output checkpoint replay

`nagoyaction.restore_checkpoint` restores an explicitly declared local
step's single direct output into a caller-owned private replay workspace using
CCCC's `BinaryCache.restore_verified`. Supply the successful baseline receipt
and independent expected cache key, digest and size from that baseline. It
also requires baseline input evidence from `checkpoint_input_identity`, explicit
committed input files, independently established runtime/contract SHA-256 values,
and the enrolled GHI provider. Re-observe current Git object identity and actual
file bytes/modes; a different enclosing commit is allowed only when the explicit
scope and complete declaration/runtime/contract match. First local step only;
directory, symlink, gitlink, missing and oversized inputs are not eligible.
Refuses missing or altered cached bytes, pre-existing output paths and failed receipts.
Use the existing `run(..., start=...)` for the subsequent steps, and pass its
actual receipts and the restoration receipt/ID to
`pipeline_execution_conformance` with the pinned ONTO `Graph` and
`execution_conformance` providers. Diagram and execution reports use the same
`pipeline_step_ids`. A successful suffix with missing/unverified prerequisites
is not a complete pass. The caller establishes full dependency closure,
captures baseline evidence at execution, verifies run provenance and that the
output captures all required state. Runtime/contract digests must describe
actual independently verified conditions. This is not an automatic production
resume, a sandbox, or evidence about unobserved side effects. Unknown closure
requires execution, not replay. The existing RFP
CI runs the actual cold/warm/fault regression with the pinned sources.

### Workflow cache impact planning

`nagoyaction.workflow_cache_plan(reference, observed, dependency_order=...)`
uses ONTO's existing `dependency_order` to propagate explicit changes through
a resolved job DAG in prerequisite order. Each inventory maps stable job
instance IDs to `{"needs": [...], "input_sha256": "...", "cacheable": true}`.
The SHA-256 must bind the complete independently observed input contract:
commands, source/dependency scope, runtime, workflow/uses revisions, matrix
and relevant environment and external inputs. Use `null` for unavailable
identity; network/side-effecting or otherwise non-replayable jobs are not
cacheable. The caller must resolve actual job instances, conditionals and
artifact dependencies; YAML names alone are not complete identities.

The result separates `execute` from `reuse_candidates`, with per-job reasons,
upstream jobs requiring execution, and removed IDs. A changed, new, unknown
or non-cacheable job conservatively invalidates all of its current dependents.
Missing prerequisites and cycles are errors. Unchanged unrelated branches
remain candidates. This does not infer semantic equivalence of changed outputs.

This is read-only planning, **not** automatic GitHub Actions job skipping,
a cache hit or a successful test verdict. A candidate still requires a
verified successful baseline, independent output evidence, complete restored
state and a valid consumer contract. ONTO execution conformance continues to
reject unverified restorations. Existing single-output checkpoint replay
remains first-local-step only; no new runner or workflow is introduced.

### Verified byte-output DAG replay

`nagoyaction.workflow_cache_replay()` composes the existing cache
plan, bounded `nagoyalib.parallel.execute_dependencies()` (pass explicitly as
`execute_dependencies`), CCCC `BinaryCache.restore_verified()`, and ONTO
`execution_conformance()`. It accepts explicitly resolved job
inventories and independent baseline receipts. The trusted caller's
`run_job(id, inputs)` executes an isolated local job using the declared
prerequisite bytes, returning one complete byte output or raising on failure.
There is no automatic discovery of command effects, filesystem state,
secrets, network input or dependency closure.

Return `(report, outputs)`. A successful cold run supplies the baseline
receipts (job, status, input digest, prerequisite output digests, content
key, output digest and size). The caller separately writes the successful
bytes to CCCC and retains the receipts independently. A warm run verifies
the input contract and actual prerequisite digests, then asks CCCC to
restore against the independently retained digest and size. Restored rows
keep the original execution receipt with a separate restoration status.

Missing receipt or CCZ executes the job; its dependents execute too, even
if the newly computed bytes match. Inconsistent receipts, corrupt CCZ or
failed jobs block dependents; independent jobs can proceed. Actual completion
events and verified restoration IDs feed ONTO's final conformance check.
Worker count and per-job byte limit are explicit; aggregate memory, runtime
isolation, baseline authenticity and complete state are caller responsibilities.

Existing RFP CI exercises actual subprocesses and verified CCZ reuse with real
ONTO, including missing/corrupt cache, wrong prerequisite digest and failed
execution. Timing is one local fixture observation, not a hosted CI speedup.
This is a local byte-output replay building block, not native Actions job
skipping or a cached GitHub test verdict.

### Retry a dependency-closed subset from one JSONL ledger

The existing collect runner can create one private local ledger that contains
the expanded declaration, raw start/terminal receipts, and subsequent
diagnostic observations and retry attempts. No persistent plan/report files:

```sh
olnm nagoyaction run pipeline.toml --ledger ci.jsonl
olnm nagoyaction show pipeline.toml --retry-ledger ci.jsonl --diagnose-with olnm erroroadrunner --json
olnm nagoyaction run pipeline.toml --retry-ledger ci.jsonl --diagnose-with olnm erroroadrunner
```

If `erroroadrunner` is installed on PATH, omit `--diagnose-with`. If OLNM is
available only as a shell function, use `--diagnose-with python3 /path/to/olnm.py erroroadrunner`.
Only the explicitly configured executable is invoked, without a shell.
The normal nonzero exit of the first failing run is not hidden.

The ledger starts with a `nagoyaction-pipeline-ledger/1` plan header, followed
by the existing collect receipt records. A retry uses Err-o-RoadRunner's
existing squad CLI on the latest attempt (temporary private JSON/JSONL
transport, automatically removed), verifies the original and projected
declarations, and appends a diagnostic record bound to the preceding bytes
by SHA-256 plus a new plan header and fresh execution receipts. Each attempt
has a distinct run ID and retry-parent ID. Preview via show does not write.
Repeated retries use the latest projected attempt; a successful or
incomplete attempt is not a retryable failure. No commands from diagnostic
data are executed. All selected prerequisites actually execute; omitted
independent jobs are not asserted as restored or passed.

The existing 8 MiB ledger limit applies to every write as well as reads.
At most 2500 declared steps per attempt are allowed (the diagnostic provider
accepts 5000 receipt rows). Initial creation is exclusive and uses owner-only
permissions on POSIX. Each record is compact UTF-8 JSON plus LF; retries
validate the prior prefix digest on the open ledger before appending.
A budget failure stops before any further child execution and preserves
prior complete records. If the child already ran but its terminal record
cannot fit, the unmatched start is incomplete evidence, not success or
automatic retry permission. Abrupt interruption likewise leaves its start
record. This is not a filesystem crash-durability guarantee.

Use a single writer in a trusted workspace; this is not an authenticated
or concurrently writable audit database. Do not store secrets in expanded
commands or variables. Keep the ledger private. Unknown termination,
incomplete or contradictory evidence, network steps, changed declarations,
malformed ledger records and stale diagnosis hashes refuse retry. The raw
`--receipt` option for ordinary collect evidence remains unchanged; it does
not accept ledger headers. The new retry route uses only `--retry-ledger`,
not separate plan/report/receipt destinations. The replay API above remains
the separate verified byte-output cache mechanism.

#### Compact historical attempts without another persistent file

```sh
olnm nagoyaction ledger compact ci.jsonl
olnm nagoyaction ledger verify ci.jsonl
olnm nagoyaction ledger history ci.jsonl
```

An explicit compaction replaces only closed prior attempts (including their
diagnosis records) with a Base64-embedded standard zlib segment using the
existing CCCC `DeflateWriter` / `inflate_verified` APIs. Previous compressed
segments remain byte-identical; the latest plan and receipts remain ordinary
JSONL, not compressed. The operation checks exact expanded history before
and after, includes envelope overhead when comparing size, and atomically
replaces the one private ledger only if smaller. No persistent archive file.
No-op or unfavorable compression leaves bytes unchanged. The physical ledger
remains bounded by 8 MiB; expanded history is bounded by 64 MiB. Reserve
8 MiB for subsequent live appends: compaction refuses to accumulate more
than 56 MiB of uncompressed archived history and leaves the ledger unchanged.

Retry still reads the bounded physical ledger and checks archive envelopes
and current prefix hashes, but does not inflate old segments or send them to
Err-o-RoadRunner. Explicit verify checks CCCC size/SHA-256 and historical
diagnosis chains, not execution success or independent authenticity.
History exports the exact original JSONL records to stdout after verification.
The flattened export is for inspection, not a retry ledger: later diagnosis
hashes bind the physical representation at the time of their creation.
A trusted single writer is required; this is not a concurrent audit database,
a malicious-tampering proof, or a filesystem crash-durability guarantee.

### Estimated CI energy (no power meter)

Hosted runners expose no power measurement, so every joule here is an
estimate. The constants and their published sources live only in
`nagoyaction.py` (`CI_ENERGY_RUNNER_VCPUS`, `CI_ENERGY_MAX_WATTS_PER_VCPU_BY_CLOUD`,
`CI_ENERGY_WATTS_PER_VCPU`, `CI_ENERGY_RISE_THRESHOLD_PERCENT`):

- vCPUs per label: GitHub Docs "GitHub-hosted runners reference", standard
  runners for public repositories (Linux x64 labels only; others are refused).
- Watts per vCPU at full load: Cloud Carbon Footprint methodology, Compute
  "Max Watts" per provider (AWS 3.5 W, Azure 3.76 W, GCP 4.26 W). Linux runners use
  a multi-cloud pool, so the largest figure, 4.26 W, is used: an upper bound.

`nagoyaction.ci_energy_estimate(runner_label, *, cpu_seconds=None, wall_seconds=None, measured_vcpus=None)`
returns `estimated_joules` (unrounded float), `energy_time_basis`,
`runner_label`, `vcpus` and `vcpus_source`. `vcpus` is `measured_vcpus` (a positive
int the caller observed on the executing runner; `vcpus_source` is `"measured"`)
or else the label's table entry (`"table"`). CPU time is preferred and is already summed over
cores, so it is priced once per core-second; wall-clock time is priced for
every vCPU of the label. Do not add totals of different bases together.

`nagoyaction.ci_energy_rise_exceeds(previous_joules, current_joules, *, threshold_percent=CI_ENERGY_RISE_THRESHOLD_PERCENT)`
compares two periods exactly and returns `exceeded` (rise strictly above the
threshold), `rise_percent` (`None` for a rise from zero, which exceeds any
threshold) and `threshold_percent`. The default 20% is a policy choice, not a
published figure.

The `localci-budget.json` artifact of the `local-ci` job adds these five
fields to every run (CPU basis, label `ubuntu-latest`). The probe measures the
vCPU count with the pinned `vendor/yourself.py` `resource_facts()` (usable CPUs by
scheduler affinity, else the CPU count) and records them as `runner_cpu_facts`;
if neither is available the table entry is used. yourself reports no CPU model,
so none is recorded. The X-ray and the retry ledger do not run on a measured
runner and always report `vcpus_source` `"table"`. For the retry ledger:

```sh
olnm nagoyaction ledger energy ci.jsonl --runner-label ubuntu-latest
```

prints one row per attempt of the verified, restored history:
`estimated_joules` from the receipts' `elapsed_ms` (wall basis, priced for the
runner label you name; the ledger does not record where it ran) and
`wasted_retry_joules`, the energy of failed receipts in an attempt that a
later retry superseded. The ledger itself is not rewritten.

### Checkout scope conformance

`nagoyalib.role_tests.checkout_scope_report(declared, observed, expected_scope=..., observed_scope=...)`
compares independently resolved and observed checkout roles for one candidate
attempt. A row has `id`, `repository`, `commit_sha` and `root_tree_sha`.
Multiple roles may intentionally select different commits of the same repository.
Expected identities must be full, resolved GitHub SHAs; observed unknown fields
are null. An omitted, duplicate or unexpected role never establishes completeness.
An unambiguous known mismatch fails; incomplete evidence remains unknown.
Its three-valued `all_matched` can be supplied as an ordinary condition fact to
the existing role-test report. Resolve the expected refs independently and observe
actual checkouts with the locked gh_identity provider; do not infer identities
from lock filenames or assume two references to one repository must match.
The caller establishes candidate/run/attempt provenance and actual test evidence.
The report itself cannot authenticate receipt strings, dirty worktrees or prove
native test success. No checkout, rerun, publish or permission change occurs.
The existing role-test CI exercises real local Git/gh_identity, PythDRagoras,
ONTO, SakAnalytics and xprobe faults, without a separate workflow.

### Seeded relocation factor suite

The existing `relocation` command accepts an explicit identity layout and
named `factors` instead of a single candidate layout. For example:

```toml
entry = "caller.py"
seed = 42
max_order = 3
combination_count = 4
[files]
"provider.py" = "provider.py"
"caller.py" = "caller.py"
[factors.module.files]
"provider.py" = "probe_module.py"
[factors.module.python_renames."caller.py"]
provider = "probe_module"
[factors.function.python_renames."provider.py"]
calculate = "probe_fn"
[factors.function.python_renames."caller.py"]
calculate = "probe_fn"
[factors.cwd]
candidate_cwd = "workspace"
```

Use xprobe #118 or its merged successor with `relocation_factor_cases`, and
SakAnalytics #113 or its merged successor with `combination_space_size`.
For a factor suite, pass `--saka-source /reviewed/sakalib/metrics.py` in addition
to the explicit xprobe and cli_args sources; a missing provider is an error.
NagoyAction composes the declared edits and invokes the existing observer for
each selected case, singles first. Conflicting assignments and no-op factors
are rejected. At most 64 combinations plus singles are executed per invocation.
Incomplete selection, an ineffective mutation receipt and baseline failure
are not passes; a baseline failure stops the remaining trials. Even if each
pair matches, a different prepared baseline snapshot or successful baseline
comparison digest across trials is `baseline_changed`: stop, keep both snapshot
and output digests and trial IDs in `baseline_drift`, retain missing IDs, and do
not claim complete coverage. The explicit xprobe source must include the
prepared snapshot receipt (xprobe #156, integrated SHA 9e34e752c5c2a3c73dfc033c9e1c249b2701d05a). Missing or malformed
snapshot digests are invalid evidence. This does not establish determinism or
external environment equivalence, nor authorize baseline reuse. No additional child runs. A provider
claiming a completed comparison without two independently recorded successful
subprocess observations is `invalid_evidence`, not a passing or complete
trial. The original provider verdict remains visible; no extra subprocess is
run to check it. The raw provider reports, seed and case selection remain visible. Deletion stays a
separate trial; arbitrary inferred edits or production sandboxing are not
provided.

`reconcile_evidence_ids(expected_ids, observed_ids)` compares independently
declared trial IDs and receipt IDs, without evaluating detector verdicts or
calculating rates. Reordering is valid; duplicates, unknown/missing IDs and
an empty inventory cannot establish coverage. The relocation suite checks that
all independently declared factors have a unique single-factor trial before
combinations, and that trial IDs correspond to their canonical factor lists.
It checks candidate-space cardinality against the integer returned by
SakAnalytics for the independently declared factor count and order, and
applies the caller's selection budget. It does not calculate combinations or
reimplement xprobe's seeded selection. It uses the same inventory API to
reject duplicate or empty plans before execution and expose
`evidence_inventory` including missing IDs after an early stop.

### Role and proposition test priorities

`nagoyalib.role_tests.role_test_plan(plan, graph_factory=Graph)` accepts a
`nagoyaction-role-tests/1` declaration. Roles bind to canonical function IDs,
propositions constrain one or more roles, and each test declares its checked
propositions, scalar conditions, `needs` and priority factors. These are
many-to-many bindings; a filename is not the identity or importance of a role.
The existing verified source mechanism resolves each function binding. A
declared binding alone does not establish an observed runtime call.

The [synthetic fixture](tests/fixtures/role_tests.toon) (📜 TOON) is the complete input
contract. `priority_weights` are explicit policy coefficients; `factors` are
caller-normalized values in `[0, 1]` or `null`. Impact, coupling, detection gaps,
change exposure and measured critical-path contribution can be separate axes.
Unknown factors retain a lower/upper score interval. Priority is required
tests (including their prerequisite closure), then descending upper and lower
scores, then stable test ID, **within each dependency-ready layer**. Every
declared test remains in the plan. This API does not execute, omit tests, infer
concurrency safety, calculate a temporal critical path or change Actions
`needs`. Only the explicit `needs` relation forms the execution DAG.

`role_test_report(plan, evidence, expected_scope=..., graph_factory=Graph,
execution_conformance=..., compare_condition=..., conjunction=..., weighted_proportion=...,
density=...)` composes the actual specialist APIs:

- ONTO `Graph` and `execution_conformance` own typed relations, prerequisite
  traversal and completion order checks.
- PythDRagoras `compare_condition` evaluates each declared scalar condition; its `conjunction` combines them (a proposition nothing evaluated stays unknown).
  All declared checks for one proposition must establish it; this aggregation
  is not an arbitrary logical formula evaluator or a formal proof.
- SakAnalytics `weighted_observed_proportion` and `observed_density` own
  proportions, coverage, weighted mass and density, with explicit denominators.
- xprobe supplies controlled mutations; DRAgoWing consumes the graph without
  inventing dependency strength; TalkCompress preserves the exact report bytes.

The evidence envelope names the declaration SHA-256 and one independent
attempt `scope`. The caller establishes real repository/source/run/attempt,
input and runtime identity through its existing provenance checks. Matching
labels and hashes do not independently authenticate that evidence. Receipt
IDs are reconciled before dictionaries are used. Duplicate prerequisites
invalidate their descendants' accepted evidence, while independent branches
remain available. `accepted_test_ids` is the effective set after reconciliation;
the original ONTO conformance result remains visible for diagnosis.

Reports retain raw observation status counts separately from unique proposition
counts. Missing, blocked, skipped, cancelled, timed-out and restored records
keep their distinct status. Only explicit independently verified restoration
IDs can satisfy cached execution evidence. Repeating a test or assigning the
same proposition to several roles does not multiply the proposition population.
The reported coverage is conclusive **proposition** coverage, not testcase
execution coverage. Density is unique propositions per declared role, not
tests per second or code coverage. A counterexample can decide a proposition
even while another check remains unknown; its inventory deficit is retained.

The required gate uses every required proposition even at weight zero.
Optional deficits stay in the report. `needs` requires the prerequisite test's
verified execution success, not every optional proposition checked there;
declare a proposition required when it must gate acceptance. Empty required
scope, missing required checks and invalid IDs cannot certify success. The
returned gate is an observation for the caller's existing final check, not an
automatic change to repository protection or publication policy.

`role_test_evidence(plan, observations, scope=..., graph_factory=Graph)` binds
received observation documents to the plan and one attempt. `observations` maps
a declared test ID to a document its producer wrote with a `status` and flat
`facts`, such as Err-o-RoadRunner's `run --facts-json` (`sentinel-facts/v1`:
`hung`, `verdict`, `waiting_on`, `longest_silence_seconds`, …). A test without a
document stays missing; undeclared IDs and malformed documents are rejected.
The command evaluates them with explicit reviewed sources and exits `0` only
when the gate passed (`1` failed or incomplete, `2` invalid input):

```bash
python -S nagoyaction.py role-report plan.json --scope "$GITHUB_RUN_ID/attempt-$GITHUB_RUN_ATTEMPT" \
  --observation suite=reports/sentinel-facts.json \
  --onto-source /reviewed/onto.py --pyth-source /reviewed/pythlib/conditions.py --saka-source /reviewed/sakalib/metrics.py
```

The plan and each observation come from a JSON file, from stdin (`-`, read once
and shared) or inline as JSON text, so a producer can hand them over without a
file. A document that carries a `plan` member next to its `status` and `facts`
supplies that plan, so one piped observation can bring its own declaration:

```bash
erroroadrunner run --require 'not_hung=hung == false' --facts-json - -- pytest -q \
  | python -S nagoyaction.py role-report - --observation run=- --scope "$SCOPE" \
      --onto-source /reviewed/onto.py --pyth-source /reviewed/pythlib/conditions.py --saka-source /reviewed/sakalib/metrics.py
```

The report goes to stdout. With `--report PATH` it goes to that file (kept as
evidence) and stdout carries one line a log reader can judge without opening it:
the gate, the observed statuses and each condition, `✅` true, `❌` false, `❔`
unknown (`🎭 ❌ failed · 🏁 timed_out 1 · not_hung ❌`). The exit code is the same.
The command reads only the named sources; it runs no test and does not establish
where a document came from.

The existing RFP CI matrix tests these contracts with pinned providers on
Python 3.12 and 3.15, including semantic graph rendering and byte-exact JSON
transport. The role suite runs once per version with pytest's native JUnit,
published as `junit-role-py<version>/role-tests.xml` through the existing
failure collector. Once the staged Python environment is ready, independent
parallel/role contracts still run after another RFP check fails; the original
failure is retained. Fixtures are synthetic and do not measure real CI speedup, browser
appearance or tokenizer savings. No additional workflow, public page, runtime
dependency or compatibility import is introduced.

## Case-mismatch link lookup

Local link checking lazily builds a lowercase-path index after the first missing
exact path. Subsequent mismatches reuse it, including directory references.
Exact-path checks, missing-path errors and output order remain unchanged. The
first candidate encountered in the same tracked-path union remains the diagnostic
for case-colliding names. No dependency/API changes or network requests added.

```sh
python -m pytest -q tests/test_linkcheck.py -k LinkCaseIndexTests
python -S -m scripts.benchmark_link_case_index
```

The regression covers exact, case-mismatched, directory, absent and repeated links.
The pinned-baseline benchmark verifies complete result equality on 2001 synthetic
tracked files / 500 mismatched links. CPython 3.12.14/Linux, one warmup plus three
alternating samples: median 90.235 ms → 2.709 ms. The original raw samples are in the TOON block below. This stresses repeated mismatches, not ordinary
all-valid documents. The lazy index costs O(files) additional references/strings
when needed; memory and full CI/build improvements are not measured or claimed.

~~~toon performance-evidence
baseline_sha: da68f374ad1ae7c786f926190b98c94920d91420
files: 2001
links: 500
samples_ns:
  baseline[3]: 84410095,91390762,90235110
  indexed[3]: 2708871,3465240,2648411
median_ns:
  baseline: 90235110
  indexed: 2708871
~~~
