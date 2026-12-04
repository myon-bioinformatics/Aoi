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
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

import aoi


ROOT = Path(__file__).resolve().parents[1]
CLI = aoi._cli_runner()
Command, CommandResult, run_cli = (CLI[name] for name in ("Command", "CommandResult", "run_cli"))


class LiveLauncherTests(unittest.TestCase):
    def test_main_delegates_exact_command_and_environment(self):
        argv = [sys.executable, "-I", "-S", "-c", "print('ok')"]
        env = {"AOI_ROOT": "/fixture", "AOI_RESEARCH_CYCLE": "test-cycle"}
        expected = Command(tuple(argv))
        execute = Mock(return_value=CommandResult(expected.argv, 17, "", "", True))
        with (
            patch.object(aoi, "launch", return_value=(argv, env)) as launch,
            patch.object(aoi, "_cli_runner", return_value={**CLI, "run_command": execute}),
        ):
            self.assertEqual(aoi.main(["queryu", "--help"]), 17)
        launch.assert_called_once_with(["queryu", "--help"])
        execute.assert_called_once_with(expected, env=env, capture=False)

    def test_no_target_keeps_posix_exports_without_loading_the_runner(self):
        with patch.object(aoi, "_cli_runner", side_effect=AssertionError("unexpected runner load")):
            stdout = StringIO()
            with redirect_stdout(stdout):
                self.assertEqual(aoi.main([]), 0)
        lines = stdout.getvalue().splitlines()
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].startswith("export AOI_ROOT="))
        self.assertTrue(lines[1].startswith("export AOI_RESEARCH_CYCLE="))
        self.assertTrue(lines[2].startswith("export PYTHONPATH="))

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
                   if key not in ("PYTHONSAFEPATH", "PYTHONNOUSERSITE")},
                "AOI_RESEARCH_CYCLE": "cycle-contract",
                "PYTHONPATH": str(caller_dir),
                "PYTHONIOENCODING": "utf-8",
            }
            for flags in ((), ("-S",), ("-P",), ("-E",), ("-I",), ("-I", "-S")):
                with self.subTest(flags=flags):
                    completed = run_cli(
                        "-c", runner, str(ROOT), str(checkout),
                        python_options=flags, env=env, cwd=ROOT,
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


if __name__ == "__main__":
    unittest.main()
