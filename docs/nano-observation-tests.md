# Optional saved-observation test environment

BlueProbe's runtime is already standard-library-only. This opt-in environment
reduces **test-tool installation** for the existing saved-observation tests; it
does not replace a parser or remove an independent comparison.

## Reproduce

Use Python 3.12+ and uv from the repository root. The measurement below used
CPython 3.12.14 and uv 0.13.5 on Linux x86_64.

```sh
UV_PROJECT_ENVIRONMENT=build/observation-test/.venv \
  uv sync --locked --only-group observation-test
UV_PROJECT_ENVIRONMENT=build/observation-test/.venv \
  uv run --locked --no-sync python -m pytest -q tests/test_blueprobe_observations.py
```

The 49 tests were measured in six files (`test_blueprobe_accessible_names.py`,
`test_blueprobe_emoji_observations.py`, `test_blueprobe_heading_observations.py`,
`test_blueprobe_snapshot_source.py`, `test_web_observations.py`,
`test_accessible_iterative_walk.py`). They are now that one file with the same test
names, so the node IDs in the recorded receipts keep the old file names.

`--only-group` omits the default dev group; `--no-sync` prevents a later `uv run`
from reinstalling it. Use the same explicit environment for both commands.
This selection includes comparisons with the repository's saved Chromium
observations, but does not launch Chromium or prove current browser equivalence.

For parser changes, use the unchanged default `uv sync --locked` environment,
including real selectolax/Lexbor, and the full existing test suite. Full integration
also requires the source checkouts described in CI. The
new group does not change CI, its required-integration guard, conftest, runtime
source, default dev dependencies, or any existing test. Do not present these
49 tests as the full suite. Explicitly collecting `test_blueprobe_html_parity.py`
without selectolax must fail rather than silently count the oracle as tested.

## Measurements and boundaries

Base: `c4137406f93c30b01f2720977f9923ab9b8813d4`.
All seven third-party lock records, versions, sources, dependency edges and
hashes are unchanged. Only BlueProbe's group metadata was added to the lock.
An initial offline lock attempt with an empty cache failed; online lock resolution
then succeeded without changing third-party records.

