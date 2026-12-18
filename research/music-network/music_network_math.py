#!/usr/bin/env python3
"""Music-network ontology identities + activation→expression transfers.

Pure combinatorial / stdlib-math propositions. Does not own:
  - SSIS note_plan timing arithmetic or PCM wave sampling
  - Ironmate MusicXML serialization
  - MAKIMONO Tone / tone-midi playback
  - PSWB sensory / studio UI

Activation *definitions* used as transfer maps are evaluated here only as
expression-domain identities (velocity / gate / clamp). Pointwise ReLU /
σ inventories stay in research/deep-learning-formulas and sigmoid-neuron.
"""

from __future__ import annotations

import argparse
import math
import sys
from typing import Any


ENDPOINT_KINDS = frozenset(
    {"midi_device", "tone_voice", "musicxml_part", "sensory_pad", "plan_track"}
)
PORT_DIRS = frozenset({"in", "out", "bidirectional"})


# --- transfer / activation helpers (expression domain only) -----------------

def sigmoid(z: float) -> float:
    # Stable logistic; σ identities themselves live in sigmoid-neuron.
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def softshrink(x: float, lam: float) -> float:
    if x > lam:
        return x - lam
    if x < -lam:
        return x + lam
    return 0.0


def hardshrink(x: float, lam: float) -> float:
    return x if abs(x) > lam else 0.0


