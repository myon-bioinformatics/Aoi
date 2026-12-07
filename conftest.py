"""Aoi root test setup: AOI_ROOT for subtree children, the NPB team table for QueRyu, distinct test module names."""
import importlib.util
import os
import sys
from pathlib import Path

import pytest

import aoi_paths

# 子（queryu/ など）の conftest.py は Aoi の場所を AOI_ROOT で受け取る。Aoi の中ではここで入れる
os.environ.setdefault("AOI_ROOT", str(aoi_paths.resolve_aoi_root(anchor=Path(__file__))))


def _install_npb_teams():
    """QueRyu's ask holds no team table; Aoi passes the NPB one (aoi_npb.TEAMS)."""
    from queryulib import ask
    import aoi_npb
    ask.set_teams(aoi_npb.TEAMS)


_install_npb_teams()


@pytest.fixture(scope="session")
def aoi_root() -> Path:
    return aoi_paths.resolve_aoi_root(anchor=Path(__file__))


class _DistinctBasenameModule(pytest.Module):
    """Import one test file under a path-derived module name."""

    def _getobj(self):
        path = self.path.resolve()
        root = Path(self.config.rootpath).resolve()
        try:
            rel = path.relative_to(root)
        except ValueError:
            rel = path
        module_name = 'aoi_test_' + '_'.join(rel.with_suffix('').parts)
        cached = sys.modules.get(module_name)
        if cached is not None and Path(getattr(cached, '__file__', '') or '').resolve() == path:
            return cached
        spec = importlib.util.spec_from_file_location(module_name, path)
        if spec is None or spec.loader is None:
            raise ImportError(path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        try:
            spec.loader.exec_module(module)
        except Exception:
            sys.modules.pop(module_name, None)
            raise
        self.config.pluginmanager.consider_module(module)
        return module


_DISTINCT_BASENAMES = frozenset({
    # Pure subtrees ship the same basename. Pytest's default import mode loads
    # it once, then aborts when the next copy does not match.
    'test_no_sibling_imports.py',
    'test_vendor_lock.py',
    'test_node_launcher_regressions.py',
    # DRAgoWing と SakAnalytics が、別々の中身で同じ名前の検査を持つ（SakAnalytics #36）。
    'test_benchmark_optimization_guard.py',
    # QueRyu（#33〜#43）と DRAgoWing が、別々の中身で同じ名前の検査を持つ。
    'test_benchmark_validation.py',
    # PythDRagoras #46 と SakAnalytics が、別々の中身で同じ名前の検査を持つ。
    'test_standalone_examples.py',
    # 子リポジトリは親の共通検査（vendor/fleet_check.py）を呼ぶ検査を、組織共通の名前 test_fleet.py で持つ
    # （SakAnalytics #46・PythDRagoras #48 から。中身はリポジトリごとに違う）。
    'test_fleet.py',
})


@pytest.hookimpl(tryfirst=True)
def pytest_pycollect_makemodule(module_path, parent):
    if module_path.name not in _DISTINCT_BASENAMES:
        return None
    return _DistinctBasenameModule.from_parent(parent, path=module_path)
