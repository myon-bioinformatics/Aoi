"""research/makimono-library-ontology: recipe graph, centrality and vectors."""

from __future__ import annotations

import os, subprocess, sys, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/makimono_library_ontology_evaluate.py"
ONTO_ROOT = os.environ.get("AOI_MAKIMONO_ONTO_ROOT")
MAKIMONO_ROOT = os.environ.get("AOI_MAKIMONO_ROOT")


class MakimonoLibraryOntologyTests(unittest.TestCase):
    def test_missing_provider_fails_check(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--makimono", str(ROOT / "missing-makimono"),
             "--onto", str(ROOT / "missing-onto"), "--check"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)

    def test_the_stored_graph_uses_the_vocabulary_that_ontology_toon_writes(self):
        import runpy

        module = runpy.run_path(str(SCRIPT))
        relations, graph = module["load_relations"](), module["parse_toon"]((SCRIPT.with_name("makimono-library-ontology") / "graph.toon").read_text(encoding="utf-8"))
        kinds = {node["id"]: node["type"] for node in graph["nodes"]}
        self.assertEqual({edge["relation"] for edge in graph["edges"]}, set(relations))
        for edge in graph["edges"]:
            self.assertEqual(((kinds[edge["source"]],), kinds[edge["target"]]), relations[edge["relation"]], edge)

    @unittest.skipUnless(
        ONTO_ROOT and MAKIMONO_ROOT,
        "set AOI_MAKIMONO_ONTO_ROOT and AOI_MAKIMONO_ROOT to the pinned checkouts",
    )
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--makimono", MAKIMONO_ROOT, "--onto", ONTO_ROOT, "--check"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK libraries=67", proc.stdout)
        self.assertIn("OK pagerank", proc.stdout)
        self.assertIn("three-webgpu", proc.stdout)


if __name__ == "__main__":
    unittest.main()
