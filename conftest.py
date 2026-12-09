"""Optional cross-repository integration with an explicit fail-closed mode, and the shared no-network guard."""
import os, socket
from pathlib import Path; from unittest.mock import Mock

import pytest


LAB_INTEGRATION_NODE_IDS = {
    'tests/test_blueprobe_html_source.py::test_optional_real_lab_extractor_reuses_all_calendar_rows',
    'tests/test_blueprobe_html_compare.py::test_real_saved_npb_fixture_coverage_and_css',
    'tests/test_blueprobe_html_compare.py::test_real_saved_stylesheet_relocation_and_stale_references',
    'tests/test_blueprobe_html_source.py::test_verified_cache_real_lab_snapshot_replay',
}
_LAB_REPORTS = pytest.StashKey[dict[str, dict[str, str]]]()


def pytest_addoption(parser):
    parser.addoption(
        '--require-blueprobe-lab-integration', action='store_true',
        help='Require all real offline MAKIMONO regressions to pass without skips.',
    )


def pytest_configure(config):
    config.stash[_LAB_REPORTS] = {}


@pytest.fixture
def no_network(monkeypatch):
    """Any socket use fails the test (saved-page tests and the lab integration)."""
    blocked = Mock(side_effect=AssertionError('unexpected network'))
    monkeypatch.setattr(socket.socket, 'connect', blocked)
    monkeypatch.setattr(socket.socket, 'connect_ex', blocked)
    monkeypatch.setattr(socket, 'create_connection', blocked)
    monkeypatch.setattr(socket, 'getaddrinfo', blocked)


@pytest.fixture
def lab_html_snapshot(pytestconfig, no_network):
    if not pytestconfig.getoption('--require-blueprobe-lab-integration'):
        return pytest.importorskip('makimono', reason='optional cross-repository integration')
    source_root = os.environ.get('AOI_LAB_SOURCE_ROOT')
    if not source_root:
        pytest.fail('--require-blueprobe-lab-integration requires AOI_LAB_SOURCE_ROOT', pytrace=False)
    root = Path(source_root).resolve()
    try:
        import makimono
        origins = {
            'extract': 'makimonolib/adapters/html_snapshot.py',
            'inspect_css': 'makimonolib/adapters/css_inspect.py',
            'extract_snapshot': 'makimonolib/source_access.py',
        }
        if Path(makimono.__file__).resolve() != root / 'makimono.py':
            pytest.fail(f'Unexpected MAKIMONO public module: {makimono.__file__}', pytrace=False)
        for name, relative in origins.items():
            origin = Path(getattr(makimono, name).__code__.co_filename).resolve()
            if origin != root / relative:
                pytest.fail(f'{name} imported from {origin}; expected {root / relative}', pytrace=False)
    except (ImportError, AttributeError) as exc:
        pytest.fail(f'Required MAKIMONO public API unavailable: {exc}', pytrace=False)
    return makimono


@pytest.fixture
def lab_source_access(lab_html_snapshot):
    return lab_html_snapshot


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if item.config.getoption('--require-blueprobe-lab-integration') and report.nodeid in LAB_INTEGRATION_NODE_IDS:
        phases = item.config.stash[_LAB_REPORTS].setdefault(report.nodeid, {})
        phases[report.when] = report.outcome


def pytest_sessionfinish(session, exitstatus):
    if not session.config.getoption('--require-blueprobe-lab-integration'):
        return
    reports = session.config.stash[_LAB_REPORTS]
    passed = {'setup': 'passed', 'call': 'passed', 'teardown': 'passed'}
    incomplete = sorted(node_id for node_id in LAB_INTEGRATION_NODE_IDS
                        if reports.get(node_id) != passed)
    if incomplete:
        # A skip, xfail, deselection, or an accidentally narrowed test command
        # must never turn the dedicated integration check green.
        if exitstatus == pytest.ExitCode.OK:
            session.exitstatus = pytest.ExitCode.TESTS_FAILED
        terminal = session.config.pluginmanager.get_plugin('terminalreporter')
        if terminal is not None:
            terminal.write_sep('=', 'required lab integration tests did not pass')
            for node_id in incomplete:
                terminal.write_line(f'{node_id}: {reports.get(node_id, "not run")}')
