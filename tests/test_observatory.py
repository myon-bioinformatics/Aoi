"""research/observatory: printed identities for the secret-observatory short."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/observatory_math.py"


class ObservatoryTests(unittest.TestCase):
    def test_original_propositions_toon_is_a_complete_definition(self):
        from aoi_paths import load_cli_args

        codec = load_cli_args().load_vendored("aoi_observatory_toon", ROOT / "vendor/json_structure.py")
        source = ROOT / "research/observatory/propositions.toon"
        definition = codec.parse_toon(source.read_text(encoding="utf-8"))
        notes = definition["registration"]["notes"]
        self.assertEqual(len(notes), 2)
        self.assertIn("高さ 1, 3, 8, 12, 16, 20 m", notes[1])
        self.assertEqual(len(definition["proposition"]), 7)
        self.assertEqual(codec.parse_toon(codec.dump_toon(definition)), definition)

    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK O1", proc.stdout)
        self.assertIn("OK O5", proc.stdout)
        self.assertIn("OK O7", proc.stdout)


if __name__ == "__main__":
    unittest.main()
