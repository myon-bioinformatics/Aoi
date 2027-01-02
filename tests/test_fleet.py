"""🌐 Fleet contracts through the parent's shared checks (vendor/fleet_check.py): vendor lock, parent pins, CI jobs,
Node entries through the vendored py_launch.cjs and the launcher contract.
Historical neighbor timings are stored as data, not re-executed from retired Git history.

共通の検査（ロックのバイト列・親のピン・ジョブの本文・Node 26 の解決・Node と Python の一致・ランチャーの契約・
アクションのピン・vendor-dispatch の中身）は親の vendor/fleet_check.py を呼ぶ。
ここに残すのは、このリポジトリの期待値（ピン・ツール・ケース・文言）だけ。

Node entry: `node vendor/py_launch.cjs --env-var <TOOL>_PYTHON -- sakalib/<tool>.py ARGS` (no per-tool wrapper).
"""
from __future__ import annotations
import unittest
from types import SimpleNamespace

import json
from pathlib import Path

import pytest


from sakalib import load_cli_args


ROOT = Path(__file__).resolve().parents[1]
# Aoi は子をまとめて 1 回の pytest で動かす。トップの vendor パッケージは子どうしでぶつかるので、場所から固有の名前で読む
fleet = load_cli_args().load_vendored("sakanalytics_fleet_check", ROOT / "vendor/fleet_check.py")

PARENT_WORKFLOW_PIN = "main"  # 🔁 own sources follow main (2026-11-28)
ACCEPTED = {
    "vendor/cli_args.py",
    "vendor/py_launch.cjs",
    "vendor/fleet_check.py",
    "vendor/gh_identity.py",
    "vendor/gh_identity-LICENSE",
    "vendor/pythdragoras.py",
    "vendor/conditions.py",
    "vendor/PythDRagoras-LICENSE",
    "vendor/cacherecycle.py",
    "vendor/CaChereCyCle-LICENSE",
    "vendor/json_structure.py",  # 📜 TOON simulator input (Ironmate parse_toon)
    "vendor/Ironmate-LICENSE",
    *(f"vendor/toon_format/{name}" for name in ("__init__.py", "_api.py", "_decoder.py", "_encoder.py", "_errors.py", "_text.py", "LICENSE")),
    "AGENTS.md",  # 📜 written for this repository in the parent
}  # 🔁 locked destinations; they follow main
ACTION_PINS = {
    "actions/setup-node": "8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0",
    "astral-sh/setup-uv": "36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2",
    "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1",
    "actions/upload-artifact": "cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2",
}
# Node 入口: ツール名 -> 本体（トップには汎用版だけ。ツールは sakalib/ にいる）。環境変数は <TOOL>_PYTHON
TOOLS = {"annual_audit": "sakalib/annual_audit.py", "synthetic_league": "sakalib/synthetic_league.py"}
CASES = [{"id": "help", "args": ["--help"], "rc": 0}, {"id": "bogus", "args": ["--bogus"], "rc": 2}]
# GitHub Actions の test ジョブでは、Node 26 が無いと fleet.node() が AssertionError で止める（skip にしない）
NODE = fleet.node()
needs_node = pytest.mark.skipif(NODE is None, reason="Node 26+ not available (set NODE)")


def test_every_vendor_locked_destination_is_text_pinned():
    # 🪟 A Windows checkout must not CRLF-rewrite a digest-pinned vendor copy:
    # every vendor.lock.json destination is covered by a `-text` rule in
    # .gitattributes, the ones outside vendor/ included.
    import fnmatch, json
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


def _env_var(tool: str) -> str:
    return f"{tool.upper()}_PYTHON"


# ==== vendor lock と親のピン: local rollout contract; adopted vendor locks are deliberately independent

