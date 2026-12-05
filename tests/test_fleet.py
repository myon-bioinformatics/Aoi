"""🌐 Fleet contracts through the parent's shared checks (vendor/fleet_check.py):
🔒 vendor lock · 📌 parent pins · ⏱️ current overlap benchmark and preserved selection evidence · 🧾 CI jobs.

検査の本体は親の fleet_check.py。ここに残すのは DRAgoWing の期待値（pin・ケース・文言）だけ。
Aoi は子を subtree で持ち、全部の子のテストを1回の pytest で動かす。最上位の `vendor` パッケージは子どうしで
ぶつかるので、fleet_check はファイルの場所から固有の名前で読み込む。
"""
import sys
import tempfile, unittest
from pathlib import Path

import pytest


from draglib import load_vendored


ROOT = Path(__file__).resolve().parents[1]
fleet = load_vendored("dragowing_fleet_check", "vendor/fleet_check.py")

WORKFLOWS = fleet.repo_root(__file__)  # 単独では ROOT。Aoi の中では、ワークフローを持つ一番近い親
PARENT_WORKFLOW_PIN = "main"  # 🔁 own sources follow main (2026-11-28)
# destination -> (repository, source)。Aoi の写しは vendor/aoi/<source>。使わない shrink_module.py・polars_min.py などは置かない
SOURCES = {"vendor/aoi/shrink/numpy_min.py": ("myon-bioinformatics/Aoi", "shrink/numpy_min.py")}
SOURCES["vendor/fleet_check.py"] = (fleet.PARENT, "fleet_check.py")
SOURCES["vendor/tools/stdlib_min/plotly_min.py"] = (fleet.PARENT, "tools/stdlib_min/plotly_min.py")
SOURCES["vendor/markdown/markdown.py"] = ("myon-bioinformatics/markdown", "markdown.py")
SOURCES["vendor/cli_args/cli_args.py"] = ("myon-bioinformatics/cli_args", "cli_args.py")
SOURCES["vendor/cli_args/LICENSE"] = ("myon-bioinformatics/cli_args", "LICENSE")
SOURCES["vendor/gh_identity/gh_identity.py"] = ("myon-bioinformatics/gh_identity", "gh_identity.py")
SOURCES["vendor/gh_identity/LICENSE"] = ("myon-bioinformatics/gh_identity", "LICENSE")
# 🌡️ the heatmap page (scripts/build_heatmap_page.py) builds its sheet, controls and browser modules from it under python -S
SETUP_NODE = "actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0"
SETUP_UV = "astral-sh/setup-uv@2a39bcff78b189a5800d31cfcf0205c7a3e8381e # v10.4.1"


# ==== 🔒 vendor lock（旧 test_vendor_lock.py の写しの照合。scripts/check_vendor_lock.py の検査は test_vendor_lock.py）

def test_vendor_lock_matches_vendored_copy():
    rows = fleet.check_lock(ROOT)
    assert {where: (row["repository"], row["source"]) for where, row in rows.items()} == SOURCES
    for row in rows.values():
        assert set(row) == {"repository", "ref", "commit", "source", "destination", "blob_sha", "sha256"}


# ==== 📌 parent pins（旧 test_dragowing_parent_workflow_pins.py）: local rollout contract; adopted vendor locks are deliberately independent

def test_parent_workflow_references_use_reviewed_rollout_commit():
    pins = fleet.parent_refs(WORKFLOWS)
    assert pins, "shared parent references must remain observable"
    assert set(pins) == {PARENT_WORKFLOW_PIN}, pins


# ==== ⏱️ benchmark guards: parity checks run without git history and survive -O

