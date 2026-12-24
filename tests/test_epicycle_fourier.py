"""research/epicycle-fourier: pre-registered epicycle and Fourier checks."""

from __future__ import annotations

import cmath, math, runpy, subprocess, sys, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/epicycle-fourier/epicycle_fourier_math.py"


class EpicycleFourierTests(unittest.TestCase):
    def test_even_and_odd_samples_complete_fourier_basis(self):
        reference = runpy.run_path(str(SCRIPT))
        for count in (8, 9, 31, 32, 33):
            with self.subTest(count=count):
                half = count // 2
                edge = [cmath.exp(2j * math.pi * half * k / count) for k in range(count)]
                for samples in (edge, reference["star_samples"](count)):
                    coefficients = reference["fourier_coefficients"](samples)
                    self.assertEqual(len(coefficients), count)
                    self.assertEqual(len({k % count for k, _ in coefficients}), count)
                    self.assertAlmostEqual(sum(abs(c)**2 for _, c in coefficients),
                                           sum(abs(v)**2 for v in samples) / count, places=12)
                    self.assertLess(reference["rms_error"](samples, count), 1e-12)
                self.assertLess(reference["rms_error"](edge, 1), 1e-12)

    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK EF4", proc.stdout)
        self.assertIn("OK EF7", proc.stdout)
        self.assertIn("OK EF8", proc.stdout)
        self.assertIn("OK EF10", proc.stdout)


if __name__ == "__main__":
    unittest.main()
