"""Live Aoi launcher contracts, with no test-side subprocess wrapper.

This suite is stdlib-only and can run on both supported Python lanes.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

import aoi


ROOT = Path(__file__).resolve().parents[1]
CLI = aoi.aoi_paths.load_cli_args()
Command, CommandResult, run_cli = CLI.Command, CLI.CommandResult, CLI.run_cli


class LiveLauncherTests(unittest.TestCase):
    def test_main_delegates_exact_command_and_environment(self):
        argv = [sys.executable, "-I", "-S", "-c", "print('ok')"]
        env = {"AOI_ROOT": "/fixture", "AOI_RESEARCH_CYCLE": "test-cycle"}
        expected = Command(tuple(argv))
        execute = Mock(return_value=CommandResult(expected.argv, 17, "", "", True))
        with (
            patch.object(aoi, "launch", return_value=(argv, env)) as launch,
            patch.object(CLI, "run_command", execute),
        ):
            self.assertEqual(aoi.main(["queryu", "--help"]), 17)
        launch.assert_called_once_with(["queryu", "--help"])
        execute.assert_called_once_with(expected, env=env, capture=False)

    def test_no_target_keeps_posix_exports_without_loading_the_runner(self):
        with patch.object(aoi.aoi_paths, "load_cli_args", side_effect=AssertionError("unexpected runner load")):
            stdout = StringIO()
            with redirect_stdout(stdout):
                self.assertEqual(aoi.main([]), 0)
        lines = stdout.getvalue().splitlines()
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].startswith("export AOI_ROOT="))
        self.assertTrue(lines[1].startswith("export AOI_RESEARCH_CYCLE="))
        self.assertTrue(lines[2].startswith("export PYTHONPATH="))

    def test_provider_identity_and_conflicting_module_entries(self):
        self.assertIs(aoi.aoi_paths.load_cli_args(), CLI)
        self.assertEqual(Path(CLI.__file__).resolve(), ROOT / "vendor/cli_args.py")
        for foreign in (None, SimpleNamespace(), SimpleNamespace(__file__=42),
                        SimpleNamespace(__file__=__file__)):
            with self.subTest(foreign=foreign), patch.dict(sys.modules, {"aoi_cli_args": foreign}):
                with self.assertRaises(ImportError):
                    aoi.aoi_paths.load_cli_args()

    def test_real_child_inherits_stdin_stdout_stderr_exit_and_flags(self):
        """Nested cli_args calls expose Aoi's *real* inherited child streams."""
        with tempfile.TemporaryDirectory(prefix="aoi-cli-contract-") as directory:
            checkout = Path(directory).resolve()
            caller_dir = checkout / "caller"
            caller_dir.mkdir()
            probe = checkout / "probe.py"
            probe.write_text(
                "import json, os, sys\n"
                "received = sys.stdin.read()\n"
                "print(json.dumps({\n"
                "    'argv': sys.argv,\n"
                "    'root': os.environ['AOI_ROOT'],\n"
                "    'cycle': os.environ['AOI_RESEARCH_CYCLE'],\n"
                "    'env_caller': os.environ['PYTHONPATH'].split(os.pathsep)[0],\n"
                "    'path_caller': os.environ['PYTHONPATH'].split(os.pathsep)[0] in sys.path,\n"
                "    'isolated': sys.flags.isolated,\n"
                "    'ignore_environment': sys.flags.ignore_environment,\n"
                "    'safe_path': sys.flags.safe_path,\n"
                "    'no_site': sys.flags.no_site,\n"
                "    'dont_write_bytecode': sys.flags.dont_write_bytecode,\n"
                "    'effective_write_suppression': sys.dont_write_bytecode,\n"
                "}))\n"
                "sys.stdout.write(received)\n"
                "print('child-stderr', file=sys.stderr)\n"
                "raise SystemExit(23)\n",
                encoding="utf-8",
            )
            runner = (
                "import sys; from pathlib import Path; "
                "sys.path.insert(0, sys.argv[1]); import aoi; "
                "aoi.ROOT = Path(sys.argv[2]).resolve(); "
                "raise SystemExit(aoi.main(['probe.py', '引数 ; $(echo not-a-shell)']))"
            )
            env = {
                **{key: value for key, value in os.environ.items()
                   if key not in ("PYTHONSAFEPATH", "PYTHONNOUSERSITE",
                                  "PYTHONDONTWRITEBYTECODE")},
                "AOI_RESEARCH_CYCLE": "cycle-contract",
                "PYTHONPATH": str(caller_dir),
                "PYTHONIOENCODING": "utf-8",
            }
            cases = [(flags, False) for flags in ((), ("-S",), ("-P",), ("-E",),
                     ("-I",), ("-I", "-S"), ("-B",), ("-E", "-B"), ("-I", "-S", "-B"))]
            cases += [((), True), (("-I",), True)]
            for flags, env_suppression in cases:
                with self.subTest(flags=flags, env_suppression=env_suppression):
                    case_env = {**env, **({"PYTHONDONTWRITEBYTECODE": "1"} if env_suppression else {})}
                    completed = run_cli(
                        "-c", runner, str(ROOT), str(checkout),
                        python_options=flags, env=case_env, cwd=ROOT,
                        stdin="標準入力 with spaces\n", timeout=30,
                    )
                    self.assertEqual(completed.returncode, 23, completed.stderr)
                    self.assertFalse(completed.timed_out)
                    self.assertEqual(completed.stderr, "child-stderr\n")
                    metadata, echo = completed.stdout.split("\n", 1)
                    info = json.loads(metadata)
                    self.assertEqual(echo, "標準入力 with spaces\n")
                    self.assertEqual(
                        info["argv"],
                        [str(probe), "引数 ; $(echo not-a-shell)"],
                    )
                    self.assertEqual(info["root"], str(checkout))
                    self.assertEqual(info["cycle"], "cycle-contract")
                    self.assertEqual(info["env_caller"], str(caller_dir))
                    self.assertEqual(info["path_caller"], "-I" not in flags and "-E" not in flags)
                    self.assertEqual(bool(info["isolated"]), "-I" in flags)
                    self.assertEqual(bool(info["ignore_environment"]), "-I" in flags or "-E" in flags)
                    self.assertEqual(bool(info["safe_path"]), "-I" in flags or "-P" in flags)
                    self.assertEqual(bool(info["no_site"]), "-S" in flags)
                    suppressed = "-B" in flags or (env_suppression and "-I" not in flags and "-E" not in flags)
                    self.assertEqual(bool(info["dont_write_bytecode"]), suppressed)
                    self.assertEqual(info["effective_write_suppression"], suppressed)

