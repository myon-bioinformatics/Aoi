"""🌐 Fleet contracts through the parent's shared checks (vendor/fleet_check.py):
🔒 vendor lock · 📌 parent pins · ⏱️ benchmark guard (-S / -O) · 🧾 CI source receipts.

Aoi は子を subtree で持ち、全部の子のテストを1回の pytest で動かす。最上位の `vendor` パッケージは子どうしで
ぶつかるので、fleet_check はファイルの場所から固有の名前で読み込む。
"""
import sys
import hashlib, os, subprocess, unittest
from pathlib import Path

import pytest


from _cli import load_vendored


ROOT = Path(__file__).resolve().parents[1]
fleet = load_vendored("queryu_fleet_check", "vendor/fleet_check.py")

PARENT_WORKFLOW_PIN = "main"  # 🔁 own sources follow main, as the siblings' do (2026-12-01)
ACCEPTED = {"vendor/fleet_check.py": "eee8c096fc753465a5d5a26264e64c12e555638f",
            "vendor/cli_args.py": "66fe7314b8a4f4069ccafa48f6ec442aee934ae5",
            "vendor/cli_args-LICENSE": "66fe7314b8a4f4069ccafa48f6ec442aee934ae5",
            "vendor/cacherecycle.py": "0419cb935504f2c1ee6d1f05a6f4bd8a05d33bde",        # 📜 CaChereCyCle #37 (spell)
            "vendor/CaChereCyCle-LICENSE": "0419cb935504f2c1ee6d1f05a6f4bd8a05d33bde"}
SOURCES = {  # destination -> (repository, source)
    "vendor/aoi/shrink/numpy_min.py": ("myon-bioinformatics/Aoi", "shrink/numpy_min.py"),
    "vendor/fleet_check.py": (fleet.PARENT, "fleet_check.py"),
    "vendor/cli_args.py": ("myon-bioinformatics/cli_args", "cli_args.py"),
    "vendor/cli_args-LICENSE": ("myon-bioinformatics/cli_args", "LICENSE"),
    "vendor/cacherecycle.py": ("myon-bioinformatics/CaChereCyCle", "cacherecycle.py"),
    "vendor/CaChereCyCle-LICENSE": ("myon-bioinformatics/CaChereCyCle", "LICENSE"),
}


# ==== 🔒 vendor lock（旧 test_queryu_numpy_min.py の lock 照合。Aoi の checkout とのずれは test_queryu_numpy_min.py に残した）

def test_vendor_loading_delegates_to_locked_cli_args():
    from unittest.mock import patch

    provider = load_vendored("queryu_cli_args", "vendor/cli_args.py")
    with patch.object(provider, "load_vendored", wraps=provider.load_vendored) as delegate:
        assert load_vendored("queryu_fleet_check", "vendor/fleet_check.py") is fleet
        delegate.assert_called_once_with("queryu_fleet_check", ROOT / "vendor/fleet_check.py")


def test_vendor_lock_matches_vendored_copy():
    rows = fleet.check_lock(ROOT, commits=ACCEPTED)
    assert {where: (row["repository"], row["source"]) for where, row in rows.items()} == SOURCES
    for row in rows.values():
        assert set(row) == {"repository", "ref", "commit", "source", "destination", "blob_sha", "sha256"}


# ==== 📌 parent pins: local rollout contract; adopted vendor locks are deliberately independent

def test_parent_workflow_references_use_reviewed_rollout_commit():
    refs = fleet.parent_refs(ROOT)  # mutable and shortened references are captured too
    assert refs, "shared parent references must remain observable"
    assert set(refs) == {PARENT_WORKFLOW_PIN}, refs


# ==== ⏱️ benchmark: scripts/benchmark_query_retention.py in normal and optimized subprocesses（旧 test_queryu_cache.py）

# 比較の基準（旧 cache_share.py の代わり）: 今の share.query に、差し替えられる _rows を通す
BASELINE = b"""import queryu
from unittest import mock
def _rows(cache):
    return queryu._share_rows(cache)
def query(cache, **kw):
    with mock.patch.object(queryu, "_share_rows", lambda c: _rows(c)):
        return queryu.share.query(cache, **kw)
"""