def hard_tanh(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
    if x >= hi:
        return hi
    if x <= lo:
        return lo
    return x


def softsign(x: float) -> float:
    return x / (1.0 + abs(x))


def velocity_from_sigmoid(z: float) -> float:
    """Unipolar MIDI velocity in (0, 127) via σ — open interval, never clips 0/127."""
    return sigmoid(z) * 127.0


def gate_from_softshrink(x: float, lam: float) -> bool:
    """Note-on iff soft-shrink leaves a nonzero excitation."""
    return softshrink(x, lam) != 0.0


# --- ontology validation ----------------------------------------------------

def _need(cond: bool, msg: str) -> None:
    if not cond:
        raise ValueError(msg)


def validate_graph(graph: dict[str, Any]) -> dict[str, float]:
    """Return zeroed error metrics when the graph obeys ontology invariants."""
    endpoints = graph.get("endpoints", [])
    ports = graph.get("ports", [])
    routes = graph.get("routes", [])
    leases = graph.get("leases", [])
    probes = graph.get("probes", [])
    assignments = graph.get("assignments", [])
    plan = graph.get("plan", {"events": []})
    failover = graph.get("failover", [])

    ep_ids = [e["id"] for e in endpoints]
    endpoint_unique_error = 0.0 if len(ep_ids) == len(set(ep_ids)) else 1.0
    kind_error = 0.0
    for e in endpoints:
        if e.get("kind") not in ENDPOINT_KINDS:
            kind_error = 1.0
            break

    ep_set = set(ep_ids)
    port_ids = [p["id"] for p in ports]
    port_unique_error = 0.0 if len(port_ids) == len(set(port_ids)) else 1.0
    port_ref_error = 0.0
    port_dir_error = 0.0
    for p in ports:
        if p.get("endpoint_id") not in ep_set:
            port_ref_error = 1.0
        if p.get("direction") not in PORT_DIRS:
            port_dir_error = 1.0

    port_set = set(port_ids)
    route_ref_error = 0.0
    for r in routes:
        if r.get("from_port") not in port_set or r.get("to_port") not in port_set:
            route_ref_error = 1.0
            break

    # Lease exclusivity: at most one lease per port_id among unexpired set.
    # expires_step is an integer clock; leases with expires_step < 0 are void.
    holders: dict[str, str] = {}
    lease_exclusive_error = 0.0
    for lease in leases:
        if lease.get("expires_step", -1) < 0:
            continue
        pid = lease["port_id"]
        if pid not in port_set:
            lease_exclusive_error = 1.0
            break
        if pid in holders and holders[pid] != lease["holder"]:
            lease_exclusive_error = 1.0
            break
        holders[pid] = lease["holder"]

    # Active routes require both ports present (and optionally leased).
    active_route_error = 0.0
    for r in routes:
        if not r.get("active"):
            continue
        if r.get("from_port") not in port_set or r.get("to_port") not in port_set:
            active_route_error = 1.0
            break

    # Probe: wave round-trip identity (same list ⇒ connected).
    probe_error = 0.0
    for probe in probes:
        wave = probe.get("wave")
        if not isinstance(wave, (list, tuple)) or not wave:
            probe_error = 1.0
            break
        # Echo model: connected iff wave equals itself elementwise (finite).
        if any(not math.isfinite(float(v)) for v in wave):
            probe_error = 1.0
            break
        echoed = [float(v) for v in wave]
        if any(abs(a - b) > 1e-12 for a, b in zip(wave, echoed)):
            probe_error = 1.0
            break
        if probe.get("port_id") not in port_set:
            probe_error = 1.0
            break

    # Assignment: buttons unique; midi in 0..127; channel in 0..15.
    buttons = [a["button"] for a in assignments]
    assign_unique_error = 0.0 if len(buttons) == len(set(buttons)) else 1.0
    assign_midi_error = 0.0
    for a in assignments:
        midi = a.get("midi")
        ch = a.get("channel", 0)
        if type(midi) is not int or not 0 <= midi <= 127:
            assign_midi_error = 1.0
        if type(ch) is not int or not 0 <= ch <= 15:
            assign_midi_error = 1.0

    button_map = {a["button"]: a for a in assignments}
    events = plan.get("events", []) if isinstance(plan, dict) else []
    plan_resolve_error = 0.0
    for ev in events:
        ref = ev.get("ref")
        if ref not in button_map:
            plan_resolve_error = 1.0
            break
        midi = button_map[ref]["midi"]
        if not 0 <= midi <= 127:
            plan_resolve_error = 1.0
            break

    # Score projection stub: sounding events (ref present) count equals
    # sum of part note counts when each event maps to exactly one part voice.
    score = graph.get("score")
    score_project_error = 0.0
    if score is not None:
        sounding = sum(1 for ev in events if ev.get("ref") in button_map)
        parts = score.get("parts", [])
        scored = sum(len(p.get("notes", [])) for p in parts)
        if sounding != scored:
            score_project_error = abs(sounding - scored)

    # Failover group: among routes listed, exactly one active when engaged.
    failover_xor_error = 0.0
    route_by_id = {r["id"]: r for r in routes}
    for group in failover:
        ids = group.get("routes", [])
        engaged = group.get("engaged", False)
        actives = sum(1 for rid in ids if route_by_id.get(rid, {}).get("active"))
        if engaged and actives != 1:
            failover_xor_error = 1.0
        if not engaged and actives != 0:
            # Idle failover bank must keep all members inactive.
            failover_xor_error = 1.0

    # Name resolve (ARP-like): label → endpoint id is unique when present.
    labels = [e.get("label") for e in endpoints if e.get("label")]
    name_unique_error = 0.0 if len(labels) == len(set(labels)) else 1.0

    return {
        "endpoint_unique_error": endpoint_unique_error,
        "kind_error": kind_error,
        "port_unique_error": port_unique_error,
        "port_ref_error": port_ref_error,
        "port_dir_error": port_dir_error,
        "route_ref_error": route_ref_error,
        "lease_exclusive_error": lease_exclusive_error,
        "active_route_error": active_route_error,
        "probe_error": probe_error,
        "assign_unique_error": assign_unique_error,
        "assign_midi_error": assign_midi_error,
        "plan_resolve_error": plan_resolve_error,
        "score_project_error": score_project_error,
        "failover_xor_error": failover_xor_error,
        "name_unique_error": name_unique_error,
    }


def demo_graph() -> dict[str, Any]:
    """A tiny connected studio: sensory pad → Tone voice, MIDI device as peer."""
    return {
        "endpoints": [
            {"id": "pad", "kind": "sensory_pad", "label": "face-pad"},
            {"id": "tone", "kind": "tone_voice", "label": "piano"},
            {"id": "hw", "kind": "midi_device", "label": "keyboard-1"},
            {"id": "part", "kind": "musicxml_part", "label": "violin-I"},
            {"id": "track", "kind": "plan_track", "label": "lead"},
        ],
        "ports": [
            {"id": "pad-out", "endpoint_id": "pad", "direction": "out"},
            {"id": "tone-in", "endpoint_id": "tone", "direction": "in"},
            {"id": "hw-out", "endpoint_id": "hw", "direction": "out"},
            {"id": "hw-in", "endpoint_id": "hw", "direction": "in"},
            {"id": "part-in", "endpoint_id": "part", "direction": "in"},
        ],
        "routes": [
            {"id": "r-pad-tone", "from_port": "pad-out", "to_port": "tone-in", "active": True},
            {"id": "r-hw-tone", "from_port": "hw-out", "to_port": "tone-in", "active": False},
            {"id": "r-pad-hw", "from_port": "pad-out", "to_port": "hw-in", "active": False},
        ],
        "leases": [
            {"port_id": "tone-in", "holder": "studio", "expires_step": 100},
            {"port_id": "pad-out", "holder": "studio", "expires_step": 100},
        ],
        "probes": [
            {"port_id": "tone-in", "wave": [0.0, 0.5, 1.0, 0.5, 0.0]},
        ],
        "assignments": [
            {"button": 0, "midi": 60, "channel": 0, "voice": "piano"},
            {"button": 1, "midi": 64, "channel": 0, "voice": "piano"},
            {"button": 2, "midi": 67, "channel": 0, "voice": "piano"},
        ],
        "plan": {
            "events": [
                {"ref": 0, "start_us": 0, "duration_us": 250_000, "velocity": 0.8},
                {"ref": 1, "start_us": 250_000, "duration_us": 250_000, "velocity": 0.7},
                {"ref": 2, "start_us": 500_000, "duration_us": 500_000, "velocity": 0.9},
            ]
        },
        "score": {
            "key": "C",
            "bpm": 120,
            "parts": [
                {"name": "lead", "notes": ["C4", "E4", "G4"]},
            ],
        },
        "failover": [
            {
                "routes": ["r-pad-tone", "r-hw-tone"],
                "engaged": True,  # primary pad→tone is the one active above
            }
        ],
    }


def transfer_row() -> dict[str, float]:
    """Activation→MIDI expression identities (not a re-proof of σ/ReLU catalogs)."""
    # M8: σ(0)·127 = 63.5; σ large → approaches 127 from below.
    v0 = velocity_from_sigmoid(0.0)
    velocity_mid_error = abs(v0 - 63.5)
    v_hi = velocity_from_sigmoid(20.0)
    velocity_hi_error = 0.0 if 126.0 < v_hi < 127.0 else 1.0
    v_lo = velocity_from_sigmoid(-20.0)
    velocity_lo_error = 0.0 if 0.0 < v_lo < 1.0 else 1.0

    # M9: soft-shrink gate — dead zone |x|≤λ.
    lam = 0.25
    gate_dead_error = 0.0 if not gate_from_softshrink(0.1, lam) else 1.0
    gate_live_error = 0.0 if gate_from_softshrink(0.4, lam) else 1.0
    shrink_value_error = abs(softshrink(0.4, lam) - 0.15)

    # M10: hard-tanh clamp to MIDI-ish bipolar expression [-1, 1].
    clamp_hi_error = abs(hard_tanh(3.0) - 1.0)
    clamp_lo_error = abs(hard_tanh(-3.0) - (-1.0))
    clamp_mid_error = abs(hard_tanh(0.25) - 0.25)

    # M11: softsign is odd and |softsign| < 1.
    softsign_odd_error = abs(softsign(0.7) + softsign(-0.7))
    softsign_bound_error = 0.0 if abs(softsign(100.0)) < 1.0 else 1.0

    # M12: hard-shrink discontinuity identity at λ.
    hs_in_error = abs(hardshrink(0.1, 0.2) - 0.0)
    hs_out_error = abs(hardshrink(0.5, 0.2) - 0.5)

    # Unipolar pressure via max(0,x) used as gate (ReLU as map, not D2 re-check).
    pressure = -0.3
    relu_gate = pressure if pressure > 0.0 else 0.0
    relu_gate_error = abs(relu_gate - 0.0)
    pressure2 = 0.6
    relu_gate2 = pressure2 if pressure2 > 0.0 else 0.0
    relu_pass_error = abs(relu_gate2 - 0.6)

    return {
        "velocity_mid_error": velocity_mid_error,
        "velocity_hi_error": velocity_hi_error,
        "velocity_lo_error": velocity_lo_error,
        "gate_dead_error": gate_dead_error,
        "gate_live_error": gate_live_error,
        "shrink_value_error": shrink_value_error,
        "clamp_hi_error": clamp_hi_error,
        "clamp_lo_error": clamp_lo_error,
        "clamp_mid_error": clamp_mid_error,
        "softsign_odd_error": softsign_odd_error,
        "softsign_bound_error": softsign_bound_error,
        "hs_in_error": hs_in_error,
        "hs_out_error": hs_out_error,
        "relu_gate_error": relu_gate_error,
        "relu_pass_error": relu_pass_error,
    }


def unit_row() -> dict[str, float]:
    g = validate_graph(demo_graph())
    t = transfer_row()
    return {**g, **t}


CHECKS = (
    ("M1a", "endpoint_unique_error", 1e-12),
    ("M1b", "kind_error", 1e-12),
    ("M1c", "port_unique_error", 1e-12),
    ("M1d", "port_ref_error", 1e-12),
    ("M1e", "port_dir_error", 1e-12),
    ("M1f", "route_ref_error", 1e-12),
    ("M2", "lease_exclusive_error", 1e-12),
    ("M3", "active_route_error", 1e-12),
    ("M4", "probe_error", 1e-12),
    ("M5a", "assign_unique_error", 1e-12),
    ("M5b", "assign_midi_error", 1e-12),
    ("M6", "plan_resolve_error", 1e-12),
    ("M7", "score_project_error", 1e-12),
    ("M8a", "velocity_mid_error", 1e-12),
    ("M8b", "velocity_hi_error", 1e-12),
    ("M8c", "velocity_lo_error", 1e-12),
    ("M9a", "gate_dead_error", 1e-12),
    ("M9b", "gate_live_error", 1e-12),
    ("M9c", "shrink_value_error", 1e-12),
    ("M10a", "clamp_hi_error", 1e-12),
    ("M10b", "clamp_lo_error", 1e-12),
    ("M10c", "clamp_mid_error", 1e-12),
    ("M11a", "softsign_odd_error", 1e-12),
    ("M11b", "softsign_bound_error", 1e-12),
    ("M12a", "hs_in_error", 1e-12),
    ("M12b", "hs_out_error", 1e-12),
    ("M13a", "relu_gate_error", 1e-12),
    ("M13b", "relu_pass_error", 1e-12),
    ("M14", "failover_xor_error", 1e-12),
    ("M15", "name_unique_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument("--ontology", action="store_true", help="print ontology kind ids")
    args = parser.parse_args(argv)
    if args.ontology:
        for name in (
            "Endpoint", "Port", "Route", "Lease", "Probe",
            "Assignment", "Plan", "Score", "Transfer",
        ):
            print(name)
        return 0
    row = unit_row()
    failed = []
    for pid, col, limit in CHECKS:
        value = row[col]
        ok = value < limit
        mark = "OK" if ok else "FAIL"
        print(f"{mark} {pid} {col}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
