"""🌐 Fleet contracts through the parent's shared checks (vendor/fleet_check.py): vendor lock, parent pins, and frozen measurement evidence.
共通の処理は親の fleet_check.py が持ち、ここには BlueProbe 固有の期待値（pin・メッセージ）だけを置く。
"""
import sys
import unittest
import re
import json
from pathlib import Path


from probelib import load_cli_args


# Aoi は子を subtree で並べて 1 回の pytest で回すので、`from vendor import …` は子同士でぶつかる。ファイルパスで読む。
fleet = load_cli_args().load_vendored("blueprobe_fleet_check", Path(__file__).resolve().parents[1] / "vendor/fleet_check.py")

ROOT = fleet.repo_root(__file__)
PARENT_WORKFLOW_PIN = "main"  # 🔁 own sources follow main (2026-11-28)
ACCEPTED = {
    "vendor/cli_args.py",
    "vendor/fleet_check.py",
    "AGENTS.md",  # 📜 the parent's canonical template
    "vendor/xprobe.py",
    "tests/cases/emoji_corpus.txt",  # xprobe's emoji corpus fixture
    "vendor/ironlib/json_structure.py",  # 📜 Ironmate's JSON/TOON reader and writer
    *(f"vendor/toon_format/{name}" for name in ("__init__.py", "_api.py", "_decoder.py", "_encoder.py", "_errors.py",
                                                 "_text.py", "LICENSE")),  # 📜 its pinned codec
}  # Locked destinations; own sources follow main.
ACTION_PINS = {
    "actions/setup-node": "8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0",
    "astral-sh/setup-uv": "36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2",
    "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1",
    "actions/upload-artifact": "cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2",
}


def _workflow_text():
    return (ROOT / ".github/workflows" / "ci.yml").read_text(encoding="utf-8")


# ==== vendor lock: 親の fleet_check

def test_vendor_lock_matches_checked_in_bytes_and_accepted_commits():
    rows = fleet.check_lock(ROOT)
    assert set(rows) == set(ACCEPTED)
    row = rows["vendor/fleet_check.py"]
    assert (row["repository"], row["source"]) == (fleet.PARENT, "tools/fleet_check.py")
    row = rows["vendor/xprobe.py"]
    assert (row["repository"], row["source"]) == ("myon-bioinformatics/xprobe", "xprobe.py")
    assert row["ref"] == "main"  # 🔁 own sources follow main
    row = rows["vendor/ironlib/json_structure.py"]
    assert (row["repository"], row["source"], row["ref"]) == ("myon-bioinformatics/Ironmate", "ironlib/json_structure.py", "main")
    assert {rows[d]["commit"] for d in rows if d.startswith("vendor/toon_format/")} == {"536a508d486847cb01ec1869cf21d1f7556b0db0"}

def test_every_vendor_locked_destination_is_text_pinned():
    # 🪟 A Windows checkout must not CRLF-rewrite a digest-pinned vendor copy:
    # every vendor.lock.json destination is covered by a `-text` rule in
    # .gitattributes, the ones outside vendor/ included.
    import fnmatch
    rules = [line.split() for line in (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.startswith("#")]
    patterns = [pattern for pattern, *attrs in rules if "-text" in attrs]
    destinations = [entry["destination"] for entry in
                    json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"]]
    uncovered = [path for path in destinations
                 if not any(fnmatch.fnmatch(path, pattern)
                            or fnmatch.fnmatch(path, pattern.removesuffix("/**") + "/*")
                            for pattern in patterns)]
    assert uncovered == [], uncovered


# ==== parent pins: local rollout contract; adopted vendor locks are deliberately independent

def test_parent_workflow_references_use_reviewed_rollout_commit():
    refs = fleet.parent_refs(ROOT)  # mutable and shortened references are captured too
    assert refs, "shared parent references must remain observable"
    assert set(refs) == {PARENT_WORKFLOW_PIN}, refs
    # 親を checkout して lock を照合するジョブは持たない（lock はこのテストがオフラインで照合する）。
    workflows = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / ".github/workflows").glob("*.y*ml")))
    assert not re.search(r"repository:\s*['\"]?" + re.escape(fleet.PARENT) + r"['\"]?\s*$", workflows, re.M)