class BenchmarkValidationTests(unittest.TestCase):
    def test_parity_in_both_interpreter_modes(self):
        for optimized in (False, True):
            for mismatch in (False, True):
                with self.subTest(optimized=optimized, mismatch=mismatch):
                    patch = f"g['subprocess'].check_output = mock.Mock(return_value={BASELINE!r})\n"
                    if mismatch:
                        patch += "g['queryu'].share.query = mock.Mock(side_effect=[['first'], ['different']])\n"
                    result = fleet.run_main(ROOT, "scripts/benchmark_query_retention.py", patch, optimized=optimized)
                    if mismatch:
                        self.assertEqual(result.returncode, 1, result.stderr)
                        self.assertEqual(result.stdout, '')
                        self.assertIn('result mismatch', result.stderr)
                    else:
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertTrue(result.stdout.startswith('{'), result.stdout)


# ==== 🧾 CI receipts（旧 test_ci_blueprobe_sources.py）: select the pinned layout without relaxing byte identity


@pytest.mark.parametrize('layout', ['probelib/', '', 'npb/'])
@pytest.mark.parametrize('damage', ['none', 'missing', 'changed'])
def test_source_receipts(tmp_path, layout, damage, monkeypatch):
    import sys
    sys.path.insert(0, str(ROOT / 'scripts'))
    import ci_checks

    repo = tmp_path / 'repo'
    repo.mkdir()
    subprocess.run(['git', 'init', '-q', str(repo)], check=True)
    files = ['blueprobe.py', layout + 'npb_calendar.py', layout + 'npb_team_annual.py']
    for name in files:
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('# pinned ' + name + '\n')
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                    'commit', '-qm', 'fixture'], check=True)
    target = repo / files[-1]
    if damage == 'missing':
        target.unlink()
    elif damage == 'changed':
        target.write_text('# not the pinned blob\n')
    summary = tmp_path / 'summary'
    monkeypatch.setenv('GITHUB_STEP_SUMMARY', str(summary))
    try:
        ci_checks.check_source(repo, 'blueprobe.py', strict=True)
        ci_checks.check_npb_source(repo, 'npb_calendar.py', strict=True)
        ci_checks.check_npb_source(repo, 'npb_team_annual.py', strict=True)
        ok = True
    except SystemExit:
        ok = False
    assert ok == (damage == 'none' and layout == 'probelib/')
    if ok:
        for name in files:
            path = repo / name
            assert f'{path}: {hashlib.sha256(path.read_bytes()).hexdigest()}' in summary.read_text()


# 🧰 Scripts: 📝 each one describes itself and ⌨️ one that reads sys.argv declares its arguments (argparse /
# cli_args). Read with ast, never run; the portfolio's script catalog reads the same facts.

class ScriptsDescribeThemselves(unittest.TestCase):
    def test_every_script_has_a_description_and_declared_arguments(self):
        fleet.check_scripts(fleet.repo_root(__file__))

    def test_pull_request_ci_stays_quick(self):
        # ⏱ push limited to branches, superseded PR runs cancelled, every job timed (fleet_check.check_ci)
        fleet.check_ci(fleet.repo_root(__file__))

    def test_queryu_imports_only_the_standard_library_its_core_and_blueprobe(self):
        root = fleet.repo_root(__file__)
        fleet.check_imports(root, "queryu.py", allow=("blueprobe", "probelib"))

    def test_no_top_level_vendor_package_imports(self):
        assert fleet.check_no_vendor_package_imports(ROOT) == []


def test_parity_has_only_the_automatic_ci_entry():
    assert not (ROOT / ".github/workflows/python-result-parity.yml").exists()
    parity = fleet.workflow_job(ROOT, "python-result-parity")
    assert "github.event_name == 'pull_request' || github.event_name == 'push'" in parity
    assert parity.count('candidate-versions: "3.12"') == 2
    assert parity.count("compare-python-results@main") == 2
    assert "Compare emoji lookup against Python 3.15" in parity
    assert "Compare offline cache snapshots against Python 3.15" in parity


def test_shared_failure_handoff_declarations():
    # Repository-specific expectations using the existing shared job reader.
    job = fleet.workflow_job(ROOT, "failure-identity")
    assert "    needs: [changes, resolve-vendor, test, actionlint, python-result-parity]" in job
    assert "    if: ${{ !cancelled() && (needs.changes.outputs.product_changed == 'true' || github.event_name == 'schedule' || contains(needs.*.result, 'failure')) }}" in job
    assert "      producer-failed: ${{ contains(needs.*.result, 'failure') }}" in job
    assert "      contents: read" in job
    assert "      actions: read" in job
    lint = fleet.workflow_job(ROOT, "actionlint")
    assert "enforce-rfp: true" in lint
    test_job = fleet.workflow_job(ROOT, "test")
    assert "sudo apt-get" not in test_job
    assert ".nano-apt/ci/nano_apt.py --list ci/apt-lapack.txt --install --strict" in test_job
    assert (ROOT / "ci/apt-lapack.txt").is_file()
