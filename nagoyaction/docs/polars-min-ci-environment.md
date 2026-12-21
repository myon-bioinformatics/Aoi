# Smaller dependencies for the existing Polars comparison job

The `polars-min` job in `.github/workflows/ci.yml` still runs the same real-Polars
reference, the six existing vendor tests, the installed-Polars absence check,
the vendored-minimal collect, and the final byte comparison. It does not replace
the real baseline with a stub or reduce the ordinary Python 3.12–3.15 test matrix.

Only this job's environment setup changes:

1. Sync the resolved Aoi checkout's **unchanged lock**, omitting five unused
   direct packages: NumPy, httpx, coverage, selectolax and PyPI Markdown.
2. Run the same pytest and real-collect commands with `--no-sync`, so uv does not
   silently restore the omitted packages. Real Polars and its compiled runtime
   remain installed for the reference.
3. Sync with `--no-default-groups --no-install-project` for the minimal collect.
   In the measured Aoi revision this leaves no installed distributions. The
   existing explicit import-absence check still fails if Polars is importable.

The selected tests use pytest, real Polars and stdlib/vendored helpers.
`nagoyalib/research_digest.py` explicitly loads Aoi's vendored `markdown.py`, not PyPI
Markdown. Anyio and the HTTP transport dependencies are deliberately retained
in the real phase to preserve pytest's plugin environment. This is a conservative
five-package omission, not a claim to the smallest possible dependency closure.
No dependency versions, Aoi files, source algorithms, vendor pins, source
provenance checks, full test jobs or local-ci gates are changed.

## Commands

After the existing workflow has verified the resolved Aoi SHA and overlaid
NagoyAction, run from the Aoi root:

```sh
(
set -eu
comparison_dir="$(mktemp -d)"
uv sync --locked --python 3.15 \
  --no-install-package numpy --no-install-package httpx \
  --no-install-package coverage --no-install-package selectolax \
  --no-install-package markdown
uv run --locked --no-sync --python 3.15 pytest -q -c pyproject.toml nagoyaction/tests/test_vendor_aoi.py
uv run --locked --no-sync --python 3.15 python nagoyaction/scripts/collect_with_polars_min.py --deps real "$comparison_dir/reference.json"
uv sync --locked --no-default-groups --no-install-project --python 3.15
# The workflow explicitly fails if this import succeeds.
if .venv/bin/python -c 'import polars'; then exit 1; fi
.venv/bin/python nagoyaction/scripts/collect_with_polars_min.py --deps min "$comparison_dir/minimal.json"
cmp "$comparison_dir/reference.json" "$comparison_dir/minimal.json"
printf 'Reports: %s\n' "$comparison_dir"
)
```

The workflow remains the authoritative executable sequence, including the
checkout/tree/hash guards and vendored-file existence checks omitted above.
Use the unchanged full README command for all tests. This environment is not
suitable for unrelated Aoi workloads. If future Aoi base dependencies or the
selected tests change, validate both phases again rather than suppressing
imports, skipping tests, or weakening the comparison.

## Local comparison, 2026-11-04

- NagoyAction: `da68f374ad1ae7c786f926190b98c94920d91420`.
- Aoi: `157c67ce8b6f49008ad1063f1727f433d7ce4ab3`.
- Linux x86_64, CPython 3.15.1, uv 0.13.5, pytest 9.1.1, Polars 2.0.0.
- Three alternating pairs, each with a fresh venv and separate empty uv cache.

| Measurement | Existing setup | Proposed setup |
| --- | ---: | ---: |
| Installed distributions, real phase | 18 | 13 |
| Venv logical bytes, real phase | 265,828,362 | 199,856,780 |
| Installed distributions, minimal phase | 9 | 0 |
| Venv logical bytes, minimal phase | 58,666,081 | 30,313 |
| Initial cache logical bytes | 266,802,909 | 200,831,375 |
| Install seconds, trials 1/2/3 | 13.289 / 6.440 / 17.156 | 6.488 / 5.390 / 5.297 |
| Install median seconds | 13.289 | 5.390 |
| Pipeline process seconds, trials 1/2/3 | 16.489 / 9.736 / 20.653 | 9.839 / 9.107 / 8.824 |
| Pipeline process median seconds | 16.489 | 9.107 |

The real-phase venv is about **24.8% smaller**, and the minimal phase about
**99.9% smaller**. The local install and measured-process medians were lower,
but six variable local samples do not establish hosted CI speed or cost savings.
The real Polars oracle still accounts for most of the real-phase environment.

