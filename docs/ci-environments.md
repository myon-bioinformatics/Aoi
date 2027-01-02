# Measured CI environment profiles

These are independent opt-in environments. Each keeps its original commands, limits and historical TOON receipt.

## Optional locked localci self-test environment

`tools/localci-env` is an opt-in environment for the existing
`tests/test_localci.py` file. It installs the real pytest runner and its complete
locked dependency closure. The root `pyproject.toml` installs the stdlib-only CLI; this separate profile remains the opt-in pytest environment. It does not replace a dependency with a stub or
remove any tests. The full Aoi-integrated matrix and the existing Polars
real/minimal comparison stay unchanged.

### Run from this repository's root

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

### Measured comparison (2026-11-05)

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
sample timings are retained in the [historical measurement receipt](#localci-historical-measurement-receipt).

### Reproduction and boundaries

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

### GitHub Actions resource probe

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

### Localci historical measurement receipt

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

---

## Smaller dependencies for the existing Polars comparison job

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

### Commands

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

### Local comparison, 2026-11-04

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
[the historical measurement receipt](#polars-historical-measurement-receipt).

### Final local validation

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

### Measurement limits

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

### Polars historical measurement receipt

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
