"""research/symbolic-syntax: pre-registered catalog identity checks."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/symbolic-syntax/symbolic_syntax_math.py"
# Optional sibling / env checkout pinned in README (SSIS PR #310 head).
SSIS_ROOT = Path(os.environ.get("AOI_SSIS_ROOT", "/tmp/ssis-symbolic"))


class SymbolicSyntaxTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK S1", proc.stdout)
        self.assertIn("OK S3", proc.stdout)
        self.assertIn("OK S5", proc.stdout)
        self.assertIn("OK S7", proc.stdout)
        self.assertIn("OK S9", proc.stdout)

    def test_ssis_missing_skips_without_failing_local(self):
        missing = ROOT / "does-not-exist-ssis"
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(missing), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("skip/partial SSIS", proc.stdout)
        self.assertIn("OK S1", proc.stdout)

    @unittest.skipUnless(
        (SSIS_ROOT / "ssislib" / "symbolic_syntax_reference.py").is_file(),
        "SSIS symbolic_syntax_reference not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK SX1", proc.stdout)
        self.assertIn("OK SX5", proc.stdout)
        self.assertIn("OK SX6", proc.stdout)
        self.assertIn("SSIS SYMBOL_CATALOG entries: 10", proc.stdout)


if __name__ == "__main__":
    unittest.main()