All six samples passed the **same six tests with zero skips**. Collection IDs,
all 18 setup/call/teardown outcomes and pytest configuration matched, with the
same `anyio==4.15.1` plugin and normal plugin autoloading. Both phases passed
`uv pip check --offline`. Initial inventories were unchanged after the tests.

Each reference and minimal output was **56,638 bytes**, with SHA-256
`7dc308a31d969d3f410f100737613e2073586a3e041cc15c41429272086ead35`.
All twelve files were byte-identical. These are deterministic reports of the
same pinned research records, not new observations or additional scientific
validation. All samples and package inventories are in
[the historical measurement receipt](#historical-measurement-receipt).

## Final local validation

- Replayed the five affected workflow run blocks verbatim against the final
  patch: six vendor tests passed, both collect phases succeeded, Polars was
  absent for the minimal phase, and `cmp` passed. Installed inventories were
  13 distributions before the transition and zero afterward.
- Complete NagoyAction suite on the original tree: **296 passed, 23 subtests
  passed, zero skipped**. Final patch: **297 passed, 23 subtests passed, zero
  skipped**. All original JUnit test identities and outcomes matched; only the
  new workflow contract test was added. Node-entry tests used Node 26.13.0.
- The new contract test accepts the proposed workflow and rejects the original
  broad-install configuration. It retains the real oracle, absence guard,
  minimal collect, byte comparison and full-test command.
- Actionlint 1.7.12 and `git diff --check` passed. Aoi's `pyproject.toml` and
  `uv.lock` stayed byte-identical throughout. Workflow jobs other than
  `polars-min` are byte-identical to the original.

## Measurement limits

Sizes sum regular-file logical lengths without following symlinks. Shared
Python/stdlib, source checkouts, OS packages and generated reports are excluded.
Venv/cache may share hardlinks, so do not add their sizes as physical disk
savings. Acquisition of dependencies is included; source/interpreter provisioning
is not. Pipeline time sums the two syncs, pytest, both collects and the expected
failed Polars import. Observer, inventory, pip checks and hashing were not used
to alter the tested behavior. OS/CDN caching and unrelated host load were not
controlled. No measured sample was discarded or retried.

Hosted CI has not been run for this local change. The rest of the CI workflow
and its matrix remain unchanged; no new job is added.

## Historical measurement receipt

All original measurement values, record order, nulls and types are retained
in the TOON below. This is the historical 2026-11-04 measurement, not a new run.
[Original JSON](https://github.com/myon-bioinformatics/NagoyAction/blob/51b76baa54b543b842e15e756e97b03bc44fad94/docs/polars-min-ci-environment.json)
is preserved at the fixed source revision. The existing fleet test freezes the
receipt SHA-256 to detect accidental loss or alteration.

~~~toon
schema: nagoyaction-polars-min-environment/1
platform: Linux-6.18.57-x86_64-with-glibc2.41
python: Python 3.15.1
uv: uv 0.13.5 (x86_64-unknown-linux-gnu)
source_commits:
  NagoyAction: da68f374ad1ae7c786f926190b98c94920d91420
  Aoi: 157c67ce8b6f49008ad1063f1727f433d7ce4ab3
aoi_lock_sha256: c7b36d70d9ae8f47dfbd77570c3901f6d14114eefa9430e1a624b46343f8a73d
aoi_pyproject_sha256: 7f4033fcce6e113fcdf0eb74962f4ec9bc7083f83831ff171977eced550e2495
omitted_direct_packages[5]: numpy,httpx,coverage,selectolax,markdown
selected_tests[1]: nagoyaction/tests/test_vendor_aoi.py
all_observations_identical: true
all_outputs_identical: true
medians[2:]{initial_venv_bytes,initial_cache_bytes,minimal_venv_bytes,final_cache_bytes,pipeline_process_seconds,install_seconds}:
  baseline: 265828362,266802909,58666081,266805077,16.48946333600179,13.288649248002912
  candidate: 199856780,200831375,30313,200833552,9.10709040400252,5.389979810999648
collection_ids[6]: "nagoyaction/tests/test_vendor_aoi.py::test_lock_lists_only_the_polars_tools_this_tree_uses","nagoyaction/tests/test_vendor_aoi.py::test_collect_ast_uses_dataframe_and_col","nagoyaction/tests/test_vendor_aoi.py::test_hash_mismatch_is_reported_and_warn_exits_zero","nagoyaction/tests/test_vendor_aoi.py::test_upstream_byte_mismatch_is_reported","nagoyaction/tests/test_vendor_aoi.py::test_fixture_collect_matches_polars_when_polars_is_absent","nagoyaction/tests/test_vendor_aoi.py::test_real_cycle_collect_matches_polars_when_polars_is_absent"
pytest_external_plugins[1]:
  - [2]: anyio,4.15.1
samples[6]{trial,mode,install{seconds,exitcode},initial_venv_bytes,initial_cache_bytes,pytest{seconds,exitcode},real_collect{seconds,exitcode},initial_pip_check{seconds,exitcode},minimal_sync{seconds,exitcode},minimal_venv_bytes,final_cache_bytes,absence{seconds,exitcode},minimal_collect{seconds,exitcode},minimal_pip_check{seconds,exitcode},output_bytes,output_sha256,reference_equals_minimal,pipeline_process_seconds,collected_tests,passed_phase_reports,skipped_tests,initial_inventory_count,minimal_inventory_count,initial_inventory_unchanged_after_tests}:
  1,baseline,13.288649248002912,0,265828362,266802909,2.1898545410003862,0,0.6620148310030345,0,0.01077335599984508,0,0.02411121099430602,0,58666081,266805077,0.07231270000193035,1,0.2525208049992216,0,0.00842994299455313,0,56638,7dc308a31d969d3f410f100737613e2073586a3e041cc15c41429272086ead35,true,16.48946333600179,6,18,0,18,9,true
  1,candidate,6.488291437002772,0,199856780,200831375,2.256804066004406,0,0.7363673760046368,0,0.008378651000384707,0,0.020470901996304747,0,30313,200833552,0.06314363700221293,1,0.2738798179998412,0,0.006644478002272081,0,56638,7dc308a31d969d3f410f100737613e2073586a3e041cc15c41429272086ead35,true,9.838957236010174,6,18,0,13,0,true
  2,candidate,5.389979810999648,0,199856780,200831375,2.5714361220016144,0,0.7976208210020559,0,0.011195112994755618,0,0.02357584900164511,0,30313,200833552,0.06335127700003795,1,0.26112652399751823,0,0.0072386749961879104,0,56638,7dc308a31d969d3f410f100737613e2073586a3e041cc15c41429272086ead35,true,9.10709040400252,6,18,0,13,0,true
  2,baseline,6.439938759998768,0,265828362,266802909,2.203888193995226,0,0.7441676899979939,0,0.00901582100050291,0,0.02327327599778073,0,58666081,266805077,0.07629421700403327,1,0.2482113770020078,0,0.009857659999397583,0,56638,7dc308a31d969d3f410f100737613e2073586a3e041cc15c41429272086ead35,true,9.73577351399581,6,18,0,18,9,true
  3,baseline,17.155955631002143,0,265828362,266802909,2.445097114999953,0,0.6995044599971152,0,0.0103341680005542,0,0.01950462099921424,0,58666081,266805077,0.061137062999478076,1,0.2713392650039168,0,0.008869299999787472,0,56638,7dc308a31d969d3f410f100737613e2073586a3e041cc15c41429272086ead35,true,20.65253815500182,6,18,0,18,9,true
  3,candidate,5.296962683998572,0,199856780,200831375,2.503497484998661,0,0.6559449559936184,0,0.008600123001087923,0,0.02240406999771949,0,30313,200833552,0.07797657499759225,1,0.26725802200235194,0,0.008558772002288606,0,56638,7dc308a31d969d3f410f100737613e2073586a3e041cc15c41429272086ead35,true,8.824043791988515,6,18,0,13,0,true
measurement_notes[11]: "Each sample used a fresh venv and separate empty uv cache. Pair order: baseline/candidate, candidate/baseline, baseline/candidate.","Source overlay and interpreter provision happened before measurement; source, interpreter, and OS packages are excluded from size.",Regular-file logical bytes do not follow symlinks. Venv and uv cache can share hardlinks; do not add their sizes as physical savings.,"Aoi lock and pyproject were unchanged; candidate omitted only the five named direct distributions and retained all other real-phase distributions, including anyio.","Same source, pytest configuration, read-only observer and normal plugin autoload in both modes. PYTHONDONTWRITEBYTECODE=1 in both modes.","Pipeline process seconds sum the two syncs, selected pytest, real collect, failed Polars import and minimal collect. Provenance checkout, pip/inventory checks and hashing are excluded.",OS/CDN caches and unrelated host load were not controlled. All six samples retained; no measured command retried.,"Six unchanged tests passed without skips per sample. All18phase reports, collection IDs, rootdir/config and external plugin inventories matched.","Reference/minimal JSON matched within every sample and across all samples. The reports derive from the same pinned Aoi research records, not new observations.","These are local environment measurements, not hosted CI runtime or billing measurements.",Shared per-mode commands and package inventories are factored into environment_profiles; each sample was independently checked against its mode profile.
additional_validation:
  full_nagoyaction_baseline:
    passed: 296
    subtests_passed: 23
    skipped: 0
  full_nagoyaction_candidate:
    passed: 297
    subtests_passed: 23
    skipped: 0
    all_original_test_identities_outcomes_unchanged: true
    new_case: test_polars_comparison_keeps_real_oracle_without_unused_dependencies
  workflow_run_body_replay:
    steps[5]:
      - name: "Vendored polars_min equivalence, then record real collect"
        exitcode: 0
        installed_packages[13]:
          - [2]: Pygments,2.21.0
          - [2]: anyio,4.15.1
          - [2]: aoi,0.1.0
          - [2]: certifi,2026.10.19
          - [2]: h11,0.16.0
          - [2]: httpcore,1.0.9
          - [2]: idna,"3.20"
          - [2]: iniconfig,2.3.1
          - [2]: packaging,"26.3"
          - [2]: pluggy,1.7.0
          - [2]: polars,2.0.0
          - [2]: polars-runtime-32,2.0.0
          - [2]: pytest,9.1.1
      - name: Remove project and dependency groups for the stdlib-only collect
        exitcode: 0
        installed_packages: []
      - name: polars is not installed
        exitcode: 0
      - name: Same collect on vendored polars_min
        exitcode: 0
      - name: Byte-identical to the real polars collect result
        exitcode: 0
    output_bytes: 56638
    output_sha256: 7dc308a31d969d3f410f100737613e2073586a3e041cc15c41429272086ead35
  workflow_contract:
    candidate_passes: true
    original_broad_install_rejected: true
  actionlint_version: 1.7.12
  actionlint_exitcode: 0
  git_diff_check_exitcode: 0
environment_profiles:
  baseline:
    sync_command[5]: uv,sync,"--locked","--python",python3.15
    minimal_sync_command[10]: uv,sync,"--locked","--python",python3.15,"--no-dev","--no-install-package",polars,"--no-install-package",polars-runtime-32
    initial_packages[18]:
      - [2]: Markdown,3.11.2
      - [2]: Pygments,2.21.0
      - [2]: anyio,4.15.1
      - [2]: aoi,0.1.0
      - [2]: certifi,2026.10.19
      - [2]: coverage,7.16.2
      - [2]: h11,0.16.0
      - [2]: httpcore,1.0.9
      - [2]: httpx,0.28.1
      - [2]: idna,"3.20"
      - [2]: iniconfig,2.3.1
      - [2]: numpy,2.5.4
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: polars,2.0.0
      - [2]: polars-runtime-32,2.0.0
      - [2]: pytest,9.1.1
      - [2]: selectolax,1.0.1
    minimal_packages[9]:
      - [2]: Markdown,3.11.2
      - [2]: anyio,4.15.1
      - [2]: aoi,0.1.0
      - [2]: certifi,2026.10.19
      - [2]: h11,0.16.0
      - [2]: httpcore,1.0.9
      - [2]: httpx,0.28.1
      - [2]: idna,"3.20"
      - [2]: numpy,2.5.4
  candidate:
    sync_command[15]: uv,sync,"--locked","--python",python3.15,"--no-install-package",numpy,"--no-install-package",httpx,"--no-install-package",coverage,"--no-install-package",selectolax,"--no-install-package",markdown
    minimal_sync_command[7]: uv,sync,"--locked","--python",python3.15,"--no-default-groups","--no-install-project"
    initial_packages[13]:
      - [2]: Pygments,2.21.0
      - [2]: anyio,4.15.1
      - [2]: aoi,0.1.0
      - [2]: certifi,2026.10.19
      - [2]: h11,0.16.0
      - [2]: httpcore,1.0.9
      - [2]: idna,"3.20"
      - [2]: iniconfig,2.3.1
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: polars,2.0.0
      - [2]: polars-runtime-32,2.0.0
      - [2]: pytest,9.1.1
    minimal_packages: []
~~~