def test_vendor_lock_matches_checked_in_bytes_and_accepted_commits():
    rows = fleet.check_lock(ROOT, sources={
        "vendor/gh_identity.py": ("myon-bioinformatics/gh_identity", "gh_identity.py"),
        "vendor/gh_identity-LICENSE": ("myon-bioinformatics/gh_identity", "LICENSE"),
        "vendor/pythdragoras.py": ("myon-bioinformatics/PythDRagoras", "pythdragoras.py"),
        "vendor/conditions.py": ("myon-bioinformatics/PythDRagoras", "pythlib/conditions.py"),
        "vendor/PythDRagoras-LICENSE": ("myon-bioinformatics/PythDRagoras", "LICENSE"),
        "vendor/cacherecycle.py": ("myon-bioinformatics/CaChereCyCle", "cccc.py"),
        "vendor/CaChereCyCle-LICENSE": ("myon-bioinformatics/CaChereCyCle", "LICENSE"),
        "vendor/json_structure.py": ("myon-bioinformatics/Ironmate", "ironlib/json_structure.py"),
        "vendor/Ironmate-LICENSE": ("myon-bioinformatics/Ironmate", "LICENSE"),
        **{f"vendor/toon_format/{name}": ("toon-format/toon-python", "LICENSE" if name == "LICENSE" else f"src/toon_format/{name}")
           for name in ("__init__.py", "_api.py", "_decoder.py", "_encoder.py", "_errors.py", "_text.py", "LICENSE")},
    })
    assert set(rows) == ACCEPTED
    launcher = rows["vendor/py_launch.cjs"]
    assert (launcher["repository"], launcher["source"]) == (fleet.PARENT, "tools/py_launch.cjs")


def test_parent_workflow_references_use_reviewed_rollout_commit():
    refs = fleet.parent_refs(ROOT)
    live = "${{ steps.parent.outputs.sha }}"
    assert refs.count(live) == 1
    assert {ref for ref in refs if ref != live} == {PARENT_WORKFLOW_PIN}


# ==== action pins: 親の reusable workflow は 40 桁 SHA、ほかは SHA と版のコメント（ここの表と一字一句同じ）

def test_all_actions_are_pinned_to_reviewed_shas():
    used = {action for action, _sha, version in fleet.check_actions(ROOT, ACTION_PINS) if version}
    assert used == set(ACTION_PINS)


# ==== CI のジョブ: vendor-dispatch は vendor.lock.json の検証のまま、test は pytest の前に Node 26 を入れる

def test_vendor_dispatch_verifies_the_lock_behind_the_node_floor():
    job = fleet.workflow_job(ROOT, "vendor-dispatch", node_floor=26)
    assert "actions/setup-node" + AT + ACTION_PINS["actions/setup-node"] in job
    assert 'node-version: "26.15.1"' in job
    assert 'python -S vendor/gh_identity.py repo-identity myon-bioinformatics/myon-bioinformatics --expected-id 638801160 --expected-branch main --head-only --github-output "$GITHUB_OUTPUT"' in job
    assert "repository: myon-bioinformatics/myon-bioinformatics" in job
    assert "ref: ${{ steps.parent.outputs.sha }}" in job
    assert "sparse-checkout: pilot" in job
    assert "checkout-parent" not in job
    assert 'python .parent-dispatch/pilot/vendor_dispatch.py --manifest vendor.lock.json --verify-ci-lock "${{ steps.parent.outputs.sha }}"' in job
    assert "--record" not in job
    assert "verify-vendor-dispatch" not in job


AT = chr(64)


def test_ci_requires_node_for_node_entry_parity():
    job = fleet.workflow_job(ROOT, "test", node_floor=26)
    assert "actions/setup-node" + AT + ACTION_PINS["actions/setup-node"] in job
    assert "node-version: '26.15.1'" in job
    assert "Require supported Node in parity CI" not in job
    lint = fleet.workflow_job(ROOT, "actionlint")
    assert "enforce-rfp: true" in lint


def _assert_sentinel_gate(lane):
    # 🐺 Err-o-RoadRunner watches the full suite run; 🎭 the parent's shared sentinel action fetches the providers (own
    # sources follow main) and gates the declared propositions on its observation, then keeps it (not junit-*).
    # The wiring itself (fetch → exact command → gate) is the parent's fleet_check.sentinel_gate; here: this lane's values.
    suite = """uv run --locked --python "${{ matrix.python == '3.x' && '3' || matrix.python }}" pytest -q --junitxml=reports/junit.xml"""
    wired = fleet.sentinel_gate(lane, suite, timeout=300, silence=60, deps=".test-deps/sentinel", observation="reports/sentinel",
                                junit="reports/junit.xml", runner="python -S")
    assert "          AOI_ROOT: ${{ github.workspace }}/.test-deps/aoi" in wired["run"].splitlines()
    steps = lane.split("\n      - ")
    run = steps.index(wired["run"])
    assert steps[run + 1] == wired["gate"] and steps[:run].count(wired["fetch"]) == 1  # the gate right after the suite
    assert "if:" not in wired["fetch"] and "continue-on-error" not in wired["fetch"]  # the fetch is unconditional
    season, raw = steps[run + 2 : run + 4]
    assert "--junitxml=reports/season-exact.xml" in season and "        if: ${{ !cancelled() }}" in season.splitlines()
    for expected in ("        if: always()", "          name: junit-py${{ matrix.python }}", "            reports/junit.xml",
                     "            reports/season-exact.xml"):
        assert expected in raw.splitlines()


