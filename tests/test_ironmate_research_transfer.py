"""Regression tests for stdlib research modules transferred from Ironmate into PythDRagoras/pythlib."""
from __future__ import annotations

import ast
from contextlib import redirect_stdout
from fractions import Fraction
import io
import json
from pathlib import Path
import random
import tempfile
import unittest

from pythlib import adaptive_fingerprint
from pythlib import bit_representation
from pythlib import boundary_synthesis
from pythlib import boundary_twins
from pythlib import instance_scene
from pythlib import littlebit_jev_3way_survey as survey3
from pythlib import littlebit_jev_5way_survey as survey5
from pythlib import observable_choice
from pythlib import robust_observation
from pythlib import stream_phase_report
from pythlib.diagram_records import ladder_diagram_data
from pythlib import survey_holdout


class TransferredResearchModulesTests(unittest.TestCase):
    def test_comparison_grid_preserves_both_masks(self):
        grid = survey3.comparison_grid(2, 2, {0, 3}, {1, 3})
        self.assertEqual(grid["matrix"], [[1, 2], [0, 3]])
        flat = [v for row in grid["matrix"] for v in row]
        self.assertEqual({i for i, v in enumerate(flat) if v & 1}, {0, 3})
        self.assertEqual({i for i, v in enumerate(flat) if v & 2}, {1, 3})
        self.assertEqual([v["color"] for v in grid["items"]],
                         ["#eeeeee", "#e6ae24", "#d44848", "#169b62"])
        large = survey3.comparison_grid(128, 128, {16383}, {0})
        self.assertEqual(large["matrix"][0][0], 2)
        self.assertEqual(large["matrix"][-1][-1], 1)
        for width, height, truth in ((0, 2, set()), (129, 1, set()), (2, 2, {4}),
                                     (2, 2, {-1}), (2, 2, {True})):
            with self.assertRaises(ValueError):
                survey3.comparison_grid(width, height, truth, set())

    def test_adaptive_fingerprint_lazy_gate_and_tie_escalation(self):
        def forbidden():
            self.fail("fine encoder called on easy negative")

        easy = adaptive_fingerprint.adaptive_match(0, (1 << 64) - 1, forbidden)
        self.assertFalse(easy["escalated"])

        a, b = 1, 1 << 32
        escalated = adaptive_fingerprint.adaptive_match(
            adaptive_fingerprint.reduce256(a),
            adaptive_fingerprint.reduce256(b),
            lambda: (a, b),
        )
        self.assertTrue(escalated["escalated"])
        self.assertEqual(escalated["coarse"]["distance"], 0)
        self.assertEqual(escalated["fine"]["distance"], 2)

    def test_bit_representation_lossless_roundtrips(self):
        for value in (-1025, -1, 0, 1, 42, 65537):
            sign, digits = bit_representation.integer_to_digits(value, 16)
            self.assertEqual(bit_representation.digits_to_integer(sign, digits, 16), value)
            trits = bit_representation.integer_to_balanced_ternary(value)
            self.assertEqual(bit_representation.balanced_ternary_to_integer(trits), value)

        fp = (1 << 63) + 0x12345678
        raw = bit_representation.fingerprint64_to_bytes(fp)
        self.assertEqual(bit_representation.fingerprint64_from_bytes(raw), fp)

        num_rep, den_rep = bit_representation.rational_to_digits(7, 12, 10)
        self.assertEqual(bit_representation.rational_from_digits(num_rep, den_rep, 10), Fraction(7, 12))

    def test_boundary_twins_and_synthesis(self):
        self.assertTrue(boundary_twins.evaluate_rule(0b011, must_and=0b011, forbid_not=0b100))
        self.assertFalse(boundary_twins.evaluate_rule(0b111, must_and=0b011, forbid_not=0b100))

        audit = boundary_twins.audit_boundary_twins(
            0b011,
            mutable_mask=0b111,
            predicate=lambda b: boundary_twins.evaluate_rule(b, must_and=0b011, forbid_not=0b100),
        )
        self.assertTrue(audit["label"])
        self.assertEqual(len(audit["pairs"]), 3)
        self.assertTrue(audit["complete_within_mutable_mask"])

        synth = boundary_synthesis.synthesize_boundary_twins(
            mutable_mask=0b111, must_and=0b011, forbid_not=0b100
        )
        self.assertTrue(synth["complete_sensitive_bits"])
        self.assertEqual(len(synth["pairs"]), 3)
        for pair in synth["pairs"]:
            self.assertTrue(boundary_twins.evaluate_rule(pair["positive"], must_and=0b011, forbid_not=0b100))
            self.assertFalse(boundary_twins.evaluate_rule(pair["negative"], must_and=0b011, forbid_not=0b100))

    def test_observable_choice_robust_observation_and_instance_scene(self):
        protos = [
            observable_choice.Prototype("alpha", must=0b0011, forbid=0b1100),
            observable_choice.Prototype("beta", must=0b1100, forbid=0b0011),
        ]
        choice = observable_choice.ObservableChoice(protos, width=4)
        self.assertEqual(
            [c["name"] for c in choice.query(0b0011, 0b1111)["candidates"]],
            ["alpha"],
        )
        self.assertEqual(
            [c["name"] for c in choice.query(0b1100, 0b1111)["candidates"]],
            ["beta"],
        )

        robust = robust_observation.BoundedErrorChoice(protos, width=4)
        res = robust.query(0b0011, 0b1111, errors=0)
        self.assertEqual(res["status"], "unique")
        self.assertEqual(res["candidates"][0]["name"], "alpha")

        pred = robust_observation.temporal_prediction(
            0b0011, 0b1111, 0b0001, 0b1111, width=2, height=2
        )
        self.assertEqual(pred["board"], 0b0011)

        comps = instance_scene.components(0b1001, width=2, height=2)
        self.assertEqual(len(comps), 2)
        scene = instance_scene.quorum_scene(protos, 0b0011, 0b1111, width=4, errors=0)
        self.assertEqual([c["name"] for c in scene["candidates"]], ["alpha"])
        self.assertEqual(scene["residual"], 0)

    def test_observable_choice_settles_candidates_that_do_not_exclude_one_another(self):
        # Three benefits a person may hold at once: every observation decides on one side only.
        paid, over, drugs, checkup, monthly, insured = (1 << b for b in range(6))
        choice = observable_choice.ObservableChoice([
            observable_choice.Prototype("deduction", must=paid | over),
            observable_choice.Prototype("self-medication", must=drugs | checkup),
            observable_choice.Prototype("high-cost", must=monthly | insured),
        ], width=6)
        # The default probe keeps its meaning (a candidate dropped whichever value is observed) and its keys.
        before = choice.query(0, 0)
        self.assertEqual([c["truth"] for c in before["candidates"]], ["unknown"] * 3)
        self.assertIsNone(before["next_probe"])
        self.assertEqual(choice.query(0, 0, skip=0, costs={}, settle=False), before)
        exclusive = observable_choice.ObservableChoice([
            observable_choice.Prototype("a", must=1, forbid=2), observable_choice.Prototype("b", must=2, forbid=1),
            observable_choice.Prototype("c", forbid=3)], width=2)
        self.assertEqual(exclusive.query(0, 0)["next_probe"], dict(bit=0, zero_survivors=2, one_survivors=1))
        self.assertEqual(exclusive.query(0, 0, costs={0: 1})["next_probe"],
                         dict(bit=1, zero_survivors=2, one_survivors=1, score=8, acquisition_cost=0))
        self.assertEqual(exclusive.query(0, 0, skip=1)["next_probe"]["bit"], 1)
        self.assertIsNone(exclusive.query(0, 0, skip=3)["next_probe"])

        # settle: a one-sided observation qualifies; equal gains fall to the lower bit.
        self.assertEqual(choice.query(0, 0, settle=True)["next_probe"],
                         dict(bit=0, zero_survivors=2, one_survivors=3, zero_unknown=2, one_unknown=3))
        # An explicit cost moves the first question to the cheapest of the equally decisive ones.
        costs = {0: 6, 1: 6, 2: 3, 3: 0, 4: 3, 5: 1}
        first = choice.query(0, 0, costs=costs, settle=True)["next_probe"]
        self.assertEqual((first["bit"], first["score"], first["acquisition_cost"]), (3, 4, 0))
        # A stronger observation still wins when its extra gain exceeds its extra cost.
        known = choice.query(paid | insured, paid | insured, costs={1: 3, 4: 3, 2: 0, 3: 0}, settle=True)["next_probe"]
        self.assertEqual((known["bit"], known["score"]), (1, 5))
        self.assertEqual((known["zero_unknown"], known["one_unknown"]), (2, 2))

        # "I do not know" is a skipped bit: never proposed again, and its candidate stays unknown, not false.
        active = observed = skip = 0
        answers = {0: True, 3: False, 5: True, 4: None, 1: True, 2: True}
        asked = []
        for _ in range(8):
            result = choice.query(active, observed, skip=skip, costs={1: 6, 2: 3, 4: 3}, settle=True)
            probe = result["next_probe"]
            if probe is None:
                break
            asked.append(probe["bit"])
            self.assertFalse((observed | skip) >> probe["bit"] & 1)
            if answers[probe["bit"]] is None:
                skip |= 1 << probe["bit"]
            else:
                observed |= 1 << probe["bit"]
                active |= answers[probe["bit"]] << probe["bit"]
        self.assertEqual(asked, [0, 3, 5, 4, 1])
        self.assertEqual(result["candidates"], [dict(name="deduction", truth="true"),
                                                dict(name="high-cost", truth="unknown")])
        # One undecided candidate is still worth an observation with settle, not by default.
        single = observable_choice.ObservableChoice([observable_choice.Prototype("only", must=1)], width=1)
        self.assertIsNone(single.query(0, 0)["next_probe"])
        self.assertEqual(single.query(0, 0, settle=True)["next_probe"],
                         dict(bit=0, zero_survivors=0, one_survivors=1, zero_unknown=0, one_unknown=0))
        self.assertIsNone(single.query(1, 1, settle=True)["next_probe"])

        # The chosen observation is the best exact one-step count, against a second evaluation over random engines.
        rng = random.Random(20261230)
        for _ in range(300):
            width = rng.randint(1, 8)
            protos = []
            for n in range(rng.randint(1, 5)):
                must = rng.getrandbits(width) & rng.getrandbits(width)
                forbid = rng.getrandbits(width) & rng.getrandbits(width) & ~must
                clauses = tuple(c for c in (rng.getrandbits(width) & ~forbid for _ in range(rng.randint(0, 2))) if c)
                protos.append(observable_choice.Prototype(f"p{n}", must, forbid, clauses))
            engine = observable_choice.ObservableChoice(protos, width)
            active, observed = rng.getrandbits(width), rng.getrandbits(width)
            skip = rng.getrandbits(width) & rng.getrandbits(width)
            costs = {b: rng.randint(0, 9) for b in range(width) if rng.getrandbits(1)}
            result = engine.query(active, observed, skip=skip, costs=costs, settle=True)
            alive = [p for p in protos if engine.evaluate(p, active, observed) != "false"]
            self.assertEqual([c["name"] for c in result["candidates"]], [p.name for p in alive])
            open_now = sum(engine.evaluate(p, active, observed) == "unknown" for p in alive)
            options = []
            for b in range(width):
                if (observed | skip) >> b & 1:
                    continue
                left = [sum(engine.evaluate(p, active & ~(1 << b) | value << b, observed | 1 << b) == "unknown"
                            for p in alive) for value in (0, 1)]
                decided = open_now - left[0] + open_now - left[1]
                if decided:
                    options.append((costs.get(b, 0) - 4 * decided, max(left), b, left))
            probe = result["next_probe"]
            with self.subTest(width=width, active=active, observed=observed, skip=skip, costs=costs):
                if not options:
                    self.assertIsNone(probe)
                else:
                    key, _, b, left = min(options)
                    self.assertEqual((probe["bit"], probe["zero_unknown"], probe["one_unknown"]), (b, *left))
                    self.assertEqual(probe.get("score", -key), -key)

        for options in (dict(skip=64), dict(skip=-1), dict(skip=True), dict(costs={6: 1}), dict(costs={0: -1}),
                        dict(costs={0: True}), dict(costs={"0": 1}), dict(costs=[1]), dict(settle=1)):
            with self.subTest(options=options), self.assertRaises(ValueError):
                choice.query(0, 0, **options)
        # A mask is one integer, so the bound is only a sanity limit: hundreds of conditions still decide as a few do.
        far = observable_choice.Prototype("far", must=1 << 1023, clauses=(0b11,))
        wide = observable_choice.ObservableChoice([far], width=1024, node_budget=1)
        self.assertEqual([wide.evaluate(far, *seen) for seen in ((0, 0), (1 << 1023 | 1, 1 << 1023 | 1), (0, 1 << 1023))], ["unknown", "true", "false"])
        for width in (0, 1025, True):
            with self.subTest(width=width), self.assertRaises(ValueError):
                observable_choice.ObservableChoice([], width=width)
        # The module's own claim: integer scoring without multiplication.
        tree = ast.parse(Path(observable_choice.__file__).read_text(encoding="utf-8"))
        self.assertFalse([node.lineno for node in ast.walk(tree) if isinstance(node, (ast.Mult, ast.MatMult, ast.Pow))])

    def test_three_way_five_way_holdout_and_stream_phase_report(self):
        # Real consumer descriptors retain the former half-scaled spectrum.
        values = [1, 2, 3, 4, 5, 6, 7, 8]
        three = survey3.LittleBitTernaryPatch(values, values)
        five = survey5.CalibratedTernaryPatch(values, values)
        self.assertEqual(three.l1_energy, 28)
        self.assertEqual(five.dc_level, 18)
        self.assertEqual(five.ac, ([-2, -4, 0, -8, 0, 0, 0],) * 2)
        self.assertEqual(five.ac_l1, 28)
        self.assertIs(survey3.pd, survey5.pd)
        self.assertFalse(hasattr(survey3, "fwht8_add_only"))
        self.assertFalse(hasattr(survey5, "fwht8_add_only"))

        case = survey_holdout.generate_case(
            survey_holdout.SEEDS[0],
            survey_holdout.REFERENCE_SHAPE,
            survey_holdout.REFERENCE_SIGNAL,
            0,
        )
        self.assertEqual(len(case), 2)

        csv_text = io.StringIO("id,a,b\nr1,1.00,2.00\nr2,3.00,4.00\n")
        rows = list(stream_phase_report.csv_spins(csv_text, "id", ["a", "b"]))
        self.assertEqual(len(rows), 2)
        pgm = b"P5\n2 2\n255\n" + bytes([10, 20, 30, 40])
        view, w, h = stream_phase_report.pgm_view(pgm)
        self.assertEqual((w, h, bytes(view)), (2, 2, bytes([10, 20, 30, 40])))


