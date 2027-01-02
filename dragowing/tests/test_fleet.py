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


from dragolib import load_vendored


ROOT = Path(__file__).resolve().parents[1]
fleet = load_vendored("dragowing_fleet_check", "vendor/fleet_check.py")

WORKFLOWS = fleet.repo_root(__file__)  # 単独では ROOT。Aoi の中では、ワークフローを持つ一番近い親
PARENT_WORKFLOW_PIN = "main"  # 🔁 own sources follow main (2026-11-28)
# destination -> (repository, source)
SOURCES = {"vendor/fleet_check.py": (fleet.PARENT, "tools/fleet_check.py")}
SOURCES["AGENTS.md"] = (fleet.PARENT, "templates/agents/DRAgoWing.md")  # 📜 the parent's canonical template
SOURCES["vendor/markdown/markdown.py"] = ("myon-bioinformatics/markdown", "markdown.py")
SOURCES["vendor/cli_args/cli_args.py"] = ("myon-bioinformatics/cli_args", "cli_args.py")
SOURCES["vendor/cli_args/LICENSE"] = ("myon-bioinformatics/cli_args", "LICENSE")
SOURCES["vendor/gh_identity/gh_identity.py"] = ("myon-bioinformatics/gh_identity", "gh_identity.py")
SOURCES["vendor/gh_identity/LICENSE"] = ("myon-bioinformatics/gh_identity", "LICENSE")
SOURCES["vendor/pythdragoras/pythlib/finite_partition.py"] = ("myon-bioinformatics/PythDRagoras", "pythlib/finite_partition.py")
SOURCES["vendor/pythdragoras/LICENSE"] = ("myon-bioinformatics/PythDRagoras", "LICENSE")
SOURCES["vendor/yourself/yourself.py"] = ("myon-bioinformatics/yourself", "yourself.py")
SOURCES["vendor/yourself/LICENSE"] = ("myon-bioinformatics/yourself", "LICENSE")
SOURCES["vendor/sakanalytics/metrics.py"] = ("myon-bioinformatics/SakAnalytics", "sakalib/metrics.py")
SOURCES["vendor/sakanalytics/LICENSE"] = ("myon-bioinformatics/SakAnalytics", "LICENSE")
SOURCES["vendor/ssislib/spatial_paths.py"] = ("myon-bioinformatics/SciSeqInfSuites", "ssislib/spatial_paths.py")
for path in ("LICENSE", "ironlib/__init__.py", "ironlib/xlsx_spec.py", "ironlib/xlsx_ooxml.py",
             "ironlib/xml_structure.py", "ironlib/delimited.mjs", "ironlib/json_structure.py"):
    SOURCES[f"vendor/ironmate/{path}"] = ("myon-bioinformatics/Ironmate", path)
# 📜 the TOON codec json_structure.py finds beside its ironlib (Ironmate's pin of toon-format/toon-python)
for path in ("__init__.py", "_api.py", "_decoder.py", "_encoder.py", "_errors.py", "_text.py"):
    SOURCES[f"vendor/ironmate/toon_format/{path}"] = ("toon-format/toon-python", f"src/toon_format/{path}")
SOURCES["vendor/ironmate/toon_format/LICENSE"] = ("toon-format/toon-python", "LICENSE")
# 🌡️ the heatmap page (scripts/build_heatmap_page.py) builds its sheet, controls and browser modules from it under python -S
SETUP_NODE = "actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0"
SETUP_UV = "astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2"


# ==== 🔒 vendor lock

def test_vendor_lock_matches_vendored_copy():
    rows = fleet.check_lock(ROOT)
    assert {where: (row["repository"], row["source"]) for where, row in rows.items()} == SOURCES
    for row in rows.values():
        assert set(row) == {"repository", "ref", "commit", "source", "destination", "blob_sha", "sha256"}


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



# ==== 📌 parent pins: local rollout contract; adopted vendor locks are deliberately independent

def test_parent_workflow_references_use_reviewed_rollout_commit():
    pins = fleet.parent_refs(WORKFLOWS)
    assert pins, "shared parent references must remain observable"
    # vendor-dispatch checks the parent out at the main SHA gh_identity verified; everything else follows main.
    assert pins.count("${{ steps.parent.outputs.sha }}") == 1, pins
    assert {pin for pin in pins if pin != "${{ steps.parent.outputs.sha }}"} == {PARENT_WORKFLOW_PIN}, pins


# ==== ⏱️ benchmark guards: parity checks run without git history and survive -O

