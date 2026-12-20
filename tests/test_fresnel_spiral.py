"""research/fresnel-spiral: pre-registered Fresnel / Euler-spiral checks."""

from __future__ import annotations

import os
import runpy
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/fresnel-spiral/fresnel_spiral_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))

_STUB_SSIS = textwrap.dedent(
    """\
    import math

    def _simpson(fn, a, b, steps):
        if b == a:
            return 0.0
        h = (b - a) / steps
        total = fn(a) + fn(b)
        for i in range(1, steps):
            total += (4.0 if i % 2 else 2.0) * fn(a + i * h)
        return total * h / 3.0

    def fresnel_cosine_integral(t, steps=None):
        n = 800 if steps is None else steps
        return _simpson(lambda u: math.cos(0.5 * math.pi * u * u), 0.0, t, n)

    def fresnel_sine_integral(t, steps=None):
        n = 800 if steps is None else steps
        return _simpson(lambda u: math.sin(0.5 * math.pi * u * u), 0.0, t, n)

    def euler_spiral_curvature(t):
        return math.pi * t

    def road_clothoid_curvature(s):
        return math.pi * s

    def fresnel_knife_edge_intensity(t, steps=None):
        c = fresnel_cosine_integral(t, steps=steps)
        s = fresnel_sine_integral(t, steps=steps)
        intensity = 0.5 * ((c + 0.5) ** 2 + (s + 0.5) ** 2)
        return {"intensity": intensity, "c": c, "s": s}

    def fresnel_shadow_edge_and_open_light(**_kw):
        return {
            "shadow_edge_intensity": 0.25,
            "open_light_intensity_limit": 1.0,
        }

    def fresnel_first_intensity_peak(**_kw):
        best_t, best_i = 1.217, 0.0
        t = 1.15
        while t <= 1.30:
            intensity = fresnel_knife_edge_intensity(t)["intensity"]
            if intensity > best_i:
                best_t, best_i = t, intensity
            t += 0.001
        return {
            "peak_t": best_t,
            "peak_intensity": best_i,
            "video_first_peak_label": 1.37,
        }

    def fresnel_sine_square_infinite_integral():
        return math.sqrt(math.pi / 8.0)
    """
)


class FresnelSpiralTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK FS1", proc.stdout)
        self.assertIn("OK FS2", proc.stdout)
        self.assertIn("OK FS3", proc.stdout)
        self.assertIn("OK FS4", proc.stdout)
        self.assertIn("OK FS5", proc.stdout)
        self.assertIn("OK FS6", proc.stdout)

    def test_origin_edge_and_sine(self):
        self.assertEqual(MATH["fresnel"](0.0), 0j)
        self.assertAlmostEqual(MATH["chord_intensity"](0.0), 0.25)
        self.assertAlmostEqual(MATH["math"].sqrt(MATH["math"].pi / 8.0), 0.6266570686577501)
        peak_t, peak_i = MATH["first_peak"]()
        self.assertGreater(peak_t, 1.1)
        self.assertLess(peak_t, 1.4)
        self.assertAlmostEqual(peak_i, 1.37, places=2)

    def test_rejects_nonfinite_and_odd_steps(self):
        with self.assertRaises(ValueError):
            MATH["fresnel"](float("nan"))
        with self.assertRaises(ValueError):
            MATH["simpson_complex"](lambda u: 0j, 0.0, 1.0, 3)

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
        self.assertIn("OK FS1", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "fresnel_diffraction_reference.py").write_text(_STUB_SSIS, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK FSX1", proc.stdout)
        self.assertIn("OK FSX5", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or (SSIS_ROOT / "ssislib" / "fresnel_diffraction_reference.py").is_file(),
        "SSIS fresnel_diffraction_reference not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        self.assertTrue((SSIS_ROOT / "ssislib" / "fresnel_diffraction_reference.py").is_file(), "required SSIS checkout missing")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK FS1", proc.stdout)
        for number in range(1, 6):
            self.assertIn(f"OK FSX{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
