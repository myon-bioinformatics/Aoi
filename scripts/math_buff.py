"""Baikiruto: select a bounded math capability pack and lazily invoke existing providers.

JSONL stdin actions: catalog, prepare, run. Model output is a request, never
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


def _entry(tension, provider, module, function, required, description, *,
           optional=(), fixed=None, operators=(), proposition=None):
    return dict(tension=tension, provider=provider, module=module, function=function,
                required=list(required), optional=list(optional), fixed=fixed or {},
                operators=list(operators), description=description, proposition=proposition)


# Only Aoi's dispatch policy and data contracts live here. No solver,
# arbitrary import, acquisition, weights, or source code is carried in a pack.
_CATALOG = {
    "scalar.condition": _entry(5, "PythDRagoras", "pythlib.conditions",
        "compare_condition", ("facts", "condition"),
        "Scalar predicate over supplied facts; absent observation is unknown.",
        operators=("<", "<=", ">", ">=", "==", "!=")),
    "collection.condition": _entry(20, "PythDRagoras", "pythlib.conditions",
        "compare_condition", ("facts", "condition"),
        "Finite set or ordered sequence predicate, including missing observations.",
        operators=("intersects", "contains_all", "covers_nonempty", "disjoint",
                   "set_equals", "sequence_equals")),
    "logic.facts": _entry(20, "OnTautoLogy", "ontautology",
        "evaluate_facts", ("rule", "facts"), "Boolean rule over attributed facts; partial completions retain unknown.",
        optional=("partial",), fixed={"limit": 10}),
    "statistics.proportion": _entry(20, "SakAnalytics", "sakalib.metrics",
        "observed_proportion", ("numerator", "denominator", "total"),
        "Observed proportion with missing counts; rate undefined for zero observations."),
    "logic.entailment": _entry(50, "OnTautoLogy", "ontautology",
        "entailment", ("premises", "conclusion"),
        "Finite propositional entailment; distinguishes counterexample and inconsistent premises.",
        fixed={"limit": 12}, proposition={
            "source": "formal/TruthTableSoundness.lean", "theorem": "entailed_iff",
            "statement": "Entailed iff premises are consistent and no finite assignment is a counterexample.",
            "scope": "formal finite Boolean model; not a proof of Python implementation equivalence"}),
    "graph.order": _entry(50, "ONTO", "ontolib.graph_algorithms",
        "topological_order", ("edges",), "Topological order or cycle witness of supplied directed edges."),
    "statistics.conditional": _entry(50, "SakAnalytics", "sakalib.metrics",
        "conditional_observed_proportion", ("observations",),
        "Conditional observed proportions with unknown outcomes/conditions and finite-sample bounds."),
    "geometry.coordinate_error": _entry(50, "PythDRagoras", "pythlib.coordinate_frames",
        "coordinate_error", ("points", "restored"),
        "Paired coordinate errors in input units; caller establishes correspondence.",
        optional=("max_error",)),
    "partition.signatures": _entry(50, "PythDRagoras", "pythlib.finite_partition",
        "partition_signatures", ("signatures", "width"),
        "Finite Boolean regions; all regions including empty ones, every row index retained.",
        proposition={"source": "formal/FinitePartition.lean", "theorem": "every_row_once",
                     "statement": "Every original index occurs once across all regions.",
                     "scope": "formal finite signature partition; not a proof of Python implementation equivalence"}),
    "matrix.approximation": _entry(100, "PythDRagoras", "pythlib.matrix_factors",
        "matrix_approximation", ("matrix", "rank", "max_abs_error"),
        "Low-rank matrix approximation with explicit reconstruction error budget."),
    "physics.harmonic_state": _entry(100, "SciSeqInfSuites", "ssislib.math_primitives",
        "harmonic_state", ("x0", "v0", "omega", "t"),
        "Analytic state of an undamped harmonic oscillator in consistent units."),
    "topology.homology": _entry(100, "TopOntoLogy", "topolib.topology",
        "homology", ("generators",), "Betti numbers and representatives over F2 of supplied simplices.",
        fixed={"max_simplices": 512}),
    "collection.cover": _entry(100, "PythDRagoras", "pythlib.conditions",
        "set_cover_min", ("universe", "candidate_sets"),
        "Small exact set cover, otherwise provider's greedy method; retains uncovered members.",
        fixed={"limit": 12}),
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
    return _bytes({"scope": "math-buff/1",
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
        if (type(observation) is not dict or observation.keys() != {"scope", "source", "value"}
                or any(type(observation[key]) is not str or not observation[key].strip()
                       for key in ("scope", "source"))):
            raise ValueError("observation requires scope, source and value")
    return spec, args, observation


def _plan(requests, tension, max_calls, max_pack_bytes):
    _bounds(tension, max_calls, max_pack_bytes)
    if type(requests) is not list or len(requests) > MAX_REQUESTS:
        raise ValueError("expected a bounded list of requests")
    _validate_json(requests)
    if len(_bytes(requests)) > MAX_INPUT_BYTES:
        raise ValueError("request byte budget exceeded")
    rows, selected, calls, seen, duplicates = [], set(), 0, set(), {}
    # Snapshot caller inputs once, preserving ordered requests and scopes.
    requests = json.loads(_bytes(requests))
    for req in requests:
        spec, args, obs = _request(req)
        if req["id"] in seen:
            raise ValueError("duplicate request id")
        seen.add(req["id"])
        row = dict(id=req["id"], scope=req["scope"], capability=req["capability"],
                   required_tension=spec["tension"], status="planned")
        if obs is not None and obs["scope"] != req["scope"]:
            row["observation_status"] = "scope_mismatch"
        elif obs is not None and obs["value"] is None:
            row["observation_status"] = "unknown"
        if obs is not None and obs["scope"] == req["scope"] and obs["value"] is not None:
            row.update(status="provided", value=obs["value"], source=obs["source"])
        elif spec["tension"] > tension:
            row["status"] = "blocked_tension"
        elif not set(spec["required"]) <= args.keys():
            row["status"] = "missing_input"
        else:
            # Same scope and exact data within this batch only; no cross-run
            # cache, inference, fabricated results, or implicit prerequisites.
            key = _bytes([req["scope"], req["capability"], args])
            candidate = selected | {req["capability"]}
            if key in duplicates:
                row.update(status="reuse", reused_from=duplicates[key])
            elif calls >= max_calls:
                row["status"] = "blocked_calls"
            elif len(_manifest(candidate)) > max_pack_bytes:
                row["status"] = "blocked_bytes"
            else:
                selected = candidate
                calls += 1
                duplicates[key] = req["id"]
        rows.append(row)
    payload = _manifest(selected) if selected else b""
    result = {"tension_ceiling": tension,
              "selected_tension": max((_CATALOG[key]["tension"] for key in selected), default=0),
              "capabilities": sorted(selected),
              "manifest": json.loads(payload) if payload else None, "rows": rows,
              "cost": {"planned_calls": calls, "manifest_bytes": len(payload),
                       "request_bytes": len(_bytes(requests))}}
    return requests, result, payload


def prepare(requests, *, tension=0, max_calls=8, max_pack_bytes=4096, portable=False):
    """Plan only the requested operations; optionally issue their verified-scope spell."""
    if type(portable) is not bool:
        raise ValueError("portable must be Boolean")
    _, plan, payload = _plan(requests, tension, max_calls, max_pack_bytes)
    token = buff_spell.issue(payload) if payload and portable else None
    plan["spell"] = token
    plan["cost"]["spell_bytes"] = len(token.encode()) if token is not None else 0
    return plan


def _load(spec):
    # Registry-owned module and function only. PYTHONPATH is the caller's
    # trusted, existing Aoi/optional sibling checkout environment.
    module = importlib.import_module(spec["module"])
    function = getattr(module, spec["function"])
    origin = Path(module.__file__)
    return function, {"provider": spec["provider"], "module": spec["module"],
                      "function": spec["function"],
                      "module_file_sha256": hashlib.sha256(origin.read_bytes()).hexdigest()}


def run(requests, *, tension=0, max_calls=8, max_pack_bytes=4096, spell=None):
    """Evaluate selected capabilities, without importing blocked or provided ones.

    A supplied spell must match the exact selected manifest before any call.
    Without a spell, the local registry suffices and the codec is not touched.
    Returned facts are provider evaluations or caller-reported observations, not
    evidence authenticity, general theoremhood, or an LLM's confidence.
    """
    start = perf_counter_ns()
    requests, result, payload = _plan(requests, tension, max_calls, max_pack_bytes)
    if payload and spell is not None:
        buff_spell.verify(spell, payload, max_chars=MAX_SPELL_CHARS)
    result["spell_verified"] = True if payload and spell is not None else None
    result["cost"]["spell_bytes"] = len(spell.encode()) if result["spell_verified"] else 0
    result["cost"]["preparation_ns"] = perf_counter_ns() - start
    loaded, completed, attempted, actual = {}, {}, [], 0
    for req, row in zip(requests, result["rows"], strict=True):
        if row["status"] == "reuse":
            previous = completed[row["reused_from"]]
            row.update(json.loads(_bytes({k: previous[k] for k in ("status", "value", "source", "error") if k in previous})))
            row["reused"] = True
        elif row["status"] == "planned":
            spec = _CATALOG[req["capability"]]
            key = (spec["module"], spec["function"])
            begin = perf_counter_ns()
            if key not in loaded:
                attempted.append(req["capability"])
                try:
                    loaded[key] = (*_load(spec), None)
                except (ImportError, AttributeError, OSError, TypeError) as error:
                    # Cache only the resolution outcome within this run.
                    loaded[key] = (None, None, str(error))
                except Exception as error:
                    loaded[key] = (None, None, f"{type(error).__name__}: {error}")
            function, source, error = loaded[key]
            if error is not None:
                row.update(status="unavailable", error=error)
            else:
                row["source"] = dict(source)
                actual += 1
                try:
                    value = json.loads(_bytes(function(**req.get("arguments", {}), **spec["fixed"])))
                    # Provider None is explicitly indeterminate, never false.
                    row.update(status="unknown" if value is None or
                               (type(value) is dict and value.get("verdict") == "unknown")
                               else "computed", value=value)
                except (ValueError, TypeError, KeyError, ArithmeticError) as error:
                    row.update(status="invalid", error=str(error))
                except Exception as error:
                    row.update(status="failed", error=f"{type(error).__name__}: {error}")
            row["elapsed_ns"] = perf_counter_ns() - begin
        completed[row["id"]] = row
    result["cost"].update(actual_calls=actual, load_attempts=attempted,
                          model_calls=0, elapsed_ns=perf_counter_ns() - start)
    return result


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
            else:
                raise ValueError("unknown action")
            print(_bytes(value).decode())
        except (KeyError, TypeError, ValueError, UnicodeError) as error:
            failed = True
            print(json.dumps({"error": str(error)}, ensure_ascii=False))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