# scripts/benchmark_overlap.py の worker: 2 回目の load_overlap が違う答えを返す
WORKER = """from pathlib import Path
overlap = types.ModuleType('draglib.overlap')
overlap.default_conditions = lambda *args: []
answers = iter([{{'regions': []}}, {{'regions': [1] if {mismatch} else []}}])
overlap.load_overlap = lambda *args, **kwargs: next(answers)
records = types.ModuleType('dragowing')
records.read_jsonl = lambda *args: []
mock.patch.dict(sys.modules, {{'draglib.overlap': overlap, 'dragowing': records}}).start()
g['main'] = lambda: g['worker'](types.SimpleNamespace(results=Path({tmp!r}), worker='stdlib', warm_repeats=1))
"""
# scripts/benchmark_overlap.py の controller: 2 つの backend の JSON が違う
CONTROLLER = """import json
g['platform'].platform()
def report(backend, digest):
    return types.SimpleNamespace(stdout=json.dumps(dict(
        backend=backend, canonical_sha256=digest,
        cold_seconds=1, warm_median_seconds=1, python_peak_bytes=1, process_peak_rss_bytes=1)))
mock.patch.object(g['subprocess'], 'run', side_effect=[report('native', 'same'), report('stdlib', 'other' if {mismatch} else 'same')]).start()
sys.argv = [sys.argv[1], '--results', {tmp!r}, '--repeats', '1']
"""


def test_historical_record_selection_receipt_is_frozen():
    """Historical peak/timing samples stay observable; only current behavior is tested."""
    import json

    data = json.loads((ROOT / "docs/record-selection-measurement.json").read_text(encoding="utf-8"))
    assert data["baseline_sha"] == "7aade656bd427254ad4e567c04739cce1c9a3bc8"
    assert data["rows"] == 10000
    assert [item["ids"] for item in data["results"]] == [1, 2, 100]
    for result in data["results"]:
        for name in ("baseline", "indexed"):
            assert len(result["samples_ns"][name]) == 7
            assert all(type(value) is int and value >= 0 for value in result["samples_ns"][name])
            assert result["median_ns"][name] > 0
            assert result["one_run_peak_bytes"][name] >= 0


class BenchmarkValidationTests(unittest.TestCase):
    """旧 test_benchmark_validation.py（scripts/benchmark_overlap.py の controller と worker）。"""

    def test_parity_in_both_interpreter_modes(self):
        for optimized in (False, True):
            for worker in (False, True):
                for mismatch in (False, True):
                    with self.subTest(optimized=optimized, worker=worker, mismatch=mismatch), \
                         tempfile.TemporaryDirectory() as tmp:
                        for name in ('season.jsonl', 'propositions.jsonl'):
                            (Path(tmp) / name).write_text('[]')
                        patch = (WORKER if worker else CONTROLLER).format(mismatch=mismatch, tmp=tmp)
                        result = fleet.run_main(ROOT, "scripts/benchmark_overlap.py", patch, optimized=optimized)
                        if mismatch:
                            self.assertEqual(result.returncode, 1, result.stderr)
                            self.assertEqual(result.stdout, '')
                            self.assertIn('result mismatch' if worker else 'backend JSON differs', result.stderr)
                        else:
                            self.assertEqual(result.returncode, 0, result.stderr)
                            self.assertTrue(result.stdout.startswith('{'))


# ==== 🧾 CI jobs（旧 test_vendor_dispatch_ci.py）: parent vendor_dispatch verify job stays beside the existing vendor-lock check

def test_implementation_ownership_scan_uses_verified_parent_checkout():
    """The RFP gate reuses the same parent checkout as vendor-dispatch."""
    job = fleet.workflow_job(WORKFLOWS, "vendor-dispatch", "ci.yml")
    assert "python scripts/ci_checks.py resolve-parent" in job
    assert "python scripts/ci_checks.py checkout-parent --dir .test-deps/parent" in job
    assert "--checkout myon-bioinformatics/DRAgoWing=." in job
    assert "python -S .test-deps/parent/scripts/implementation_scan.py" in job


def test_vendor_lock_check_stays_on_python_s():
    job = fleet.workflow_job(WORKFLOWS, "vendor-lock")
    assert "python -S scripts/check_vendor_lock.py --aoi .test-deps/aoi" in job
    assert "python -S scripts/check_vendor_lock.py --aoi .test-deps/aoi --warn" in job
    assert "vendor_dispatch.py" not in job
    assert "--record" not in job