def test_suite_runs_under_the_sentinel_and_its_propositions_gate_the_job():
    lane = fleet.workflow_job(ROOT, "test")
    _assert_sentinel_gate(lane)
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".test-deps/" in ignored and "reports/" in ignored
    assert "    timeout-minutes: 10" in lane.splitlines()
    assert """expected-reports: '["junit-py3.x/junit.xml","junit-py3.x/season-exact.xml"]'""" in fleet.workflow_job(ROOT, "failure-identity")
    gate_if = ("      - name: Gate and preserve the suite observation\n"
               "        if: ${{ !cancelled() && hashFiles('reports/sentinel/sentinel-facts.json') != '' }}")
    for old, new in (
            (' --require "not_hung=hung == false"', ""),
            ("run --timeout 300 --summary", "run --timeout 300 --summary --exit-mode signal"),
            (gate_if, gate_if + "\n        continue-on-error: true"),
            ("observation: reports/sentinel\n", "observation: reports/other\n"),
            ("          stage: gate\n", "          stage: fetch\n"),
            ("artifact: sentinel-py${{ matrix.python }}", "artifact: junit-sentinel-py${{ matrix.python }}"),
            ("pytest -q --junitxml=reports/junit.xml\n      # 🎭", "pytest -q --junitxml=reports/junit.xml || true\n      # 🎭"),
            ("actions/sentinel@main\n        with:\n          stage: fetch", "actions/sentinel@v1\n        with:\n          stage: fetch"),
            ("          stage: fetch\n          path: .test-deps/sentinel\n", "          stage: fetch\n          path: .test-deps/other\n"),
            ("      - name: Fetch the sentinel and its gate providers\n",
             "      - name: Fetch the sentinel and its gate providers\n        if: runner.os == 'Linux'\n")):
        mutated = lane.replace(old, new)
        assert mutated != lane, old
        with pytest.raises((AssertionError, StopIteration)):
            _assert_sentinel_gate(mutated)


# ==== Node entry: parity with sakalib/<tool>.py, and the vendored launcher's contract

@pytest.mark.parametrize("tool", TOOLS)
def test_no_per_tool_wrapper_and_readme_documents_the_direct_command(tool):
    assert not (ROOT / f"{tool}.cjs").exists()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"node vendor/py_launch.cjs --env-var {_env_var(tool)} -- {TOOLS[tool]}" in readme
    pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    assert pkg["engines"]["node"] == ">=26"


@needs_node
@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
@pytest.mark.parametrize("tool", TOOLS)
def test_node_matches_python(tool, case):
    via_node, via_python = fleet.node_parity(ROOT, TOOLS[tool], _env_var(tool), *case["args"])
    assert via_python[0] == case["rc"]
    assert via_node == via_python


@needs_node
@pytest.mark.parametrize("tool", TOOLS)
def test_vendored_launcher_keeps_its_contract(tool):
    # 無いインタープリタは終了コード 2、argv・stdin・終了コードは -S のまま素通し、探索でも sitecustomize を読まない。
    # ライブラリの resolvePython / run / main のフラグと、両方向のシグナル（直接・繰り返し、text・JSON）も親が見る
    fleet.launcher_contract(ROOT, _env_var(tool))