def test_no_vendor_dispatch_job_remains():
    text = _workflow_text()
    assert "vendor-dispatch" not in text
    assert "vendor_dispatch.py" not in text
    assert "vendor.lock.json" not in text
    assert "--record" not in text
    assert "vendor_sync.py" not in text
    assert "python -S" not in text
    assert "uv sync" not in text
    assert "matrix.python == '3.x'" not in text
    assert 'uv run --locked --python "${{ matrix.python }}" pytest' in text
    assert "pytest" in text
    assert "actions/setup-python" not in text
    job = fleet.workflow_job(ROOT, "test")
    assert "--require-blueprobe-lab-integration" in job
    assert "AOI_LAB_SOURCE_ROOT: ${{ github.workspace }}/.test-deps/lab" in job
    assert "repository: myon-bioinformatics/MAKIMONO\n          ref: 8e929d953126378b6400f991f6281a03b1c4b7d6" in job
    assert ".test-deps/lab/src" not in job
    assert "QUERYU_ROOT: ${{ github.workspace }}/.test-deps/queryu" in job
    assert "AOI_ROOT: ${{ github.workspace }}/.test-deps/aoi" in job
    collector = fleet.workflow_job(ROOT, "failure-identity")
    assert "needs: [resolve-vendor, test, actionlint, python-result-parity, follow-main]" in collector
    assert "producer-failed: ${{ contains(needs.*.result, 'failure') }}" in collector
    assert "artifact-pattern: junit-py*" in collector  # 追従候補の JUnit（junit-follow-main-*）は製品の報告に混ぜない
    follow = fleet.workflow_job(ROOT, "follow-main")
    assert "junit-report: true" in follow
    assert '--junitxml="$RUNNER_TEMP/follow-main-junit.xml"' in follow
    candidate = fleet.workflow_job(ROOT, "follow-main-failure-identity")
    assert "needs: [follow-main]" in candidate
    assert "producer-failed: ${{ contains(needs.*.result, 'failure') }}" in candidate
    assert "junit-follow-main-{0}/follow-main-junit.xml" in candidate
    assert "commit-sha: ${{ needs.follow-main.outputs.tested-commit-sha }}" in candidate


def _assert_sentinel_gate(job):
    # 🐺 Err-o-RoadRunner watches each version's one suite run; 🎭 NagoyAction gates the declared propositions on its observation.
    # The wiring itself (fetch → exact command → gate) is the parent's fleet_check.sentinel_gate; here: this lane's values.
    deps = ".test-deps/sentinel"
    suite = 'uv run --locked --python "${{ matrix.python }}" pytest -q --require-blueprobe-lab-integration --junitxml=reports/junit.xml'
    wired = fleet.sentinel_gate(job, suite, timeout=180, silence=60, deps=deps, observation="reports/sentinel",
                                junit="reports/junit.xml", runner="python")  # default --exit-mode child: the exit code is pytest's
    steps = job.split("\n      - ")
    run = steps.index(wired["run"])
    # 🧩 The parent's shared action fetches the five providers from main, runs role-report and keeps the observation
    # (its contents are pinned by the parent's tests); here: once, unconditional, before the suite, gated right after it.
    shared = "        uses: myon-bioinformatics/myon-bioinformatics/.github/actions/sentinel@main"
    assert [step for step in steps[:run] if shared in step] == [wired["fetch"]] and steps[run + 1] == wired["gate"]
    assert "if:" not in wired["fetch"] and "continue-on-error" not in wired["fetch"]
    assert job.count(shared) == 2 and f"path: {deps}/" not in job  # no provider is fetched beside the shared action
    raw = steps[run + 2]
    assert raw.startswith("name: Preserve JUnit report\n        if: always()\n") and "          path: reports/junit.xml\n" in raw