# scripts/benchmark_overlap.py の worker: 2 回目の load_overlap が違う答えを返す
WORKER = """from pathlib import Path
records = types.ModuleType('dragowing')
records.default_conditions = lambda *args: []
answers = iter([{{'regions': []}}, {{'regions': [1] if {mismatch} else []}}])
records.load_overlap = lambda *args, **kwargs: next(answers)
records.read_jsonl = lambda *args: []
mock.patch.dict(sys.modules, {{'dragowing': records}}).start()
g['main'] = lambda: g['worker'](types.SimpleNamespace(results=Path({tmp!r}), worker=True, warm_repeats=1))
"""
# scripts/benchmark_overlap.py の controller: 2 つの fresh process の JSON が違う
CONTROLLER = """import json
g['platform'].platform()
def report(digest):
    return types.SimpleNamespace(stdout=json.dumps(dict(
        canonical_sha256=digest,
        cold_seconds=1, warm_median_seconds=1, python_peak_bytes=1, process_peak_rss_bytes=1)))
mock.patch.object(g['subprocess'], 'run', side_effect=[report('same'), report('other' if {mismatch} else 'same')]).start()
sys.argv = [sys.argv[1], '--results', {tmp!r}, '--repeats', '2']
"""


def test_historical_artwork_provenance_is_single_and_frozen():
    """The supplied artwork's historical note and native crop/hash receipt remain together."""
    import hashlib

    old = ROOT / "docs/brand/README.md"
    assert not old.exists()
    readme = (ROOT / "README.md").read_bytes()
    heading = b"## Project artwork\n"
    link = b"\nCrop coordinates, exact image SHA-256 values, and resampling details: [native artwork manifest](docs/brand/manifest.toon).\n"
    assert readme.count(heading) == readme.count(link) == 1
    begin = readme.index(heading)
    end = readme.index(link, begin)
    original_note = readme[begin:end][1:]  # the old top-level heading, now under the repository README
    assert hashlib.sha256(original_note).hexdigest() == "41d048bf4ec779dae4e9042154e7aab04e45539b50e7893a25d049d9a7ecece6"

    manifest_path = ROOT / "docs/brand/manifest.toon"
    manifest = manifest_path.read_bytes()
    assert hashlib.sha256(manifest).hexdigest() == "5a3e51669ec272f1a6aa43901bc08cbc33a5611faa695f96234258953913364b"
    codec = load_vendored("dragowing_artwork_manifest_codec", "vendor/ironmate/ironlib/json_structure.py")
    evidence = codec.parse_toon(manifest)
    assert evidence["source"] == "User-supplied project artwork sheet, 2026-10-23"
    assert evidence["source_dimensions"] == [1536, 1024]
    assert evidence["coordinate_convention"] == "left, top, right-exclusive, bottom-exclusive"
    assert evidence["project"]["label"] == "DRAgoWing"
    assert evidence["project"]["icon"] == [1248, 71, 1414, 237]
    assert evidence["project"]["favicon_size"] == [64, 64]
    assert evidence["project"]["favicon_background"] == "#fafbf9"


def test_historical_record_selection_receipt_is_frozen():
    """Keep the complete historical receipt immutable; functional tests exercise current code."""
    import hashlib

    assert not list(ROOT.rglob("benchmark_record_selection.py"))
    assert not (ROOT / "docs/record-selection.md").exists()
    assert not (ROOT / "docs/record-selection-measurement.json").exists()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    _, heading, rest = readme.partition("#### Record selection measurement (TOON)\n")
    assert heading
    _, opening, rest = rest.partition("\n```toon\n")
    evidence, closing, _ = rest.partition("\n```\n")
    assert opening and closing
    assert hashlib.sha256(evidence.encode("utf-8")).hexdigest() == (
        "399871f4a5c5d06e9dcd468fcc0cd6cc5568df686d2112faea0710838f75c370"
    )


class BenchmarkValidationTests(unittest.TestCase):
    """benchmark_overlap.py（scripts 配下）の controller と worker。"""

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
                            self.assertIn('result mismatch' if worker else 'fresh-process JSON differs', result.stderr)
                        else:
                            self.assertEqual(result.returncode, 0, result.stderr)
                            self.assertTrue(result.stdout.startswith('{'))



