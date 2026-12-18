"""research/music-network: ontology + transfer proposition checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/music-network/music_network_math.py"


class MusicNetworkTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK M1a", proc.stdout)
        self.assertIn("OK M4", proc.stdout)
        self.assertIn("OK M8a", proc.stdout)
        self.assertIn("OK M14", proc.stdout)
        self.assertIn("OK M15", proc.stdout)

    def test_ontology_lists_kinds(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ontology"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for name in ("Endpoint", "Port", "Route", "Lease", "Probe", "Assignment", "Plan", "Score", "Transfer"):
            self.assertIn(name, proc.stdout)

    def test_lease_conflict_fails_exclusive(self):
        # Import without installing the package: load by path.
        import importlib.util

        spec = importlib.util.spec_from_file_location("music_network_math", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(mod)
        graph = mod.demo_graph()
        graph["leases"].append(
            {"port_id": "tone-in", "holder": "other", "expires_step": 50}
        )
        row = mod.validate_graph(graph)
        self.assertGreaterEqual(row["lease_exclusive_error"], 1.0)


if __name__ == "__main__":
    unittest.main()
