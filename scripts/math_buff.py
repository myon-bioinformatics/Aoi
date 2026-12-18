"""Baikiruto: select a bounded math capability pack and lazily invoke existing providers.

JSONL stdin actions: catalog, prepare, run, answer, compile_help. Model output is a request, never
Python code or evidence. Local configured provider checkouts must be trusted.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import math
from pathlib import Path
import sys
from time import perf_counter_ns

from scripts import buff_spell

LEVELS = buff_spell.LEVELS
MAX_INPUT_BYTES = 65536
MAX_REQUESTS = 64
MAX_PACK_BYTES = 16384
MAX_SPELL_CHARS = 32768
MAX_RECORD_BYTES = MAX_INPUT_BYTES + MAX_SPELL_CHARS + 4096


def _formal(repository, revision, path, *theorems):
    return dict(repository=repository, revision=revision, path=path, theorems=list(theorems),
                scope="formal model reference; not a proof of Python equivalence")


def _entry(tension, provider, module, function, required, statement, premises, witness, *,
           optional=(), fixed=None, operators=(), formal=(), adapter=None, none="unknown"):
    return dict(tension=tension, provider=provider, module=module, function=function,
                required=list(required), optional=list(optional), fixed=fixed or {},
                operators=list(operators), adapter=adapter, none=none,
                proposition=dict(statement=statement, premises=premises, witness=witness,
                    proof_status="formal_model_reference" if formal else "contract_only",
                    formal=list(formal)))


_TRUTH = ("OnTautoLogy", "ab27c3eb343a5a861601f1b1b6ea9d3f52ca0572",
          "formal/TruthTableSoundness.lean")
_PARTITION = ("PythDRagoras", "e80115f55d8f2a2c212ba088ab6bc04fc4dc57ee",
              "formal/FinitePartition.lean")
_RULE = (*_PARTITION[:2], "formal/RuleSoundness.lean")
_CHORD = ("TopOntoLogy", "9c2c080b1049292fff04ff068adcdb81aef00f83",
          "formal/PropertyWitnesses.lean")
_TRANSFER = ("FluidFullSpeedSimulation", "08932579c77ebdef59824d6016dc00bc28b2fc3e",
             "formal/Conservation.lean")

# Only dispatch policy and contracts live here; no solver, arbitrary import,
# acquisition, weights, or executable code is carried in a spell.
_CATALOG = {
    "scalar.condition": _entry(5, "PythDRagoras", "pythlib.conditions",
        "compare_condition", ("facts", "condition"),
        "Scalar predicate over observed facts.", "Same-scope supplied facts; compatible scalar types.",
        "Boolean or None for absent/indeterminate facts.",
        operators=("<", "<=", ">", ">=", "==", "!=")),
    "collection.condition": _entry(20, "PythDRagoras", "pythlib.conditions",
        "compare_condition", ("facts", "condition"),
        "Finite set or ordered sequence predicate.", "Supplied collections; set and sequence semantics differ.",
        "Boolean or None for missing observations.",
        operators=("intersects", "contains_all", "covers_nonempty", "disjoint",
                   "set_equals", "sequence_equals")),
    "logic.facts": _entry(20, "OnTautoLogy", "ontautology",
        "evaluate_facts", ("rule", "facts"), "Boolean rule over attributed facts; partial completions retain unknown.",
        "Finite Boolean rule and supplied facts; no natural-language interpretation.",
        "Verdict, missing facts and completion evidence.", optional=("partial",), fixed={"limit": 10}),
    "statistics.proportion": _entry(20, "SakAnalytics", "sakalib.metrics",
        "observed_proportion", ("numerator", "denominator", "total"),
        "Observed rate is successes / conclusive observations.",
        "0 <= numerator <= denominator <= total; same population.",
        "Rate and missing count; zero denominator is undefined."),
    "logic.entailment": _entry(50, "OnTautoLogy", "ontautology",
        "entailment", ("premises", "conclusion"),
        "Entailed iff premises are consistent and no finite assignment is a counterexample.",
        "Finite Boolean model with at most 12 features; inconsistent premises are distinguished.",
        "Entailed, counterexample, or inconsistent-premises verdict.",
        fixed={"limit": 12}, formal=(_formal(*_TRUTH, "entailed_iff", "counterexample_replays", "inconsistent_iff"),)),
    "graph.order": _entry(50, "ONTO", "ontolib.graph_algorithms",
        "topological_order", ("edges",),
        "A finite directed graph is acyclic iff a topological ordering exists.",
        "Complete supplied source/target edge projection; isolated nodes are not represented.",
        "Order of every endpoint with source before target, or explicit closed cycle."),
    "graph.chord_witness": _entry(20, "ONTO", "ontolib.graph_algorithms",
        "edge_transitivity_witness", ("edges",),
        "A distinct-endpoint two-edge path without its chord refutes off-diagonal chord closure.",
        "Complete selected ordered triples; first and last vertices distinct; not ordinary transitivity.",
        "Original edge indices of a counterexample; None means no witness in this projection.",
        none="computed", formal=(_formal(*_CHORD, "chord_witness_refutes",
            "chord_closed_iff_reflexive_closure_transitive"),)),
    "graph.dominators": _entry(50, "ONTO", "ontolib.graph_algorithms",
        "edge_dominators", ("edges", "roots"),
        "A dominator lies on every path from a virtual entry to the reachable vertex.",
        "Finite selected directed edge occurrences; nonempty roots; virtual entry joins all roots.",
        "Immediate dominator map, dominated sets, unreachable vertices.", optional=("nodes",)),
    "graph.shortest_path": _entry(50, "ONTO", "ontolib.graph_algorithms",
        "dijkstra", ("graph", "start"),
        "Nonnegative shortest distances and predecessor paths from start.",
        "Finite typed graph, selected nonnegative finite costs, default unit cost; direction declared.",
        "Distance and predecessor maps; unreachable distance is None.",
        optional=("predicates", "direction", "weights"), adapter="graph"),
    "graph.strong_components": _entry(50, "ONTO", "ontolib.graph_algorithms",
        "strongly_connected_components", ("graph",),
        "Each strongly connected component is a maximal mutually reachable vertex set.",
        "Finite directed projection; isolated declared vertices included.",
        "Partition into strongly connected components.", optional=("predicates",), adapter="graph"),
    "graph.bipartite": _entry(50, "ONTO", "ontolib.graph_algorithms",
        "bipartite_partition", ("graph",),
        "An undirected graph is bipartite iff it contains no odd cycle (including self-loops).",
        "Selected complete undirected projection; isolated nodes included.",
        "Two vertex sets or None for non-bipartite; no odd-cycle witness returned.",
        optional=("predicates",), adapter="graph", none="computed"),
    "graph.minimum_forest": _entry(100, "ONTO", "ontolib.graph_algorithms",
        "minimum_spanning_forest", ("graph",),
        "A minimum spanning forest spans each component with minimum total cost and no cycle.",
        "Finite simple undirected cost projection; parallel costs collapse to minimum.",
        "Forest edges, total weight and component count; not a separate optimality proof.",
        optional=("predicates", "weights"), adapter="graph"),
    "graph.maximum_flow": _entry(100, "ONTO", "ontolib.graph_algorithms",
        "maximum_flow", ("graph", "source", "sink", "capacities"),
        "Maximum directed integral flow equals minimum cut capacity.",
        "Distinct source/sink; each selected triple has nonnegative integer capacity; loops ignored.",
        "Flow value and residual min-cut vertex partition; no individual flow certificate.",
        optional=("predicates",), adapter="graph"),
    "ontology.property_violations": _entry(50, "TaxOntOy", "taxontoy",
        "property_violations", ("table", "edges"),
        "Find counterexamples to declared disjointness and endpoint type constraints.",
        "Caller supplies validated property table and observations; missing declarations are not proof.",
        "Violations (with original edges) and skipped count; empty is not global validity.",
        optional=("node_types",)),
    "statistics.conditional": _entry(50, "SakAnalytics", "sakalib.metrics",
        "conditional_observed_proportion", ("observations",),
        "Conditional observed proportions with attainable bounds for unknown outcomes.",
        "Same population, explicit condition/outcome tri-state, no external statistical inference.",
        "Conditional counts, rates and bounds; undefined denominators remain None."),
    "statistics.weighted": _entry(20, "SakAnalytics", "sakalib.metrics",
        "weighted_observed_proportion", ("weights", "observations"),
        "Weighted observed rate divides successful weight by conclusive weight.",
        "Declared unit IDs and nonnegative finite weights; unknown is not failure.",
        "Weighted and unweighted counts, coverage and rate; zero denominator is undefined."),
    "statistics.density": _entry(20, "SakAnalytics", "sakalib.metrics",
        "observed_density", ("count", "exposure"),
        "Density is count divided by positive exposure; may exceed one.",
        "Nonnegative integer count; consistent exposure unit; None or zero is not positive exposure.",
        "Rate and none_reason; undefined for unknown/zero exposure."),
    "statistics.affine_moments": _entry(20, "SakAnalytics", "sakalib.metrics",
        "affine_moments", ("mean", "variance"),
        "For Y=aX+b, mean changes to a*mean+b and population variance to a^2*variance.",
        "Finite moments, nonnegative population variance, finite scale and offset.",
        "Transformed mean, variance and standard deviation.", optional=("scale", "offset")),
    "statistics.variance_bound": _entry(50, "SakAnalytics", "sakalib.metrics",
        "population_variance_upper_bound", ("lo", "hi"),
        "Population variance on [lo,hi] is at most (hi-lo)^2/4.",
        "Finite ordered support endpoints; not a sample variance bound or actual estimate.",
        "Upper bound (Popoviciu)."),
    "geometry.coordinate_error": _entry(50, "PythDRagoras", "pythlib.coordinate_frames",
        "coordinate_error", ("points", "restored"),
        "Coordinate reconstruction error measures differences of paired points.",
        "Equal correspondence and consistent units established by caller.",
        "Distance summary and optional maximum-error acceptance.", optional=("max_error",)),
    "partition.signatures": _entry(50, "PythDRagoras", "pythlib.finite_partition",
        "partition_signatures", ("signatures", "width"),
        "Every original index occurs once across all Boolean signature regions.",
        "Finite Boolean rows of width at most 12; indices distinguish repeated rows.",
        "All regions including empty ones with original indices.",
        adapter="partition", formal=(_formal(*_PARTITION, "every_row_once", "partition_count"),)),
    "logic.mask_implication": _entry(50, "PythDRagoras", "pythlib.bitwise_surrogate",
        "implies", ("a", "b"),
        "Reported implication is sound for the AND/NOT/positive-OR Boolean fragment.",
        "Abstract bit-feature assignments (indices 0..4095); no domain relationships assumed.",
        "Boolean semantic implication in the supported fragment.", adapter="mask",
        formal=(_formal(*_RULE, "reported_implication_sound"),)),
    "matrix.approximation": _entry(100, "PythDRagoras", "pythlib.matrix_factors",
        "matrix_approximation", ("matrix", "rank", "max_abs_error"),
        "Low-rank trial accepted only within explicit reconstruction error budget.",
        "Finite rectangular matrix, valid rank and error limit; approximation may be rejected.",
        "Trial factors, reconstruction error, accepted flag."),
    "physics.harmonic_state": _entry(100, "SciSeqInfSuites", "ssislib.math_primitives",
        "harmonic_state", ("x0", "v0", "omega", "t"),
        "Analytic state for the undamped harmonic oscillator.",
        "Finite consistent units; undamped, constant angular frequency.",
        "Position and velocity at supplied time; not numerical simulation evidence."),
    "physics.damped_oscillator": _entry(100, "SciSeqInfSuites", "ssislib.math_primitives",
        "damped_second_order_state", ("x0", "v0", "damping", "omega0", "t"),
        "Exact state for x'' + 2ζx' + ω₀²x = 0 at t ≥ 0.",
        "Finite consistent units; nonnegative damping and positive natural frequency.",
        "Position, velocity and regime label; not a numerical ODE step."),
    "physics.elliptic_k": _entry(100, "SciSeqInfSuites", "ssislib.math_primitives",
        "complete_elliptic_k", ("k",),
        "Complete elliptic integral of the first kind K(k) via AGM.",
        "k in [0, 1); finite nonnegative modulus.",
        "Scalar K(k); not a field solver or period search."),
    "physics.relaxation": _entry(50, "SciSeqInfSuites", "ssislib.math_primitives",
        "first_order_relaxation", ("y0", "y_eq", "rate", "t"),
        "Exact first-order relaxation y(t) = y_eq + (y0−y_eq)e^(−rate·t).",
        "Finite states; nonnegative rate and time.",
        "Scalar state at t; not a fitted kinetic model."),
    "physics.quantity_split": _entry(20, "FluidFullSpeedSimulation", "fluidlib.fixedq",
        "take", ("amount", "share"),
        "Integer split preserves quantity: part + rest = amount.",
        "Nonnegative integer amount and Q48 integer share in [0,2^48].",
        "Part and remainder in integer Q48 quanta; transfer identity with zero initial destination.",
        adapter="quantity", formal=(_formal(*_TRANSFER, "transfer_conserves", "transfer_nonnegative"),)),
    "calculus.cumulative_integral": _entry(50, "SciSeqInfSuites", "ssislib.calculus",
        "cumulative_integral", ("xs", "ys"),
        "Cumulative trapezoidal integral equals sum of signed interval trapezoids.",
        "Finite paired nonempty samples; order and units supplied; exact for piecewise-linear interpolation.",
        "Integral at each sample, starting at zero; not a general analytic integral."),
    "calculus.derivative": _entry(50, "SciSeqInfSuites", "ssislib.calculus",
        "derivative", ("coeffs", "x"),
        "Central-difference derivative of a real polynomial at x.",
        "Finite coefficient list (lowest power first) and evaluation point; optional positive step h.",
        "Scalar derivative estimate; not a symbolic differentiator.",
        optional=("h",), adapter="poly"),
    "calculus.integrate_simpson": _entry(50, "SciSeqInfSuites", "ssislib.calculus",
        "integrate_simpson", ("coeffs", "a", "b"),
        "Composite Simpson integral of a real polynomial on [a, b].",
        "Finite coefficient list; finite endpoints; positive even step count when supplied.",
        "Definite integral estimate; exact for cubics under even steps.",
        optional=("steps",), adapter="poly"),
    "topology.homology": _entry(100, "TopOntoLogy", "topolib.topology",
        "homology", ("generators",),
        "Betti numbers describe ranks of simplicial homology over F2.",
        "Finite simplicial closure bounded to 512 simplices; coefficients in F2.",
        "Betti numbers and representatives of supplied complex.", fixed={"max_simplices": 512}),
    "collection.cover": _entry(100, "PythDRagoras", "pythlib.conditions",
        "set_cover_min", ("universe", "candidate_sets"),
        "Set cover returns selected sets and uncovered universe elements.",
        "Small exact search within provider limit; otherwise greedy, not proof of minimum.",
        "Cover, complete flag, method and uncovered elements.", fixed={"limit": 12}),
    "trig.angle_to_trig": _entry(20, "Aoi", "triglib",
        "angle_to_trig", ("theta",),
        "Finite angle maps to cos/sin on the unit circle.",
        "Finite real theta in caller angle units (radians).",
        "cos and sin of theta."),
    "trig.trig_to_angle": _entry(20, "Aoi", "triglib",
        "trig_to_angle", ("cos", "sin"),
        "atan2(sin, cos) recovers a principal angle from components.",
        "Finite cos and sin; not both zero; radius need not be one.",
        "Principal theta in (-π, π]."),
    "trig.angle_roundtrip": _entry(20, "Aoi", "triglib",
        "angle_roundtrip", ("theta",),
        "Angle→(cos,sin)→atan2 round-trip remainder on τ is reported.",
        "Finite real theta.",
        "Forward components, recovered theta and roundtrip_error."),
    "trig.nfold": _entry(50, "Aoi", "triglib",
        "nfold", ("theta", "n"),
        "de Moivre yields cos(nθ) and sin(nθ) from the unit phasor.",
        "Finite theta; integer n in 0..64.",
        "n-fold components, reference values and error."),
    "trig.phasor_roundtrip": _entry(50, "Aoi", "triglib",
        "phasor_roundtrip", ("theta",),
        "θ→e^{iθ}→atan2 is a unit-circle complex round-trip.",
        "Finite real theta.",
        "Phasor parts, recovered theta, roundtrip and modulus errors."),
    "trig.wave_roundtrip": _entry(50, "Aoi", "triglib",
        "wave_roundtrip", ("components", "sample_rate_hz", "samples"),
        "Known-frequency sinusoid sum synthesizes and recovers by least squares.",
        "1..32 components; nonnegative frequencies strictly below Nyquist; full-rank design.",
        "Recovered components and amplitude/phase/sample/offset round-trip errors.",
        optional=("offset", "max_error")),
}


def _bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def _validate_json(value, depth=0):
    """A bounded data-only boundary, not a formula or solver implementation."""
    if depth > 32:
        raise ValueError("input nesting exceeds 32")
    kind = type(value)
    if value is None or kind in (str, bool, int) or (kind is float and math.isfinite(value)):
        return
    if kind is list:
        for item in value:
            _validate_json(item, depth + 1)
    elif kind is dict and all(type(k) is str for k in value):
        for item in value.values():
            _validate_json(item, depth + 1)
    else:
        raise ValueError("input must be finite JSON data")


def _bounds(tension, max_calls, max_pack_bytes):
    if type(tension) is not int or tension not in LEVELS:
        raise ValueError("unsupported tension")
    if type(max_calls) is not int or not 0 <= max_calls <= MAX_REQUESTS:
        raise ValueError("invalid call budget")
    if type(max_pack_bytes) is not int or not 0 <= max_pack_bytes <= MAX_PACK_BYTES:
        raise ValueError("invalid manifest byte budget")


def catalog(tension=100):
    """List available policy descriptors without importing any provider."""
    _bounds(tension, 0, 0)
    return json.loads(_bytes([dict(id=key, **spec) for key, spec in _CATALOG.items()
                             if spec["tension"] <= tension]))


def _manifest(ids):
    return _bytes({"scope": "math-buff/2",
                   "capabilities": [dict(id=key, **_CATALOG[key]) for key in sorted(ids)]})


def _request(row):
    if (type(row) is not dict or not {"id", "scope", "capability"} <= row.keys()
            or row.keys() - {"id", "scope", "capability", "arguments", "observation"}):
        raise ValueError("expected id, scope, capability and optional arguments/observation")
    if any(type(row[key]) is not str or not row[key].strip()
           for key in ("id", "scope", "capability")):
        raise ValueError("nonblank request identity and scope required")
    if row["capability"] not in _CATALOG:
        raise ValueError("unregistered capability: " + row["capability"])
    spec = _CATALOG[row["capability"]]
    args = row.get("arguments", {})
    if type(args) is not dict or args.keys() - set(spec["required"] + spec["optional"]):
        raise ValueError("arguments do not match registered contract")
    if "condition" in args and spec["operators"]:
        condition = args["condition"]
        if type(condition) is not dict or condition.get("op") not in spec["operators"]:
            raise ValueError("condition operator is not allowed at this capability")
    observation = row.get("observation")
    if observation is not None:
        if (type(observation) is not dict or not {"scope", "source", "value"} <= observation.keys()
                or observation.keys() - {"scope", "source", "value", "request_sha256"}
                or any(type(observation[key]) is not str or not observation[key].strip()
                       for key in ("scope", "source"))):
            raise ValueError("observation requires scope, source and value")
        if "request_sha256" in observation and (type(observation["request_sha256"]) is not str
                or len(observation["request_sha256"]) != 64
                or any(c not in "0123456789abcdef" for c in observation["request_sha256"])):
            raise ValueError("observation request_sha256 must be a lowercase SHA256")
    return spec, args, observation


def _plan(requests, tension, max_calls, max_pack_bytes, priority):
    _bounds(tension, max_calls, max_pack_bytes)
    if priority is None:
        priority = []
    if (type(priority) is not list or len(priority) > len(_CATALOG)
            or any(type(key) is not str or key not in _CATALOG for key in priority)
            or len(set(priority)) != len(priority)):
        raise ValueError("priority must be a unique list of registered capability IDs")
    ranks = {key: rank for rank, key in enumerate(priority)}
    if type(requests) is not list or len(requests) > MAX_REQUESTS:
        raise ValueError("expected a bounded list of requests")
    _validate_json(requests)
    if len(_bytes(requests)) > MAX_INPUT_BYTES:
        raise ValueError("request byte budget exceeded")
    rows, selected, calls, seen, duplicates = [], set(), 0, set(), {}
    eligible = []
    # Snapshot caller inputs once, preserving ordered requests and scopes.
    requests = json.loads(_bytes(requests))
    for req in requests:
        spec, args, obs = _request(req)
        if req["id"] in seen:
            raise ValueError("duplicate request id")
        seen.add(req["id"])
        key = _bytes([req["scope"], req["capability"], args, spec])
        request_sha = hashlib.sha256(key).hexdigest()
        row = dict(id=req["id"], scope=req["scope"], capability=req["capability"],
                   required_tension=spec["tension"], request_sha256=request_sha, status="planned")
        observation_matches = False
        if obs is not None and obs["scope"] != req["scope"]:
            row["observation_status"] = "scope_mismatch"
        elif obs is not None and ("request_sha256" in obs or args) and obs.get("request_sha256") != request_sha:
            row["observation_status"] = "request_mismatch"
        elif obs is not None and obs["value"] is None and not (
                spec["none"] == "computed" and obs.get("request_sha256") == request_sha):
            row["observation_status"] = "unknown"
        elif obs is not None:
            observation_matches = True
        if observation_matches:
            row.update(status="provided", value=obs["value"], source=obs["source"])
        elif spec["tension"] > tension:
            row["status"] = "blocked_tension"
        elif not set(spec["required"]) <= args.keys():
            row["status"] = "missing_input"
        else:
            eligible.append((row, key))
        rows.append(row)
    # Select by declared priority, then lowest required tension; stable input
    # order breaks ties. Equivalent requests have the same rank, so their
    # representative always precedes its reuse in the original response order.
    eligible.sort(key=lambda item: (ranks.get(item[0]["capability"], len(ranks)),
                                    item[0]["required_tension"]))
    for row, key in eligible:
        # Same scope and exact data within this batch only; no cross-run
        # cache, inference, fabricated results, or implicit prerequisites.
        candidate = selected | {row["capability"]}
        if key in duplicates:
            row.update(status="reuse", reused_from=duplicates[key])
        elif calls >= max_calls:
            row["status"] = "blocked_calls"
        elif len(_manifest(candidate)) > max_pack_bytes:
            row["status"] = "blocked_bytes"
        else:
            selected = candidate
            calls += 1
            duplicates[key] = row["id"]
    payload = _manifest(selected) if selected else b""
    result = {"tension_ceiling": tension,
              "priority": list(priority),
              "selected_tension": max((_CATALOG[key]["tension"] for key in selected), default=0),
              "capabilities": sorted(selected),
              "manifest": json.loads(payload) if payload else None, "rows": rows,
              "cost": {"planned_calls": calls, "manifest_bytes": len(payload),
                       "request_bytes": len(_bytes(requests))}}
    return requests, result, payload


def prepare(requests, *, tension=0, max_calls=8, max_pack_bytes=4096, portable=False,
            priority=None):
    """Plan only the requested operations; optionally issue their verified-scope spell."""
    if type(portable) is not bool:
        raise ValueError("portable must be Boolean")
    _, plan, payload = _plan(requests, tension, max_calls, max_pack_bytes, priority)
    token = buff_spell.issue(payload) if payload and portable else None
    plan["spell"] = token
    plan["cost"]["spell_bytes"] = len(token.encode()) if token is not None else 0
    return plan


def _resolve(module_name, function_name):
    module = importlib.import_module(module_name)
    function = getattr(module, function_name)
    return function, {"module": module_name, "function": function_name,
                      "module_file_sha256": hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()}


def _graph_arguments(Graph, *, graph, **arguments):
    """Translate JSON into the existing ONTO Graph and tuple-key numeric maps."""
    if type(graph) is not dict or graph.keys() != {"nodes", "edges"}:
        raise ValueError("graph requires nodes and edges arrays")
    nodes, edges = graph["nodes"], graph["edges"]
    if (type(nodes) is not list or any(type(n) is not str or not n for n in nodes)
            or len(set(nodes)) != len(nodes) or type(edges) is not list):
        raise ValueError("expected unique nonempty node IDs and edge array")
    projected = Graph()
    for node in nodes:
        projected.add(node, "vertex")
    for edge in edges:
        if type(edge) is not list or len(edge) != 3 or any(type(v) is not str or not v for v in edge):
            raise ValueError("expected [source, predicate, target] edge")
        projected.link(*edge)
    projected.validate()
    for field in ("weights", "capacities"):
        if field not in arguments:
            continue
        entries = arguments[field]
        if type(entries) is not list:
            raise ValueError(field + " must be an array of [source,predicate,target,value]")
        values = {}
        for entry in entries:
            if type(entry) is not list or len(entry) != 4 or any(type(v) is not str for v in entry[:3]):
                raise ValueError("invalid numeric edge entry")
            key = tuple(entry[:3])
            if key in values or key not in projected.edges:
                raise ValueError("duplicate or absent weighted edge")
            values[key] = entry[3]
        arguments[field] = values
    return dict(graph=projected, **arguments)


def _poly_from_coeffs(coeffs):
    """Build a real polynomial callable from lowest-power-first coefficients."""
    if type(coeffs) is not list or not coeffs:
        raise ValueError("coeffs must be a nonempty list of finite numbers")
    terms = []
    for value in coeffs:
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError("coeffs must be a nonempty list of finite numbers")
        terms.append(float(value))
    frozen = tuple(terms)

    def fn(x, c=frozen):
        total = 0.0
        power = 1.0
        for coef in c:
            total += coef * power
            power *= x
        return total

    return fn


def _adapt_arguments(adapter, constructor, **arguments):
    if adapter == "graph":
        arguments = _graph_arguments(constructor, **arguments)
    elif adapter == "mask":
        # Provider owns construction, validation and logical evaluation.
        for value in arguments.values():
            if type(value) is not dict or value.keys() != {"m_and_bits", "or_clauses", "m_not_bits"}:
                raise ValueError("expected described rule with three lists")
            if (type(value["or_clauses"]) is not list
                    or any(type(bits) is not list or any(type(bit) is not int or not 0 <= bit < 4096
                        for bit in bits) for bits in [value["m_and_bits"], value["m_not_bits"], *value["or_clauses"]])):
                raise ValueError("rule bit indices must be integers within 0..4095")
        arguments = {key: constructor(value) for key, value in arguments.items()}
    elif adapter == "partition":
        if type(arguments["width"]) is not int or not 0 <= arguments["width"] <= 12:
            raise ValueError("signature width must be within 0..12")
    elif adapter == "quantity":
        if (any(type(arguments[k]) is not int for k in ("amount", "share"))
                or arguments["amount"] < 0):
            raise ValueError("expected nonnegative integer amount and Q48 share")
    elif adapter == "poly":
        coeffs = arguments.pop("coeffs", None)
        arguments = dict(fn=_poly_from_coeffs(coeffs), **arguments)
    return arguments


def _load(spec):
    # Registry-controlled names only; local provider environment is trusted.
    function, source = _resolve(spec["module"], spec["function"])
    source["provider"] = spec["provider"]
    adapter = spec["adapter"]
    constructor = None
    if adapter in ("graph", "mask"):
        module_name, function_name = (("onto", "Graph") if adapter == "graph"
            else ("pythlib.bitwise_surrogate", "rule_from_describe"))
        constructor, source["constructor"] = _resolve(module_name, function_name)
    return function, source, constructor


def run(requests, *, tension=0, max_calls=8, max_pack_bytes=4096, spell=None,
        priority=None):
    """Evaluate selected capabilities, without importing blocked or provided ones.

    A supplied spell must match the exact selected manifest before any call.
    Without a spell, the local registry suffices and the codec is not touched.
    Returned facts are provider evaluations or caller-reported observations, not
    evidence authenticity, general theoremhood, or an LLM's confidence.
    """
    start = perf_counter_ns()
    requests, result, payload = _plan(requests, tension, max_calls, max_pack_bytes, priority)
    if payload and spell is not None:
        buff_spell.verify(spell, payload, max_chars=MAX_SPELL_CHARS)
    result["spell_verified"] = True if payload and spell is not None else None
    result["cost"]["spell_bytes"] = len(spell.encode()) if result["spell_verified"] else 0
    result["cost"]["preparation_ns"] = perf_counter_ns() - start
    loaded, completed, attempted, actual, dispatches = {}, {}, [], 0, 0
    for req, row in zip(requests, result["rows"], strict=True):
        if row["status"] == "reuse":
            previous = completed[row["reused_from"]]
            row.update(json.loads(_bytes({k: previous[k] for k in ("status", "value", "source", "error") if k in previous})))
            row["reused"] = True
        elif row["status"] == "planned":
            spec = _CATALOG[req["capability"]]
            key = (spec["module"], spec["function"], spec["adapter"])
            begin = perf_counter_ns()
            if key not in loaded:
                attempted.append(req["capability"])
                try:
                    loaded[key] = (*_load(spec), None)
                except (ImportError, AttributeError, OSError, TypeError) as error:
                    # Cache only the resolution outcome within this run.
                    loaded[key] = (None, None, None, str(error))
                except Exception as error:
                    loaded[key] = (None, None, None, f"{type(error).__name__}: {error}")
            function, source, constructor, error = loaded[key]
            if error is not None:
                row.update(status="unavailable", error=error)
            else:
                row["source"] = json.loads(_bytes(source))
                dispatches += 1
                try:
                    arguments = _adapt_arguments(spec["adapter"], constructor, **req.get("arguments", {}), **spec["fixed"])
                    actual += 1
                    value = json.loads(_bytes(function(**arguments)))
                    # The registered contract distinguishes missing information
                    # from a conclusive None (e.g. no chord witness).
                    row.update(status="unknown" if (value is None and spec["none"] == "unknown") or
                               (type(value) is dict and value.get("verdict") == "unknown")
                               else "computed", value=value)
                except (ValueError, TypeError, KeyError, ArithmeticError) as error:
                    row.update(status="invalid", error=str(error))
                except Exception as error:
                    row.update(status="failed", error=f"{type(error).__name__}: {error}")
            row["elapsed_ns"] = perf_counter_ns() - begin
        completed[row["id"]] = row
    result["cost"].update(actual_calls=actual, dispatch_attempts=dispatches, load_attempts=attempted,
                          model_calls=0, elapsed_ns=perf_counter_ns() - start)
    return result


_PRESENTATIONS = {
    "boolean": "scalar.condition",
    "tri_state": "scalar.condition",
    "rate": "statistics.proportion",
    "integer": "statistics.variance_bound",
    "minimum_cover_size": "collection.cover",
}


def _direct_projection(request, presentation, receipt):
    """Project only a receipt obtained by answer in this call."""
    row = receipt["row"]
    if any(row.get(key) != request[key] for key in ("id", "scope", "capability")):
        raise ValueError("math receipt identity mismatch")
    if row["status"] == "blocked_tension":
        if receipt["cost"]["actual_calls"] != 0:
            raise ValueError("blocked receipt has provider calls")
        return None
    if receipt["spell_verified"] is not True or receipt["cost"]["actual_calls"] != 1:
        raise ValueError("unverified math receipt")
    if row.get("status") == "unknown":
        if presentation == "tri_state" and request["capability"] == "scalar.condition" and row.get("value") is None:
            return "UNKNOWN"
        raise ValueError("unknown result cannot be projected")
    if row.get("status") != "computed":
        raise ValueError("non-conclusive math receipt")
    value = row["value"]
    if presentation in ("boolean", "tri_state") and request["capability"] == "scalar.condition" and type(value) is bool:
        return "TRUE" if value else "FALSE"
    if presentation == "rate" and request["capability"] == "statistics.proportion" and type(value) is dict:
        rate = value.get("rate")
        if type(rate) in (int, float) and math.isfinite(rate) and 0 <= rate <= 1:
            return json.dumps(rate)
    if (presentation == "integer" and request["capability"] == "statistics.variance_bound"
            and type(value) in (int, float) and math.isfinite(value) and value >= 0 and value == int(value)):
        return str(int(value))
    if presentation == "minimum_cover_size" and request["capability"] == "collection.cover" and type(value) is dict:
        size = value.get("size")
        if value.get("complete") is True and value.get("method") == "exact" and type(size) is int and size >= 0:
            return str(size)
    raise ValueError("result does not satisfy presentation contract")


def answer(request, presentation, *, tension=0, max_calls=8, max_pack_bytes=4096,
           priority=None):
    """Return a direct typed answer or a tension-only fallback with its receipt.

    Accept a structured request, never a caller-supplied observation or receipt.
    Issue and verify the selected portable spell before the provider call.
    No model, free-text intent inference, or external observation is authoritative.
    """
    if type(request) is not dict or "observation" in request:
        raise ValueError("answer requires a request without caller observation")
    spec, arguments, _ = _request(request)
    if type(presentation) is not str or _PRESENTATIONS.get(presentation) != request["capability"]:
        raise ValueError("presentation does not match registered capability")
    if not set(spec["required"]) <= arguments.keys():
        raise ValueError("answer requires all input arguments")
    options = dict(tension=tension, max_calls=max_calls, max_pack_bytes=max_pack_bytes,
                   priority=priority)
    plan = prepare([request], portable=True, **options)
    result = run([request], spell=plan["spell"], **options)
    receipt = {"row": result["rows"][0], "cost": result["cost"],
               "spell_verified": result["spell_verified"]}
    value = _direct_projection(request, presentation, receipt)
    return dict(route="fallback" if value is None else "direct", answer=value, **receipt)


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON key")
        value[key] = item
    return value


def main():
    """JSONL transport for a caller/LLM; a bad record cannot execute arbitrary code."""
    # Reuse the established Aoi checkout environment for bundled providers.
    import aoi
    failed = False
    while line := sys.stdin.buffer.readline(MAX_RECORD_BYTES + 1):
        if len(line) > MAX_RECORD_BYTES:
            print(json.dumps({"error": "JSONL record exceeds byte limit"}))
            return 1
        try:
            record = json.loads(line, object_pairs_hook=_unique_object)
            _validate_json(record)
            if type(record) is not dict:
                raise ValueError("expected JSON object")
            action = record.pop("action")
            if action == "catalog":
                value = catalog(**record)
            elif action == "prepare":
                value = prepare(**record)
            elif action == "run":
                value = run(**record)
            elif action == "answer":
                value = answer(**record)
            elif action == "compile_help":
                from scripts.help_propositions import compile_help
                value = compile_help(**record)
            else:
                raise ValueError("unknown action")
            print(_bytes(value).decode())
        except (KeyError, TypeError, ValueError, UnicodeError) as error:
            failed = True
            print(json.dumps({"error": str(error)}, ensure_ascii=False))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
