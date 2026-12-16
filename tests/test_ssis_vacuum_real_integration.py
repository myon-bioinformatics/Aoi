"""Real cross-repository C004 regression against SSIS / OnTautoLogy; no mock runner or new dependencies.

The ordinary Aoi pytest suite keeps its mock-runner contract. This suite is
activated by the dedicated matrix and the synchronization gate, so lack of external
checkouts can never be misreported as a successful end-to-end experiment.
"""
import copy
import hashlib
import json
import math
import os
import re
from pathlib import Path
import sys
import tempfile
import unittest

from aoi_paths import load_cli_args

ROOT = Path(__file__).resolve().parents[1]
CYCLE = ROOT / "cycles" / "c004-vacuum"
PDB = CYCLE / "fixtures" / "two-points.pdb"
FORCEFIELD = CYCLE / "fixtures" / "two-points-forcefield.json"


def _c004_identity_provider():
    return load_cli_args().load_vendored(
        "aoi_c004_gh_identity", ROOT / "nagoyaction/vendor/gh_identity.py")


def _c004_source_identity(ssis_root, onto_root, talk_root):
    """Observe committed sources once, via the existing Git identity provider.

    A subtree tree OID is the exact committed content in Aoi, not a guessed
    upstream commit. The existing child-heads audit resolves its upstream
    commit. External checkouts have their own actual commit and root tree.
    Committed identities alone do not prove runtime closure or clean files.
    """
    ghi = _c004_identity_provider()
    scope = ghi.git_scope_identity(ROOT, paths=[
        "pythdragoras", "nagoyaction", "dragowing", "blueprobe",
        "cycles/c004-vacuum/fixtures", "cycles/c004-vacuum/pipeline.toml",
        "scripts/ssis_vacuum_relax.py", "scripts/ssis_vacuum_proposition.py", "scripts/ci_checks.py",
        "tests/test_ssis_vacuum_real_integration.py", ".github/workflows/ci.yml",
    ])
    return {
        "aoi_scope": scope,
        "external_checkouts": {
            "ssis": ghi.checkout_tree_identity(ssis_root),
            "ontautology": ghi.checkout_tree_identity(onto_root),
            "talkcompress": ghi.checkout_tree_identity(talk_root),
        },
    }


def _c004_directory(test_name):
    retained = os.environ.get("AOI_C004_EVIDENCE_ROOT")
    if retained:
        root = Path(retained)
        if not root.is_absolute():
            raise ValueError("AOI_C004_EVIDENCE_ROOT must be absolute")
        target = root / test_name
        target.mkdir(parents=True, exist_ok=False)
        return target, None
    scratch = tempfile.TemporaryDirectory()
    return Path(scratch.name), scratch


