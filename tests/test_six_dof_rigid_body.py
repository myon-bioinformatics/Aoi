"""research/six-dof-rigid-body: pre-registered 6DOF kinematics identity checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/six-dof-rigid-body/six_dof_rigid_body_math.py"


class SixDofRigidBodyTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK D1", proc.stdout)
        self.assertIn("OK D4", proc.stdout)
        self.assertIn("OK D5", proc.stdout)
        self.assertIn("OK D6", proc.stdout)


if __name__ == "__main__":
    unittest.main()
