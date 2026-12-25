"""research/epicycle-fourier: pre-registered epicycle and Fourier checks."""

from __future__ import annotations

import cmath, contextlib, io, math, os, runpy, subprocess, sys, unittest
from unittest.mock import patch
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

    def test_ef8_strict_rms_boundary(self):
        reference = runpy.run_path(str(SCRIPT))
        row = reference["unit_row"]()
        limit = 0.002
        for value, expected in ((math.nextafter(limit, 0.0), 0),
                                (limit, 1), (math.nextafter(limit, math.inf), 1)):
            with self.subTest(rms=value):
                output = io.StringIO()
                with patch.dict(reference["main"].__globals__,
                                {"unit_row": lambda: {**row, "star_thirty_two": value}}):
                    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
                        self.assertEqual(reference["main"](["--check"]), expected)
                self.assertIn(("OK" if expected == 0 else "FAIL") + " EF8", output.getvalue())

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


@unittest.skipUnless(os.environ.get("AOI_EPICYCLE_REAL") == "1",
                     "requires real FFSS and SSIS provider checkouts")
class EpicycleRealIntegration(unittest.TestCase):
    def test_discrete_longitude_rate_converges_to_closed_form(self):
        from fluidlib import epicycle_fourier_sim as discrete
        from ssislib import geocentric_epicycle_reference as closed

        for module, key in ((discrete, "FFSS"), (closed, "SSIS")):
            root = Path(os.environ[f"AOI_EPICYCLE_{key}_ROOT"]).resolve(strict=True)
            self.assertTrue(Path(module.__file__).resolve().is_relative_to(root), module.__file__)
        opposition = closed.geocentric_mars_reference()
        synodic = opposition["synodic_period_s"] / opposition["earth_period_s"]
        analytic = opposition["longitude_rate_rad_s"] * opposition["earth_period_s"]
        conjunction = closed.geocentric_mars_reference(opposition["synodic_period_s"] / 2)
        conjunction_rate = conjunction["longitude_rate_rad_s"] * conjunction["earth_period_s"]
        self.assertLess(analytic, 0.0)
        self.assertGreater(conjunction_rate, 0.0)
        previous = None
        for count in (180, 360, 720):
            with self.subTest(count=count):
                observation = discrete.simulate_epicycle_fourier(mars_samples=count)
                self.assertAlmostEqual(observation["synodic_years"], synodic, places=12)
                step = observation["synodic_years"] / count
                rate = observation["opposition_step_rad"] / (2 * step)
                self.assertLess(rate, 0.0)
                error = abs(rate - analytic)
                self.assertLess(error, 0.017)
                if previous is not None:
                    self.assertGreater(error, 0.0)
                    self.assertGreater(previous / error, 3.9)
                    self.assertLess(previous / error, 4.1)
                previous = error
                angle = (discrete.mars_longitude(synodic / 2 + step)
                         - discrete.mars_longitude(synodic / 2 - step))
                rate = math.atan2(math.sin(angle), math.cos(angle)) / (2 * step)
                self.assertGreater(rate, 0.0)
                self.assertAlmostEqual(rate, conjunction_rate, delta=4e-5)


if __name__ == "__main__":
    unittest.main()