# Historical runtime comparisons are frozen evidence, never re-executed old code.
def test_neighbor_retention_evidence_is_frozen_without_old_benchmark():
    """Keep the complete historical receipt immutable; functional tests exercise current code."""
    import hashlib

    assert not list(ROOT.rglob("benchmark_neighbor_retention.py"))
    assert not (ROOT / "docs/neighbor-retention.md").exists()
    assert not (ROOT / "docs/neighbor-retention-measurement.json").exists()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    _, heading, rest = readme.partition("#### Neighbor retention measurement (TOON)\n")
    assert heading
    _, opening, rest = rest.partition("\n```toon\n")
    evidence, closing, _ = rest.partition("\n```\n")
    assert opening and closing
    assert hashlib.sha256(evidence.encode("utf-8")).hexdigest() == (
        "b2713ff85caa219133e2a21b4d8d0729dd8c551aa5b9e7adce88d1e1c9585652"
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


def test_shared_failure_handoff_declarations():
    # Repository-specific expectations using the existing shared job reader.
    job = fleet.workflow_job(ROOT, "failure-identity")
    assert "    needs: [resolve-vendor, vendor-dispatch, test, actionlint, python-result-parity, follow-main]" in job
    assert "    if: ${{ !cancelled() && ((needs.resolve-vendor.outputs.product_changed == 'true' || github.event_name == 'schedule') && github.event.schedule != '0 0-6,8-23 * * *' || contains(needs.*.result, 'failure')) }}" in job
    assert "      producer-failed: ${{ contains(needs.*.result, 'failure') }}" in job
    assert "      contents: read" in job
    assert "      actions: read" in job

def test_vendor_provider_is_shared_by_ci_and_tests():
    provider = load_cli_args()
    assert provider.load_vendored("sakanalytics_fleet_check", ROOT / "vendor/fleet_check.py") is fleet
    helper = provider.load_vendored("sakanalytics_ci_helper_test", ROOT / "scripts/ci_checks.py")
    assert helper.load_cli_args() is provider
    assert "_identity" not in vars(helper)  # gh_identity runs as its own CLI in ci.yml (repo-identity)
    assert "_git_env" not in vars(helper)
    assert "run_path" not in vars(helper)


def test_follow_main_clone_uses_shared_environment_and_fails_closed(monkeypatch, tmp_path):
    from argparse import Namespace

    provider = load_cli_args()
    helper = provider.load_vendored("sakanalytics_ci_helper_test", ROOT / "scripts/ci_checks.py")
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "1")
    monkeypatch.setenv("GCM_INTERACTIVE", "always")
    monkeypatch.setenv("FLEET_TEST_ENV", "retained")
    built = []
    real_build_env = provider.build_env

    def build(extra):
        built.append(extra)
        return real_build_env(extra)

    def run(command, **kwargs):
        assert command.argv[:2] == ("git", "clone")
        assert kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"
        assert kwargs["env"]["GCM_INTERACTIVE"] == "never"
        assert kwargs["env"]["FLEET_TEST_ENV"] == "retained"
        return SimpleNamespace(returncode=17)

    monkeypatch.setattr(provider, "build_env", build)
    monkeypatch.setattr(provider, "run_command", run)
    assert helper._cmd_follow_main_check(Namespace(aoi_dir=str(tmp_path / "aoi"))) == 17
    assert built == [{"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}]


def test_scheduled_suite_checks_the_published_commit_and_tree():
    for name in ["resolve-vendor","test","vendor-dispatch","python-result-parity"]:
        job = fleet.workflow_job(ROOT, name, "ci.yml")
        assert "follow-main]" in job and "needs.follow-main.result == 'success'" in job
        assert "ref: ${{ github.event_name != 'schedule' && github.sha || needs.follow-main.outputs.result-commit-sha }}" in job
        # 🕒 The parent's shared action refuses a missing or other commit/tree (one step, the name ci_status proves).
        assert "uses: myon-bioinformatics/myon-bioinformatics/.github/actions/scheduled-checkout@main" in job
        assert "commit-sha: ${{ needs.follow-main.outputs.result-commit-sha }}" in job and "tree-sha: ${{ needs.follow-main.outputs.result-tree-sha }}" in job
    assert "commit-sha: ${{ github.event_name == 'schedule' && needs.follow-main.outputs.result-commit-sha || (github.event_name != 'schedule' && (github.event.pull_request.head.sha || github.sha)) || '' }}" in fleet.workflow_job(ROOT, "failure-identity", "ci.yml")
    parity = fleet.workflow_job(ROOT, "python-result-parity")
    assert "github.event.schedule == '0 7 * * *'" in parity
    assert "github.event_name != 'schedule' ||" in parity
    assert parity.index("Verify scheduled checkout tree") < parity.index("Compare Python 3.15 and 3.12 results")
    follow = fleet.workflow_job(ROOT, "follow-main")
    assert "junit-report: true" in follow
    assert 'follow-main-check --junitxml="$RUNNER_TEMP/follow-main-junit.xml"' in follow
    assert 'artifact-pattern: "junit-py*"' in fleet.workflow_job(ROOT, "failure-identity")
    candidate = fleet.workflow_job(ROOT, "follow-main-failure-identity")
    assert "commit-sha: ${{ needs.follow-main.outputs.tested-commit-sha }}" in candidate
    assert "junit-follow-main-{0}/follow-main-junit.xml" in candidate

    lint = fleet.workflow_job(ROOT, "actionlint", "ci.yml")
    assert "needs: [resolve-vendor, follow-main]" in lint
    assert "needs.resolve-vendor.result == 'success'" in lint
    assert "github.event_name != 'schedule' && needs.resolve-vendor.outputs.workflow_changed == 'true'" in lint
    assert "github.event.schedule == '0 7 * * *' && needs.follow-main.result == 'success'" in lint
    assert "require-synchronized-checkout: ${{ github.event_name == 'schedule' }}" in lint
    for kind in ("commit", "tree"):
        assert f"checkout-{kind}-sha: ${{{{ github.event_name == 'schedule' && needs.follow-main.outputs.result-{kind}-sha || '' }}}}" in lint


def test_historical_season_plan_is_retained():
    """Keep the historical text and all links, without a second Markdown file."""
    import hashlib, re

    assert not (ROOT / "docs/season-simulator-plan.md").exists()
    doc = (ROOT / "docs/season-simulator.md").read_text(encoding="utf-8")
    marker = '## Historical pre-implementation plan\n'
    assert doc.count(marker) == 1
    _, _, rest = doc.partition(marker)
    assert "662358c086e0c185fc6173ea17a6f698acbc371c/docs/season-simulator-plan.md" in rest
    _, _, retained = rest.lstrip("\n").partition("\n\n")
    original = re.sub(r"(?m)^##(#+ )", r"\1", retained)
    assert hashlib.sha256(original.encode("utf-8")).hexdigest() == "af9daef6c6c0bfc371c2f9ac64d5793311847eebf2b705f5e84decedd17a839a"


def test_historical_season_validation_receipt_restores_exact_computed_json(tmp_path):
    import hashlib, shutil, sys
    cli = load_cli_args()
    run_command, Command = cli.run_command, cli.Command

    root = Path(__file__).resolve().parents[1]
    archived = root / "docs/season-simulator.md"
    source = archived.read_text(encoding="utf-8")
    output = tmp_path / "season-validation-2022.json"
    script = root / "scripts/ci_checks.py"
    result = run_command(Command([sys.executable, "-S", str(script), "restore-season-validation",
                                  "--output", str(output)]), cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    raw = output.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "231ab7a9649c0dc892a822baca7abeaffd011a91a655c6f0ad7f343ff44b71fb"
    report = json.loads(raw)
    assert report["games"] == 858
    assert report["schedule_basis"] == "retrospective actual played schedule; not an archived as-of schedule"
    assert not (root / "npb/season-validation-2022.json").exists()

    # Exercise the actual CLI on an isolated copy, without importing scripts or
    # changing the checked-in historical receipt.
    checkout = tmp_path / "negative"
    for rel in ("scripts/ci_checks.py", "sakalib/__init__.py", "vendor/cli_args.py",
                "vendor/json_structure.py"):
        target = checkout / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / rel, target)
    shutil.copytree(root / "vendor/toon_format", checkout / "vendor/toon_format")
    copied = checkout / "docs/season-simulator.md"
    copied.parent.mkdir()
    rejected = tmp_path / "rejected.json"
    for bad in (source.replace("source_sha256:", "bad_sha256:", 1), source + source):
        copied.write_text(bad, encoding="utf-8")
        result = run_command(Command([sys.executable, "-S", str(checkout / "scripts/ci_checks.py"),
                                      "restore-season-validation", "--output", str(rejected)]), cwd=tmp_path)
        assert result.returncode != 0 and "ValueError" in result.stderr
        assert not rejected.exists()