@pytest.mark.parametrize("values", [(None, None), (1, None)])
def test_overlap_benchmark_does_not_invent_rss_median(tmp_path, values):
    import json

    for name in ("season.jsonl", "propositions.jsonl"):
        (tmp_path / name).write_text("[]")
    patch = CONTROLLER.format(tmp=str(tmp_path), mismatch=False)
    patch = patch.replace("def report(digest):",
                          f"rss_values = iter({values!r})\ndef report(digest):")
    patch = patch.replace("process_peak_rss_bytes=1", "process_peak_rss_bytes=next(rss_values)")
    result = fleet.run_main(ROOT, "scripts/benchmark_overlap.py", patch)
    assert result.returncode == 0, result.stderr
    receipt = json.loads(result.stdout)
    assert [sample["process_peak_rss_bytes"] for sample in receipt["samples"]] == list(values)
    assert receipt["medians"]["process_peak_rss_bytes"] is None
    assert receipt["medians"]["cold_seconds"] == 1


def test_overlap_benchmark_uses_real_provider_and_frozen_semantic_digest(aoi_root):
    import hashlib
    import json
    import subprocess

    out = aoi_root / "cycles/c001-chunichi/outputs"
    evidence = json.loads((ROOT / "docs/evidence/overlap-stdlib-benchmark.json").read_text())
    inputs = {name: hashlib.sha256((out / name).read_bytes()).hexdigest()
              for name in ("season.jsonl", "propositions.jsonl")}
    assert inputs == evidence["input_sha256"]
    result = subprocess.run(
        [sys.executable, "-S", str(ROOT / "scripts/benchmark_overlap.py"),
         "--results", str(out), "--repeats", "2", "--warm-repeats", "1"],
        cwd=ROOT, capture_output=True, text=True, timeout=60, check=True)
    report = json.loads(result.stdout)
    assert report["input_sha256"] == inputs
    assert len(report["samples"]) == 2
    assert {sample["canonical_sha256"] for sample in report["samples"]} == {
        sample["canonical_sha256"] for sample in evidence["samples"]}
    for sample in report["samples"]:
        assert sample["rows"] == 168 and sample["regions"] == 8
        if sys.platform in ("linux", "darwin"):
            assert type(sample["process_peak_rss_bytes"]) is int
            assert sample["process_peak_rss_bytes"] > 0
            assert sample["process_peak_rss_reason"] is None
        else:
            assert sample["process_peak_rss_bytes"] is None
            assert sample["process_peak_rss_reason"] == "unsupported_platform"
    assert {name: hashlib.sha256((out / name).read_bytes()).hexdigest()
            for name in inputs} == inputs

# ==== 🧾 CI jobs: parent vendor_dispatch verify job

def test_implementation_ownership_scan_uses_verified_parent_checkout():
    """The RFP gate reuses the same parent checkout as vendor-dispatch."""
    job = fleet.workflow_job(WORKFLOWS, "vendor-dispatch", "ci.yml")
    assert 'python -S vendor/gh_identity/gh_identity.py repo-identity myon-bioinformatics/myon-bioinformatics --expected-id 638801160 --expected-branch main --head-only --github-output "$GITHUB_OUTPUT"' in job
    assert "ref: ${{ steps.parent.outputs.sha }}\n          path: .test-deps/parent" in job
    assert "--checkout myon-bioinformatics/DRAgoWing=." in job
    assert "python -S .test-deps/parent/scripts/implementation_scan.py" in job
    assert "--contract" not in job  # the parent's scanner reads its own ownership record, in whatever format the parent keeps it


