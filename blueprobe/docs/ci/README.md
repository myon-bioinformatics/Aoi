# CI

The run definition is `.github/workflows/ci.yml`.

- **Aoi**: at run time, resolves main's SHA with `git ls-remote https://github.com/myon-bioinformatics/Aoi refs/heads/main`, checks the repository id on the public page, then checks out to `.test-deps/aoi`. The resolved SHA is left in the job summary. The ref can be overridden with `aoi_ref` in `workflow_dispatch`. Commit SHAs are not pinned in files.
- **Parent vendor dispatch**: removed. `vendor.lock.json` had no registered rows, so the lock and the `vendor-dispatch` job that verified it (`pilot/vendor_dispatch.py --manifest vendor.lock.json`) were both removed. The lock is back with one row, the parent's shared checks `vendor/fleet_check.py`; `tests/test_fleet.py` verifies its bytes offline (`check_lock`), so no dispatch job or parent checkout returns.
- **MAKIMONO**: checked out at main (like QueRyu); `verify-checkouts` prints the observed commit and the fixtures verify the import origins.
- **Source hashes**: if a floating source-hash check is added, it only reports on `pull_request` and fails on push to `main` and on `schedule`. Aoi's source hashes are not recorded.
- **JUnit XML**: `pytest -q --junitxml=reports/junit.xml`, artifact name `junit-py<python>`, retained 14 days. Aggregation is the org parent's `reusable-junit-identity.yml`.
- **🐺 Sentinel / 🎭 gate**: the suite step runs under Err-o-RoadRunner's `erroroadrunner.py run --timeout 180` (the exit code stays pytest's). It declares `finishes=timed_out == false` and `not_hung=hung == false` (required) and `keeps_talking=longest_silence_seconds < 60` (reported only); the next step gates them with NagoyAction's `role-report` (PythDRagoras judges each condition). Facts and the role report are kept as artifact `sentinel-py<python>` for 14 days, apart from `junit-py*`. The parent's shared action `.github/actions/sentinel` fetches the providers from main (sparse, under `.test-deps/sentinel/`), runs the gate and keeps the artifact.
- **lint**: ruff is not added. `python -m compileall` checks syntax only.
- **Runtime**: standard library only. No upper bounds on dependencies.
