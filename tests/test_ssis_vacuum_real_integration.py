"""Real cross-repository C004 regression against SSIS / FFSS / OnTautoLogy; no mock runner or new dependencies.

The ordinary Aoi pytest suite keeps its mock-runner contract. This suite is
activated by the dedicated matrix and the synchronization gate, so lack of external
checkouts can never be misreported as a successful end-to-end experiment.
"""
import copy
import hashlib
from importlib import import_module
import json
import math
import os
import re
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from aoi_paths import load_cli_args
from scripts import c004_evidence

ROOT = Path(__file__).resolve().parents[1]
CYCLE = ROOT / "cycles" / "c004-vacuum"
PDB = CYCLE / "fixtures" / "two-points.pdb"
FORCEFIELD = CYCLE / "fixtures" / "two-points-forcefield.json"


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


if os.environ.get("AOI_C004_EVIDENCE_ROOT") and os.environ.get("AOI_C004_REAL_INTEGRATION") != "1":
    raise RuntimeError("C004 evidence requested without real integration")


@unittest.skipUnless(os.environ.get("AOI_C004_REAL_INTEGRATION") == "1",
                     "real C004 providers are supplied by the CI lane")
class C004RealVacuumPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nagoya = load_cli_args().load_vendored("aoi_c004_nagoyaction", ROOT / "nagoyaction/nagoyaction.py")
        cls.ssis_root = Path(os.environ["AOI_C004_SSIS_ROOT"]).resolve(strict=True)
        cls.ffss_root = Path(os.environ["AOI_C004_FFSS_ROOT"]).resolve(strict=True)
        cls.onto_root = Path(os.environ["AOI_C004_ONTO_ROOT"]).resolve(strict=True)
        cls.talk_root = Path(os.environ["AOI_C004_TALK_ROOT"]).resolve(strict=True)
        cls.source_identity = (
            c004_evidence.source_identity(os.environ)
            if os.environ.get("AOI_C004_EVIDENCE_ROOT") else None)
        cls.producer = (c004_evidence.capture_producer(Path(os.environ["AOI_C004_EVIDENCE_ROOT"]),
                                                       cls.source_identity)
                        if cls.source_identity is not None else None)
        # Physics and numerical-gradient verification live in SSIS's own CI.
        # Aoi reads only the fixed experiment parameters to build bad-input cases.
        cls.params = json.loads(FORCEFIELD.read_text(encoding="utf-8"))

    def setUp(self):
        self.outdir, scratch = _c004_directory(self._testMethodName)
        if scratch is not None:
            self.addCleanup(scratch.cleanup)
        else:
            self.addCleanup(c004_evidence.write_index, self.outdir, self.id(),
                            self.source_identity, self.producer)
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

    def test_coupled_modes_simulation_handoff(self):
        """Physical time in seconds is independent of the optimizer's step numbers."""
        import aoi  # noqa: F401 - configure the tested subtrees
        import dragowing
        from pythlib.conditions import compare_conditions

        load = load_cli_args().load_vendored
        ffss_package = load("aoi_c004_modes", self.ffss_root / "fluidlib/__init__.py")
        ffss = import_module(f"{ffss_package.__name__}.coupled_modes_sim")
        onto = load("aoi_c004_provenance", self.onto_root / "ontautology.py")
        if str(self.ssis_root) not in sys.path:
            sys.path.insert(0, str(self.ssis_root))
            self.addCleanup(sys.path.remove, str(self.ssis_root))
        from ssislib.coupled_modes_reference import coupled_modes_state
        from ssislib.waveform_compare import compare_waveforms

        for provider, root in ((ffss.simulate_coupled_modes, self.ffss_root),
                               (coupled_modes_state, self.ssis_root), (compare_waveforms, self.ssis_root),
                               (dragowing.figure_gif, ROOT / "dragowing"),
                               (compare_conditions, ROOT / "pythdragoras")):
            self.assertTrue(Path(provider.__code__.co_filename).resolve().is_relative_to(root))
        # Binary-exact time grid and asymmetric inputs expose channel swaps.
        initial = dict(x1_0_m=.25, x2_0_m=-.125, v1_0_mps=.125, v2_0_mps=-.25)
        inputs = dict(initial, duration_s=4, steps=4096, sample_count=33)
        simulation = self.outdir / "simulation.json"
        simulation.write_text(json.dumps({"inputs": inputs, "result": ffss.simulate_coupled_modes(**inputs)},
                                         sort_keys=True, allow_nan=False), encoding="utf-8")
        saved = onto.parse_evidence_json(simulation.read_text(encoding="utf-8"))
        result = saved["result"]
        rows = result["samples"]
        self.assertEqual(saved["inputs"], inputs)
        self.assertEqual(result["steps"], inputs["steps"])
        grid = [i / 8 for i in range(33)]
        reference = [coupled_modes_state(t, **initial) for t in grid]
        limits = {"x1_m": 5e-6, "x2_m": 5e-6, "v1_mps": 2e-5, "v2_mps": 2e-5,
                  "total_energy_j": 5e-6, "max_energy_error_j": 5e-6}
        conditions = {key: {"col": key, "op": "<=", "value": limit} for key, limit in limits.items()}
        conditions["time_s"] = {"col": "time_s", "op": "sequence_equals", "value": grid}

        def compare(samples):
            errors = {key: compare_waveforms([r[key] for r in reference],
                                             [r[key] for r in samples])["max_abs_diff"]
                      for key in limits if key != "max_energy_error_j"}
            facts = dict(errors, time_s=[r["time_s"] for r in samples],
                         max_energy_error_j=result["max_energy_error_j"])
            return facts, compare_conditions(facts, conditions)

        facts, verdicts = compare(rows)
        self.assertEqual(onto.digest(saved), hashlib.sha256(simulation.read_bytes()).hexdigest())
        comparison = {"source_sha256": onto.digest(saved), "observed": facts,
                      "conditions": conditions, "verdicts": verdicts}
        (self.outdir / "comparison.json").write_text(json.dumps(comparison, allow_nan=False), encoding="utf-8")
        self.assertEqual(verdicts, dict.fromkeys(conditions, True))
        for field in limits:
            if field != "max_energy_error_j":
                self.assertEqual(result[field], rows[-1][field])
        series = [{"name": key, "x": facts["time_s"], "y": [r[key] for r in rows]}
                  for key in ("x1_m", "x2_m")]
        # Progressive series start with a segment. Each frame adds exactly
        # one interval, including the initial point in the first segment.
        intervals = len(grid) - 1
        spec = dragowing.gif_series_figure(series, frames=intervals, x_title="time (s)", y_title="x (m)")
        self.assertEqual([{k: t[k] for k in ("name", "x", "y")} for t in spec["data"]], series)
        self.assertEqual(spec["layout"]["xaxis"]["title"]["text"], "time (s)")
        self.assertEqual(spec["layout"]["yaxis"]["title"]["text"], "x (m)")
        gif = dragowing.figure_gif(spec)
        (self.outdir / "displacement.gif").write_bytes(gif)
        self.assertTrue(gif.startswith(b"GIF89a") and gif.endswith(b";"))
        self.assertEqual(gif.count(bytes.fromhex("21 f9 04")), intervals)

        with self.assertRaises(ValueError):
            compare(rows[:-1])
        shifted = copy.deepcopy(rows)
        shifted[8]["time_s"] = shifted[7]["time_s"]
        self.assertIs(compare(shifted)[1]["time_s"], False)
        shifted[8]["time_s"] = grid[8]
        shifted[8]["x1_m"] = rows[8]["x2_m"]
        self.assertIs(compare(shifted)[1]["x1_m"], False)

    def test_etch_sketch_cross_provider_handoff(self):
        """FFSS dial/shake state, SSIS powder decay and DRAgoWing SVG agree.

        Parent #685: Aoi only orchestrates the provider contracts. The
        kinematics and shake-erase transition stay in FFSS, the closed-form
        decay reference stays in SSIS, and the trajectory composition stays
        in the DRAgoWing subtree; no provider algorithm is copied here.
        """
        import xml.etree.ElementTree as ET

        import aoi  # noqa: F401 - configure the tested subtrees
        from dragolib.etch_sketch_figure import etch_sketch_svg

        load = load_cli_args().load_vendored
        ffss_package = load("aoi_c004_etch", self.ffss_root / "fluidlib/__init__.py")
        ffss = import_module(f"{ffss_package.__name__}.etch_sketch_sim")
        if str(self.ssis_root) not in sys.path:
            sys.path.insert(0, str(self.ssis_root))
            self.addCleanup(sys.path.remove, str(self.ssis_root))
        from ssislib.etch_sketch_powder_reference import etch_powder_decay_state

        for provider, root in ((ffss.simulate_etch_sketch, self.ffss_root),
                               (etch_powder_decay_state, self.ssis_root),
                               (etch_sketch_svg, ROOT / "dragowing")):
            self.assertTrue(Path(provider.__code__.co_filename).resolve().is_relative_to(root))

        # Two dial strokes, two identical shakes, then a fresh stroke.
        # (20 - 10) * 0.02 = 0.2 erase per shake, matching the SSIS
        # reference fraction below without a fitted conversion factor.
        inputs = {
            "commands": [
                {"dtheta_x": 1.0},
                {"dtheta_y": 1.0},
                {"shake_delta": 20.0},
                {"shake_delta": 20.0},
                {"dtheta_x": 1.0},
            ],
            "width": 400.0,
            "height": 300.0,
            "px_per_rad": 50.0,
            "shake_threshold": 10.0,
            "shake_gain": 0.02,
        }
        result = ffss.simulate_etch_sketch(**inputs)
        (self.outdir / "etch-simulation.json").write_text(
            json.dumps({"inputs": inputs, "result": result}, sort_keys=True,
                       allow_nan=False), encoding="utf-8")
        self.assertEqual((result["final_x"], result["final_y"]), (300.0, 200.0))
        self.assertEqual(result["shake_erase_events"], 2)
        self.assertEqual(result["final_trace_visibility"], 1.0)
        self.assertIs(result["samples_truncated"], False)
        self.assertEqual(result["initial_sample"]["step"], -1.0)
        shakes = [s for s in result["samples"] if s["erase_amount"] > 0.0]
        self.assertEqual([s["erase_amount"] for s in shakes], [0.2, 0.2])
        self.assertEqual([s["trace_visibility"] for s in shakes], [0.8, 0.64])

        # The independent SSIS closed form predicts the same visibility
        # after each shake; Aoi does not recompute the decay itself.
        states = [etch_powder_decay_state(steps, erase_fraction=0.2)
                  for steps in (1, 2)]
        for state, sample in zip(states, shakes):
            self.assertAlmostEqual(state["trace_visibility"],
                                   sample["trace_visibility"], delta=1e-9)
            self.assertAlmostEqual(state["conservation_sum"], 1.0, delta=1e-12)

        # Replay starts at the initial sample. The shakes fade only the
        # strokes drawn before them, so the first polyline renders at the
        # SSIS-predicted 0.64 opacity and the post-shake stroke at 1.0.
        svg = etch_sketch_svg([result["initial_sample"], *result["samples"]],
                              width=result["width"], height=result["height"])
        (self.outdir / "etch.svg").write_text(svg, encoding="utf-8")
        paths = ET.fromstring(svg).findall("{http://www.w3.org/2000/svg}path")
        self.assertEqual([p.attrib["stroke-opacity"] for p in paths],
                         ["0.6400", "1.0000"])
        self.assertEqual(paths[0].attrib["d"],
                         "M 200.000 150.000 L 250.000 150.000 L 250.000 200.000")
        self.assertEqual(paths[1].attrib["d"], "M 250.000 200.000 L 300.000 200.000")
        (self.outdir / "etch-reference.json").write_text(json.dumps({
            "schema": "etch-cross-provider/1",
            "erase_fraction": 0.2,
            "ssis_states": states,
            "svg_opacities": [p.attrib["stroke-opacity"] for p in paths],
        }, sort_keys=True, allow_nan=False), encoding="utf-8")

        # Wall clamp and backlash deadzone stay FFSS-owned boundary cases:
        # a reversal inside the 0.06 rad slack does not move the stylus,
        # and the next reversal only travels past the remaining slack.
        clamped = ffss.simulate_etch_sketch(
            [{"dtheta_x": 100.0}, {"dtheta_x": -0.03}, {"dtheta_x": -1.0}],
            width=400.0, height=300.0, px_per_rad=50.0)
        self.assertEqual(clamped["clamped_steps"], 1)
        self.assertEqual(clamped["backlash_events"], 1)
        self.assertEqual(clamped["final_x"], 351.5)

        # Provider input contracts reject out-of-range visibility/floor
        # instead of silently rendering or decaying past the bounds.
        with self.assertRaises(ValueError):
            etch_sketch_svg([{"x": 0.0, "y": 0.0, "trace_visibility": 1.5,
                              "erase_amount": 0.0}])
        with self.assertRaises(ValueError):
            etch_powder_decay_state(1, erase_fraction=0.2,
                                   initial_visibility=0.5, residual_floor=0.75)

    def test_exam_science_provider_grid(self):
        """Run the canonical SSIS/FFSS cross-check once per C004 Python lane."""
        # Keep the existing provider test source and its independent assertions.
        # A fresh stdlib-only subprocess avoids Aoi's imports and pytest plugins
        # influencing the external package or its fixed FFSS checkout.
        cli = load_cli_args()
        required = {
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_magnetic_braking_integrated_relaxation",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_exact_trajectories",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_mutual_inductance_fast_quarter_period",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_shared_rk4_rl_and_henry_analytic_trajectories",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_shared_rk4_two_stage_rc_exact_decay_modes",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_adiabatic_piston_linearized_and_nonlinear",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_cart_pendulum_linearized_and_nonlinear",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_driven_oscillator_steady_and_transient",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_kepler_elements_and_circular_trajectory",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_predator_prey_equilibrium_and_nonlinear",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_sir_invariant_peak_and_time_convergence",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_bouncing_ball_rest_matches_closed_form",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_fabry_perot_sampled_fwhm_and_fsr",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_fabry_perot_off_grid_absolute_half_maximum",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_planck_spectrum_pointwise_units_peak_and_band",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_grating_nongrazing_orders_and_neighboring_minima",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_acoustic_modes_effective_length_and_end_conditions",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_rlc_steady_state_half_power_and_bandwidth",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_rayleigh_to_shockley_every_observation",
            "test_exam_science_cross_repo.ExamScienceCrossRepo.test_domain_and_sampling_boundaries",
            "test_exam_science_cross_repo.EvidenceTests.test_exam_checkout_rejects_wrong_revision_missing_and_modified_source",
            "test_exam_science_cross_repo.EvidenceTests.test_missing_and_old_current_fail_even_if_energy_passes",
            "test_exam_science_cross_five_waves.FiveWaves.test_normalized_roundoff_boundary",
            "test_exam_science_cross_five_waves.FiveWaves.test_pointwise_laws_and_integrated_trajectories",
            "test_exam_science_cross_five_waves.FiveWaves.test_equilibrium_between_samples",
            "test_exam_science_cross_five_waves.FiveWaves.test_threshold_and_charge",
            "test_exam_science_cross_five_waves.FiveWaves.test_radiative_energy_and_decay",
            "test_exam_science_cross_five_waves.FiveWaves.test_steady_state_only",
            "test_exam_science_cross_five_waves.FiveWaves.test_rare_allele_approximation",
            "test_exam_science_cross_five_waves.FiveWaves.test_drag_refinement_and_corrupt_observations",
            "test_exam_science_wave_cross_repo.WaveRegistrationTests.test_ssis_registration_and_duplicate_rejection",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_invalid_inputs_rejected_by_both_dispatchers",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_dispatch_rejects_unknown_id_and_invalid_sampling",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_ffss_discovery_and_duplicate_rejection",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_pointwise_sweeps",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_eddington_and_davenport_equilibrium",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_rk4_closed_form_and_balances",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_gauss_radial_integration",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_coriolis_first_order_not_exact",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_luria_expected_events_not_mutant_count",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_bergman_steady_state_not_transient",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_seir_linearized_growth_and_population",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_coupled_pendulum_linear_modes_and_verlet_energy",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_renal_clearance_to_washout_balance",
            "test_exam_science_wave_cross_repo.WaveCrossRepo.test_crossed_eb_cycloid_and_work",
            "test_exam_science_cross_wave_helmholtz_lithosphere.HelmholtzLithosphereCrossRepo.test_pointwise_sweeps_and_empirical_laws",
            "test_exam_science_cross_wave_helmholtz_lithosphere.HelmholtzLithosphereCrossRepo.test_gauss_numeric_potential_including_surface",
            "test_exam_science_cross_wave_helmholtz_lithosphere.HelmholtzLithosphereCrossRepo.test_eddington_force_and_davenport_equilibrium",
            "test_exam_science_cross_wave_helmholtz_lithosphere.HelmholtzLithosphereCrossRepo.test_exact_rk4_trajectories_and_conservation",
            "test_exam_science_cross_wave_helmholtz_lithosphere.HelmholtzLithosphereCrossRepo.test_beer_lambert_and_windkessel_restricted_exact_solutions",
            "test_exam_science_cross_wave_helmholtz_lithosphere.HelmholtzLithosphereCrossRepo.test_coupled_pendulum_linear_model",
            "test_exam_science_cross_wave_helmholtz_lithosphere.HelmholtzLithosphereCrossRepo.test_approximate_coriolis_and_steady_bergman",
            "test_exam_science_cross_wave_helmholtz_lithosphere.HelmholtzLithosphereCrossRepo.test_luria_renal_and_seir_distinct_contracts",
        }
        script = """
import json, sys, unittest
suite = unittest.defaultTestLoader.discover("tests", pattern="test_exam_science*cross*.py")
ids = [case.id() for module in suite for group in module for case in group]
result = unittest.TextTestRunner(verbosity=2).run(suite)
with open(sys.argv[1], "x", encoding="utf-8") as stream:
    json.dump({"cases": ids, "tests_run": result.testsRun,
               "successful": result.wasSuccessful(),
               "skipped": len(result.skipped), "failures": len(result.failures),
               "errors": len(result.errors), "unexpected_successes": len(result.unexpectedSuccesses),
               "expected_failures": len(result.expectedFailures)}, stream, sort_keys=True)
"""
        env = dict(os.environ, SSIS_EXAM_PROVIDER_ROOT=str(self.ffss_root))
        if self.source_identity is not None:
            env["SSIS_EXAM_PROVIDER_SHA"] = self.source_identity["external_checkouts"]["ffss"]["commit_sha"]
        receipt = self.outdir / "exam-cases.json"
        run = cli.run_command(cli.Command([sys.executable, "-E", "-S", "-B", "-c", script,
                                           str(receipt)]), cwd=self.ssis_root,
                              env=env, timeout=240, max_output_bytes=2_000_000)
        (self.outdir / "exam-run.json").write_text(json.dumps({
            "returncode": run.returncode, "timed_out": run.timed_out,
            "output_limited": run.output_limited, "stdout": run.stdout, "stderr": run.stderr,
        }, sort_keys=True), encoding="utf-8")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertFalse(run.timed_out or run.output_limited)
        observed = json.loads(receipt.read_text(encoding="utf-8"))
        cases = observed["cases"]
        self.assertEqual(len(cases), len(set(cases)))
        self.assertLessEqual(required, set(cases))
        self.assertEqual(observed["tests_run"], len(cases))
        self.assertIs(observed["successful"], True)
        for key in ("skipped", "failures", "errors", "unexpected_successes", "expected_failures"):
            self.assertEqual(observed[key], 0, key)

    def test_sampling_preserves_unconverged_final_step_across_pipeline(self):
        """Sampling changes the observation grid, never the underlying optimization."""
        status, records = self.run_steps(
            only=["relax"], receipt_name="dense.jsonl", max_steps="7", frame_stride="1",
            report=self.outdir / "dense.json", html=self.outdir / "dense.html")
        self.assertEqual(status, 0, records)
        dense = json.loads((self.outdir / "dense.json").read_bytes())
        self.assertEqual([f["step"] for f in dense["trajectory"]], list(range(8)))

        status, records = self.run_steps(max_steps="7", frame_stride="3")
        self.assertEqual(status, 0, records)
        self.assertEqual([r["step"] for r in records], ["relax", "evidence", "proposition"])
        report = json.loads((self.outdir / "relax.json").read_bytes())
        evidence = json.loads((self.outdir / "evidence.json").read_bytes())
        proposition = json.loads((self.outdir / "proposition.json").read_bytes())
        html = (self.outdir / "relax.html").read_text(encoding="utf-8")
        self.assertNotEqual(report["execution_id"], dense["execution_id"])
        self.assertEqual(report["status"], "max-steps")
        self.assertIs(report["converged"], False)
        self.assertEqual(report["accepted_steps"], 7)
        frames = report["trajectory"]
        self.assertEqual(frames, [dense["trajectory"][i] for i in (0, 3, 6, 7)])
        self.check_evidence_graph(report, evidence)
        self.assertIs(proposition["verdict"], True)  # Energy fell despite the step limit.
        self.assertEqual(proposition["execution_id"], report["execution_id"])
        self.assertEqual(proposition["observation"]["final_frame"],
                         f"run:{evidence['source_report_sha256']}:frame:7")
        view = report["final"]["visualization"]
        self.check_rendered_atoms(html, view, frames)
        # A sampled frame index is not an accepted step. A position-only
        # mismatch must also fail when the entire energy trace still agrees.
        wrong_step = copy.deepcopy(frames)
        wrong_step[-1]["step"] = len(frames) - 1
        with self.assertRaisesRegex(AssertionError, "energy steps"):
            self.check_rendered_atoms(html, view, wrong_step)
        wrong_energy = copy.deepcopy(frames)
        wrong_energy[1]["energy_kj_mol"] += 1
        with self.assertRaisesRegex(AssertionError, "energy observations"):
            self.check_rendered_atoms(html, view, wrong_energy)
        wrong_position = copy.deepcopy(frames)
        wrong_position[1]["positions_angstrom"]["a0"][0] += 1
        with self.assertRaisesRegex(AssertionError, "3Dmol frames"):
            self.check_rendered_atoms(html, view, wrong_position)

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
        # A facade can return the right bytes without reaching its provider.
        # Wrap the real pinned functions, retaining their results and exceptions.
        packet_module = import_module("RulePeerCodec.json_packet")
        for function in (packet_module.pack_json, packet_module.unpack_json):
            self.assertEqual(Path(function.__code__.co_filename).resolve(),
                             root / "RulePeerCodec/json_packet.py")
        real_pack = patch.object(packet_module, "pack_json", wraps=packet_module.pack_json)
        real_unpack = patch.object(packet_module, "unpack_json", wraps=packet_module.unpack_json)
        pack_calls = real_pack.start()
        self.addCleanup(real_pack.stop)
        unpack_calls = real_unpack.start()
        self.addCleanup(real_unpack.stop)
        restored = {}
        measurements = {}
        compressed_count = 0
        for filename in ("relax.json", "evidence.json", "proposition.json"):
            raw = (self.outdir / filename).read_bytes()
            measurement, packet = codec.pack_json(raw)
            measurements[filename] = measurement
            if packet is None:
                self.assertIn(measurement["status"], ("no_saving", "over_limit"))
                decoded = raw  # No compression: keep the original, never claim a roundtrip.
            else:
                compressed_count += 1
                self.assertIs(measurement["roundtrip_verified"], True)
                before_unpack = unpack_calls.call_count
                decoded = codec.unpack_json(packet)
                self.assertEqual(unpack_calls.call_count, before_unpack + 1)
                (self.outdir / (filename + ".tcpacket")).write_bytes(packet)
                with self.assertRaises(ValueError):
                    codec.unpack_json(packet[:-1] + b"!")
                self.assertEqual(unpack_calls.call_count, before_unpack + 2)
            self.assertEqual(decoded, raw)
            restored[filename] = self.outdir / ("restored-" + filename)
            restored[filename].write_bytes(decoded)
        self.assertEqual(pack_calls.call_count, 3)
        # The two explicit calls are valid and tampered packets. pack_json may
        # also invoke unpack_json internally for its own verification.
        self.assertGreaterEqual(unpack_calls.call_count, 2 * compressed_count)
        self.assertGreaterEqual(compressed_count, 2)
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
        self.assertEqual(trace["x"], [f["step"] for f in trajectory], "energy steps")
        self.assertEqual(trace["y"], [f["energy_kj_mol"] for f in trajectory], "energy observations")
        self.assertEqual(chart["layout"]["xaxis"]["title"]["text"], "ステップ")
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
            for frame in trajectory], "3Dmol frames")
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

    def test_junit_and_receipts_require_the_same_successful_case_and_bytes(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
                "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "3"}):
            root = Path(tmp)
            path = root / "test_sample"
            path.mkdir()
            report = root / "junit.xml"
            payload = path / "receipt.jsonl"
            payload.write_bytes(b"{}\n")
            source = {"aoi_scope": {"commit_sha": "a"*40, "root_tree_sha": "b"*40}}
            producer = c004_evidence.capture_producer(root, source)
            c004_evidence.write_index(path, c004_evidence.SUITE + ".test_sample", source, producer)
            case = f'<testcase classname="tests.{c004_evidence.SUITE}" name="test_sample"></testcase>'

            def verify(body, identity=source):
                report.write_text('<testsuite><testcase classname="other"><skipped/></testcase>'
                                  + body + '</testsuite>', encoding="utf-8")
                c004_evidence.verify_cases(report, root, identity, required={"test_sample": {payload.name}})

            verify(case)
            for changed in ("", case * 2, case.replace("test_sample", "test_other"),
                            *(case.replace("</testcase>", f"<{tag}/></testcase>")
                              for tag in ("skipped", "failure", "error"))):
                with self.subTest(body=changed), self.assertRaises(ValueError):
                    verify(changed)
            with self.assertRaisesRegex(ValueError, "mismatch"):
                verify(case, {"aoi_scope": dict(source["aoi_scope"], root_tree_sha="c"*40)})
            for change in ({"GITHUB_RUN_ID": "43"}, {"GITHUB_RUN_ATTEMPT": "4"}):
                with patch.dict(os.environ, change), self.assertRaisesRegex(ValueError, "mismatch"):
                    verify(case)
            payload.write_bytes(b"[]\n")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                verify(case)
            payload.unlink()
            with self.assertRaisesRegex(ValueError, "incomplete"):
                verify(case)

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
                producer = c004_evidence.capture_producer(path.parent, source_identity)
                c004_evidence.write_index(path, "fixture", source_identity, producer)
                index = json.loads((path / "evidence-index.json").read_text(encoding="utf-8"))
                self.assertEqual(index["schema"], "c004-evidence-index/3")
                self.assertEqual(index["producer"], producer[0])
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
                producer = c004_evidence.capture_producer(path.parent, None)
                c004_evidence.write_index(path, "invalid-identity", None, producer)
                index = json.loads((path / "evidence-index.json").read_text(encoding="utf-8"))
                self.assertIsNone(index["run_id"])
                self.assertIsNone(index["run_attempt"])

    def test_producer_receipts_are_scoped_and_reused_without_reobservation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
                "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "3", "GITHUB_JOB": "c004"}):
            root = Path(tmp)
            source = {"aoi_scope": {"commit_sha": "a"*40, "root_tree_sha": "b"*40}}
            provider = c004_evidence._yourself_provider()
            with patch.object(provider, "collect", wraps=provider.collect) as collect, \
                    patch.object(provider, "resource_facts", return_value={
                        "memory_available_bytes": None, "swap_total_bytes": 0}) as resources:
                first = c004_evidence.capture_producer(root, source)
                second = c004_evidence.capture_producer(root, source)
                self.assertNotEqual(first[0]["path"], second[0]["path"])
                for name, producer in (("test_first", first), ("test_second", first), ("test_third", second)):
                    case = root / name
                    case.mkdir()
                    (case / "receipt.jsonl").write_bytes(b"{}\n")
                    c004_evidence.write_index(case, c004_evidence.SUITE + "." + name, source, producer)
                self.assertEqual((collect.call_count, resources.call_count), (2, 2))
                report = root / "junit.xml"
                required = {name: {"receipt.jsonl"} for name in ("test_first", "test_second", "test_third")}
                report.write_text("<testsuite>" + "".join(
                    f'<testcase classname="{c004_evidence.SUITE}" name="{name}"/>'
                    for name in required) + "</testsuite>", encoding="utf-8")
                c004_evidence.verify_cases(report, root, source, required=required)
                self.assertEqual((collect.call_count, resources.call_count), (2, 2))
            receipt = root / first[0]["path"]
            original = receipt.read_bytes()
            record = json.loads(original)
            self.assertEqual(record["resources"], {"memory_available_bytes": None, "swap_total_bytes": 0})
            self.assertNotIn("host", record["facts"])
            self.assertNotIn("directory", record["facts"])
            for change in ({"GITHUB_RUN_ID": "43"}, {"GITHUB_RUN_ATTEMPT": "4"}, {"GITHUB_JOB": "other"}):
                with patch.dict(os.environ, change), self.assertRaisesRegex(ValueError, "scope mismatch"):
                    c004_evidence.verify_cases(report, root, source, required=required)
            wrong_lane = root / ("c004-3.15.xml" if sys.version_info[:2] == (3, 12) else "c004-3.12.xml")
            wrong_lane.write_bytes(report.read_bytes())
            with self.assertRaisesRegex(ValueError, "matrix mismatch"):
                c004_evidence.verify_cases(wrong_lane, root, source, required=required)
            receipt.write_bytes(original + b" ")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                c004_evidence.verify_cases(report, root, source, required=required)
            receipt.unlink()
            with self.assertRaisesRegex(ValueError, "missing or linked"):
                c004_evidence.verify_cases(report, root, source, required=required)
            receipt.write_bytes(original)
            index_path = root / "test_first/evidence-index.json"
            index = json.loads(index_path.read_bytes())
            index["producer"]["path"] = "../" + first[0]["path"]
            index_path.write_text(c004_evidence._index_text(index), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid C004 producer path"):
                c004_evidence.verify_cases(report, root, source, required=required)

    def test_producer_provider_mismatch_does_not_load_untrusted_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = {"fixture": True}
            missing = c004_evidence._provider_source(root / "absent.py")
            self.assertEqual(missing, {"sha256": None, "status": "FileNotFoundError"})
            for digest in (missing, {"sha256": "0"*64, "status": "observed"},
                           {"sha256": None, "status": "PermissionError"}):
                with patch.object(c004_evidence, "_provider_source", return_value=digest), \
                        patch.object(c004_evidence, "_yourself_provider") as load:
                    reference, identity = c004_evidence.capture_producer(root, source)
                    load.assert_not_called()
                record = json.loads((root / reference["path"]).read_bytes())
                self.assertEqual(record["provider_source"], digest)
                self.assertIsNone(record["facts"])
                self.assertIsNone(record["resources"])
                source_digest = hashlib.sha256(c004_evidence._index_text(source).encode("utf-8")).hexdigest()
                with self.assertRaisesRegex(ValueError, "provider mismatch"):
                    c004_evidence._verify_producer(root, reference, identity, source_digest,
                                                  c004_evidence._expected_provider_digest(), None)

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
