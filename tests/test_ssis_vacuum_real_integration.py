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
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CYCLE = ROOT / "cycles" / "c004-vacuum"
PDB = CYCLE / "fixtures" / "two-points.pdb"
FORCEFIELD = CYCLE / "fixtures" / "two-points-forcefield.json"

# Immutable source snapshots for the real integration, not moving main refs.
SSIS_COMMIT = "7c2d591f9c57107ffeee0ab37c2da3caecd14295"
ONTO_COMMIT = "e3acb660559dff9f61defc168001c10e74520753"
K_COULOMB = 138.935458  # kJ mol^-1 nm e^-2, independent analytic oracle


def analytic_pair(distance_nm, sites):
    """Closed-form energy and dE/dr for the two *unbonded* fixture sites."""
    left, right = sites
    charge_product = left["charge_e"] * right["charge_e"]
    epsilon = math.sqrt(left["epsilon_kj_mol"] * right["epsilon_kj_mol"])
    sigma = (left["sigma_nm"] + right["sigma_nm"]) / 2
    sr6 = (sigma / distance_nm) ** 6
    sr12 = sr6 * sr6
    coulomb = K_COULOMB * charge_product / distance_nm
    lj = 4 * epsilon * (sr12 - sr6)
    derivative = (-K_COULOMB * charge_product / distance_nm**2
                  + 24 * epsilon * (sr6 - 2 * sr12) / distance_nm)
    return coulomb, lj, derivative