def test_suite_runs_under_the_sentinel_and_its_propositions_gate_the_job():
    job = fleet.workflow_job(ROOT, "test")
    _assert_sentinel_gate(job)
    assert ".test-deps/" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "timeout-minutes: 10" in job
    gate_if = ("      - name: Gate and preserve the suite observation\n"
               "        if: ${{ !cancelled() && hashFiles('reports/sentinel/sentinel-facts.json') != '' }}")
    fetch = "          stage: fetch\n          path: .test-deps/sentinel\n"
    for old, new in (
            (' --require "not_hung=hung == false"', ""),
            ("run --timeout 180 --summary", "run --timeout 180 --summary --exit-mode signal"),
            (gate_if, gate_if + "\n        continue-on-error: true"),
            (gate_if, gate_if.replace("!cancelled() && ", "")),
            ("observation: reports/sentinel\n", "observation: reports/other\n"),
            ("artifact: sentinel-py${{ matrix.python }}", "artifact: junit-py-sentinel-${{ matrix.python }}"),
            ("/py${{ matrix.python }}\n          artifact:", "\n          artifact:"),
            (fetch, "          stage: fetch\n          path: .test-deps/other\n"),
            ("      - name: Fetch the sentinel and its gate providers\n", "      - name: Fetch the sentinel and its gate providers\n        if: runner.os == 'Linux'\n"),
            (fetch, fetch.replace("stage: fetch", "stage: gate")),
            ("--junitxml=reports/junit.xml\n      # 🎭", "--junitxml=reports/junit.xml || true\n      # 🎭"),
            ("actions/sentinel@main\n        with:\n          stage: gate", "actions/sentinel@v1\n        with:\n          stage: gate"),
            ("actions/sentinel@main\n        with:\n          stage: fetch", "actions/sentinel@v1\n        with:\n          stage: fetch")):
        mutated = job.replace(old, new)
        assert mutated != job, old
        try:
            _assert_sentinel_gate(mutated)
        except (AssertionError, StopIteration):
            continue
        raise AssertionError(f"contract did not notice: {new or old}")


def test_actions_use_reviewed_full_shas_and_version_comments():
    assert fleet.check_actions(ROOT, ACTION_PINS)  # 全 uses: が 40 桁 SHA + 版コメント、かつレビュー済みの pin


def _managed_retired_benchmarks(root):
    cli = load_cli_args()
    result = cli.run_command(
        cli.Command(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "."]),
        cwd=root, check=True,
    )
    return [name for name in result.stdout.split("\0") if Path(name).name == "benchmark_accessible_walk.py"]


def test_retired_benchmark_scan_excludes_dependency_checkouts_but_detects_moved_sources(tmp_path):
    cli = load_cli_args()
    cli.run_command(cli.Command(["git", "init", "-q"]), cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".test-deps/\n", encoding="utf-8")
    external = tmp_path / ".test-deps/aoi/blueprobe/scripts/benchmark_accessible_walk.py"
    external.parent.mkdir(parents=True)
    external.touch()
    assert _managed_retired_benchmarks(tmp_path) == []
    moved = tmp_path / "tools/benchmark_accessible_walk.py"
    moved.parent.mkdir()
    moved.touch()
    assert _managed_retired_benchmarks(tmp_path) == ["tools/benchmark_accessible_walk.py"]


# Historical benchmark evidence is data, not an executable alternative walker.
def test_accessible_walk_evidence_is_retained_without_old_benchmark():
    """Keep the complete historical receipt immutable; functional tests exercise current code."""
    import hashlib

    assert not _managed_retired_benchmarks(ROOT)
    assert not (ROOT / "docs/accessible-walk.md").exists()
    assert not (ROOT / "docs/accessible-walk-measurement.json").exists()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    _, heading, rest = readme.partition("#### Accessible walk measurement (TOON)\n")
    assert heading
    _, opening, rest = rest.partition("\n```toon\n")
    evidence, closing, _ = rest.partition("\n```\n")
    assert opening and closing
    assert hashlib.sha256(evidence.encode("utf-8")).hexdigest() == (
        "fb99cd7dd04b556e10ef95247d8339f8758b7cdb15a1a408250a4fa3fce247bb"
    )


