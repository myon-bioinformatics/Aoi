"""Independent arithmetic oracle plus protocol and measurement checks."""
import hashlib
import importlib.util
import math
import os
import sys
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]

def load(name):
    spec = importlib.util.spec_from_file_location('nano_' + name, ROOT / 'scripts/nano' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(sys.platform == 'linux', 'Linux-only measurement harness')
class MeasurementTests(unittest.TestCase):
    def test_cli_rejects_unexpected_python_before_install(self):
        benchmark = load('benchmark')
        actual = f'{sys.version_info.major}.{sys.version_info.minor}'
        with patch('signal.alarm'), patch('sys.stderr'), patch('sys.stdout'), \
             patch.object(benchmark, 'benchmark',
                          return_value={'equivalent': True, 'inputs_unchanged': True}) as execute:
            with self.assertRaises(SystemExit) as rejected:
                benchmark.main(['--output', 'unused', '--expected-python', '3.999'])
            self.assertEqual(rejected.exception.code, 2)
            execute.assert_not_called()
            self.assertEqual(benchmark.main(['--output', 'unused', '--expected-python', actual]), 0)
            execute.assert_called_once_with(Path('unused'), 'uv', 3, 4)

    def test_observer_inputs_are_recorded_and_mutation_rejected(self):
        import json

        names = ('uv.lock', 'pyproject.toml', 'vendor/yourself.py',
                 'vendor/cli_args.py', 'aoi_paths.py', 'workload.py',
                 'pythdragoras/pythlib/season.py', 'pythdragoras/pythdragoras.py')
        cases = [(None, None)] + [(name, action) for name in names
                                  for action in ('change', 'remove')]
        for name, action in cases:
            with self.subTest(name=name, action=action), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                for item in names:
                    path = root / item
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(item.encode())
                benchmark = load('benchmark')
                output = root / 'output'

                def fake_run(argv, **kwargs):
                    if argv[0] == 'git' or argv[-1] == '--version':
                        return SimpleNamespace(stdout='fixture\n')
                    if action == 'change':
                        (root / name).write_bytes(b'changed')
                    elif action == 'remove':
                        (root / name).unlink()
                    raise RuntimeError('stop before installation')

                with patch.object(benchmark, 'ROOT', root), \
                     patch.object(benchmark, 'WORKLOAD', root / 'workload.py'), \
                     patch.object(benchmark, 'run', side_effect=fake_run):
                    with self.assertRaisesRegex(RuntimeError, 'stop before installation'):
                        benchmark.benchmark(output, 'uv')
                result = json.loads((output / 'result.json').read_text())
                self.assertEqual(result['input_sha256'], {
                    item: hashlib.sha256(item.encode()).hexdigest() for item in names})
                self.assertEqual(result['workload_sha256'], result['input_sha256']['workload.py'])
                self.assertIs(result['inputs_unchanged'], action is None)
                self.assertEqual(result.get('input_recheck_error'),
                                 'FileNotFoundError' if action == 'remove' else None)

    def test_disk_bytes_exclude_base_interpreter_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'file').write_bytes(b'abc')
            (path / 'link').symlink_to(path / 'file')
            self.assertEqual(load('benchmark').directory_bytes(path), 3)

    def test_isolated_worker_reports_actual_memory(self):
        result = load('benchmark').observe(sys.executable, 1, os.environ.copy())
        self.assertGreater(result['sum_resident_bytes_at_barrier'], 0)
        self.assertGreater(result['process_peak_rss_bytes'][0], 0)

    def test_missing_worker_rss_is_not_counted_as_zero(self):
        benchmark = load('benchmark')
        with tempfile.TemporaryDirectory() as directory:
            worker = Path(directory) / 'worker.py'
            worker.write_text(
                "import json, sys\n"
                "print(json.dumps(dict(cases={}, resident_bytes=None, "
                "resident_reason='PermissionError', peak_rss_bytes=0, "
                "peak_rss_reason=None)), flush=True)\n"
                "sys.stdin.readline()\n"
            )
            with patch.object(benchmark, 'WORKLOAD', worker):
                with self.assertRaisesRegex(RuntimeError, 'PermissionError'):
                    benchmark.observe(sys.executable, 1, os.environ.copy())


@unittest.skipUnless(sys.platform == 'linux', 'Linux-only experiment worker')
class ResearchOracleTests(unittest.TestCase):
    def test_worker_observes_each_counter_once_and_preserves_missing(self):
        worker = load('workload')
        with patch.object(worker, 'evaluate', return_value={}), \
             patch.object(worker.yourself, 'process_resident_rss',
                          return_value={'resident_rss_bytes': 0, 'reason': None}) as current, \
             patch.object(worker.yourself, 'process_peak_rss',
                          return_value={'peak_rss_bytes': None, 'reason': 'unsupported_platform'}) as peak:
            result = worker.report()
        current.assert_called_once_with()
        peak.assert_called_once_with()
        self.assertEqual(result['resident_bytes'], 0)
        self.assertIsNone(result['peak_rss_bytes'])
        self.assertEqual(result['peak_rss_reason'], 'unsupported_platform')

    def test_real_polars_agrees_with_independent_scalar_math(self):
        worker = load('workload')
        rows = worker.evaluate('valid')['output']
        self.assertEqual(len(rows), 4)
        for row in rows:
            if row['team'] == 'A':
                probabilities = [.55, .5] if row['model'] == 'fixed' else [.6, .52]
                wins = [70, 60]
            else:
                probabilities = [.45] if row['model'] == 'fixed' else [.4]
                wins = [40]
            excess = sum(w - 120*p for w, p in zip(wins, probabilities))
            variance = sum(120*p*(1-p) for p in probabilities)
            z = excess / math.sqrt(variance)
            self.assertAlmostEqual(row['excess_wins'], excess)
            self.assertAlmostEqual(row['z'], z)
            self.assertAlmostEqual(row['p_two_sided'], math.erfc(abs(z)/math.sqrt(2)))

    def test_invalid_inputs_produce_errors_and_empty_is_valid(self):
        worker = load('workload')
        for case in ('missing-column', 'bad-type'):
            self.assertIsNone(worker.evaluate(case)['output'])
            self.assertTrue(worker.evaluate(case)['error']['message'])
        self.assertEqual(worker.evaluate('empty'), {'output': [], 'error': None})


if __name__ == '__main__':
    unittest.main()
