"""Research calculus and differential identities: independent pre-registered CLI checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CalculusTopicsTests(unittest.TestCase):
    SCRIPT = ROOT / "research/calculus_topics_math.py"

    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(self.SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK T1", proc.stdout)
        self.assertIn("OK T4", proc.stdout)
        self.assertIn("OK T8", proc.stdout)


class IntegralTypesTests(unittest.TestCase):
    SCRIPT = ROOT / "research/integral_types_math.py"

    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(self.SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK I1", proc.stdout)
        self.assertIn("OK I3", proc.stdout)
        self.assertIn("OK I6", proc.stdout)


class IntegralTransformTests(unittest.TestCase):
    SCRIPT = ROOT / "research/integral_transforms_math.py"

    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(self.SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 9):
            self.assertIn(f"OK IT{number}", proc.stdout)


class VectorDerivativesTests(unittest.TestCase):
    SCRIPT = ROOT / "research/vector_derivatives_math.py"

    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(self.SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK V1", proc.stdout)
        self.assertIn("OK V3", proc.stdout)
        self.assertIn("OK V5", proc.stdout)
        self.assertIn("OK V6", proc.stdout)


class JacobianHessianTests(unittest.TestCase):
    SCRIPT = ROOT / "research/jacobian_hessian_math.py"

    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(self.SCRIPT), "--check"],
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
            [sys.executable, "-S", str(self.SCRIPT)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("JH1", proc.stdout)


if __name__ == "__main__":
    unittest.main()