def _c004_index(directory, test_name, source_identity):
    """Hash original receipts in place, including failed cases; do not copy them."""
    files = sorted(path for path in directory.rglob("*") if path.is_file())
    identity = _c004_identity_provider().actions_environment_identity()
    index = {
        "schema": "c004-evidence-index/2",
        "test": test_name,
        "run_id": identity["run_id"],
        "run_attempt": identity["run_attempt"],
        "source_identity": source_identity,
        "files": [{"path": path.relative_to(directory).as_posix(),
                   "size": path.stat().st_size,
                   "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                  for path in files],
    }
    with (directory / "evidence-index.json").open("x", encoding="utf-8") as stream:
        json.dump(index, stream, sort_keys=True, allow_nan=False)
        stream.write("\n")


if os.environ.get("AOI_C004_EVIDENCE_ROOT") and os.environ.get("AOI_C004_REAL_INTEGRATION") != "1":
    raise RuntimeError("C004 evidence requested without real integration")


@unittest.skipUnless(os.environ.get("AOI_C004_REAL_INTEGRATION") == "1",
                     "real SSIS/OnTautoLogy checkouts are supplied by the CI lane")
class C004RealVacuumPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nagoya = load_cli_args().load_vendored("aoi_c004_nagoyaction", ROOT / "nagoyaction/nagoyaction.py")
        cls.ssis_root = Path(os.environ["AOI_C004_SSIS_ROOT"]).resolve(strict=True)
        cls.onto_root = Path(os.environ["AOI_C004_ONTO_ROOT"]).resolve(strict=True)
        cls.talk_root = Path(os.environ["AOI_C004_TALK_ROOT"]).resolve(strict=True)
        cls.source_identity = (
            _c004_source_identity(cls.ssis_root, cls.onto_root, cls.talk_root)
            if os.environ.get("AOI_C004_EVIDENCE_ROOT") else None)
        # Physics and numerical-gradient verification live in SSIS's own CI.
        # Aoi reads only the fixed experiment parameters to build bad-input cases.
        cls.params = json.loads(FORCEFIELD.read_text(encoding="utf-8"))

    def setUp(self):
        self.outdir, scratch = _c004_directory(self._testMethodName)
        if scratch is not None:
            self.addCleanup(scratch.cleanup)
        else:
            self.addCleanup(_c004_index, self.outdir, self.id(),
                            self.source_identity)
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
        if self.source_identity is not None:
            scope = self.source_identity["aoi_scope"]
            self.assertEqual(scope["schema"], "git-scope/1")
            entries = {entry["path"]: entry for entry in scope["entries"]}
            for prefix in ("pythdragoras", "nagoyaction", "dragowing", "blueprobe"):
                self.assertEqual(entries[prefix]["kind"], "tree")
                self.assertRegex(entries[prefix]["oid"], r"^[0-9a-f]{40}$")
            for provider, checkout in self.source_identity["external_checkouts"].items():
                with self.subTest(provider=provider):
                    self.assertEqual(checkout["schema"], "gh-identity-checkout-tree/1")
                    self.assertRegex(checkout["commit_sha"], r"^[0-9a-f]{40}$")
                    self.assertRegex(checkout["root_tree_sha"], r"^[0-9a-f]{40}$")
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
        self.check_rendered_atoms(html, report["final"]["visualization"], report["trajectory"])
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


    def test_recorded_pair_frames_match_ssis_independent_reference(self):
        """Use the real pipeline at stride one; no accepted state may be missing."""
        status, records = self.run_steps(frame_stride="1")
        self.assertEqual(status, 0, records)
        report = json.loads((self.outdir / "relax.json").read_text(encoding="utf-8"))
        evidence = json.loads((self.outdir / "evidence.json").read_text(encoding="utf-8"))
        self.check_evidence_graph(report, evidence)
        trajectory = report["trajectory"]
        self.assertGreater(report["accepted_steps"], 0)
        self.assertIs(report["converged"], True)
        self.assertEqual([frame["step"] for frame in trajectory],
                         list(range(report["accepted_steps"] + 1)))
        self.assertTrue(all(b["energy_kj_mol"] <= a["energy_kj_mol"] + 1e-10
                            for a, b in zip(trajectory, trajectory[1:])))
        self.check_rendered_atoms((self.outdir / "relax.html").read_text(encoding="utf-8"),
                                  report["final"]["visualization"], trajectory)
        self.assertEqual(report["final"]["atom_count"], 2)
        self.assertEqual(self.params["bonds"], [])
        self.assertNotIn("pair_scales", self.params)

        # Import the independent oracle from the checked-out SSIS provider only.
        if str(self.ssis_root) not in sys.path:
            sys.path.insert(0, str(self.ssis_root))
            self.addCleanup(sys.path.remove, str(self.ssis_root))
        from ssislib.vacuum_reference import bracketed_pair_minimum, isolated_pair_reference
        oracle = Path(isolated_pair_reference.__code__.co_filename).resolve()
        self.assertEqual(oracle, (self.ssis_root / "ssislib/vacuum_reference.py").resolve())
        self.assertEqual(Path(bracketed_pair_minimum.__code__.co_filename).resolve(), oracle)
        import aoi  # noqa: F401 - activate existing Aoi child roots
        from pythlib.conditions import compare_conditions
        self.assertTrue(Path(compare_conditions.__code__.co_filename).resolve()
                        .is_relative_to(ROOT / "pythdragoras"))

        run = "run:" + evidence["source_report_sha256"]
        frame_ids = {node["id"] for node in evidence["graph"]["nodes"]
                     if node["type"] == "CoordinateFrame"}
        observations = []
        oracle_sha256 = hashlib.sha256(oracle.read_bytes()).hexdigest()
        initial = trajectory[0]["positions_angstrom"]
        midpoint = [(a + b) / 2 for a, b in zip(initial["a0"], initial["a1"])]
        for frame in trajectory:
            frame_id = f"{run}:frame:{frame['step']}"
            self.assertIn(frame_id, frame_ids)
            points = frame["positions_angstrom"]
            for a, b, center in zip(points["a0"], points["a1"], midpoint):
                self.assertAlmostEqual((a + b) / 2, center, delta=1e-10)
            delta = [b - a for a, b in zip(points["a0"], points["a1"])]
            distance_nm = math.sqrt(math.fsum(v*v for v in delta)) / 10
            reference = isolated_pair_reference(distance_nm, self.params["sites"])
            derivative = reference["denergy_dr_kj_mol_nm"]
            gradient = max(abs(derivative * v / (10*distance_nm)) for v in delta)
            observed = {"energy_error": abs(frame["energy_kj_mol"] -
                                            reference["energy_kj_mol"]["total"]),
                        "gradient_error": abs(frame["max_abs_gradient_kj_mol_nm"] - gradient)}
            verdicts = compare_conditions(observed, {
                "energy": {"col": "energy_error", "op": "<=", "value": 1e-9},
                "gradient": {"col": "gradient_error", "op": "<=", "value": 1e-8}})
            observations.append({"schema": "c004-pair-reference-observation/1",
                                 "run": run, "frame": frame_id, "step": frame["step"],
                                 "oracle_sha256": oracle_sha256,
                                 "distance_nm": distance_nm,
                                 "energy_kj_mol": {"actual": frame["energy_kj_mol"],
                                                   "reference": reference["energy_kj_mol"]["total"]},
                                 "max_abs_gradient_kj_mol_nm": {
                                     "actual": frame["max_abs_gradient_kj_mol_nm"],
                                     "reference": gradient},
                                 "observed": observed,
                                 "verdicts": verdicts})
        with (self.outdir / "analytic-comparison.jsonl").open("x", encoding="utf-8") as stream:
            for row in observations:
                stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
        self.assertTrue(observations)
        self.assertEqual(len(observations), len(frame_ids))
        for row in observations:
            with self.subTest(step=row["step"]):
                self.assertEqual(row["verdicts"], {"energy": True, "gradient": True})

        # The fixed attractive Coulomb/LJ fixture has its force-balance
        # minimum in [0.3, 1.0] nm. Use the independent SSIS radial oracle,
        # not the minimizer's final gradient or an optimizer-derived bracket.
        bracket_nm = [0.3, 1.0]
        minimum_nm = bracketed_pair_minimum(self.params["sites"], *bracket_nm)
        minimum_energy = isolated_pair_reference(
            minimum_nm, self.params["sites"])["energy_kj_mol"]["total"]
        final = observations[-1]
        errors = {
            "distance_error_nm": abs(final["distance_nm"] - minimum_nm),
            "energy_error_kj_mol": abs(
                final["energy_kj_mol"]["actual"] - minimum_energy),
        }
        verdicts = compare_conditions(errors, {
            "distance": {"col": "distance_error_nm", "op": "<=", "value": 1e-6},
            "energy": {"col": "energy_error_kj_mol", "op": "<=", "value": 1e-9},
        })
        minimum_observation = {
            "schema": "c004-pair-minimum-observation/1",
            "run": run, "frame": final["frame"], "oracle_sha256": oracle_sha256,
            "bracket_nm": bracket_nm,
            "distance_nm": {"actual": final["distance_nm"], "reference": minimum_nm},
            "energy_kj_mol": {"actual": final["energy_kj_mol"]["actual"],
                              "reference": minimum_energy},
            "observed": errors, "verdicts": verdicts,
        }
        with (self.outdir / "minimum-comparison.jsonl").open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(minimum_observation, sort_keys=True, allow_nan=False) + "\n")
        self.assertEqual(verdicts, {"distance": True, "energy": True})

        # Fixed PDB coordinates are an independent initial-state expectation;
        # midpoint invariance alone cannot catch an incorrectly shifted input.
        self.assertEqual(initial, {"a0": [0.0, 0.0, 0.0], "a1": [10.0, 0.0, 0.0]})
        # Do not rely solely on the optimizer's convergence flag.
        self.assertLessEqual(trajectory[-1]["max_abs_gradient_kj_mol_nm"], 1e-5)

    def test_talkcompress_roundtrip_preserves_existing_proposition(self):
        """Only an exact reversible packet may replace C004 source bytes."""
        status, records = self.run_steps()
        self.assertEqual(status, 0, records)
        root = self.talk_root
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
            self.addCleanup(sys.path.remove, str(root))
        codec = load_cli_args().load_vendored("aoi_c004_talkcompress",
                                               root / "talkcompress.py")
        self.assertEqual(Path(codec.pack_json.__code__.co_filename).resolve(),
                         (root / "talkcompress.py").resolve())
        restored = {}
        measurements = {}
        for filename in ("relax.json", "evidence.json", "proposition.json"):
            raw = (self.outdir / filename).read_bytes()
            measurement, packet = codec.pack_json(raw)
            measurements[filename] = measurement
            if packet is None:
                self.assertIn(measurement["status"], ("no_saving", "over_limit"))
                decoded = raw  # No compression: keep the original, never claim a roundtrip.
            else:
                self.assertIs(measurement["roundtrip_verified"], True)
                decoded = codec.unpack_json(packet)
                (self.outdir / (filename + ".tcpacket")).write_bytes(packet)
                with self.assertRaises(ValueError):
                    codec.unpack_json(packet[:-1] + b"!")
            self.assertEqual(decoded, raw)
            restored[filename] = self.outdir / ("restored-" + filename)
            restored[filename].write_bytes(decoded)
        with (self.outdir / "compression-measurements.json").open("x", encoding="utf-8") as stream:
            json.dump(measurements, stream, sort_keys=True, allow_nan=False)
            stream.write("\n")
        # Run only the canonical proposition step over restored report/evidence.
        verdict = self.outdir / "restored-verdict.json"
        status, steps = self.run_steps(only=["proposition"],
                                       receipt_name="compression-replay.jsonl",
                                       report=restored["relax.json"],
                                       evidence=restored["evidence.json"],
                                       proposition=verdict)
        self.assertEqual(status, 0, steps)
        self.assertEqual(verdict.read_bytes(),
                         restored["proposition.json"].read_bytes())
        # Keep the originals, packets and replay verdict. On failure retain
        # every replay input for diagnosis, including partial writes.
        for name, path in restored.items():
            self.assertEqual(path.read_bytes(), (self.outdir / name).read_bytes())
        for path in restored.values():
            path.unlink()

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
        self.check_rendered_atoms(html, report["final"]["visualization"], report["trajectory"])
        self.check_evidence_graph(report, evidence)

    def check_rendered_atoms(self, html, view, trajectory):
        """Compare both the DRAgoWing series and 3Dmol frames with the recorded trajectory."""
        self.assertIn("plotly.js", html)
        probe = load_cli_args().load_vendored("aoi_c004_blueprobe", ROOT / "blueprobe/blueprobe.py")
        charts = probe.HtmlTree(html).css("#vacuum-energy-data")
        self.assertEqual(len(charts), 1)
        self.assertEqual((charts[0].tag, charts[0].attributes.get("type")), ("script", "application/json"))
        chart = json.loads(charts[0].text())
        self.assertEqual(len(chart["data"]), 1)
        trace = chart["data"][0]
        self.assertTrue(all(type(step) is int for step in trace["x"]))
        self.assertTrue(all(type(value) in (int, float) for value in trace["y"]))
        self.assertEqual(trace["x"], [frame["step"] for frame in trajectory])
        self.assertEqual(trace["y"], [frame["energy_kj_mol"] for frame in trajectory])
        self.assertEqual(chart["layout"]["yaxis"]["title"]["text"], "kJ/mol")

        match = re.search(r'const input = JSON\.parse\((".*?")\);\n', html)
        self.assertIsNotNone(match, "missing MAKIMONO entry data")
        data = json.loads(json.loads(match[1]))
        nodes = view["nodes"]
        self.assertEqual(data["atoms"], [[view["elements"][n], view["labels"][n]] for n in nodes])
        self.assertEqual(sum(map(len, data["bonds"])), 2 * len(view["edges"]))
        self.assertEqual(data["frames"], [
            {"step": frame["step"], "energy": frame["energy_kj_mol"],
             "xyz": [frame["positions_angstrom"][n] for n in nodes]}
            for frame in trajectory])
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
        for index, changed in enumerate(({"structure": bad_pdb}, {"parameters": bad_json})):
            with self.subTest(changed=changed):
                for name in ("relax.json", "relax.html", "evidence.json"):
                    (self.outdir / name).unlink(missing_ok=True)
                status, records = self.run_steps(
                    receipt_name=f"invalid-input-{index}.jsonl", **changed)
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
        for label, value in (("list status", []), ("mapping status", {})):
            cases[label] = json.dumps(dict(valid, status=value))
        cases["overflowing integer energy"] = json.dumps(
            dict(valid, initial_energy_kj_mol=10**400))
        for index, (label, body) in enumerate(cases.items()):
            with self.subTest(case=label):
                corrupt = self.outdir / f"invalid-{index}.json"
                rejected = self.outdir / f"rejected-{index}.json"
                corrupt.write_text(body, encoding="utf-8")
                status, records = self.run_steps(
                    only=["evidence"], receipt_name=f"rejected-evidence-{index}.jsonl",
                    report=corrupt, evidence=rejected)
                self.assertEqual(status, 2, records)
                self.assertEqual([r["step"] for r in records], ["evidence"])
                self.assertEqual(records[0]["returncode"], 2)
                self.assertFalse(rejected.exists())



class C004RetentionContracts(unittest.TestCase):
    """Direct stdlib-only tests; no scientific checkout or mock runner needed."""

    def test_capture_original_file_and_run_attempt(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temporary:
            with patch.dict(os.environ, {
                    "AOI_C004_EVIDENCE_ROOT": temporary, "GITHUB_RUN_ID": "42",
                    "GITHUB_RUN_ATTEMPT": "3"}):
                path, scratch = _c004_directory("fixture")
                self.assertIsNone(scratch)
                original = b'{"returncode":2}' + bytes([10])
                (path / "failure.jsonl").write_bytes(original)
                source_identity = {
                    "aoi_scope": {"schema": "git-scope/1", "commit_sha": "a"*40,
                                  "entries": [{"path": "pythdragoras", "kind": "tree",
                                               "mode": "040000", "oid": "b"*40}]},
                    "external_checkouts": {
                        "ssis": {"commit_sha": "c"*40},
                        "ontautology": {"commit_sha": "d"*40},
                        "talkcompress": {"commit_sha": "e"*40},
                    },
                }
                _c004_index(path, "fixture", source_identity)
                index = json.loads((path / "evidence-index.json").read_text(encoding="utf-8"))
                self.assertEqual(index["schema"], "c004-evidence-index/2")
                self.assertEqual((index["run_id"], index["run_attempt"]), ("42", "3"))
                self.assertEqual(index["source_identity"], source_identity)
                self.assertEqual(index["files"], [{
                    "path": "failure.jsonl", "size": len(original),
                    "sha256": hashlib.sha256(original).hexdigest()}])
                self.assertEqual((path / "failure.jsonl").read_bytes(), original)
                with self.assertRaises(FileExistsError):
                    _c004_directory("fixture")

    def test_invalid_actions_identity_is_not_recorded_as_an_observed_run(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temporary:
            with patch.dict(os.environ, {
                    "AOI_C004_EVIDENCE_ROOT": temporary, "GITHUB_RUN_ID": "not-a-run",
                    "GITHUB_RUN_ATTEMPT": "0"}):
                path, _ = _c004_directory("invalid-identity")
                _c004_index(path, "invalid-identity", None)
                index = json.loads((path / "evidence-index.json").read_text(encoding="utf-8"))
                self.assertIsNone(index["run_id"])
                self.assertIsNone(index["run_attempt"])

    def test_default_is_temporary_and_relative_root_rejected(self):
        from unittest.mock import patch
        with patch.dict(os.environ, {"AOI_C004_EVIDENCE_ROOT": ""}):
            path, scratch = _c004_directory("fixture")
            self.assertTrue(path.is_dir())
            scratch.cleanup()
            self.assertFalse(path.exists())
        with patch.dict(os.environ, {"AOI_C004_EVIDENCE_ROOT": "relative"}):
            with self.assertRaises(ValueError):
                _c004_directory("fixture")


if __name__ == "__main__":
    unittest.main()
