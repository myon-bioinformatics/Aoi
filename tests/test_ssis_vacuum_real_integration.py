"""Real, pinned cross-repository C004 regression; no mock runner or new dependencies.

The ordinary Aoi pytest suite keeps its mock-runner contract. This suite is
activated only by the explicit two-checkout CI lane, so lack of external
checkouts can never be misreported as a successful end-to-end experiment.
"""
import copy
import hashlib
import json
import math
import os
import re
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CYCLE = ROOT / "cycles" / "c004-vacuum"
PDB = CYCLE / "fixtures" / "two-points.pdb"
FORCEFIELD = CYCLE / "fixtures" / "two-points-forcefield.json"

# Immutable source snapshots for the real integration, not moving main refs.
SSIS_COMMIT = "75bd249a4a2dcfc14c6ea9393bbb74d2691e6b00"
ONTO_COMMIT = "0d19eea070c459b0cf28e236ab09a209f6549f7e"
@unittest.skipUnless(os.environ.get("AOI_C004_REAL_INTEGRATION") == "1",
                     "real SSIS/OnTautoLogy checkouts are supplied by the pinned CI lane")
class C004RealVacuumPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Resolve the dedicated unittest layout only when this lane is enabled.
        from nagoyaction import nagoyaction as nagoya
        cls.nagoya = nagoya

        cls.ssis_root = Path(os.environ["AOI_C004_SSIS_ROOT"]).resolve(strict=True)
        cls.onto_root = Path(os.environ["AOI_C004_ONTO_ROOT"]).resolve(strict=True)
        for root, expected in ((cls.ssis_root, SSIS_COMMIT),
                               (cls.onto_root, ONTO_COMMIT)):
            sha = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                                 capture_output=True, text=True, check=True).stdout.strip()
            if sha != expected:
                raise AssertionError(f"external checkout does not match pinned SHA: {root}: {sha}")
        # Physics and numerical-gradient verification live in SSIS's own CI.
        # Aoi reads only the fixed experiment parameters to build bad-input cases.
        cls.params = json.loads(FORCEFIELD.read_text(encoding="utf-8"))

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.outdir = Path(self.scratch.name)
        self.recipe = self.nagoya.load(CYCLE / "pipeline.toml")

    def overrides(self, **extra):
        overrides = {
            "ssis_root": str(self.ssis_root),
            "onto_root": str(self.onto_root),
            "report": str(self.outdir / "relax.json"),
            "html": str(self.outdir / "relax.html"),
            "evidence": str(self.outdir / "evidence.json"),
        }
        overrides.update({k: str(v) for k, v in extra.items()})
        return overrides

    def run_steps(self, *, only=None, **overrides):
        records = []
        receipt = self.outdir / "receipt.jsonl"
        status = self.nagoya.run(self.recipe, offline=True, only=only, quiet=True,
                                var_overrides=self.overrides(**overrides),
                                receipt=receipt, records=records)
        recorded = [json.loads(line) for line in receipt.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(recorded, records)
        return status, records

    def test_actual_nagoyaction_ssis_pythdragoras_dragowing_onto(self):
        status, records = self.run_steps()
        self.assertEqual(status, 0, records)
        self.assertEqual([r["step"] for r in records], ["relax", "evidence"])
        self.assertEqual([r["returncode"] for r in records], [0, 0])
        self.assertTrue(all("skipped" not in r for r in records))
        self.assertEqual(records[1]["argv"], [
            "python", "-I", "-S", str(self.onto_root / "examples/ssis_vacuum_evidence.py"),
            str(self.outdir / "relax.json"), "--output", str(self.outdir / "evidence.json"),
        ])
        report = json.loads((self.outdir / "relax.json").read_text(encoding="utf-8"))
        evidence = json.loads((self.outdir / "evidence.json").read_text(encoding="utf-8"))
        html = (self.outdir / "relax.html").read_text(encoding="utf-8")
        self.assertEqual(report["algorithm"], "normalized-steepest-descent-armijo")
        self.assertEqual(report["model"], "1")
        self.assertEqual(report["source_sha256"], hashlib.sha256(PDB.read_bytes()).hexdigest())
        parameter_digest = hashlib.sha256(
            json.dumps(self.params, sort_keys=True, allow_nan=False,
                       separators=(",", ":")).encode()
        ).hexdigest()
        self.assertEqual(report["parameters_sha256"], parameter_digest)
        self.assertGreater(report["accepted_steps"], 0)
        self.assertLess(report["final_energy_kj_mol"], report["initial_energy_kj_mol"])
        self.assertIs(report["converged"], True)
        self.assertEqual(report["status"], "gradient-converged")
        self.assertEqual(report["trajectory"][0]["step"], 0)
        self.assertEqual(report["trajectory"][-1]["step"], report["accepted_steps"])
        self.assertTrue(all(b["energy_kj_mol"] <= a["energy_kj_mol"] + 1e-10
                            for a, b in zip(report["trajectory"], report["trajectory"][1:])))
        self.check_rendered_atoms(html, report["final"]["visualization"])
        self.check_evidence_graph(report, evidence)

    def test_real_angular_pipeline_uses_ssis_and_checks_evidence(self):
        """Aoi orchestrates an angular problem; SSIS owns all derivatives."""
        angular_pdb = CYCLE / "fixtures" / "angular-four-points.pdb"
        angular_ff = CYCLE / "fixtures" / "angular-four-points-forcefield.json"
        status, records = self.run_steps(
            structure=angular_pdb, parameters=angular_ff,
            max_steps="80", step_size="0.002", frame_stride="5",
        )
        self.assertEqual(status, 0, records)
        self.assertEqual([r["step"] for r in records], ["relax", "evidence"])
        self.assertEqual([r["returncode"] for r in records], [0, 0])
        report = json.loads((self.outdir / "relax.json").read_text(encoding="utf-8"))
        evidence = json.loads((self.outdir / "evidence.json").read_text(encoding="utf-8"))
        html = (self.outdir / "relax.html").read_text(encoding="utf-8")
        self.assertEqual(report["final"]["atom_count"], 4)
        self.assertEqual(report["source_sha256"],
                         hashlib.sha256(angular_pdb.read_bytes()).hexdigest())
        params = json.loads(angular_ff.read_text(encoding="utf-8"))
        digest = hashlib.sha256(json.dumps(params, sort_keys=True, allow_nan=False,
                                           separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(report["parameters_sha256"], digest)
        terms = report["final"]["energy_kj_mol"]
        self.assertIn("angle", terms)
        self.assertIn("torsion", terms)
        self.assertIn("improper", terms)
        self.assertTrue(all(math.isfinite(term) for term in terms.values()))
        self.assertLessEqual(report["final_energy_kj_mol"],
                             report["initial_energy_kj_mol"] + 1e-9)
        self.assertEqual(set(report["final"]["visualization"]["positions"]),
                         {"a0", "a1", "a2", "a3"})
        self.assertIn("scatter3d", html)
        self.check_rendered_atoms(html, report["final"]["visualization"])
        self.check_evidence_graph(report, evidence)

    def check_rendered_atoms(self, html, view):
        self.assertIn("plotly.js", html)
        match = re.search(r'<script type="application/json" id="vacuum-coordinates-data">(.*?)</script>',
                          html, re.DOTALL)
        self.assertIsNotNone(match, "missing DRAgoWing coordinate data")
        traces = json.loads(match[1])["data"]
        atoms, = (trace for trace in traces if "markers" in trace["mode"])
        self.assertEqual(atoms["type"], "scatter3d")
        self.assertCountEqual(atoms["text"], list(view["positions"]))
        rendered = dict(zip(atoms["text"], zip(atoms["x"], atoms["y"], atoms["z"], strict=True),
                            strict=True))
        for key, xyz in rendered.items():
            self.assertEqual(list(xyz), view["positions"][key])

    def check_evidence_graph(self, report, evidence):
        self.assertEqual(evidence["schema"], "vacuum-evidence-graph/1")
        digest = hashlib.sha256(json.dumps(report, sort_keys=True, ensure_ascii=False,
                                            separators=(",", ":"), allow_nan=False).encode()).hexdigest()
        self.assertEqual(evidence["source_report_sha256"], digest)
        graph = evidence["graph"]
        nodes = {node["id"]: node for node in graph["nodes"]}
        run = "run:" + digest
        frames = report["trajectory"]
        self.assertEqual(len(nodes), len(graph["nodes"]))
        self.assertEqual(len(nodes), 3 + len(frames))
        self.assertEqual(nodes[run]["type"], "OptimizationRun")
        for field in ("status", "converged", "accepted_steps", "model"):
            self.assertEqual(nodes[run][field], report[field])
        expected_edges = []
        for kind, node_type, relation, sha in (
            ("structure", "InputStructure", "usesStructure", report["source_sha256"]),
            ("parameters", "ForceFieldParameters", "usesParameters", report["parameters_sha256"]),
        ):
            key = f"{kind}:{sha}"
            self.assertEqual((nodes[key]["type"], nodes[key]["sha256"]), (node_type, sha))
            expected_edges.append((run, relation, key))
        previous = None
        for frame in frames:
            key = f"{run}:frame:{frame['step']}"
            self.assertEqual(nodes[key]["type"], "CoordinateFrame")
            for field in ("step", "energy_kj_mol"):
                self.assertEqual(nodes[key][field], frame[field])
            expected_edges.append((run, "hasFrame", key))
            if previous is not None:
                expected_edges.append((key, "followsFrame", previous))
            previous = key
        self.assertCountEqual([(e["source"], e["relation"], e["target"]) for e in graph["edges"]],
                              expected_edges)
        self.assertIn("force/energy recomputation", evidence["not_checked"])

    def test_bad_pdb_or_forcefield_stops_before_evidence(self):
        source = PDB.read_text(encoding="utf-8")
        lines = source.splitlines(keepends=True)
        # Exact overlap of two parsed sites: SSIS must refuse singular pair forces.
        lines[1] = lines[1][:30] + "   0.000" + lines[1][38:]
        bad_pdb = self.outdir / "overlap.pdb"
        bad_pdb.write_text("".join(lines), encoding="utf-8")
        invalid_parameters = copy.deepcopy(self.params)
        invalid_parameters["sites"][1]["atom_id"] = "wrong"
        bad_json = self.outdir / "bad-forcefield.json"
        bad_json.write_text(json.dumps(invalid_parameters), encoding="utf-8")
        for changed in ({"structure": bad_pdb}, {"parameters": bad_json}):
            with self.subTest(changed=changed):
                # Remove output/receipt from the previous case, if any.
                for name in ("relax.json", "relax.html", "evidence.json", "receipt.jsonl"):
                    (self.outdir / name).unlink(missing_ok=True)
                status, records = self.run_steps(**changed)
                self.assertNotEqual(status, 0)
                self.assertEqual([r["step"] for r in records], ["relax"])
                self.assertNotEqual(records[0]["returncode"], 0)
                self.assertFalse((self.outdir / "relax.json").exists())
                self.assertFalse((self.outdir / "evidence.json").exists())

    def test_tampered_receipts_are_rejected_by_real_ontautology(self):
        status, records = self.run_steps(only=["relax"])
        self.assertEqual(status, 0, records)
        valid = json.loads((self.outdir / "relax.json").read_text(encoding="utf-8"))
        cases = {}
        case = copy.deepcopy(valid)
        case["converged"] = False
        cases["inconsistent convergence claim"] = json.dumps(case)
        case = copy.deepcopy(valid)
        case["parameters_sha256"] = "0" * 64
        cases["wrong parameter digest"] = json.dumps(case)
        case = copy.deepcopy(valid)
        case["trajectory"][-1]["positions_angstrom"]["a1"][0] += 1.0
        cases["stale final frame"] = json.dumps(case)
        case = copy.deepcopy(valid)
        case["trajectory"][-1]["energy_kj_mol"] = float("nan")
        cases["nonfinite frame"] = json.dumps(case)
        cases["duplicate JSON key"] = json.dumps(valid).replace(
            '"schema":', '"schema": "tampered", "schema":', 1)
        cases["overflow outside known fields"] = json.dumps(valid)[:-1] + ', "extra":1e9999}'
        for index, (label, body) in enumerate(cases.items()):
            with self.subTest(case=label):
                corrupt = self.outdir / f"invalid-{index}.json"
                rejected = self.outdir / f"rejected-{index}.json"
                receipt = self.outdir / "receipt.jsonl"
                receipt.unlink(missing_ok=True)
                corrupt.write_text(body, encoding="utf-8")
                status, records = self.run_steps(only=["evidence"], report=corrupt, evidence=rejected)
                self.assertNotEqual(status, 0)
                self.assertEqual([r["step"] for r in records], ["evidence"])
                self.assertFalse(rejected.exists())


if __name__ == "__main__":
    unittest.main()
