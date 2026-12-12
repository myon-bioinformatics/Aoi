"""Real cross-repository C004 regression against SSIS / OnTautoLogy main; no mock runner or new dependencies.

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
import tempfile
import unittest

from aoi_paths import load_cli_args

ROOT = Path(__file__).resolve().parents[1]
CYCLE = ROOT / "cycles" / "c004-vacuum"
PDB = CYCLE / "fixtures" / "two-points.pdb"
FORCEFIELD = CYCLE / "fixtures" / "two-points-forcefield.json"

@unittest.skipUnless(os.environ.get("AOI_C004_REAL_INTEGRATION") == "1",
                     "real SSIS/OnTautoLogy checkouts (main) are supplied by the CI lane")
class C004RealVacuumPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nagoya = load_cli_args().load_vendored("aoi_c004_nagoyaction", ROOT / "nagoyaction/nagoyaction.py")
        cls.ssis_root = Path(os.environ["AOI_C004_SSIS_ROOT"]).resolve(strict=True)
        cls.onto_root = Path(os.environ["AOI_C004_ONTO_ROOT"]).resolve(strict=True)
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
            "proposition": str(self.outdir / "proposition.json"),
        }
        overrides.update({k: str(v) for k, v in extra.items()})
        return overrides

    def run_steps(self, *, only=None, receipt_name="receipt.jsonl", **overrides):
        records = []
        receipt = self.outdir / receipt_name
        status = self.nagoya.run(self.recipe, offline=True, only=only, quiet=True,
                                var_overrides=self.overrides(**overrides),
                                receipt=receipt, records=records)
        recorded = [json.loads(line) for line in receipt.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(recorded, records)
        return status, records

    def test_actual_nagoyaction_ssis_pythdragoras_dragowing_onto(self):
        status, records = self.run_steps()
        self.assertEqual(status, 0, records)
        self.assertEqual([r["step"] for r in records], ["relax", "evidence", "proposition"])
        self.assertEqual([r["returncode"] for r in records], [0, 0, 0])
        self.assertTrue(all("skipped" not in r for r in records))
        self.assertEqual(records[1]["argv"], [
            "python", "-I", "-S", str(self.onto_root / "examples/ssis_vacuum_evidence.py"),
            str(self.outdir / "relax.json"), "--output", str(self.outdir / "evidence.json"),
        ])
        report = json.loads((self.outdir / "relax.json").read_text(encoding="utf-8"))
        evidence = json.loads((self.outdir / "evidence.json").read_text(encoding="utf-8"))
        proposition = json.loads((self.outdir / "proposition.json").read_text(encoding="utf-8"))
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
        digest = evidence["source_report_sha256"]
        run = f"run:{digest}"
        self.assertEqual(proposition, {
            "schema": "c004-energy-proposition/1", "proposition": "final_energy_below_initial",
            "execution_id": report["execution_id"], "source_report_sha256": digest,
            "evidence_report_sha256": digest, "verdict": True, "reason": None,
            "observation": {"run": run, "initial_frame": f"{run}:frame:0",
                            "final_frame": f"{run}:frame:{report['accepted_steps']}",
                            "initial_energy_kj_mol": report["trajectory"][0]["energy_kj_mol"],
                            "final_energy_kj_mol": report["trajectory"][-1]["energy_kj_mol"]},
        })

    def test_proposition_reuses_a_saved_run_and_leaves_an_identical_rerun_unknown(self):
        status, records = self.run_steps()
        self.assertEqual(status, 0, records)
        report_path, graph_path = self.outdir / "relax.json", self.outdir / "evidence.json"
        report_bytes, graph_bytes = report_path.read_bytes(), graph_path.read_bytes()
        replay = self.outdir / "replay.json"
        status, records = self.run_steps(only=["proposition"], receipt_name="replay.jsonl", proposition=replay)
        self.assertEqual(status, 0, records)
        self.assertEqual([r["step"] for r in records], ["proposition"])
        self.assertEqual(replay.read_bytes(), (self.outdir / "proposition.json").read_bytes())

        other_report, other_graph = self.outdir / "other-relax.json", self.outdir / "other-evidence.json"
        status, records = self.run_steps(only=["relax", "evidence"], receipt_name="other.jsonl",
                                         report=other_report, evidence=other_graph, html=self.outdir / "other-relax.html")
        self.assertEqual(status, 0, records)
        original, other = json.loads(report_bytes), json.loads(other_report.read_bytes())
        original_id, other_id = original.pop("execution_id"), other.pop("execution_id")
        self.assertNotEqual(original_id, other_id)
        self.assertEqual(original, other)  # Input, settings and every observed number agree.

        mixed = self.outdir / "mixed.json"
        status, records = self.run_steps(only=["proposition"], receipt_name="mixed.jsonl",
                                         evidence=other_graph, proposition=mixed)
        self.assertEqual(status, 0, records)
        result = json.loads(mixed.read_bytes())
        self.assertEqual(result["reason"], "different_run")
        self.assertIsNone(result["verdict"])
        self.assertIsNone(result["observation"])
        self.assertEqual(result["execution_id"], original_id)
        self.assertEqual(result["source_report_sha256"], json.loads(graph_bytes)["source_report_sha256"])
        self.assertEqual(result["evidence_report_sha256"], json.loads(other_graph.read_bytes())["source_report_sha256"])
        self.assertNotEqual(result["source_report_sha256"], result["evidence_report_sha256"])
        self.assertEqual(report_path.read_bytes(), report_bytes)
        self.assertEqual(graph_path.read_bytes(), graph_bytes)

    def test_equal_energies_are_false_and_unverifiable_provenance_stays_unknown(self):
        status, records = self.run_steps(gradient_tolerance="1000000")
        self.assertEqual(status, 0, records)
        report = json.loads((self.outdir / "relax.json").read_bytes())
        proposition = json.loads((self.outdir / "proposition.json").read_bytes())
        self.assertEqual(report["accepted_steps"], 0)
        self.assertIs(proposition["verdict"], False)
        self.assertIsNone(proposition["reason"])
        observation = proposition["observation"]
        self.assertEqual(observation["initial_frame"], observation["final_frame"])
        self.assertEqual(observation["initial_energy_kj_mol"], observation["final_energy_kj_mol"])

        legacy_report, legacy_graph, legacy_result = (self.outdir / name for name in
                                                       ("legacy-report.json", "legacy-graph.json", "legacy-result.json"))
        del report["execution_id"]
        legacy_report.write_text(json.dumps(report), encoding="utf-8")
        status, records = self.run_steps(only=["evidence", "proposition"], receipt_name="legacy.jsonl",
                                         report=legacy_report, evidence=legacy_graph, proposition=legacy_result)
        self.assertEqual(status, 0, records)
        result = json.loads(legacy_result.read_bytes())
        self.assertEqual(result["reason"], "missing_execution_id")
        self.assertIsNone(result["verdict"])
        self.assertIsNone(result["observation"])

        tampered = json.loads((self.outdir / "evidence.json").read_bytes())
        next(node for node in tampered["graph"]["nodes"] if node["type"] == "CoordinateFrame")["energy_kj_mol"] -= 1
        bad_graph, bad_result = self.outdir / "bad-graph.json", self.outdir / "bad-result.json"
        bad_graph.write_text(json.dumps(tampered), encoding="utf-8")
        status, records = self.run_steps(only=["proposition"], receipt_name="bad-graph.jsonl",
                                         evidence=bad_graph, proposition=bad_result)
        self.assertEqual(status, 2, records)
        self.assertFalse(bad_result.exists())

    def test_real_angular_pipeline_uses_ssis_and_checks_evidence(self):
        """Aoi orchestrates an angular problem; SSIS owns all derivatives."""
        angular_pdb = CYCLE / "fixtures" / "angular-four-points.pdb"
        angular_ff = CYCLE / "fixtures" / "angular-four-points-forcefield.json"
        status, records = self.run_steps(
            structure=angular_pdb, parameters=angular_ff,
            max_steps="80", step_size="0.002", frame_stride="5",
        )
        self.assertEqual(status, 0, records)
        self.assertEqual([r["step"] for r in records], ["relax", "evidence", "proposition"])
        self.assertEqual([r["returncode"] for r in records], [0, 0, 0])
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
        self.check_rendered_atoms(html, report["final"]["visualization"])
        self.check_evidence_graph(report, evidence)

    def check_rendered_atoms(self, html, view):
        """⚛️ 3Dmol gets SSIS's atoms, elements and forcefield bonds as given; the last frame is the final geometry."""
        self.assertIn("plotly.js", html)                                   # 📉 the energy stays DRAgoWing / Plotly
        match = re.search(r'const input = JSON\.parse\((".*?")\);\n', html)
        self.assertIsNotNone(match, "missing MAKIMONO entry data")
        data = json.loads(json.loads(match[1]))
        nodes = view["nodes"]
        self.assertEqual(data["atoms"], [[view["elements"][n], view["labels"][n]] for n in nodes])
        self.assertEqual(sum(map(len, data["bonds"])), 2 * len(view["edges"]))
        self.assertEqual(data["frames"][-1]["xyz"], [view["positions"][n] for n in nodes])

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
                self.assertFalse((self.outdir / "proposition.json").exists())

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