def equilibrium_nm(sites):
    """Analytic force-balance reference; not a second relaxation runner."""
    low, high = 0.30, 0.40
    assert analytic_pair(low, sites)[2] < 0 < analytic_pair(high, sites)[2]
    for _ in range(60):
        middle = (low + high) / 2
        if analytic_pair(middle, sites)[2] > 0:
            high = middle
        else:
            low = middle
    return (low + high) / 2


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
        # Actual SSIS imports; the scripts also verify their import origin.
        sys.path.insert(0, str(cls.ssis_root))
        from seqlib.structured_readers import strict_json
        from seqlib.structure_tools import parse_structure
        from seqlib.vacuum_model import vacuum_evaluate
        cls.structure = parse_structure(PDB.read_text(encoding="utf-8"), format="pdb")
        cls.params = strict_json(FORCEFIELD.read_text(encoding="utf-8"))
        cls.single_point = vacuum_evaluate(cls.structure, cls.params, model="1")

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

    def test_real_ssis_forcefield_matches_closed_form(self):
        measured = self.single_point
        self.assertEqual(measured["atom_count"], 2)
        self.assertEqual(measured["nonbonded_pair_count"], 1)
        self.assertEqual(measured["excluded_pair_count"], 0)
        self.assertEqual(measured["model"], "1")
        self.assertEqual(measured["source_sha256"], hashlib.sha256(PDB.read_bytes()).hexdigest())
        parameter_bytes = json.dumps(self.params, sort_keys=True, allow_nan=False,
                                     separators=(",", ":")).encode()
        self.assertEqual(measured["parameters_sha256"],
                         hashlib.sha256(parameter_bytes).hexdigest())
        self.assertEqual(measured["visualization"]["coordinate_unit"], "angstrom")
        self.assertEqual(measured["visualization"]["nodes"], ["a0", "a1"])
        self.assertEqual(measured["visualization"]["positions"]["a1"], [10.0, 0.0, 0.0])
        c, lj, derivative = analytic_pair(1.0, self.params["sites"])
        energy = measured["energy_kj_mol"]
        self.assertAlmostEqual(energy["bond"], 0.0, places=12)
        self.assertAlmostEqual(energy["coulomb"], c, places=11)
        self.assertAlmostEqual(energy["lennard_jones"], lj, places=11)
        self.assertAlmostEqual(energy["total"], c + lj, places=11)
        forces = measured["forces_kj_mol_nm"]
        self.assertAlmostEqual(forces[0][0], derivative, places=11)
        self.assertAlmostEqual(forces[1][0], -derivative, places=11)
        self.assertEqual([v for row in forces for v in row[1:]], [0.0] * 4)

    def test_actual_nagoyaction_ssis_pythdragoras_dragowing_onto(self):
        status, records = self.run_steps()
        self.assertEqual(status, 0)
        self.assertEqual([r["step"] for r in records], ["relax", "evidence"])
        self.assertEqual([r["returncode"] for r in records], [0, 0])
        self.assertTrue(all("skipped" not in r for r in records))
        report = json.loads((self.outdir / "relax.json").read_text(encoding="utf-8"))
        evidence = json.loads((self.outdir / "evidence.json").read_text(encoding="utf-8"))
        html = (self.outdir / "relax.html").read_text(encoding="utf-8")
        self.assertEqual(report["algorithm"], "normalized-steepest-descent-armijo")
        self.assertEqual(report["model"], "1")
        self.assertEqual(report["source_sha256"], self.single_point["source_sha256"])
        self.assertEqual(report["parameters_sha256"], self.single_point["parameters_sha256"])
        self.assertAlmostEqual(report["initial_energy_kj_mol"],
                               self.single_point["energy_kj_mol"]["total"], places=11)
        self.assertGreater(report["accepted_steps"], 0)
        self.assertLess(report["final_energy_kj_mol"], report["initial_energy_kj_mol"])
        self.assertIs(report["converged"], True)
        self.assertEqual(report["status"], "gradient-converged")
        self.assertEqual(report["trajectory"][0]["step"], 0)
        self.assertEqual(report["trajectory"][-1]["step"], report["accepted_steps"])
        self.assertTrue(all(b["energy_kj_mol"] <= a["energy_kj_mol"] + 1e-10
                            for a, b in zip(report["trajectory"], report["trajectory"][1:])))
        self.check_trajectory(report)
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
        self.assertEqual(status, 0)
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
        self.check_evidence_graph(report, evidence)

    def check_trajectory(self, report):
        frames = report["trajectory"]
        initial = self.single_point["visualization"]["positions"]
        self.assertEqual(frames[0]["positions_angstrom"], initial)
        midpoint = (initial["a0"][0] + initial["a1"][0]) / 2
        sites = self.params["sites"]
        # Symmetry fixes the midpoint and confines motion to the initial x axis.
        for frame in frames:
            with self.subTest(step=frame["step"]):
                left, right = (frame["positions_angstrom"][key] for key in ("a0", "a1"))
                self.assertEqual(left[1:], [0.0, 0.0])
                self.assertEqual(right[1:], [0.0, 0.0])
                self.assertAlmostEqual((left[0] + right[0]) / 2, midpoint, places=10)
                self.assertGreater(right[0], left[0])
                c, lj, derivative = analytic_pair((right[0] - left[0]) / 10, sites)
                self.assertAlmostEqual(frame["energy_kj_mol"], c + lj, places=10)
                self.assertAlmostEqual(frame["max_abs_gradient_kj_mol_nm"], abs(derivative), places=10)

        final = report["final"]
        self.assertEqual(final["atom_count"], 2)
        coords = final["visualization"]["positions"]
        self.assertEqual(coords, frames[-1]["positions_angstrom"])
        half_distance_angstrom = 5 * equilibrium_nm(sites)
        for key, sign in (("a0", -1), ("a1", 1)):
            self.assertAlmostEqual(coords[key][0], midpoint + sign * half_distance_angstrom, delta=2e-6)
        tolerance = float(self.recipe["vars"]["gradient_tolerance"])
        self.assertLessEqual(frames[-1]["max_abs_gradient_kj_mol_nm"], tolerance)
        forces = final["forces_kj_mol_nm"]
        self.assertEqual(len(forces), 2)
        separation = (coords["a1"][0] - coords["a0"][0]) / 10
        derivative = analytic_pair(separation, sites)[2]
        for force, expected in zip(forces, (derivative, -derivative), strict=True):
            self.assertAlmostEqual(force[0], expected, places=10)
            self.assertEqual(force[1:], [0.0, 0.0])

    def check_rendered_atoms(self, html, view):
        self.assertIn("plotly.js", html)
        match = re.search(r'<script type="application/json" id="vacuum-coordinates-data">(.*?)</script>',
                          html, re.DOTALL)
        self.assertIsNotNone(match, "missing DRAgoWing coordinate data")
        traces = json.loads(match[1])["data"]
        atoms, = (trace for trace in traces if "markers" in trace["mode"])
        self.assertEqual(atoms["type"], "scatter3d")
        self.assertCountEqual(atoms["text"], ["a0", "a1"])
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
        status, _ = self.run_steps(only=["relax"])
        self.assertEqual(status, 0)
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
