# Optional locked localci self-test environment

`tools/localci-env` is an opt-in environment for the existing
`tests/test_localci.py` file. It installs the real pytest runner and its complete
locked dependency closure. The root `pyproject.toml` installs the stdlib-only CLI; this separate profile remains the opt-in pytest environment. It does not replace a dependency with a stub or
remove any tests. The full Aoi-integrated matrix and the existing Polars
real/minimal comparison stay unchanged.

## Run from this repository's root

Python 3.11 or later and uv are required. Use an explicit writable cache path if
uv's default cache is unavailable. The first sync may download packages from
PyPI; subsequent use can be offline once all required wheels are cached.

```sh
uv sync --project tools/localci-env --locked --python 3.12
PYTHONPATH="$PWD" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  uv run --project tools/localci-env --locked --no-sync python -m pytest \
  -q tests/test_localci.py
```

The three profile-contract tests (`test_localci_profile_*`, `test_localci_lock_*`)
sit at the end of `tests/test_localci.py`, after the self-test cases. Third-party plugin autoload is disabled
explicitly; the subprocess tests still load the plugin (`-p nagoyaction`) to check
seed substitution, disjoint sharding and complete coverage. This setting does
not disable built-in pytest assertions or fixtures.

This command runs pytest directly. It does **not** run `nagoyaction.py localci run
--self-tests`, which also resolves external references and runs workflow checks.
Git is required by the local temporary-repository tests. Tests mock external
network responses; no model, browser, Docker or production service is started.
The test command is not a security or egress sandbox.

## Measured comparison (2026-11-05)

- NagoyAction source: `fb92e04eeb70acf99f3aa3935bcff7d486f25b03`.
- Baseline dependency source: Aoi `301b6844b74ad5938b8d32aaa55d8478a9421e3b`,
  its exact `uv.lock`, default `dev` and `runtime` groups, `--no-install-project`.
  This is the complete third-party dependency environment, **not** an installed
  Aoi application or a measurement of its complete CI job.
- One Linux x86_64 host, CPython 3.12.15, uv 0.13.5; identical interpreter and
  the same repository and unchanged `tests/test_localci.py` in both arms.
- All five installed candidate distribution names and versions match the
  baseline. Colorama is a Windows-only lock record, not an installed Linux
  package.
- Both arms use `PYTHONPATH` set to the same source and
  `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`; `PYTEST_ADDOPTS` is unset.
- Three sequential pairs, alternating full/nano, nano/full, full/nano. All six
  executions have the same 39 ordered test identities and **39 passed, zero
  skipped/failed/errors**. The fixtures exercise local Git and child pytest.

Installed third-party distributions: **18 → 5**.
Virtual-environment regular-file apparent bytes, after tests:
**267,981,866 → 8,667,505** (about 96.8% smaller).
These are logical file lengths, counting each regular-file path, not filesystem
allocation or total disk savings. The Python interpreter symlinks, shared uv
cache, repository source and external dependencies are not included. uv may
hardlink cached files, so this is not a claim of physical storage reclaimed.

Test subprocess wall seconds (includes Python/pytest startup):

- Full: 1.713, 1.701, 1.656; median **1.701**.
- Nano: 1.873, 1.755, 1.684; median **1.755**.

There is **no measured speedup**. The value here is avoiding unused research
packages for this narrowly defined workload. These are three runs on a shared
host, not a statistical performance guarantee. Dependency preparation used a
partially warm shared cache and is not reported as a cold/warm install benchmark.