class LadderDiagramTests(unittest.TestCase):
    def test_verified_path_retains_state_and_transition_records(self):
        def choose(board):
            return 'winner <&`>' if board & 1 else "other"

        result = stream_phase_report.shortest_ladder(
            2, 'winner <&`>', choose, 2, valid=lambda board: board != 3)
        self.assertEqual(result, {"status": "found", "path": [2, 0, 1], "distance": 2})
        data = ladder_diagram_data(result["path"], choose, {0: "High", 1: "Low"})
        self.assertEqual(data["layout"], "cards")
        self.assertEqual([node["note"] for node in data["nodes"]], ["0x2", "0x0", "0x1"])
        self.assertEqual(data["nodes"][-1]["label"], 'winner <&`>')
        self.assertEqual(data["edges"], [
            {"source": "state-0", "target": "state-1", "label": "-Low"},
            {"source": "state-1", "target": "state-2", "label": "+High"},
        ])
        self.assertEqual(data["rows"], [["state-0"], ["state-1"], ["state-2"]])
        self.assertEqual(result["path"], [2, 0, 1])
        for path in ([], [0, 3], [0, 1, 0], [-1], [True]):
            with self.subTest(path=path), self.assertRaises(ValueError):
                ladder_diagram_data(path, choose, {})

    def test_csv_cli_emits_json_records_not_parallel_markdown_renderers(self):
        with tempfile.TemporaryDirectory() as directory:
            csv = Path(directory) / "rows.csv"
            spec = Path(directory) / "classes.json"
            csv.write_text("id,x\nlow,0\nhigh,4\n", encoding="utf-8")
            spec.write_text(json.dumps({"target": "high", "classes": [
                {"name": "high", "must_and": 1}, {"name": "other"}
            ]}), encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                stream_phase_report.main(["--csv", str(csv), "--id-col", "id",
                                          "--columns", "x", "--ladder-spec", str(spec)])
            rows = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["id"], "low")
        self.assertEqual(rows[1]["path"], [2, 0, 1])
        self.assertEqual([edge["label"] for edge in rows[1]["diagram"]["edges"]], ["-x_Low", "+x_High"])
        self.assertEqual(rows[2]["id"], "high")
        self.assertEqual(rows[3]["path"], [1])
        self.assertEqual(rows[3]["diagram"]["edges"], [])


if __name__ == "__main__":
    unittest.main()