# 🧰 Scripts: 📝 each one describes itself and ⌨️ one that reads sys.argv declares its arguments (argparse /
# cli_args). Read with ast, never run; the portfolio's script catalog reads the same facts.

class ScriptsDescribeThemselves(unittest.TestCase):
    def test_every_script_has_a_description_and_declared_arguments(self):
        fleet.check_scripts(fleet.repo_root(__file__))

    def test_pull_request_ci_stays_quick(self):
        # ⏱ push limited to branches, superseded PR runs cancelled, every job timed (fleet_check.check_ci)
        fleet.check_ci(fleet.repo_root(__file__))

    def test_root_scripts_import_only_the_standard_library(self):
        fleet.check_imports(fleet.repo_root(__file__), "*.py")

    def test_no_top_level_vendor_package_imports(self):
        assert fleet.check_no_vendor_package_imports(ROOT) == []


def test_ci_checkout_verification_preserves_raw_git_bytes(tmp_path, monkeypatch):
    import pytest
    import subprocess

    cli = load_cli_args()
    helper = cli.load_vendored("blueprobe_ci_checks_test", ROOT / "scripts/ci_checks.py")
    root = tmp_path / "workspace"
    sha = "a" * 40
    data = b"\xff\x00line\r\n"
    source = root / ".test-deps/queryu/queryu.py"
    source.parent.mkdir(parents=True)
    source.write_bytes(data)
    seen = []

    def head(command, **kwargs):
        assert kwargs["check"] is True
        assert command.argv[-2:] == ("rev-parse", "HEAD")
        seen.append(command.argv)
        return cli.CommandResult(command.argv, 0, sha + "\n", "", True)

    def blob(command, **kwargs):
        assert command.argv[-2:] == ("show", "HEAD:queryu.py")
        seen.append(command.argv)
        return subprocess.CompletedProcess(command.argv, 0, data, b"")

    monkeypatch.setattr(cli, "run_command", head)
    monkeypatch.setattr(cli, "run_command_bytes", blob)
    assert helper.cmd_verify_checkouts(root, aoi_sha=sha, lab_sha=sha, queryu_sha=sha) == 0
    assert len(seen) == 4
    source.write_bytes(b"\xfe\x00line\n")
    with pytest.raises(SystemExit):
        helper.cmd_verify_checkouts(root, aoi_sha=sha, lab_sha=sha, queryu_sha=sha)
    seen.clear()
    with pytest.raises(SystemExit):
        helper.cmd_verify_checkouts(root, aoi_sha="b" * 40, lab_sha=sha, queryu_sha=sha)
    assert len(seen) == 1
    seen.clear()
    with pytest.raises(SystemExit):
        helper.cmd_verify_checkouts(root, aoi_sha=sha, lab_sha="b" * 40, queryu_sha=sha)
    assert len(seen) == 2
    for bad_sha in ("", "b" * 40):
        seen.clear()
        with pytest.raises(SystemExit):
            helper.cmd_verify_checkouts(root, aoi_sha=sha, lab_sha=sha, queryu_sha=bad_sha)
        assert len(seen) == 3


def test_aoi_resolver_checkout_follows_main_and_precedes_resolution():
    job = fleet.workflow_job(ROOT, "resolve-vendor")
    assert "repository: myon-bioinformatics/gh_identity" in job
    assert "repository: myon-bioinformatics/gh_identity\n          ref: main" in job
    assert "GH_TOKEN: ${{ github.token }}" in job
    assert job.index("Check out gh_identity resolver") < job.index("Resolve Aoi ref")
    assert 'python3 -S .test-deps/gh-identity/gh_identity.py repo-identity myon-bioinformatics/Aoi --expected-id 1402862784 --expected-branch main --head-only --github-output "$GITHUB_OUTPUT"' in job