Exact inventories, test-source hash, each test identity/outcome and all six
sample timings are retained in the [historical measurement receipt](#historical-measurement-receipt).

## Reproduction and boundaries

For the baseline, check out the named Aoi commit separately and sync its lock
with the same Python, `uv sync --locked --no-install-project`, using an explicit
`UV_PROJECT_ENVIRONMENT` to avoid changing an existing environment. For the
candidate, sync `tools/localci-env` to a different environment. From this
NagoyAction checkout run each environment's absolute Python with:

```sh
PYTHONPATH="$PWD" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  /absolute/path/to/environment/bin/python -m pytest -q tests/test_localci.py \
  --junitxml=/absolute/path/to/unique-result.xml
```

Unset `PYTEST_ADDOPTS` in both arms. Compare JUnit classname/name pairs and
outcomes, including skips and failures, before interpreting timings. Retain all
samples, including failures. Do not use a reduced collection to claim a full
suite pass. Do not infer Windows/macOS or other Python-version compatibility
from this Linux/Python 3.12 measurement. The profile lock is cross-platform;
only this platform/interpreter combination was executed here.

The exact pytest pin matches the measured Aoi baseline. When refreshing it,
update the lock, profile-contract expectations and measurements together.
The application source, vendor locks, workflow files and default installation
behavior are unchanged. No hosted workflow was dispatched for this experiment.

## GitHub Actions resource probe

The existing Linux `local-ci` job records the `localci-budget` artifact. The
probe compares four fixed linkcheck shards (seed 7) at parallelism 1 and 2
with three interleaved repetitions per setting. It checks exact, complete
JUnit identities/outcomes against an independent unsharded run and requires
RSS availability on the Linux runner, but does not gate on timing. It records wall time,
CPU time, estimated joules of that CPU time (`nagoyaction.ci_energy_estimate`,
an estimate, not a power measurement), throughput, first dependency-sync duration, and sampled process
tree RSS including shared-page double counting; sampled maxima are not
cgroup or physical RAM high-water marks. The pinned `yourself.process_rss_snapshot()`
owns bounded visible-process PID/PPID/RSS observation and page-size conversion;
this probe owns descendant selection, sampling and maxima. Incomplete scans do
not contribute RSS values. Each run records sample counts, incomplete reasons
and per-entry error counts; unavailable observations remain unknown, not zero.
A complete scan describes visible entries read sequentially, not an atomic
snapshot or a guarantee that every host process is visible. The separate 128 MiB address-space
limit test is on a purpose-built child, not on production workloads or the
whole runner. Fault tests cover missing executable, missing cache binary,
malformed cache metadata, and a timed-out child; they do not attest integrity
of every cache hit. This experiment does not change production defaults or
require a deployment.

## Historical measurement receipt

The original 2026-11-05 result is retained here unchanged, not a fresh measurement. The [original JSON at its historical commit](https://github.com/myon-bioinformatics/NagoyAction/blob/cdfe07541e169e346eb558465a8ddde7077cbce6/docs/nano-localci-measurement.json) remains available for byte-level provenance.

~~~toon
baseline_aoi_commit: 301b6844b74ad5938b8d32aaa55d8478a9421e3b
nagoyaction_commit: fb92e04eeb70acf99f3aa3935bcff7d486f25b03
python: Python 3.12.15
inventory:
  full:
    distributions[18]:
      - [2]: Markdown,3.11.2
      - [2]: Pygments,2.21.0
      - [2]: anyio,4.15.1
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
      - [2]: typing_extensions,4.16.0
    regular_file_apparent_bytes: 267981866
  nano:
    distributions[5]:
      - [2]: Pygments,2.21.0
      - [2]: iniconfig,2.3.1
      - [2]: packaging,"26.3"
      - [2]: pluggy,1.7.0
      - [2]: pytest,9.1.1
    regular_file_apparent_bytes: 8667505
samples[6]:
  - sample: 1
    mode: full
    returncode: 0
    wall_seconds: 1.7128616329991928
    cases[39]{id,outcome}:
      "tests.test_localci::test_shards_cover_each_check_once_and_stay_balanced",passed
      "tests.test_localci::test_empty_shards_when_repeat_exceeds_checks",passed
      "tests.test_localci::test_round_seed_is_stable_and_distinct",passed
      "tests.test_localci::test_substitute_keeps_the_fixed_value_until_a_round_seed_is_active",passed
      "tests.test_localci::test_sha_shape_survives_substitution",passed
      "tests.test_localci::test_fail_fast_reports_round_shard_and_seed",passed
      "tests.test_localci::test_keep_going_finishes_every_round",passed
      "tests.test_localci::test_parse_uses_skips_local_docker_and_comments",passed
      "tests.test_localci::test_classify_pin",passed
      "tests.test_localci::test_pin_check_reports_outdated_unless_strict_and_rejects_a_random_probe",passed
      "tests.test_localci::test_pin_without_a_release_is_not_a_strict_failure",passed
      "tests.test_localci::test_known_sources_and_vendor_lock",passed
      "tests.test_localci::test_resolve_checks_repository_id_and_ref_forms",passed
      "tests.test_localci::test_ls_remote_prefers_peeled_tag_and_rejects_a_mismatch",passed
      "tests.test_localci::test_env_file_github_output_and_provenance",passed
      "tests.test_localci::test_checksum_and_actionlint_cache",passed
      "tests.test_localci::test_github_actions_fails_closed_without_go",passed
      "tests.test_localci::test_local_go_fallback_uses_the_resolved_tag",passed
      "tests.test_localci::test_run_records_actionlint_next_to_resolved_shas",passed
      "tests.test_localci::test_refs_env_collapses_an_existing_file_of_duplicates",passed
      "tests.test_localci::test_refs_env_rewrite_is_atomic",passed
      "tests.test_localci::test_run_local_refs_env_stays_one_line_per_key",passed
      "tests.test_localci::test_parse_collect_only_and_collection",passed
      "tests.test_localci::test_workflow_delegates_resolution_and_follows_parent_uses_style",passed
      "tests.test_localci::test_polars_comparison_keeps_real_oracle_without_unused_dependencies",passed
      "tests.test_localci::test_dependabot_matches_the_parent_github_actions_schedule",passed
      "tests.test_localci::test_pytest_plugin_shards_are_disjoint_and_cover_every_test",passed
      "tests.test_localci::test_pytest_plugin_monkeypatches_substitute",passed
      "tests.test_localci::test_run_local_is_fail_fast_and_prints_the_master_seed",passed
      "tests.test_localci::test_checkout_aoi_fails_when_head_differs",passed
      "tests.test_localci::test_checkout_aoi_matches_a_local_origin",passed
      "tests.test_localci::test_overlay_matches_the_committed_tree_only",passed
      "tests.test_localci::test_self_tests_do_not_fetch_aoi",passed
      "tests.test_localci::test_full_suite_checks_out_the_resolved_sha",passed
      "tests.test_localci::test_aoi_collection_failure_is_an_error",passed
      "tests.test_localci::test_session_reuses_the_checked_out_sha",passed
      "tests.test_localci::test_pytest_shard_runs_as_one_batch_and_stops",passed
      "tests.test_localci::test_pytest_batch_names_the_failed_node",passed
      "tests.test_localci::test_round_seed_is_applied_per_node",passed
  - sample: 1
    mode: nano
    returncode: 0
    wall_seconds: 1.8734774330005166
    cases[39]{id,outcome}:
      "tests.test_localci::test_shards_cover_each_check_once_and_stay_balanced",passed
      "tests.test_localci::test_empty_shards_when_repeat_exceeds_checks",passed
      "tests.test_localci::test_round_seed_is_stable_and_distinct",passed
      "tests.test_localci::test_substitute_keeps_the_fixed_value_until_a_round_seed_is_active",passed
      "tests.test_localci::test_sha_shape_survives_substitution",passed
      "tests.test_localci::test_fail_fast_reports_round_shard_and_seed",passed
      "tests.test_localci::test_keep_going_finishes_every_round",passed
      "tests.test_localci::test_parse_uses_skips_local_docker_and_comments",passed
      "tests.test_localci::test_classify_pin",passed
      "tests.test_localci::test_pin_check_reports_outdated_unless_strict_and_rejects_a_random_probe",passed
      "tests.test_localci::test_pin_without_a_release_is_not_a_strict_failure",passed
      "tests.test_localci::test_known_sources_and_vendor_lock",passed
      "tests.test_localci::test_resolve_checks_repository_id_and_ref_forms",passed
      "tests.test_localci::test_ls_remote_prefers_peeled_tag_and_rejects_a_mismatch",passed
      "tests.test_localci::test_env_file_github_output_and_provenance",passed
      "tests.test_localci::test_checksum_and_actionlint_cache",passed
      "tests.test_localci::test_github_actions_fails_closed_without_go",passed
      "tests.test_localci::test_local_go_fallback_uses_the_resolved_tag",passed
      "tests.test_localci::test_run_records_actionlint_next_to_resolved_shas",passed
      "tests.test_localci::test_refs_env_collapses_an_existing_file_of_duplicates",passed
      "tests.test_localci::test_refs_env_rewrite_is_atomic",passed
      "tests.test_localci::test_run_local_refs_env_stays_one_line_per_key",passed
      "tests.test_localci::test_parse_collect_only_and_collection",passed
      "tests.test_localci::test_workflow_delegates_resolution_and_follows_parent_uses_style",passed
      "tests.test_localci::test_polars_comparison_keeps_real_oracle_without_unused_dependencies",passed
      "tests.test_localci::test_dependabot_matches_the_parent_github_actions_schedule",passed
      "tests.test_localci::test_pytest_plugin_shards_are_disjoint_and_cover_every_test",passed
      "tests.test_localci::test_pytest_plugin_monkeypatches_substitute",passed
      "tests.test_localci::test_run_local_is_fail_fast_and_prints_the_master_seed",passed
      "tests.test_localci::test_checkout_aoi_fails_when_head_differs",passed
      "tests.test_localci::test_checkout_aoi_matches_a_local_origin",passed
      "tests.test_localci::test_overlay_matches_the_committed_tree_only",passed
      "tests.test_localci::test_self_tests_do_not_fetch_aoi",passed
      "tests.test_localci::test_full_suite_checks_out_the_resolved_sha",passed
      "tests.test_localci::test_aoi_collection_failure_is_an_error",passed
      "tests.test_localci::test_session_reuses_the_checked_out_sha",passed
      "tests.test_localci::test_pytest_shard_runs_as_one_batch_and_stops",passed
      "tests.test_localci::test_pytest_batch_names_the_failed_node",passed
      "tests.test_localci::test_round_seed_is_applied_per_node",passed
  - sample: 2
    mode: nano
    returncode: 0
    wall_seconds: 1.7547554690008837
    cases[39]{id,outcome}:
      "tests.test_localci::test_shards_cover_each_check_once_and_stay_balanced",passed
      "tests.test_localci::test_empty_shards_when_repeat_exceeds_checks",passed
      "tests.test_localci::test_round_seed_is_stable_and_distinct",passed
      "tests.test_localci::test_substitute_keeps_the_fixed_value_until_a_round_seed_is_active",passed
      "tests.test_localci::test_sha_shape_survives_substitution",passed
      "tests.test_localci::test_fail_fast_reports_round_shard_and_seed",passed
      "tests.test_localci::test_keep_going_finishes_every_round",passed
      "tests.test_localci::test_parse_uses_skips_local_docker_and_comments",passed
      "tests.test_localci::test_classify_pin",passed
      "tests.test_localci::test_pin_check_reports_outdated_unless_strict_and_rejects_a_random_probe",passed
      "tests.test_localci::test_pin_without_a_release_is_not_a_strict_failure",passed
      "tests.test_localci::test_known_sources_and_vendor_lock",passed
      "tests.test_localci::test_resolve_checks_repository_id_and_ref_forms",passed
      "tests.test_localci::test_ls_remote_prefers_peeled_tag_and_rejects_a_mismatch",passed
      "tests.test_localci::test_env_file_github_output_and_provenance",passed
      "tests.test_localci::test_checksum_and_actionlint_cache",passed
      "tests.test_localci::test_github_actions_fails_closed_without_go",passed
      "tests.test_localci::test_local_go_fallback_uses_the_resolved_tag",passed
      "tests.test_localci::test_run_records_actionlint_next_to_resolved_shas",passed
      "tests.test_localci::test_refs_env_collapses_an_existing_file_of_duplicates",passed
      "tests.test_localci::test_refs_env_rewrite_is_atomic",passed
      "tests.test_localci::test_run_local_refs_env_stays_one_line_per_key",passed
      "tests.test_localci::test_parse_collect_only_and_collection",passed
      "tests.test_localci::test_workflow_delegates_resolution_and_follows_parent_uses_style",passed
      "tests.test_localci::test_polars_comparison_keeps_real_oracle_without_unused_dependencies",passed
      "tests.test_localci::test_dependabot_matches_the_parent_github_actions_schedule",passed
      "tests.test_localci::test_pytest_plugin_shards_are_disjoint_and_cover_every_test",passed
      "tests.test_localci::test_pytest_plugin_monkeypatches_substitute",passed
      "tests.test_localci::test_run_local_is_fail_fast_and_prints_the_master_seed",passed
      "tests.test_localci::test_checkout_aoi_fails_when_head_differs",passed
      "tests.test_localci::test_checkout_aoi_matches_a_local_origin",passed
      "tests.test_localci::test_overlay_matches_the_committed_tree_only",passed
      "tests.test_localci::test_self_tests_do_not_fetch_aoi",passed
      "tests.test_localci::test_full_suite_checks_out_the_resolved_sha",passed
      "tests.test_localci::test_aoi_collection_failure_is_an_error",passed
      "tests.test_localci::test_session_reuses_the_checked_out_sha",passed
      "tests.test_localci::test_pytest_shard_runs_as_one_batch_and_stops",passed
      "tests.test_localci::test_pytest_batch_names_the_failed_node",passed
      "tests.test_localci::test_round_seed_is_applied_per_node",passed
  - sample: 2
    mode: full
    returncode: 0
    wall_seconds: 1.700684674000513
    cases[39]{id,outcome}:
      "tests.test_localci::test_shards_cover_each_check_once_and_stay_balanced",passed
      "tests.test_localci::test_empty_shards_when_repeat_exceeds_checks",passed
      "tests.test_localci::test_round_seed_is_stable_and_distinct",passed
      "tests.test_localci::test_substitute_keeps_the_fixed_value_until_a_round_seed_is_active",passed
      "tests.test_localci::test_sha_shape_survives_substitution",passed
      "tests.test_localci::test_fail_fast_reports_round_shard_and_seed",passed
      "tests.test_localci::test_keep_going_finishes_every_round",passed
      "tests.test_localci::test_parse_uses_skips_local_docker_and_comments",passed
      "tests.test_localci::test_classify_pin",passed
      "tests.test_localci::test_pin_check_reports_outdated_unless_strict_and_rejects_a_random_probe",passed
      "tests.test_localci::test_pin_without_a_release_is_not_a_strict_failure",passed
      "tests.test_localci::test_known_sources_and_vendor_lock",passed
      "tests.test_localci::test_resolve_checks_repository_id_and_ref_forms",passed
      "tests.test_localci::test_ls_remote_prefers_peeled_tag_and_rejects_a_mismatch",passed
      "tests.test_localci::test_env_file_github_output_and_provenance",passed
      "tests.test_localci::test_checksum_and_actionlint_cache",passed
      "tests.test_localci::test_github_actions_fails_closed_without_go",passed
      "tests.test_localci::test_local_go_fallback_uses_the_resolved_tag",passed
      "tests.test_localci::test_run_records_actionlint_next_to_resolved_shas",passed
      "tests.test_localci::test_refs_env_collapses_an_existing_file_of_duplicates",passed
      "tests.test_localci::test_refs_env_rewrite_is_atomic",passed
      "tests.test_localci::test_run_local_refs_env_stays_one_line_per_key",passed
      "tests.test_localci::test_parse_collect_only_and_collection",passed
      "tests.test_localci::test_workflow_delegates_resolution_and_follows_parent_uses_style",passed
      "tests.test_localci::test_polars_comparison_keeps_real_oracle_without_unused_dependencies",passed
      "tests.test_localci::test_dependabot_matches_the_parent_github_actions_schedule",passed
      "tests.test_localci::test_pytest_plugin_shards_are_disjoint_and_cover_every_test",passed
      "tests.test_localci::test_pytest_plugin_monkeypatches_substitute",passed
      "tests.test_localci::test_run_local_is_fail_fast_and_prints_the_master_seed",passed
      "tests.test_localci::test_checkout_aoi_fails_when_head_differs",passed
      "tests.test_localci::test_checkout_aoi_matches_a_local_origin",passed
      "tests.test_localci::test_overlay_matches_the_committed_tree_only",passed
      "tests.test_localci::test_self_tests_do_not_fetch_aoi",passed
      "tests.test_localci::test_full_suite_checks_out_the_resolved_sha",passed
      "tests.test_localci::test_aoi_collection_failure_is_an_error",passed
      "tests.test_localci::test_session_reuses_the_checked_out_sha",passed
      "tests.test_localci::test_pytest_shard_runs_as_one_batch_and_stops",passed
      "tests.test_localci::test_pytest_batch_names_the_failed_node",passed
      "tests.test_localci::test_round_seed_is_applied_per_node",passed
  - sample: 3
    mode: full
    returncode: 0
    wall_seconds: 1.6563195919989084
    cases[39]{id,outcome}:
      "tests.test_localci::test_shards_cover_each_check_once_and_stay_balanced",passed
      "tests.test_localci::test_empty_shards_when_repeat_exceeds_checks",passed
      "tests.test_localci::test_round_seed_is_stable_and_distinct",passed
      "tests.test_localci::test_substitute_keeps_the_fixed_value_until_a_round_seed_is_active",passed
      "tests.test_localci::test_sha_shape_survives_substitution",passed
      "tests.test_localci::test_fail_fast_reports_round_shard_and_seed",passed
      "tests.test_localci::test_keep_going_finishes_every_round",passed
      "tests.test_localci::test_parse_uses_skips_local_docker_and_comments",passed
      "tests.test_localci::test_classify_pin",passed
      "tests.test_localci::test_pin_check_reports_outdated_unless_strict_and_rejects_a_random_probe",passed
      "tests.test_localci::test_pin_without_a_release_is_not_a_strict_failure",passed
      "tests.test_localci::test_known_sources_and_vendor_lock",passed
      "tests.test_localci::test_resolve_checks_repository_id_and_ref_forms",passed
      "tests.test_localci::test_ls_remote_prefers_peeled_tag_and_rejects_a_mismatch",passed
      "tests.test_localci::test_env_file_github_output_and_provenance",passed
      "tests.test_localci::test_checksum_and_actionlint_cache",passed
      "tests.test_localci::test_github_actions_fails_closed_without_go",passed
      "tests.test_localci::test_local_go_fallback_uses_the_resolved_tag",passed
      "tests.test_localci::test_run_records_actionlint_next_to_resolved_shas",passed
      "tests.test_localci::test_refs_env_collapses_an_existing_file_of_duplicates",passed
      "tests.test_localci::test_refs_env_rewrite_is_atomic",passed
      "tests.test_localci::test_run_local_refs_env_stays_one_line_per_key",passed
      "tests.test_localci::test_parse_collect_only_and_collection",passed
      "tests.test_localci::test_workflow_delegates_resolution_and_follows_parent_uses_style",passed
      "tests.test_localci::test_polars_comparison_keeps_real_oracle_without_unused_dependencies",passed
      "tests.test_localci::test_dependabot_matches_the_parent_github_actions_schedule",passed
      "tests.test_localci::test_pytest_plugin_shards_are_disjoint_and_cover_every_test",passed
      "tests.test_localci::test_pytest_plugin_monkeypatches_substitute",passed
      "tests.test_localci::test_run_local_is_fail_fast_and_prints_the_master_seed",passed
      "tests.test_localci::test_checkout_aoi_fails_when_head_differs",passed
      "tests.test_localci::test_checkout_aoi_matches_a_local_origin",passed
      "tests.test_localci::test_overlay_matches_the_committed_tree_only",passed
      "tests.test_localci::test_self_tests_do_not_fetch_aoi",passed
      "tests.test_localci::test_full_suite_checks_out_the_resolved_sha",passed
      "tests.test_localci::test_aoi_collection_failure_is_an_error",passed
      "tests.test_localci::test_session_reuses_the_checked_out_sha",passed
      "tests.test_localci::test_pytest_shard_runs_as_one_batch_and_stops",passed
      "tests.test_localci::test_pytest_batch_names_the_failed_node",passed
      "tests.test_localci::test_round_seed_is_applied_per_node",passed
  - sample: 3
    mode: nano
    returncode: 0
    wall_seconds: 1.6838549910007714
    cases[39]{id,outcome}:
      "tests.test_localci::test_shards_cover_each_check_once_and_stay_balanced",passed
      "tests.test_localci::test_empty_shards_when_repeat_exceeds_checks",passed
      "tests.test_localci::test_round_seed_is_stable_and_distinct",passed
      "tests.test_localci::test_substitute_keeps_the_fixed_value_until_a_round_seed_is_active",passed
      "tests.test_localci::test_sha_shape_survives_substitution",passed
      "tests.test_localci::test_fail_fast_reports_round_shard_and_seed",passed
      "tests.test_localci::test_keep_going_finishes_every_round",passed
      "tests.test_localci::test_parse_uses_skips_local_docker_and_comments",passed
      "tests.test_localci::test_classify_pin",passed
      "tests.test_localci::test_pin_check_reports_outdated_unless_strict_and_rejects_a_random_probe",passed
      "tests.test_localci::test_pin_without_a_release_is_not_a_strict_failure",passed
      "tests.test_localci::test_known_sources_and_vendor_lock",passed
      "tests.test_localci::test_resolve_checks_repository_id_and_ref_forms",passed
      "tests.test_localci::test_ls_remote_prefers_peeled_tag_and_rejects_a_mismatch",passed
      "tests.test_localci::test_env_file_github_output_and_provenance",passed
      "tests.test_localci::test_checksum_and_actionlint_cache",passed
      "tests.test_localci::test_github_actions_fails_closed_without_go",passed
      "tests.test_localci::test_local_go_fallback_uses_the_resolved_tag",passed
      "tests.test_localci::test_run_records_actionlint_next_to_resolved_shas",passed
      "tests.test_localci::test_refs_env_collapses_an_existing_file_of_duplicates",passed
      "tests.test_localci::test_refs_env_rewrite_is_atomic",passed
      "tests.test_localci::test_run_local_refs_env_stays_one_line_per_key",passed
      "tests.test_localci::test_parse_collect_only_and_collection",passed
      "tests.test_localci::test_workflow_delegates_resolution_and_follows_parent_uses_style",passed
      "tests.test_localci::test_polars_comparison_keeps_real_oracle_without_unused_dependencies",passed
      "tests.test_localci::test_dependabot_matches_the_parent_github_actions_schedule",passed
      "tests.test_localci::test_pytest_plugin_shards_are_disjoint_and_cover_every_test",passed
      "tests.test_localci::test_pytest_plugin_monkeypatches_substitute",passed
      "tests.test_localci::test_run_local_is_fail_fast_and_prints_the_master_seed",passed
      "tests.test_localci::test_checkout_aoi_fails_when_head_differs",passed
      "tests.test_localci::test_checkout_aoi_matches_a_local_origin",passed
      "tests.test_localci::test_overlay_matches_the_committed_tree_only",passed
      "tests.test_localci::test_self_tests_do_not_fetch_aoi",passed
      "tests.test_localci::test_full_suite_checks_out_the_resolved_sha",passed
      "tests.test_localci::test_aoi_collection_failure_is_an_error",passed
      "tests.test_localci::test_session_reuses_the_checked_out_sha",passed
      "tests.test_localci::test_pytest_shard_runs_as_one_batch_and_stops",passed
      "tests.test_localci::test_pytest_batch_names_the_failed_node",passed
      "tests.test_localci::test_round_seed_is_applied_per_node",passed
test_source_sha256: 929dbf703cd35158abacb8b8ea1d42a4d73d206f55f7e26068f8c7bfcc1f3e3f
scope: Existing tests/test_localci.py only; not all NagoyAction or Aoi tests
conditions:
  platform: Linux x86_64
  uv: 0.13.5
  python: CPython 3.12.15
  baseline: "Aoi locked default dev/runtime third-party dependencies, --no-install-project"
  plugins: PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 in both environments; localci_pytest explicitly loaded by unchanged subprocess tests
  installation: "Shared pre-existing uv cache, not a cold install benchmark"
  capacity: "Logical regular-file apparent bytes after workload; excludes interpreter symlinks, cache, source, and filesystem allocation; hardlinked files counted per pathname"
source_sha256:
  "aoi159-ci-20261104/pyproject.toml": 7f4033fcce6e113fcdf0eb74962f4ec9bc7083f83831ff171977eced550e2495
  "aoi159-ci-20261104/uv.lock": c7b36d70d9ae8f47dfbd77570c3901f6d14114eefa9430e1a624b46343f8a73d
  "nano-nagoyaction-20261105/tools/localci-env/pyproject.toml": 72cccd8f4f25efa47da1be2bd94c7fd2dcf977369406db783d3adefec6c10049
  "nano-nagoyaction-20261105/tools/localci-env/uv.lock": 7c03b22b922b994bb5122e35644a5fcb98d72ca96829b9a93e55cf5cc04aa55b
retained_lock_artifacts_match_baseline: true
~~~
