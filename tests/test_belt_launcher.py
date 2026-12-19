"""research/belt-launcher: pre-registered belt counting / calculus checks."""

from __future__ import annotations

import os, runpy, subprocess, sys, tempfile, textwrap, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/belt-launcher/belt_launcher_math.py"
MATH = runpy.run_path(str(SCRIPT))
# Optional sibling / env checkout pinned in README (SSIS PR #311 head).
SSIS_ROOT = Path(os.environ.get("AOI_SSIS_ROOT", "/tmp/ssis-belt"))

_STUB_SSIS = textwrap.dedent(
    """\
    DEFAULT_SPROCKET_RADIUS_M = 0.016

    def belt_speed_mps(omega_rad_s, *, sprocket_radius_m=DEFAULT_SPROCKET_RADIUS_M):
        return omega_rad_s * sprocket_radius_m

    def shot_period_s(belt_speed_mps, *, pitch_m):
        return pitch_m / belt_speed_mps

    def rate_of_fire_hz(belt_speed_mps, *, pitch_m):
        return belt_speed_mps / pitch_m

    def shot_time_s(n, *, t0_s, period_s):
        return t0_s + n * period_s

    def remaining_loaded(n_fired, magazine):
        left = magazine - n_fired
        return 0 if left < 0 else left

    def feed_jam(*, feed_angle_deg, max_feed_angle_deg):
        return feed_angle_deg > max_feed_angle_deg

    def empty_time_s(magazine, period_s, t0_s=0.0):
        if magazine == 0:
            return t0_s
        return shot_time_s(magazine - 1, t0_s=t0_s, period_s=period_s)

    def belt_cycle_state(time_s, *, omega_rad_s, magazine, pitch_m, sprocket_radius_m, t0_s=0.0):
        speed = belt_speed_mps(omega_rad_s, sprocket_radius_m=sprocket_radius_m)
        period = shot_period_s(speed, pitch_m=pitch_m)
        if magazine == 0 or time_s < t0_s:
            shots = 0
        else:
            raw = int((time_s - t0_s) // period) + 1
            shots = magazine if raw > magazine else raw
        left = remaining_loaded(shots, magazine)
        return {"shots_fired": shots, "remaining": left}
    """
)


class BeltLauncherTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK B1", proc.stdout)
        self.assertIn("OK B2", proc.stdout)
        self.assertIn("OK B3", proc.stdout)
        self.assertIn("OK B4b", proc.stdout)
        self.assertIn("OK B5c", proc.stdout)
        self.assertIn("OK B6", proc.stdout)
        self.assertIn("OK B7", proc.stdout)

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
        self.assertIn("OK B1", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "belt_launcher_reference.py").write_text(_STUB_SSIS, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK BX1", proc.stdout)
        self.assertIn("OK BX8", proc.stdout)

    @unittest.skipUnless(
        (SSIS_ROOT / "ssislib" / "belt_launcher_reference.py").is_file(),
        "SSIS belt_launcher_reference not checked out",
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
        self.assertIn("OK BX1", proc.stdout)
        self.assertIn("OK BX7", proc.stdout)
        self.assertIn("OK BX8", proc.stdout)

    def test_finite_magazine_stops_and_jam_is_boolean(self):
        t_empty = MATH["empty_time"](t0=0.0, period_s=0.25, magazine=9)
        self.assertEqual(t_empty, 2.0)
        self.assertEqual(
            MATH["shot_count"](t_empty, t0=0.0, period_s=0.25, magazine=9),
            9,
        )
        self.assertEqual(
            MATH["remaining"](t_empty + 1.0, t0=0.0, period_s=0.25, magazine=9),
            0,
        )
        self.assertIs(
            MATH["jammed"](feed_angle=0.5, threshold=0.4),
            True,
        )
        self.assertIs(
            MATH["jammed"](feed_angle=0.4, threshold=0.4),
            False,
        )

    def test_rejects_nonpositive_speed_and_empty_magazine(self):
        with self.assertRaises(ValueError):
            MATH["period"](pitch=0.5, speed=0.0)
        with self.assertRaises(ValueError):
            MATH["shot_count"](0.0, t0=0.0, period_s=0.25, magazine=0)


if __name__ == "__main__":
    unittest.main()