def test_full_schedule_lanes_use_one_synchronized_checkout_and_dependency_resolution():
    for name in ("resolve-vendor", "test", "python-result-parity"):
        job = fleet.workflow_job(ROOT, name)
        assert "needs.follow-main.result == 'success'" in job
        assert "github.event.schedule == '0 7 * * *'" in job
        assert "ref: ${{ github.event_name != 'schedule' && github.sha || needs.follow-main.outputs.result-commit-sha }}" in job
        # 🕒 The parent's shared action refuses a missing or other commit/tree (one step, the name ci_status proves).
        assert "uses: myon-bioinformatics/myon-bioinformatics/.github/actions/scheduled-checkout@main" in job
        assert "commit-sha: ${{ needs.follow-main.outputs.result-commit-sha }}" in job and "tree-sha: ${{ needs.follow-main.outputs.result-tree-sha }}" in job
    resolve = fleet.workflow_job(ROOT, "resolve-vendor")
    assert "queryu_sha: ${{ steps.queryu.outputs.sha }}" in resolve
    assert "repo-identity myon-bioinformatics/QueRyu --expected-id 1423051557" in resolve
    test = fleet.workflow_job(ROOT, "test")
    assert "repository: myon-bioinformatics/QueRyu\n          ref: ${{ needs.resolve-vendor.outputs.queryu_sha }}" in test
    assert '--queryu-sha "${{ needs.resolve-vendor.outputs.queryu_sha }}"' in test
    collector = fleet.workflow_job(ROOT, "failure-identity")
    assert "commit-sha: ${{ github.event_name == 'schedule' && needs.follow-main.outputs.result-commit-sha" in collector

    lint = fleet.workflow_job(ROOT, "actionlint", "ci.yml")
    assert "needs: [resolve-vendor, follow-main]" in lint
    assert "needs.resolve-vendor.result == 'success'" in lint
    assert "github.event_name != 'schedule' && needs.resolve-vendor.outputs.workflow_changed == 'true'" in lint
    assert "github.event.schedule == '0 7 * * *' && needs.follow-main.result == 'success'" in lint
    assert "require-synchronized-checkout: ${{ github.event_name == 'schedule' }}" in lint
    for kind in ("commit", "tree"):
        assert f"checkout-{kind}-sha: ${{{{ github.event_name == 'schedule' && needs.follow-main.outputs.result-{kind}-sha || '' }}}}" in lint


def test_historical_nano_observation_receipt_is_frozen():
    """Retain the exact historical native receipt; do not rerun the old measurement."""
    import hashlib

    assert not (ROOT / "docs/nano-observation-tests.json").exists()
    doc = (ROOT / "docs/nano-observation-tests.md").read_text(encoding="utf-8")
    marker = "## Historical native measurement receipt\n"
    assert doc.count(marker) == 1
    _, _, rest = doc.partition(marker)
    _, opening, rest = rest.partition("\n~~~toon\n")
    evidence, closing, _ = rest.partition("\n~~~\n")
    assert opening and closing
    assert hashlib.sha256(evidence.encode("utf-8")).hexdigest() == "6e640abf0139e21808786f18590e60cb08e80f91ecf453c55f48c288cd5e8d6c"
    codec = load_cli_args().load_vendored("blueprobe_json_structure", ROOT / "vendor/ironlib/json_structure.py")
    value = codec.parse_toon(evidence)
    tokens = codec.parse_toon(evidence, preserve_numbers=True)
    packed = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    assert hashlib.sha256(packed(value)).hexdigest() == "1ddf4a90ae9132720b01867e4035581cb08391b473fdeb9316ff77ae430978f3"
    assert hashlib.sha256(packed(tokens)).hexdigest() == "9e5bedf2d138a1ce5c2d8c01d1eea00f342c06087d4c741d0b1f0ceed3ae515f"
    assert codec.dump_toon(value) == evidence + "\n"