Each sample used a new venv and separate initially empty uv cache. Order:
full/nano, nano/full, full/nano. Python and repository acquisition were excluded.
Installation includes package downloads and uv synchronization, measured as
subprocess wall time. Test process wall time is separate. No build-time reduction
is claimed. Raw samples, distributions, collection IDs, phase outcomes and plugin
inventory are in the [historical native measurement receipt](#historical-native-measurement-receipt).

| Metric | Full dev | observation-test |
| --- | ---: | ---: |
| Installed distributions | 6 | 5 |
| Venv regular-file logical bytes | 14,691,433 | 6,616,866 |
| Cache regular-file logical bytes | 14,663,805 | 6,588,723 |
| Install seconds, all three samples | 3.168 / 3.682 / 2.666 | 4.679 / 2.351 / 3.337 |
| Install median seconds | 3.168 | 3.337 |
| Selected-test process median seconds | 0.725 | 0.633 |

Size was recorded immediately after installation, before tests created bytecode.
Venv logical size decreased by about 55.0%, but installation did not become
faster. These small local test timings do not establish general performance or
CI speedup. Host load and OS/CDN caches were not controlled; another repository's
installation may overlap the final nano sample. All samples are retained without
retrying for a better result. Preparation and source acquisition occurred outside
the timing boundary. Logical sizes omit symlink targets, the shared Python runtime,
stdlib, sources and system libraries; venv/cache can share hardlinks and must not
be added as physical disk consumption. No container security isolation or CPU/RAM
quota is introduced. Other Python versions and OSes are not measured here.

## Verification

- All six environments passed the same 49 existing tests, 294 executions total,
  with zero skips. Collection IDs, setup/call/teardown outcomes, root config and
  external pytest distribution plugin inventory matched exactly. Plugin autoload was not disabled.
- All six offline `uv pip check` runs passed.
- Full default dev suite: **465 passed, zero skips**, with the unchanged
  `--require-blueprobe-lab-integration` guard enabled. Aoi source was fixed at
  `157c67ce8b6f49008ad1063f1727f433d7ce4ab3`; lab source at
  `81b1150d633d5c6aaedc893c951c8f584ba877e3`. This includes the real Lexbor
  comparisons and all three required offline lab integration tests.
- Across all six environments, accessible-name, emoji and heading observers
  produced byte-identical JSON for every saved page fixture (15 observer outputs).
  SHA-256: `60af60e6c2f643589fd88d2ad6f96e8c4bc40fb7809c820a47b58a12d5650f4a`.
  The raw evidence describes the deterministic serialization recipe. These are
  saved inputs, not a fresh browser capture.
- The nano environment fails explicit Lexbor oracle collection with missing
  `selectolax`, exit 2. A deliberately narrowed command with the full environment's
  required-integration guard fails with exit 1 for the three missing cases.
- The documented `uv run --locked --offline --no-sync` selected-test command
  passed all 49 tests without restoring selectolax. Offline lock check and
  `git diff --check` passed. Hosted CI has not been run for this local patch.

No push, PR, workflow dispatch, merge, or deployment was performed for this local
implementation.

## Measurement harness

The [measurement runner](../scripts/nano_observation/run.py) now also contains the receipt plugin hooks and the output comparison entry point. The plugin is imported only in the pytest child process; importing it does not run measurements. These retain how the historical local evidence was collected. From a fresh checkout with uv on PATH:

```sh
python scripts/nano_observation/run.py
for sample in build/experiment/[1-6]-*; do
  PYTHONPATH="$PWD" "$sample/venv/bin/python" \
    scripts/nano_observation/run.py --output-parity > "$sample/outputs.json"
done
sha256sum build/experiment/[1-6]-*/outputs.json
for sample in build/experiment/[2-6]-*; do
  cmp build/experiment/1-full/outputs.json "$sample/outputs.json" || exit 1
done
```

The runner deliberately refuses existing sample directories and stops on a failed
installation/test/check rather than retrying. It captures failed installation
attempts before stopping. Do not mix repeated runs or remove slow samples. It
retains package caches/environments under build for inspection; they are ignored
by Git. Use the same interpreter for all samples. The receipt plugin inventories
external pytest distributions only, not pytest built-ins or the local receipt
plugin. The harness's own receipt plugin is loaded identically for all samples.
The harness was retained after the recorded run, with failure recording and
receipt-equality enforcement hardened; no successful sample was rerun.

To reproduce the historical full-suite check, use a fresh BlueProbe checkout at
`c4137406f93c30b01f2720977f9923ab9b8813d4`, the `source_sha` recorded in
the [historical native measurement receipt](#historical-native-measurement-receipt), with the external source revisions below. These
commands belong to that historical checkout. For the current MAKIMONO integration,
use the [current integration instructions](../README.md#reproducing-offline-integration-with-makimono).

```sh
mkdir -p .test-deps
git clone https://github.com/myon-bioinformatics/Aoi.git .test-deps/aoi
git -C .test-deps/aoi checkout 157c67ce8b6f49008ad1063f1727f433d7ce4ab3
git clone https://github.com/myon-bioinformatics/MAKIMONO.git .test-deps/lab
git -C .test-deps/lab checkout 81b1150d633d5c6aaedc893c951c8f584ba877e3
uv sync --locked
PYTHONPATH="$PWD/.test-deps/aoi/queryu:$PWD/.test-deps/lab/src" \
AOI_LAB_SOURCE_ROOT="$PWD/.test-deps/lab/src" \
  uv run --locked --no-sync python -m pytest -q --require-blueprobe-lab-integration
```

The recorded full-suite run reused a separate local checkout of that exact Aoi
SHA and the first full sample's environment, rather than cloning/installing again.
No external NPB service or browser was used.

## Historical native measurement receipt

This is the complete historical record, not a new run. The [original JSON](https://github.com/myon-bioinformatics/BlueProbe/blob/486ad074a3aa8e95da32e469bb377266a5746418/docs/nano-observation-tests.json) remains available at its immutable revision. Its SHA-256 is `aade423bba5d7ffcbd3c577ee0ecdd329d5660e8f00c811b108bd47ff6ec15fb`. The native TOON below preserves the original values, types, key order and number tokens.

~~~toon
source_sha: c4137406f93c30b01f2720977f9923ab9b8813d4
python: "3.12.14 (main, Aug 25 2026, 14:00:49) [Clang 22.1.3 ]"
uv: uv 0.13.5 (x86_64-unknown-linux-gnu)
tests[6]: tests/test_blueprobe_accessible_names.py,tests/test_blueprobe_emoji_observations.py,tests/test_blueprobe_heading_observations.py,tests/test_blueprobe_snapshot_source.py,tests/test_web_observations.py,tests/test_accessible_iterative_walk.py
samples[6]:
  - sample: 1
    kind: full
    install_seconds: 3.1679025499997806
    install_exit: 0
    venv_regular_bytes: 14691433
    cache_regular_bytes: 14663805
    packages[6]:
      - [2]: Pygments,2.21.0
      - [2]: iniconfig,2.3.1
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: pytest,9.1.1
      - [2]: selectolax,1.0.1
    test_exit: 0
    test_seconds: 0.7521008609996898
    receipt:
      config: pyproject.toml
      exitstatus: 0
      nodeids[49]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags","tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]","tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately","tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli","tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context","tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls","tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences","tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent","tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried","tests/test_blueprobe_emoji_observations.py::test_cli","tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence","tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations","tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection","tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors","tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors","tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output","tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]","tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names","tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot","tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree","tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]","tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented","tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence","tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass","tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console","tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding","tests/test_web_observations.py::test_documented_directory_cli_with_source_root","tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit","tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity"
      phases[147]:
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",teardown,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",setup,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",call,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",teardown,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",setup,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",call,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",teardown,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",setup,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",call,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",setup,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",call,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",teardown,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",setup,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",call,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",teardown,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",setup,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",call,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",teardown,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",setup,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",call,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",teardown,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",setup,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",call,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",teardown,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",setup,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",call,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",teardown,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",setup,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",call,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",teardown,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",setup,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",call,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",teardown,passed
      plugins: []
    pip_check_exit: 0
  - sample: 2
    kind: nano
    install_seconds: 4.678786329999639
    install_exit: 0
    venv_regular_bytes: 6616866
    cache_regular_bytes: 6588723
    packages[5]:
      - [2]: Pygments,2.21.0
      - [2]: iniconfig,2.3.1
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: pytest,9.1.1
    test_exit: 0
    test_seconds: 0.6328953570000522
    receipt:
      config: pyproject.toml
      exitstatus: 0
      nodeids[49]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags","tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]","tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately","tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli","tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context","tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls","tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences","tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent","tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried","tests/test_blueprobe_emoji_observations.py::test_cli","tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence","tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations","tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection","tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors","tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors","tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output","tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]","tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names","tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot","tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree","tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]","tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented","tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence","tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass","tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console","tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding","tests/test_web_observations.py::test_documented_directory_cli_with_source_root","tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit","tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity"
      phases[147]:
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",teardown,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",setup,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",call,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",teardown,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",setup,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",call,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",teardown,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",setup,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",call,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",setup,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",call,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",teardown,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",setup,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",call,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",teardown,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",setup,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",call,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",teardown,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",setup,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",call,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",teardown,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",setup,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",call,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",teardown,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",setup,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",call,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",teardown,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",setup,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",call,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",teardown,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",setup,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",call,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",teardown,passed
      plugins: []
    pip_check_exit: 0
  - sample: 3
    kind: nano
    install_seconds: 2.3514810180004133
    install_exit: 0
    venv_regular_bytes: 6616866
    cache_regular_bytes: 6588723
    packages[5]:
      - [2]: Pygments,2.21.0
      - [2]: iniconfig,2.3.1
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: pytest,9.1.1
    test_exit: 0
    test_seconds: 0.6041303390002213
    receipt:
      config: pyproject.toml
      exitstatus: 0
      nodeids[49]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags","tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]","tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately","tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli","tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context","tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls","tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences","tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent","tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried","tests/test_blueprobe_emoji_observations.py::test_cli","tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence","tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations","tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection","tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors","tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors","tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output","tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]","tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names","tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot","tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree","tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]","tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented","tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence","tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass","tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console","tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding","tests/test_web_observations.py::test_documented_directory_cli_with_source_root","tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit","tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity"
      phases[147]:
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",teardown,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",setup,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",call,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",teardown,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",setup,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",call,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",teardown,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",setup,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",call,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",setup,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",call,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",teardown,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",setup,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",call,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",teardown,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",setup,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",call,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",teardown,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",setup,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",call,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",teardown,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",setup,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",call,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",teardown,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",setup,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",call,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",teardown,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",setup,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",call,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",teardown,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",setup,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",call,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",teardown,passed
      plugins: []
    pip_check_exit: 0
  - sample: 4
    kind: full
    install_seconds: 3.682284483999865
    install_exit: 0
    venv_regular_bytes: 14691433
    cache_regular_bytes: 14663805
    packages[6]:
      - [2]: Pygments,2.21.0
      - [2]: iniconfig,2.3.1
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: pytest,9.1.1
      - [2]: selectolax,1.0.1
    test_exit: 0
    test_seconds: 0.7250194349999219
    receipt:
      config: pyproject.toml
      exitstatus: 0
      nodeids[49]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags","tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]","tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately","tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli","tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context","tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls","tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences","tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent","tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried","tests/test_blueprobe_emoji_observations.py::test_cli","tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence","tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations","tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection","tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors","tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors","tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output","tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]","tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names","tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot","tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree","tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]","tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented","tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence","tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass","tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console","tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding","tests/test_web_observations.py::test_documented_directory_cli_with_source_root","tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit","tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity"
      phases[147]:
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",teardown,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",setup,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",call,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",teardown,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",setup,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",call,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",teardown,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",setup,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",call,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",setup,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",call,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",teardown,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",setup,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",call,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",teardown,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",setup,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",call,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",teardown,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",setup,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",call,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",teardown,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",setup,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",call,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",teardown,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",setup,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",call,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",teardown,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",setup,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",call,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",teardown,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",setup,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",call,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",teardown,passed
      plugins: []
    pip_check_exit: 0
  - sample: 5
    kind: full
    install_seconds: 2.6656722299999274
    install_exit: 0
    venv_regular_bytes: 14691433
    cache_regular_bytes: 14663805
    packages[6]:
      - [2]: Pygments,2.21.0
      - [2]: iniconfig,2.3.1
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: pytest,9.1.1
      - [2]: selectolax,1.0.1
    test_exit: 0
    test_seconds: 0.6180178039999191
    receipt:
      config: pyproject.toml
      exitstatus: 0
      nodeids[49]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags","tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]","tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately","tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli","tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context","tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls","tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences","tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent","tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried","tests/test_blueprobe_emoji_observations.py::test_cli","tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence","tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations","tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection","tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors","tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors","tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output","tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]","tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names","tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot","tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree","tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]","tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented","tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence","tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass","tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console","tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding","tests/test_web_observations.py::test_documented_directory_cli_with_source_root","tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit","tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity"
      phases[147]:
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",teardown,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",setup,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",call,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",teardown,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",setup,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",call,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",teardown,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",setup,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",call,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",setup,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",call,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",teardown,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",setup,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",call,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",teardown,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",setup,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",call,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",teardown,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",setup,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",call,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",teardown,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",setup,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",call,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",teardown,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",setup,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",call,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",teardown,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",setup,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",call,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",teardown,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",setup,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",call,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",teardown,passed
      plugins: []
    pip_check_exit: 0
  - sample: 6
    kind: nano
    install_seconds: 3.337401233000037
    install_exit: 0
    venv_regular_bytes: 6616866
    cache_regular_bytes: 6588723
    packages[5]:
      - [2]: Pygments,2.21.0
      - [2]: iniconfig,2.3.1
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: pytest,9.1.1
    test_exit: 0
    test_seconds: 0.6494988529998409
    receipt:
      config: pyproject.toml
      exitstatus: 0
      nodeids[49]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags","tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]","tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]","tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately","tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli","tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context","tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls","tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences","tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent","tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried","tests/test_blueprobe_emoji_observations.py::test_cli","tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence","tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations","tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection","tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors","tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors","tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output","tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]","tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]","tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]","tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]","tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names","tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot","tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree","tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]","tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]","tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented","tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence","tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass","tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console","tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding","tests/test_web_observations.py::test_documented_directory_cli_with_source_root","tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit","tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity"
      phases[147]:
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_names_sources_and_flags",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_aria_snapshot_parser_and_comparison_categories",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-html-import]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[github-io-mcp-toolcall-lab]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[myon-bioinformatics-github-io-index]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-github-like]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_real_pages_agree_with_chromium[web-ui-examples-index]",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_css_generated_names_are_reported_separately",teardown,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",setup,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",call,passed
        - [3]: "tests/test_blueprobe_accessible_names.py::test_capture_validation_and_cli",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_records_every_visible_place_with_context",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_summary_forms_places_and_unlabelled_controls",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_contract_with_xprobe_sequences",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_truncation_is_recorded_not_silent",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_snapshot_provenance_is_carried",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_cli",teardown,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",setup,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",call,passed
        - [3]: "tests/test_blueprobe_emoji_observations.py::test_raw_text_is_anchored_to_each_occurrence",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_heading_and_landmark_observations",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_missing_main_landmark_detection",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_real_page_captures_run_without_errors",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_type_and_schema_validation_errors",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_cli_execution_and_json_output",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_native_landmarks_require_correct_scope_and_name",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-label=\"Named\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[aria-labelledby=\"label\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_named_sections_are_regions[title=\"Named\"]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[0]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[-1]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_invalid_aria_heading_level_defaults_to_two[invalid]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[0-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-2-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[x-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[-3]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_html_heading_aria_level_falls_back_to_html_level[5-5]",teardown,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",setup,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",call,passed
        - [3]: "tests/test_blueprobe_heading_observations.py::test_landmark_label_and_tree_are_shared_with_accessible_names",teardown,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",setup,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",call,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_generic_supplier_body_and_snapshot",teardown,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",setup,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",call,passed
        - [3]: "tests/test_blueprobe_snapshot_source.py::test_queryu_adapter_and_deprecated_alias_agree",teardown,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",setup,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",call,passed
        - [3]: "tests/test_web_observations.py::test_preserves_raw_geometry_actions_and_reports_missing_capabilities",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[None]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[True]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[nan]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",setup,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",call,passed
        - [3]: "tests/test_web_observations.py::test_invalid_coordinates_are_retained_as_unknown[20]",teardown,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",setup,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",call,passed
        - [3]: "tests/test_web_observations.py::test_mixed_builds_are_incomplete_and_missing_actions_not_invented",teardown,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",setup,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",call,passed
        - [3]: "tests/test_web_observations.py::test_empty_directory_never_becomes_successful_evidence",teardown,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",setup,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",call,passed
        - [3]: "tests/test_web_observations.py::test_failed_producer_receipt_is_observed_without_becoming_a_pass",teardown,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",setup,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",call,passed
        - [3]: "tests/test_web_observations.py::test_cli_preserves_unicode_on_legacy_console",teardown,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",setup,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",call,passed
        - [3]: "tests/test_web_observations.py::test_source_inventory_hashes_bytes_without_claiming_route_binding",teardown,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",setup,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",call,passed
        - [3]: "tests/test_web_observations.py::test_documented_directory_cli_with_source_root",teardown,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",setup,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",call,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_dom_beyond_recursion_limit",teardown,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",setup,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",call,passed
        - [3]: "tests/test_accessible_iterative_walk.py::WalkTests::test_shuffled_trees_preorder_and_full_report_parity",teardown,passed
      plugins: []
    pip_check_exit: 0
