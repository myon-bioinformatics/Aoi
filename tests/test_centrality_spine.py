"""research/centrality-spine: centrality checks on existing graphs."""

from __future__ import annotations

import os, subprocess, sys, tempfile, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/centrality_spine_math.py"
ONTO_ROOT = Path(os.environ.get("AOI_ONTO_ROOT", str(ROOT.parent / "ONTO")))
FFSS_ROOT = Path(os.environ.get("AOI_FFSS_ROOT", str(ROOT.parent / "FluidFullSpeedSimulation")))


class CentralitySpineTests(unittest.TestCase):
    def test_choose_path_delegates_to_onto_selected_path(self):
        import runpy
        from types import SimpleNamespace

        choose = runpy.run_path(str(SCRIPT))["choose_path"]
        graph, top = object(), ["b", "a", "c"]
        calls = []
        result = ["b", "x", "c"]
        def selected_path(g, nodes, **options):
            calls.append((g, nodes, options))
            return result
        algorithms = SimpleNamespace(longest_selected_shortest_path=selected_path)
        self.assertIs(choose(algorithms, graph, top), result)
        self.assertEqual(calls, [(graph, top, {"direction": "both"})])

    def test_missing_onto_fails_check(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--onto", str(ROOT / "missing-onto"), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)

    @unittest.skipUnless(
        (ONTO_ROOT / "ontolib" / "graph_algorithms.py").is_file()
        and (FFSS_ROOT / "ffss.py").is_file(),
        "ONTO or FFSS checkout not available",
    )
    def test_check_passes(self):
        with tempfile.TemporaryDirectory() as folder:
            proc = subprocess.run(
                [
                    sys.executable, "-S", str(SCRIPT),
                    "--onto", str(ONTO_ROOT),
                    "--ffss", str(FFSS_ROOT),
                    "--check",
                    "--figures", folder,
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK CS0 graphs=260", proc.stdout)
        self.assertIn("OK aoi-food ", proc.stdout)
        self.assertIn("OK ffss-titration", proc.stdout)
        self.assertIn("OK ffss-lattice", proc.stdout)
        self.assertIn("OK ffss-adiabatic-piston", proc.stdout)
        self.assertIn("OK ffss-stave-roof", proc.stdout)
        self.assertIn("OK aoi-walk", proc.stdout)
        self.assertIn("OK aoi-mlp", proc.stdout)
        self.assertIn("OK aoi-red-blue", proc.stdout)
        self.assertIn("OK aoi-kirchhoff-wheatstone", proc.stdout)
        self.assertIn("OK aoi-kirchhoff-opamp", proc.stdout)
        self.assertIn("OK aoi-food-11288", proc.stdout)
        self.assertIn("OK aoi-tetromino-T", proc.stdout)
        self.assertIn("OK ffss-settlement", proc.stdout)
        self.assertIn("OK ffss-flume-hopper", proc.stdout)
        self.assertIn("OK ffss-gripper", proc.stdout)
        self.assertIn("OK aoi-akita-fixture", proc.stdout)
        self.assertIn("OK aoi-food-18050", proc.stdout)
        self.assertIn("OK ffss-wheatstone-bridge", proc.stdout)
        self.assertIn("OK ffss-csf-paired", proc.stdout)
        self.assertIn("OK ffss-circulation", proc.stdout)
        self.assertIn("OK ffss-outlets", proc.stdout)
        self.assertIn("OK ffss-drape", proc.stdout)
        self.assertIn("OK ffss-steam-lng", proc.stdout)
        self.assertIn("OK ffss-rain", proc.stdout)
        self.assertIn("OK CS7", proc.stdout)


if __name__ == "__main__":
    unittest.main()
