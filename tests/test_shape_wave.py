"""research/shape-wave: periodic curve to unrolled wave."""

from __future__ import annotations

import subprocess, sys, tempfile, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/shape-wave/shape_wave_math.py"


class ShapeWaveTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 5):
            self.assertIn(f"OK SW{number}", proc.stdout)

    def test_draw_writes_shape_and_wave(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--check", "--draw", str(out)],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            shape = (out / "circle-shape.svg").read_text(encoding="utf-8")
            wave = (out / "circle-wave.svg").read_text(encoding="utf-8")
            self.assertIn("<svg", shape)
            self.assertIn("<svg", wave)
            self.assertNotEqual(shape, wave)
            self.assertIn("circle", shape)


if __name__ == "__main__":
    unittest.main()
