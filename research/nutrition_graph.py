"""Find nutritionally close food records and emit an ONTO-compatible graph.

Python 3.12+, standard library only. Source values stay separate from the
explicit comparison approximations; no model or database service is needed.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import heapq
import json
import math
from pathlib import Path
import sys
import unicodedata

ROOT = Path(__file__).resolve().parent / "food-nutrition-graph"
DEFAULT_DATA = ROOT / "snapshot.json.gz"
NUTRIENTS = ("ENERC_KCAL", "PROT-", "FAT-", "CHOCDF-")
SCALES = (100.0, 10.0, 10.0, 25.0)
WEIGHTS = (1.0, 1.0, 1.0, 1.0)
METHOD = "pfc-weighted-rms/1"


def _number(value, name, *, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    if not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise ValueError(f"{name} must be finite and {'positive' if positive else 'nonnegative'}")
    return float(value)


def _mode(mode, trace):
    if mode not in ("100g", "100kcal"):
        raise ValueError("mode must be 100g or 100kcal")
    if trace not in ("midpoint", "exclude"):
        raise ValueError("trace must be midpoint or exclude")


def _value(food, nutrient, trace):
    cell = food.get("nutrients", {}).get(nutrient, {})
    status, value = cell.get("status"), cell.get("value")
    if status in ("trace", "estimated_trace"):
        if trace == "midpoint" and nutrient in NUTRIENTS[1:]:
            return 0.03  # P/F/C Tr: [0.01, 0.05) g per 100 g; analysis only.
        raise ValueError(f"{food['id']}: {nutrient} is trace, without an exact numeric value")
    if status not in ("numeric", "estimated") or value is None:
        raise ValueError(f"{food['id']}: {nutrient} is missing")
    return _number(value, nutrient)


def comparison_vector(food, mode="100g", trace="midpoint"):
    """E/P/F/C in the requested basis; raise on missing values, never zero-fill."""
    _mode(mode, trace)
    if food.get("basis_g") != 100:
        raise ValueError("food values must use 100 g of edible portion")
    values = tuple(_value(food, nutrient, trace) for nutrient in NUTRIENTS)
    if mode == "100kcal":
        energy = _number(values[0], "energy for 100kcal comparison", positive=True)
        return (100.0, *(v * 100 / energy for v in values[1:]))
    return values


def _parameters(mode, weights, scales):
    _mode(mode, "midpoint")
    if len(weights) != 4 or len(scales) != 4:
        raise ValueError("weights and scales must each have E/P/F/C values")
    weights = tuple(_number(v, "weight") for v in weights)
    scales = tuple(_number(v, "scale", positive=True) for v in scales)
    active = range(1 if mode == "100kcal" else 0, 4)
    if not any(weights[i] for i in active):
        raise ValueError("at least one active weight must be positive")
    return weights, scales, active


def distance(a, b, mode="100g", weights=WEIGHTS, scales=SCALES):
    """Weighted RMS of fixed-scale E/P/F/C differences; smaller is closer.

    Scales are engineering defaults, not dietary targets. In 100kcal mode,
    energy is fixed and does not contribute. This is not cosine similarity:
    proportional vectors of different magnitude remain different in 100g mode.
    """
    weights, scales, active = _parameters(mode, weights, scales)
    if len(a) != 4 or len(b) != 4:
        raise ValueError("vectors must each have E/P/F/C values")
    a = tuple(_number(v, "vector value") for v in a)
    b = tuple(_number(v, "vector value") for v in b)
    return math.sqrt(math.fsum(weights[i] * ((a[i] - b[i]) / scales[i]) ** 2
                               for i in active) / math.fsum(weights[i] for i in active))


def _flags(food, trace):
    flags = []
    for nutrient in NUTRIENTS:
        cell = food["nutrients"][nutrient]
        if cell["status"] in ("estimated", "estimated_trace"):
            flags.append(f"{nutrient}: source estimate: {cell['raw']}")
        if cell["status"] in ("trace", "estimated_trace") and trace == "midpoint":
            flags.append(f"{nutrient}: Tr approximated as 0.03 g/100g for comparison")
    return flags


def _serving(food, grams, trace):
    values = comparison_vector(food, trace=trace)
    nutrients = {n: round(v * grams / 100, 9) for n, v in zip(NUTRIENTS, values)}
    for nutrient in ("FIB-", "NACL_EQ"):
        cell = food["nutrients"].get(nutrient, {})
        value = cell.get("value")
        nutrients[nutrient] = (round(_number(value, nutrient) * grams / 100, 9)
                               if value is not None and cell.get("status") in ("numeric", "estimated")
                               else None)
    return {"id": food["id"], "code": food["code"], "name": food["name"],
            "group_code": food.get("group_code"), "group_name": food.get("group_name"),
            "amount_g": grams, "nutrients": nutrients, "flags": _flags(food, trace)}


def closest_record(dataset, target, *, mode="100g", k=5, weights=WEIGHTS,
                   scales=SCALES, trace="midpoint", grams=100, group=None):
    """Rank all eligible records; also show their amounts and nutrient deltas."""
    weights, scales, active = _parameters(mode, weights, scales)
    grams = _number(grams, "grams", positive=True)
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("k must be a positive integer")
    vector = comparison_vector(target, mode, trace)
    reference = _serving(target, grams, trace)
    if group is not None and group not in {food.get("group_code") for food in dataset["foods"]}:
        raise ValueError(f"unknown food group: {group}")
    ranked, excluded, filtered = [], 0, 0
    for food in dataset["foods"]:
        if food["id"] == target["id"]:
            continue
        if group is not None and food.get("group_code") != group:
            filtered += 1
            continue
        try:
            other = comparison_vector(food, mode, trace)
        except ValueError:
            excluded += 1
            continue
        # Parameters and vectors are validated once per query/candidate.
        score = math.sqrt(math.fsum(weights[i] * ((vector[i] - other[i]) / scales[i]) ** 2
                                   for i in active) / math.fsum(weights[i] for i in active))
        ranked.append((score, food["id"], food))
    results = []
    target_energy = _value(target, "ENERC_KCAL", trace)
    for rank, (score, _, food) in enumerate(heapq.nsmallest(k, ranked), 1):
        amount = grams if mode == "100g" else grams * target_energy / _value(food, "ENERC_KCAL", trace)
        result = _serving(food, amount, trace)
        result.update(rank=rank, distance=score, delta={
            n: round(result["nutrients"][n] - reference["nutrients"][n], 9)
            if result["nutrients"][n] is not None and reference["nutrients"][n] is not None else None
            for n in reference["nutrients"]})
        results.append(result)
    return {"target": reference, "results": results, "excluded_count": excluded,
            "filtered_count": filtered, "eligible_count": len(ranked),
            "method": {"id": METHOD, "mode": mode, "nutrient_order": list(NUTRIENTS),
                       "weights": list(weights), "scales": list(scales), "trace_policy": trace,
                       "source_sha256": dataset["source"]["sha256"], "k": k,
                       "target_grams": grams, "group": group}}


def closest(dataset, target_code, **kwargs):
    candidates = [f for f in dataset["foods"] if target_code in (f["code"], f["id"])]
    if len(candidates) != 1:
        raise ValueError(f"expected one exact food code, found {len(candidates)}: {target_code}")
    return closest_record(dataset, candidates[0], **kwargs)


def search(dataset, query):
    """All whitespace-separated terms must occur in the NFKC-normalized name/code."""
    terms = unicodedata.normalize("NFKC", query).casefold().split()
    if not terms:
        raise ValueError("search needs a nonempty name or food code")
    return [f for f in dataset["foods"]
            if all(term in unicodedata.normalize("NFKC", f["name"] + " " + f["code"]).casefold()
                   for term in terms)]


def load_dataset(path=DEFAULT_DATA):
    path = Path(path)
    data = path.read_bytes()
    if path.resolve() == DEFAULT_DATA.resolve():
        manifest = json.loads((ROOT / "source.json").read_text(encoding="utf-8"))
        if hashlib.sha256(data).hexdigest() != manifest["snapshot_sha256"]:
            raise ValueError("snapshot SHA256 differs from source.json")
    if path.suffix == ".gz":
        data = gzip.decompress(data)
    dataset = json.loads(data)
    if dataset.get("schema_version") != 1:
        raise ValueError("unsupported food dataset schema")
    ids = [f["id"] for f in dataset["foods"]]
    codes = [f["code"] for f in dataset["foods"]]
    if len(set(ids)) != len(ids) or len(set(codes)) != len(codes):
        raise ValueError("duplicate food id/code")
    if path.resolve() == DEFAULT_DATA.resolve() and dataset["source"]["sha256"] != manifest["source_sha256"]:
        raise ValueError("snapshot provenance differs from source.json")
    return dataset


def _write(value, output):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if output:
        path = Path(output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    else:
        print(text, end="" if text.endswith("\n") else "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    sub = parser.add_subparsers(dest="command", required=True)
    find = sub.add_parser("search", help="find food codes by words in the official name")
    find.add_argument("query")
    near = sub.add_parser("similar", help="rank foods by nutrient values")
    near.add_argument("code", help="five-digit food code")
    custom = sub.add_parser("target", help="compare a labelled meal/product's supplied totals")
    custom.add_argument("--energy", type=float, required=True, help="total kcal")
    custom.add_argument("--protein", type=float, required=True, help="total g")
    custom.add_argument("--fat", type=float, required=True, help="total g")
    custom.add_argument("--carbs", type=float, required=True, help="total carbohydrate g")
    custom.add_argument("--name", default="入力した食事")
    graph = sub.add_parser("graph", help="export source facts and optional top-k edges")
    graph.add_argument("--code", action="append", default=[], help="add similarities for this code (repeatable)")
    graph.add_argument("--format", choices=("json", "cypher"), default="json")
    graph.add_argument("--neighborhood", action="store_true", help="export only the specified foods and their top candidates")
    for command in (near, custom, graph):
        command.add_argument("--mode", choices=("100g", "100kcal"), default="100g")
        command.add_argument("--top", type=int, default=5)
        command.add_argument("--weights", nargs=4, type=float, default=WEIGHTS, metavar=("E", "P", "F", "C"))
        command.add_argument("--scales", nargs=4, type=float, default=SCALES, metavar=("E", "P", "F", "C"))
        command.add_argument("--trace", choices=("midpoint", "exclude"), default="midpoint")
        command.add_argument("--grams", type=float, default=100, help="edible target amount; for target, weight of supplied meal totals")
        command.add_argument("--group", help="restrict candidates to an official two-digit food group")
    for command in (find, near, custom, graph):
        command.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        dataset = load_dataset(args.data)
        if args.command == "search":
            value = [{key: f[key] for key in ("id", "code", "name", "group_code", "group_name")}
                     for f in search(dataset, args.query)]
        else:
            options = {"mode": args.mode, "k": args.top, "weights": args.weights,
                       "scales": args.scales, "trace": args.trace, "grams": args.grams, "group": args.group}
            if args.command == "similar":
                value = closest(dataset, args.code, **options)
            elif args.command == "target":
                grams = _number(args.grams, "grams", positive=True)
                totals = (args.energy, args.protein, args.fat, args.carbs)
                food = {"id": "user:target", "code": "user:target", "name": args.name,
                        "basis_g": 100, "nutrients": {n: {"value": _number(v, n) * 100 / grams,
                        "raw": str(v), "status": "numeric"} for n, v in zip(NUTRIENTS, totals)}}
                value = closest_record(dataset, food, **options)
                value["target"]["origin"] = "user_supplied_totals"
            else:
                from graph_export import make_graph, to_cypher
                comparisons = [closest(dataset, code, **options) for code in args.code]
                if args.neighborhood:
                    if not comparisons:
                        raise ValueError("--neighborhood needs at least one --code")
                    ids = {r["id"] for c in comparisons for r in [c["target"], *c["results"]]}
                    dataset = dict(dataset, foods=[f for f in dataset["foods"] if f["id"] in ids])
                value = make_graph(dataset, comparisons=comparisons)
                if args.format == "cypher":
                    value = to_cypher(value)
        _write(value, args.output)
    except (ValueError, OSError, KeyError) as error:
        parser.exit(2, f"error: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
