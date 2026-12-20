"""Aoi triglib primitives and math-buff trig capabilities."""

from __future__ import annotations

import math
import unittest

import aoi  # noqa: F401 — activate sibling path layout
from scripts import math_buff as buff
from triglib import (
    angle_roundtrip,
    angle_to_trig,
    nfold,
    periodic_trace,
    phasor_roundtrip,
    polar_trace,
    trig_to_angle,
    wave_roundtrip,
)


class TriglibTests(unittest.TestCase):
    def test_angle_roundtrip_and_nfold(self):
        row = angle_roundtrip(theta=math.pi / 7)
        self.assertLess(row["roundtrip_error"], 1e-12)
        forward = angle_to_trig(theta=-2.5)
        back = trig_to_angle(cos=forward["cos"], sin=forward["sin"])
        self.assertAlmostEqual(back["theta"], math.atan2(math.sin(-2.5), math.cos(-2.5)))
        folded = nfold(theta=0.4, n=4)
        self.assertLess(folded["error"], 1e-12)
        phasor = phasor_roundtrip(theta=2.2)
        self.assertLess(phasor["roundtrip_error"], 1e-12)
        self.assertLess(phasor["modulus_error"], 1e-12)

    def test_wave_roundtrip_accepted(self):
        row = wave_roundtrip(
            components=[
                {"frequency_hz": 2.0, "amplitude": 1.0, "phase_rad": 0.2},
                {"frequency_hz": 5.0, "amplitude": 0.4, "phase_rad": -0.5},
            ],
            sample_rate_hz=40.0,
            samples=80,
            offset=0.1,
            max_error=1e-9,
        )
        self.assertTrue(row["accepted"])
        self.assertLess(row["roundtrip_error"], 1e-9)

    def test_signed_amplitude_and_dc_offset(self):
        row = wave_roundtrip(
            components=[{"frequency_hz": 1, "amplitude": -2, "phase_rad": 0.25}],
            sample_rate_hz=32, samples=64, offset=0.5, max_error=1e-9,
        )
        self.assertTrue(row["accepted"])
        self.assertAlmostEqual(row["recovered_offset"], 0.5)
        self.assertAlmostEqual(row["components"][0]["amplitude"], 2)
        self.assertAlmostEqual(row["components"][0]["phase_rad"], 0.25 - math.pi)

    def test_rejects_nonidentifiable_waves(self):
        for frequencies, samples, message in (
            ([0], 64, "use offset for DC"),
            ([1, 1], 64, "distinct frequencies"),
            ([1, 2], 4, "too few samples"),
        ):
            with self.subTest(frequencies=frequencies, samples=samples):
                with self.assertRaisesRegex(ValueError, message):
                    wave_roundtrip(
                        components=[{"frequency_hz": f, "amplitude": 1} for f in frequencies],
                        sample_rate_hz=32, samples=samples,
                    )

    def test_rejects_nyquist_and_zero_vector(self):
        with self.assertRaises(ValueError):
            wave_roundtrip(
                components=[{"frequency_hz": 20.0, "amplitude": 1.0}],
                sample_rate_hz=40.0,
                samples=40,
            )
        with self.assertRaises(ValueError):
            trig_to_angle(cos=0.0, sin=0.0)

    def test_periodic_trace_unrolls_the_circle_height(self):
        row = polar_trace(radius=lambda theta: 1.0, samples=64, turns=3)
        self.assertLess(row["closure_error"], 1e-12)
        self.assertLess(row["period_error"], 1e-12)
        self.assertEqual(row["wave"], "y")
        for theta, height, wave in zip(row["theta"], row["y"], row["wave_values"], strict=True):
            self.assertAlmostEqual(height, math.sin(theta), places=12)
            self.assertAlmostEqual(wave, height, places=12)
        parametric = periodic_trace(x=math.cos, y=math.sin, samples=64, turns=2)
        self.assertLess(parametric["period_error"], 1e-12)
        astroid = periodic_trace(
            x=lambda theta: math.cos(theta) ** 3,
            y=lambda theta: math.sin(theta) ** 3,
            samples=32,
            turns=2,
        )
        self.assertLess(astroid["closure_error"], 1e-12)
        self.assertAlmostEqual(astroid["wave_values"][8], 1.0, places=12)

    def test_periodic_trace_rejects_bad_wave_and_period(self):
        with self.assertRaises(ValueError):
            periodic_trace(x=math.cos, y=math.sin, period=0.0)
        with self.assertRaises(ValueError):
            periodic_trace(x=math.cos, y=math.sin, wave="z")
        with self.assertRaises(ValueError):
            polar_trace(radius=lambda theta: float("nan"))


class TrigMathBuffTests(unittest.TestCase):
    def test_trig_capabilities_compute(self):
        rows = [
            {"id": "a", "scope": "trig/1", "capability": "trig.angle_roundtrip",
             "arguments": {"theta": 1.0}},
            {"id": "b", "scope": "trig/1", "capability": "trig.wave_roundtrip",
             "arguments": {
                 "components": [{"frequency_hz": 1.0, "amplitude": -2.0, "phase_rad": 0.0}],
                 "sample_rate_hz": 32.0,
                 "samples": 32,
                 "max_error": 1e-9,
             }},
        ]
        rows.append(dict(rows[1], id="dc", arguments=dict(rows[1]["arguments"],
                         components=[{"frequency_hz": 0, "amplitude": 1}])))
        result = buff.run(rows, tension=50, max_calls=8, max_pack_bytes=16384)
        by_id = {row["id"]: row for row in result["rows"]}
        self.assertEqual(by_id["a"]["status"], "computed")
        self.assertLess(by_id["a"]["value"]["roundtrip_error"], 1e-12)
        self.assertEqual(by_id["b"]["status"], "computed")
        self.assertTrue(by_id["b"]["value"]["accepted"])
        self.assertEqual(by_id["b"]["source"]["provider"], "Aoi")
        self.assertNotEqual(by_id["dc"]["status"], "computed")
        self.assertIn("use offset for DC", str(by_id["dc"]))


if __name__ == "__main__":
    unittest.main()
