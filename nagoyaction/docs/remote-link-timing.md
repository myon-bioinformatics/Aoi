# Remote link timing on identical input

Historical reference: [Aoi run 47048235235](https://github.com/myon-bioinformatics/Aoi/actions/runs/47048235235), remote step 163 s, checkout f643c5cf9ed36c1152d35032554f243ceca2d52a, CPython 3.15.2. Counts: ok=676, broken=0, unverified=0, not-checked=383, remote_unverified=0. These are links, not API calls.

After parent topology registration (#508) and canonical vendor checks, synchronize NagoyAction with Aoi's existing non-squash subtree procedure. Retain a clean historical worktree to compare the same files and same fixed remote SHA, not a changed Aoi HEAD. Use the same read-only authorization, Python, runner image and gh version.

```sh
git -C /path/to/Aoi worktree add --detach /tmp/aoi-links-baseline f643c5cf9ed36c1152d35032554f243ceca2d52a
python -S scripts/benchmark_remote_link_tree.py --root /tmp/aoi-links-baseline --baseline /tmp/aoi-links-baseline/nagoyaction/nagoyaction.py --candidate /path/to/updated/Aoi/nagoyaction/nagoyaction.py
```

The helper alternates cold runs, checks per-link outcome digests and records script/lock hashes, environment and elapsed time. JSON output differs from historical log format; both new variants use the same flags. Compare paired medians; 163 seconds is historical evidence, not a new paired result. No manual workflow dispatch or additional CI job. Warm reuse is tested separately with `with linkcheck.remote_tree_cache() as scope:` and `cache_scope=scope`. Keep one credential/host context; no shared Actions cache or cross-process receipts. Only complete fixed-commit observations are written to the private CCCC store; an independently retained receipt verifies SHA-256 and size. Partial or unavailable trees fall back to Contents; mutable refs and small scans do not fetch trees.

Candidate vendor copies must be reviewed using parent vendor_sync.inspect_source for each pin and LICENSE, then parent vendor_sync.py enroll and check. No global catalog promotion, no hand-editing Aoi's subtree, no third-party dependencies. This draft is not proof of completed canonical enrollment.
