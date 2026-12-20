"""research/jacobian-hessian: pre-registered Jacobian / Hessian checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/jacobian-hessian/jacobian_hessian_math.py"


class JacobianHessianTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK JH1", proc.stdout)
        self.assertIn("OK JH3", proc.stdout)
        self.assertIn("OK JH7", proc.stdout)
        self.assertIn("OK JH9", proc.stdout)
        self.assertIn("OK JH13", proc.stdout)

    def test_check_exit_code_without_flag_still_prints(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("JH1", proc.stdout)


if __name__ == "__main__":
    unittest.main()