PROVIDER = (ROOT / "vendor/cli_args.py").read_text(encoding="utf-8")  # the bootstrap needs cli_args' own load_vendored


class ProviderBootstrapTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = root / "vendor/cli_args.py"
        self.source.parent.mkdir()
        self.enterContext(patch.object(aoi.aoi_paths, "__file__", str(root / "aoi_paths.py")))
        self.enterContext(patch.dict(sys.modules))
        sys.modules.pop("aoi_cli_args", None)

    def test_failed_import_cleans_identity_and_allows_retry(self):
        self.source.write_text("raise RuntimeError('provider failed')\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "provider failed"):
            aoi.aoi_paths.load_cli_args()
        self.assertNotIn("aoi_cli_args", sys.modules)
        self.source.write_text(PROVIDER + "READY = True\n", encoding="utf-8")
        loaded = aoi.aoi_paths.load_cli_args()
        self.assertTrue(loaded.READY)
        self.assertIs(aoi.aoi_paths.load_cli_args(), loaded)

    def test_concurrent_call_waits_for_complete_initialization(self):
        started, release, second_started = Event(), Event(), Event()
        sys.modules["_aoi_bootstrap_test_gate"] = SimpleNamespace(started=started, release=release)
        gate = ("from _aoi_bootstrap_test_gate import started, release\n"
                "started.set()\n"
                "assert release.wait(5), 'bootstrap test timed out'\n")
        future = "from __future__ import annotations\n"
        self.source.write_text(PROVIDER.replace(future, future + gate, 1) + "READY = True\n", encoding="utf-8")

        def second_call():
            second_started.set()
            return aoi.aoi_paths.load_cli_args().READY

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(aoi.aoi_paths.load_cli_args)
            try:
                self.assertTrue(started.wait(5))
                second = pool.submit(second_call)
                self.assertTrue(second_started.wait(5))
                with self.assertRaises(TimeoutError):
                    second.result(timeout=0.1)
            finally:
                release.set()
            self.assertTrue(first.result(timeout=5).READY)
            self.assertTrue(second.result(timeout=5))


if __name__ == "__main__":
    unittest.main()