platform: Linux-6.18.57-x86_64-with-glibc2.41
boundaries:
  venv_sizes: "regular-file logical bytes after install, before tests; excludes symlink targets"
  cache: "separate empty uv cache per sample, OS/CDN cache not controlled"
  shared_runtime: "Python executable, stdlib, source acquisition excluded"
  overlap: another repository installation may overlap final nano sample
  retries: 0
verification:
  full_suite:
    passed: 465
    skipped: 0
    require_lab_integration: true
    aoi_sha: 157c67ce8b6f49008ad1063f1727f433d7ce4ab3
    lab_sha: 81b1150d633d5c6aaedc893c951c8f584ba877e3
  output_parity:
    records: 15
    sha256: 60af60e6c2f643589fd88d2ad6f96e8c4bc40fb7809c820a47b58a12d5650f4a
    all_six_equal: true
    method: "For each sorted tests/cases/pages/*.json, call accessible_names.observe, emoji_observations.observe and heading_observations.observe with html and url; serialize rows (input path, observer module name, output) with json.dumps(sort_keys=True, ensure_ascii=False, allow_nan=False) plus newline."
  missing_oracle_exit: 2
  missing_integration_guard_exit: 1
  documented_no_sync_command_passed: 49
  lock_check_offline: true
  third_party_lock_records_unchanged: true
~~~