def test_vendor_dispatch_verifies_the_lock_without_record():
    text = (WORKFLOWS / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "python -m pytest" not in text
    assert """uv run --locked --python "${{ matrix.python == '3.x' && '3' || matrix.python }}" pytest""" in text
    job = fleet.workflow_job(WORKFLOWS, "vendor-dispatch")
    assert "needs: changes" in job
    assert "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1" in job
    assert SETUP_NODE in job
    assert "actions/setup-python" not in text
    assert SETUP_UV in job
    assert 'node-version: "26"' in job
    assert 'python-version: "3.15"' in job
    assert "python scripts/ci_checks.py resolve-parent" in job
    assert "python scripts/ci_checks.py checkout-parent --dir .test-deps/parent" in job
    assert "python scripts/ci_checks.py verify-parent-runtime --dir .test-deps/parent" in job
    assert 'PARENT_REPOSITORY_ID: "638801160"' in job
    assert "python -S .test-deps/parent/pilot/vendor_dispatch.py" not in job
    assert "python .test-deps/parent/pilot/vendor_dispatch.py --manifest vendor.lock.json" in job
    assert "--record" not in job
    assert "repository: myon-bioinformatics/myon-bioinformatics" not in job


def test_python_matrix_installs_no_browser():
    """🖼️ SVG は plotly_min が描くので、テストの行列に Chrome / Chromium を入れない。"""
    job = fleet.workflow_job(WORKFLOWS, "test")
    for word in ("chromium", "chrome", "DRAGOWING_PINNED_PLOTLY_JS", "install_ci_chromium"):
        assert word.lower() not in job.lower(), word


# 🧰 Scripts: 📝 each one describes itself and ⌨️ one that reads sys.argv declares its arguments (argparse /
# cli_args). Read with ast, never run; the portfolio's script catalog reads the same facts.

class ScriptsDescribeThemselves(unittest.TestCase):
    def test_every_script_has_a_description_and_declared_arguments(self):
        fleet.check_scripts(fleet.repo_root(__file__))

    def test_pull_request_ci_stays_quick(self):
        # ⏱ push limited to branches, superseded PR runs cancelled, every job timed (fleet_check.check_ci)
        fleet.check_ci(fleet.repo_root(__file__))

    def test_root_scripts_import_only_the_standard_library(self):
        root = fleet.repo_root(__file__)
        for path in sorted(root.glob("*.py")):
            if path.name != "conftest.py":
                fleet.check_imports(root, path.name)

    def test_no_top_level_vendor_package_imports(self):
        assert fleet.check_no_vendor_package_imports(ROOT) == []


def test_shared_failure_handoff_declarations():
    # Repository-specific expectations using the existing shared job reader.
    job = fleet.workflow_job(ROOT, "failure-identity")
    assert "    needs: [changes, resolve-vendor, vendor-lock, vendor-dispatch, test, actionlint, python-result-parity, follow-main]" in job
    assert "    if: ${{ !cancelled() && (needs.changes.outputs.product_changed == 'true' || github.event_name == 'schedule' || contains(needs.*.result, 'failure')) }}" in job
    assert "      producer-failed: ${{ contains(needs.*.result, 'failure') }}" in job
    assert "      contents: read" in job
    assert "      actions: read" in job
    lint = fleet.workflow_job(ROOT, "actionlint")
    assert "enforce-rfp: true" in lint

def test_stdlib_substitution_reuses_primary_ci_without_duplicate_aoi_resolution():
    assert not (ROOT / ".github/workflows/stdlib-substitute.yml").exists()
    changes = fleet.workflow_job(ROOT, "changes")
    assert "suite_paths:" in changes
    assert '"stdlib-substitute":' in changes
    assert '"vendor/aoi/shrink/numpy_min.py"' in changes
    assert '"scripts/run_stdlib_paths.py"' in changes
    assert '"tests/test_stdlib_paths.py"' in changes
    assert '"draglib/"' in changes
    assert '".github/workflows/ci.yml"' in changes
    job = fleet.workflow_job(ROOT, "test")
    assert job.count("repository: myon-bioinformatics/Aoi") == 1
    assert job.count("uses: " + SETUP_UV) == 1
    assert job.count("matrix.python == '3.15' && (needs.changes.outputs.run_all") == 5
    assert "python -S scripts/ci_checks.py stdlib-real --aoi .test-deps/aoi --out reference.json" in job
    assert "uv sync --locked --no-install-package pysaiyanweboo --no-install-package numpy --python 3.15" in job
    assert "python -S scripts/ci_checks.py stdlib-verify-imports" in job
    assert "python -S scripts/ci_checks.py stdlib-min --aoi .test-deps/aoi --out minimal.json --reference reference.json" in job
    assert job.index("stdlib-real") < job.index("stdlib-min") < job.index("cmp reference.json minimal.json")
    assert job.index("cmp reference.json minimal.json") < job.index("Preserve JUnit report")
    assert "if: always()" in job[job.index("Preserve JUnit report"):]


def test_ci_command_uses_canonical_cli_args():
    import runpy
    import subprocess

    module = runpy.run_path(str(ROOT / "scripts/ci_checks.py"))
    shared = module["cli_args"]
    assert shared is load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py")
    assert "_run_checked" not in module
    result = shared.run_command(shared.Command([sys.executable, "-c", "import sys; print(sys.stdin.read().strip())"]),
                                stdin="exact\n", check=True)
    assert result.stdout.strip() == "exact"
    with pytest.raises(subprocess.CalledProcessError) as failure:
        shared.run_command(shared.Command([sys.executable, "-c", "raise SystemExit(7)"]), check=True)
    assert failure.value.returncode == 7


def test_ci_queryu_verification_preserves_git_blob_bytes(monkeypatch, tmp_path):
    from runpy import run_path
    import subprocess

    module = run_path(str(ROOT / "scripts/ci_checks.py"))
    provider = module["cli_args"]
    verify = module["cmd_verify_queryu_source"]
    repo = tmp_path / "source-checkout"
    repo.mkdir()

    def git(*args):
        return provider.run_command(
            provider.Command(["git", "-C", str(repo), *args]), check=True,
        ).stdout.strip()

    git("init", "-q")
    git("config", "core.autocrlf", "false")
    git("config", "core.safecrlf", "false")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.invalid")
    git("config", "commit.gpgsign", "false")
    source = repo / "queryulib/ask.py"
    source.parent.mkdir()
    data = b"\xff\x00line\r\n"
    source.write_bytes(data)
    git("add", "--", "queryulib/ask.py")
    git("commit", "-q", "-m", "binary fixture")
    pin = git("rev-parse", "HEAD")
    monkeypatch.setitem(verify.__globals__, "QUERYU_PIN", pin)
    real = provider.run_command_bytes
    calls = []

    def read(command, **kwargs):
        calls.append(command.argv)
        result = real(command, **kwargs)
        assert result.stdout == data
        return result

    monkeypatch.setattr(provider, "run_command_bytes", read)
    assert verify(queryu_dir=repo) == 0
    assert calls == [("git", "-C", str(repo), "show", "HEAD:queryulib/ask.py")]
    source.write_bytes(b"\xff\x00line\n")
    with pytest.raises(SystemExit, match="differs from pinned blob"):
        verify(queryu_dir=repo)
    with pytest.raises(subprocess.CalledProcessError):
        real(provider.Command(["git", "-C", str(repo), "show", "HEAD:missing.py"]))
    calls.clear()
    monkeypatch.setitem(verify.__globals__, "QUERYU_PIN", "b" * 40)
    with pytest.raises(SystemExit, match="QueRyu HEAD"):
        verify(queryu_dir=repo)
    assert calls == []


def test_ci_identity_uses_canonical_provider(monkeypatch, tmp_path):
    import runpy

    module = runpy.run_path(str(ROOT / "scripts/ci_checks.py"))
    identity = load_vendored("dragowing_gh_identity", "vendor/gh_identity/gh_identity.py")
    assert "_github_repo_metadata" not in module and "_resolve_git_sha" not in module
    output = tmp_path / "outputs"
    summary = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    calls = []
    def resolve(repo, ref, **kwargs):
        calls.append((repo, ref, kwargs))
        return {"sha": "a" * 40, "ref": "refs/heads/main"}
    monkeypatch.setattr(identity, "verified_repo_ref", resolve)
    assert module["cmd_resolve_aoi"](ref="main", repo_id=1402862784) == 0
    assert module["cmd_resolve_parent"](repo_id=638801160) == 0
    assert calls == [
        ("myon-bioinformatics/Aoi", "main", {"expected_id": 1402862784, "expected_branch": "main"}),
        ("myon-bioinformatics/myon-bioinformatics", "refs/heads/main", {"expected_id": 638801160, "expected_branch": "main"}),
    ]
    assert output.read_text() == ("sha=" + "a" * 40 + "\n") * 2
    assert "repository_id: 1402862784" in summary.read_text()
    def reject(*args, **kwargs):
        raise identity.Error("identity_mismatch")
    monkeypatch.setattr(identity, "verified_repo_ref", reject)
    with pytest.raises(SystemExit, match="identity_mismatch"):
        module["cmd_resolve_aoi"](ref="main", repo_id=1402862784)
    assert output.read_text() == ("sha=" + "a" * 40 + "\n") * 2


def test_resolve_vendor_sparse_checkout_includes_canonical_runner():
    job = fleet.workflow_job(WORKFLOWS, "resolve-vendor")
    for path in ("/scripts/ci_checks.py", "/draglib/__init__.py",
                 "/vendor/cli_args/cli_args.py", "/vendor/gh_identity/gh_identity.py"):
        assert path in job
    assert "sparse-checkout-cone-mode: false" in job
    assert "python3 scripts/ci_checks.py resolve-aoi" in job


def test_vendor_loader_delegates_exact_source_and_failure_cleanup(tmp_path, monkeypatch):
    provider = load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py")
    name = "dragowing_cli_args_loader_regression"
    monkeypatch.delitem(sys.modules, name, raising=False)
    first = tmp_path / "first.py"
    second = tmp_path / "second.py"
    first.write_text("VALUE = 7\n", encoding="utf-8")
    second.write_text("raise RuntimeError('broken')\n", encoding="utf-8")
    try:
        module = load_vendored(name, first)
        assert module is provider.load_vendored(name, first)
        assert module.VALUE == 7
        with pytest.raises(ImportError, match="another source"):
            load_vendored(name, second)
        sys.modules.pop(name)
        with pytest.raises(RuntimeError, match="broken"):
            load_vendored(name, second)
        assert name not in sys.modules
    finally:
        sys.modules.pop(name, None)

def test_ci_checkout_uses_provider_checked_execution(monkeypatch, tmp_path):
    from runpy import run_path
    from types import SimpleNamespace

    module = run_path(str(ROOT / "scripts/ci_checks.py"))
    shared = module["cli_args"]
    calls = []
    expected = "a" * 40
    def observe(command, **kwargs):
        calls.append((command.argv, kwargs))
        return SimpleNamespace(stdout=expected + "\n", returncode=0)
    monkeypatch.setattr(shared, "run_command", observe)
    assert module["cmd_verify_aoi"](aoi_dir=tmp_path, expected_sha=expected, summary_heading="fixture") == 0
    assert calls[0] == (("git", "-C", str(tmp_path), "rev-parse", "HEAD"), {"check": True, "capture": True})
    assert calls[1] == (("uv", "--version"), {"check": True, "capture": False})


def test_sparse_resolve_bootstrap_needs_no_drawing_module(tmp_path):
    """Stage the exact sparse checkout paths, without any drawing module."""
    import shutil
    for name in ("scripts/ci_checks.py", "draglib/__init__.py",
                 "vendor/cli_args/cli_args.py", "vendor/gh_identity/gh_identity.py"):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    cli = load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py")
    result = cli.run_command(
        cli.Command([sys.executable, "-I", "-S", "-c",
                     "import runpy,sys; g=runpy.run_path(sys.argv[1]); "
                     "assert 'dragowing' not in sys.modules; "
                     "assert callable(g['cmd_resolve_aoi'])",
                     str(tmp_path / "scripts/ci_checks.py")]),
        cwd=tmp_path, check=True,
    )
    assert result.returncode == 0