def test_vendor_dispatch_verifies_the_lock_without_record():
    text = (WORKFLOWS / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "python -m pytest" not in text
    assert """uv run --locked --python "${{ matrix.python == '3.x' && '3' || matrix.python }}" pytest""" in text
    job = fleet.workflow_job(WORKFLOWS, "vendor-dispatch")
    assert "needs: [changes, follow-main]" in job
    assert "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1" in job
    assert SETUP_NODE in job
    assert "actions/setup-python" not in text
    assert SETUP_UV in job
    assert 'node-version: "26.15.1"' in job
    assert 'python-version: "3.15"' in job
    assert 'python -S vendor/gh_identity/gh_identity.py repo-identity myon-bioinformatics/myon-bioinformatics --expected-id 638801160 --expected-branch main --head-only --github-output "$GITHUB_OUTPUT"' in job
    assert "scripts/ci_checks.py" not in job
    assert "python -S .test-deps/parent/pilot/vendor_dispatch.py" not in job
    assert "python .test-deps/parent/pilot/vendor_dispatch.py --manifest vendor.lock.json" in job
    assert "--record" not in job
    assert "repository: myon-bioinformatics/myon-bioinformatics" in job


def test_daily_follow_main_checks_the_exact_published_tree_in_both_python_lanes():
    """Reuse canonical scheduled-checkout identity; hourly drift checks stay lightweight."""
    checkout = "ref: ${{ github.event_name != 'schedule' && github.sha || needs.follow-main.outputs.result-commit-sha }}"
    for name in ("python-result-parity", "test", "vendor-dispatch"):
        job = fleet.workflow_job(WORKFLOWS, name)
        assert "needs:" in job and "follow-main" in job.split("name: Verify scheduled checkout tree", 1)[0]
        assert "needs.follow-main.result == 'success'" in job
        assert checkout in job
        assert "name: Verify scheduled checkout tree" in job
        assert "if: github.event_name == 'schedule'" in job
        assert "myon-bioinformatics/.github/actions/scheduled-checkout@main" in job
        assert "commit-sha: ${{ needs.follow-main.outputs.result-commit-sha }}" in job
        assert "tree-sha: ${{ needs.follow-main.outputs.result-tree-sha }}" in job
        assert "continue-on-error" not in job
    parity = fleet.workflow_job(WORKFLOWS, "python-result-parity")
    assert "github.event.schedule == '17 7 * * *'" in parity
    matrix = fleet.workflow_job(WORKFLOWS, "test")
    assert 'python: ["3.12", "3.15"]' in matrix
    assert "github.event.schedule != '17 0-6,8-23 * * *'" in matrix
    assert "needs.resolve-vendor.result == 'success'" in matrix
    follow = fleet.workflow_job(WORKFLOWS, "follow-main")
    assert "github.event.schedule == '17 0-6,8-23 * * *'" in follow
    assert "needs.resolve-vendor.result == 'success'" in follow
    assert "junit-report: true" in follow
    assert "check: python3 scripts/ci_checks.py follow-main-check" in follow
    identity = fleet.workflow_job(WORKFLOWS, "failure-identity")
    assert "github.event_name == 'schedule' && needs.follow-main.outputs.result-commit-sha" in identity


def test_python_matrix_installs_no_browser():
    """🖼️ SVG は static_svg が描くので、テストの行列に Chrome / Chromium を入れない。"""
    job = fleet.workflow_job(WORKFLOWS, "test")
    for word in ("chromium", "chrome", "DRAGOWING_PINNED_PLOTLY_JS", "install_ci_chromium"):
        assert word.lower() not in job.lower(), word


def test_graph_chrome_check_is_watched_and_gated():
    """🐺🎭 graph の Chrome 検査は EoRR の見張りの内側で走り、宣言した命題を直後の関門（親の共有アクション sentinel）が判定する。"""
    job = fleet.workflow_job(ROOT, "build", "heatmap-pages.yml")
    wired = fleet.sentinel_gate(job, "python -S scripts/ci_checks.py check-graph-chrome --btk-dir .test-deps/browser-test-kit",
                                timeout=300, silence=120, deps=".test-deps/sentinel", lane="graph", runner="python -S")
    # 🎁 providers (own sources follow main) come from the shared action, on the graph lane only, before the check
    for step in (wired["fetch"], wired["run"]):
        assert "if: matrix.lane == 'graph'\n" in step and "continue-on-error" not in step
    # 📦 the observation is kept once, by the gate (its own artifact), not a second time beside the browser evidence
    evidence = next(step for step in job.split("\n      - ") if "name: graph-browser-evidence" in step)
    assert "if: always() && matrix.lane == 'graph'" in evidence and "sentinel" not in evidence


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
    assert "    needs: [changes, resolve-vendor, vendor-dispatch, test, actionlint, python-result-parity, follow-main]" in job
    assert "    if: ${{ !cancelled() && ((needs.changes.outputs.product_changed == 'true' || github.event_name == 'schedule') && github.event.schedule != '17 0-6,8-23 * * *' || contains(needs.*.result, 'failure')) }}" in job
    assert "      producer-failed: ${{ contains(needs.*.result, 'failure') }}" in job
    assert "      contents: read" in job
    assert "      actions: read" in job
    lint = fleet.workflow_job(ROOT, "actionlint")
    assert "enforce-rfp: true" in lint

def test_numpy_min_lane_is_retired():
    # NumPy itself is used where it is needed; no stdlib stand-in, comparison lane or vendored copy.
    changes = fleet.workflow_job(ROOT, "changes")
    assert "stdlib-substitute" not in changes and "numpy_min" not in changes
    job = fleet.workflow_job(ROOT, "test")
    assert job.count("repository: myon-bioinformatics/Aoi") == 1
    assert job.count("uses: " + SETUP_UV) == 1
    for retired in ("stdlib-real", "stdlib-min", "stdlib-verify-imports", "--no-install-package numpy"):
        assert retired not in job
    assert not (ROOT / "vendor/tools/stdlib_min/numpy_min.py").exists()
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
    with pytest.raises(SystemExit, match="differs from the checked-out blob"):
        verify(queryu_dir=repo)
    with pytest.raises(subprocess.CalledProcessError):
        real(provider.Command(["git", "-C", str(repo), "show", "HEAD:missing.py"]))


def test_resolve_vendor_reads_only_the_canonical_gh_identity():
    job = fleet.workflow_job(WORKFLOWS, "resolve-vendor")
    assert "sparse-checkout: |\n            /vendor/gh_identity/gh_identity.py\n" in job
    assert "sparse-checkout-cone-mode: false" in job
    assert 'python3 -S vendor/gh_identity/gh_identity.py repo-identity myon-bioinformatics/Aoi --expected-id 1402862784 --expected-branch main --head-only --github-output "$GITHUB_OUTPUT"' in job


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
    shared, ghi = module["cli_args"], module["ghi"]
    assert ghi is load_vendored("dragowing_ci_gh_identity", "vendor/gh_identity/gh_identity.py")
    verify = module["cmd_verify_aoi"]
    def git(*args):
        return shared.run_command(shared.Command(["git", "-C", str(tmp_path), *args]), check=True).stdout.strip()
    git("init", "-q")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-qm", "fixture", "--allow-empty")
    expected = git("rev-parse", "HEAD")
    summary = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    calls = []
    def observe(command, **kwargs):
        calls.append((command.argv, kwargs))
        return SimpleNamespace(stdout="", returncode=0)
    monkeypatch.setattr(shared, "run_command", observe)
    assert verify(aoi_dir=tmp_path, expected_sha=expected) == 0
    assert summary.read_text(encoding="utf-8") == f"Aoi {expected}\n"
    with pytest.raises(SystemExit, match="invalid AOI_SHA"):
        verify(aoi_dir=tmp_path, expected_sha="invalid")
    with pytest.raises(SystemExit, match="!= expected"):
        verify(aoi_dir=tmp_path, expected_sha="0" * 40)
    with pytest.raises((ghi.GitInspectionError, OSError, ValueError)):
        verify(aoi_dir=tmp_path / "missing", expected_sha=expected)
    assert calls == [(("uv", "--version"), {"check": True, "capture": False})]
    assert summary.read_text(encoding="utf-8") == f"Aoi {expected}\n"


@pytest.mark.parametrize("report", [None, "reports/with space.xml"])
def test_follow_main_check_stages_the_ci_onto_pin_and_cccc_distribution(monkeypatch, tmp_path, report):
    # The automatic push is gated on the same ONTO graph and CCCC distribution tests as the test job;
    # the ONTO SHA is read from ci.yml, never restated in scripts/ci_checks.py.
    import re
    from runpy import run_path
    from types import SimpleNamespace

    module = run_path(str(ROOT / "scripts/ci_checks.py"))
    shared, ghi, check = module["cli_args"], module["ghi"], module["cmd_follow_main_check"]
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    job = fleet.workflow_job(ROOT, "test")
    pin, = re.findall(r"repository: myon-bioinformatics/ONTO\n\s+ref: ([0-9a-f]{40})\b", job)
    assert pin not in (ROOT / "scripts/ci_checks.py").read_text(encoding="utf-8")
    follow = fleet.workflow_job(ROOT, "follow-main")
    assert "      junit-report: true" in follow
    assert '--junitxml="$RUNNER_TEMP/follow-main-junit.xml"' in follow
    assert "artifact-pattern: junit-py*" in fleet.workflow_job(ROOT, "failure-identity")
    target = tmp_path / ".github/workflows/ci.yml"
    target.parent.mkdir(parents=True)
    target.write_text(workflow, encoding="utf-8")
    monkeypatch.setitem(check.__globals__, "ROOT", tmp_path)
    calls, head = [], [pin]
    def observe(command, **kwargs):
        calls.append((list(command.argv), kwargs))
        return SimpleNamespace(stdout="", returncode=0)
    monkeypatch.setattr(shared, "run_command", observe)
    monkeypatch.setattr(ghi, "checkout_sha", lambda root: head[0])
    args = ["follow-main-check"] + (["--junitxml", report] if report else [])
    assert module["main"](args) == 0
    argv = [call[0] for call in calls]
    deps = tmp_path / ".test-deps"
    assert ["git", "fetch", "-q", "--depth", "1", "--filter=blob:none", "https://github.com/myon-bioinformatics/ONTO", pin] in argv
    for sparse in (["ontolib/knowledgegraph.py", "ontolib/graph_algorithms.py"], ["cccclib/distribution.py"]):
        assert ["git", "sparse-checkout", "set", "--no-cone", *sparse] in argv  # the files the test job stages
        assert all(f"            {path}" in job or f"sparse-checkout: {path}" in job for path in sparse)
    pytest_argv, kwargs = calls[-1]
    expected = ["uv", "run", "--locked", "pytest", "-q"]
    if report:
        expected.append(f"--junitxml={tmp_path / report}")
    assert pytest_argv == expected and kwargs["check"] is True
    env = kwargs["env"]
    assert env["AOI_ROOT"] == str(deps / "aoi")
    assert env["DRAGOWING_ONTO_ROOT"] == str(deps / "onto-graph/ontolib")
    assert env["DRAGOWING_DISTRIBUTION_AUDIT"] == str(deps / "cccc/cccclib/distribution.py")
    for name in ("DRAGOWING_ONTO_ROOT", "DRAGOWING_DISTRIBUTION_AUDIT"):
        assert f"          {name}: " in job
    head[0] = "0" * 40  # a staged checkout that is not the pinned commit never reaches pytest
    calls.clear()
    with pytest.raises(SystemExit, match="ONTO pin"):
        check()
    assert not any(call[0][:2] == ["uv", "run"] for call in calls)
    for broken in (workflow.replace(pin, "main"), workflow.replace(pin, pin[:12]), workflow + job):
        target.write_text(broken, encoding="utf-8")
        with pytest.raises(SystemExit, match="exactly one full ONTO SHA"):
            check()


def test_sparse_resolve_bootstrap_needs_no_drawing_module(tmp_path):
    """Stage the exact sparse checkout paths, without any drawing module."""
    import shutil
    for name in ("scripts/ci_checks.py", "dragolib/__init__.py",
                 "vendor/cli_args/cli_args.py", "vendor/gh_identity/gh_identity.py"):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    cli = load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py")
    result = cli.run_command(
        cli.Command([sys.executable, "-I", "-S", "-c",
                     "import runpy,sys; g=runpy.run_path(sys.argv[1]); "
                     "assert 'dragowing' not in sys.modules; "
                     "assert callable(g['cmd_verify_aoi'])",
                     str(tmp_path / "scripts/ci_checks.py")]),
        cwd=tmp_path, check=True,
    )
    assert result.returncode == 0


def test_published_ffss_gallery_reuses_frozen_records(tmp_path):
    import json
    from xml.etree import ElementTree

    from dragowing import ffss_figures, figure_svg, read_ffss

    records = ROOT / "tests" / "ffss_records.jsonl"
    run_cli = load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py").run_cli

    output = tmp_path / "demos" / "ffss"
    result = run_cli(ROOT / "scripts/ci_checks.py", "build-ffss-gallery", "--out", str(output),
                     python_options=("-S",))
    assert result.returncode == 0, result.stderr
    expected = ffss_figures(read_ffss(records))
    actual = {path.stem: path for path in output.iterdir()}
    assert set(actual) == set(expected)
    for name, spec in expected.items():
        assert actual[name].read_bytes() == figure_svg(spec)
        assert ElementTree.parse(actual[name]).getroot().tag == "{http://www.w3.org/2000/svg}svg"
    guide = load_vendored("dragowing_json_structure", "vendor/ironmate/ironlib/json_structure.py").parse_toon((ROOT / "docs" / "guide.page.toon").read_text(encoding="utf-8"))
    demos = guide["blocks"][1]["tabs"][2]["blocks"]
    section = next(block for block in demos if block["type"] == "section")
    gallery, = [block for block in section["blocks"] if block["type"] == "gallery"]
    assert [(item["title"], item["src"], item["href"]) for item in gallery["items"]] == [
        (f"FFSS {name}", *[f"./demos/ffss/{name}.svg"] * 2) for name in expected]
