"""Aoi's Akita-specific propositions and queries, using the existing providers."""

import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import time
from urllib.parse import quote

from dragolib.relation_mermaid import graph_mermaid
from ontolib import graph_algorithms, knowledgegraph, ontology
from pythlib.conditions import compare_conditions
from queryulib import graph_query
from project import RELATIONS, graph_bytes, project, sha

HERE = Path(__file__).resolve().parent / "akita-library-ontology"
ACYCLIC = ("hasPart", "dependsOn", "precedes")
ALGORITHMS_SHA = "b5c4d6cff8f56b24219b898c260ac93ee23835358b34138a42fa45e0a701453a"
ACTIONS = ("reservation", "ordering", "interlibrary_loan")
CASES = (
    ("held", {"holdings": "held"}, (True, False, False)),
    ("approved", {"holdings": "not_held", "purchase_approved": True}, (False, True, None)),
    ("out_of_print", {"holdings": "not_held", "out_of_print": True}, (False, None, True)),
    ("missing", {}, (None, None, None)),
    ("rejected", {"holdings": "not_held", "purchase_approved": False, "out_of_print": False}, (False, False, False)),
    ("both_candidates", {"holdings": "not_held", "purchase_approved": True, "out_of_print": True}, (False, True, True)),
    ("explicit_unknown", {"holdings": None, "purchase_approved": None}, (None, None, None)),
)


def candidates(graph, facts):
    """Candidate actions, not real authorizations or mutually exclusive decisions."""
    if not isinstance(facts, dict) or facts.get("holdings") not in (None, "held", "not_held"):
        raise ValueError("holdings must be held, not_held or missing")
    for name in ("purchase_approved", "out_of_print"):
        if facts.get(name) is not None and type(facts[name]) is not bool:
            raise ValueError(f"{name} must be Boolean or missing")
    nodes = {n["id"]: n for n in graph["nodes"]}
    results = {}
    for action in ACTIONS:
        rule = nodes["policy:request:" + action]
        expected = {"holdings": rule["required_holdings"]}
        if rule.get("purchase_review_required"):
            # Explicit approval is a research gate for a candidate; the source says
            # review necessity, not that this is a real-world authorization procedure.
            expected["purchase_approved"] = True
        if rule.get("required_out_of_print"):
            expected["out_of_print"] = True
        conditions = {k: {"col": k, "op": "==", "value": v} for k, v in expected.items()}
        checks = compare_conditions(facts, conditions)
        state = False if False in checks.values() else None if None in checks.values() else True
        results[action] = {"candidate": state, "checks": checks, "policy": rule["id"]}
    return {"actions": results, "holdings_investigation": facts.get("holdings") is None}


def graph_findings(graph, expected):
    """Compare a candidate with the canonically rebuilt *same* fixed observation.

    Missing assertions are gaps in this reviewed projection, not false statements
    about the world. Only the three declared relations must be acyclic.
    """
    if sha(Path(graph_algorithms.__file__).read_bytes()) != ALGORITHMS_SHA:
        raise ValueError("ONTO graph algorithms differ from pinned provider")
    findings = ontology.violations(graph, RELATIONS)
    ids = {n["id"] for n in graph["nodes"]}
    incident = {e[k] for e in graph["edges"] for k in ("source", "target")}
    for id_ in sorted(ids - incident):
        findings.append({"kind": "isolated-node", "id": id_})
    for relation in ACYCLIC:
        cycle = graph_algorithms.topological_order([e for e in graph["edges"] if e["relation"] == relation])["cycle"]
        if cycle is not None:
            findings.append({"kind": "cycle", "relation": relation, "path": cycle})
    # Compare complete records, including evidence, not just edge endpoints.
    def records(g, key):
        return Counter(graph_bytes(row) for row in g[key])
    for key in ("nodes", "edges"):
        observed, required = records(graph, key), records(expected, key)
        for kind, difference in (("missing-" + key, required - observed),
                                 ("unexpected-" + key, observed - required)):
            if difference:
                findings.append({"kind": kind, "count": sum(difference.values())})
    if graph.get("schema") != expected.get("schema"):
        findings.append({"kind": "schema-mismatch"})
    if graph.get("provenance") != expected.get("provenance"):
        findings.append({"kind": "provenance-mismatch"})
    return findings


def inverse(graph):
    kg = knowledgegraph
    impact = kg.slice_graph(graph, "activity:secondary:catalog_maintenance",
                            direction="in", depth=2, relations="dependsOn")
    holdings = kg.slice_graph(graph, "concept:holdings_search", direction="in", relations="is-a")
    mobile = kg.slice_graph(graph, "context:mobile", direction="out", relations="hasPart")
    roles = kg.slice_graph(graph, "role:meitokukan_supervisor", direction="in", relations="assignedRole")
    result = {
        "catalogue_impact": [n["id"] for n in impact["nodes"] if n["id"] != "activity:secondary:catalog_maintenance"],
        "holdings_contexts": [n["id"] for n in holdings["nodes"] if n["type"] == "Activity"],
        "mobile_interaction": {m: [n["id"] for n in mobile["nodes"] if n.get("interaction_mode") == m]
                               for m in ("public_facing", "back_office", "unspecified")},
        "chief": {m: [n["id"] for n in roles["nodes"] if n["type"] == "ActivityAssignment" and n["chief"] is v]
                  for m, v in (("explicit", True), ("unknown", None))},
    }
    return result, graph_mermaid(impact)


def iri(kind, key):
    return "<urn:akita-library:" + kind + ":" + quote(key, safe="") + ">"


def exchange_rows(graph):
    """Bounded Akita RDF view: named terms, topology, evidence and exact JSON records.

    Use JSON string literals for the case records to preserve nulls, numbers and
    interpretation metadata without a new general RDF serializer. No blank nodes.
    """
    rows = []
    def add(subject, predicate, obj):
        rows.append({"subject": subject, "predicate": predicate, "object": obj})
    for n in graph["nodes"]:
        s = iri("node", n["id"])
        add(s, iri("property", "type"), iri("class", n["type"]))
        add(s, iri("property", "record"), json.dumps(graph_bytes(n).decode("utf-8").rstrip("\n"), ensure_ascii=False))
    # Each assertion has an identity derived from the complete record, preserving
    # its basis/evidence even when two assertions have the same endpoints.
    for e in graph["edges"]:
        s, p, o = iri("node", e["source"]), iri("relation", e["relation"]), iri("node", e["target"])
        a = iri("assertion", sha(graph_bytes(e)))
        add(s, p, o)
        for name, term in (("subject", s), ("predicate", p), ("object", o)):
            add(a, iri("property", name), term)
        add(a, iri("property", "basis"), json.dumps(e["basis"]))
        for key in e["evidence"]:
            add(a, iri("property", "evidence"), iri("node", key))
        add(a, iri("property", "record"), json.dumps(graph_bytes(e).decode("utf-8").rstrip("\n"), ensure_ascii=False))
    add(iri("graph", sha(graph_bytes(graph))), iri("property", "provenance"),
        json.dumps(graph_bytes(graph["provenance"]).decode("utf-8").rstrip("\n"), ensure_ascii=False))
    return sorted(rows, key=lambda r: (r["subject"], r["predicate"], r["object"]))


SELECT = ("SELECT ?activity WHERE { ?activity " + iri("relation", "is-a") +
          " " + iri("node", "concept:holdings_search") + " . } ORDER BY ?activity")


def query_plan(graph):
    rows = exchange_rows(graph)
    scope = "akita-library:" + sha(graph_bytes(graph))
    write, params = graph_query.cypher(scope, rows=rows)
    read, read_params = graph_query.cypher(scope)
    return {"write": {"command": write, "params": params},
            "read": {"command": read, "params": read_params}, "sparql_select": SELECT}


def run(graph, expected, out):
    findings = graph_findings(graph, expected)
    if findings:
        raise ValueError(f"graph fails reviewed projection: {findings}")
    report = []
    for name, facts, wanted in CASES:
        result = candidates(graph, facts)
        actual = tuple(result["actions"][a]["candidate"] for a in ACTIONS)
        if actual != wanted or result["holdings_investigation"] != (facts.get("holdings") is None):
            raise ValueError(f"candidate regression: {name}")
        report.append({"case": name, "facts": facts, **result})
    views, mermaid = inverse(graph)
    plan = query_plan(graph)
    rows = plan["write"]["params"]["rows"]
    out.mkdir(parents=True, exist_ok=True)
    outputs = {
        "queries.json": graph_bytes(plan),
        "impact.md": mermaid.encode("utf-8"),
        "statements.nt": "".join(" ".join(r[k] for k in ("subject", "predicate", "object")) + " .\n" for r in rows).encode("utf-8"),
    }
    for name, raw in outputs.items():
        (out / name).write_bytes(raw)
    sparql = {"state": "unmeasured", "reason": "rdflib unavailable"}
    if importlib.util.find_spec("rdflib") is not None:
        rdf = ontology.read_graph(out / "statements.nt")
        # Round-trip equality of lexical statements, not only a SELECT count.
        actual = ontology.statements(rdf)
        if {tuple(r[k] for k in ("subject", "predicate", "object")) for r in actual} != {
                tuple(r[k] for k in ("subject", "predicate", "object")) for r in rows}:
            raise ValueError("RDF lexical statements do not round-trip")
        selected = json.loads(graph_query.sparql_select(rdf, SELECT))
        found = [r["activity"]["value"] for r in selected["results"]["bindings"]]
        if found != sorted(iri("node", activity)[1:-1] for activity in views["holdings_contexts"]):
            raise ValueError("SPARQL and ONTO holdings inverse differ")
        sparql = {"state": "passed", "bindings": found}
    return {"graph_sha256": sha(graph_bytes(graph)), "graph_provenance": graph["provenance"],
            "nodes": len(graph["nodes"]), "edges": len(graph["edges"]), "findings": findings,
            "cases": report, "inverse": views, "statements": len(rows),
            "sparql": sparql, "cypher_db": {"state": "unmeasured", "reason": "offline; no DB contacted"},
            "outputs": {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in outputs.items()},
            "provider_sha256": {"evaluate": sha(Path(__file__).read_bytes()),
                "graph_algorithms": sha(Path(graph_algorithms.__file__).read_bytes()),
                "conditions": sha(Path(compare_conditions.__code__.co_filename).read_bytes()),
                "graph_query": sha(Path(graph_query.__file__).read_bytes())}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observation", type=Path)
    parser.add_argument("graph", type=Path)
    parser.add_argument("--mapping", type=Path, default=HERE / "mapping.toon")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    start = time.perf_counter()
    expected = project(args.observation.read_bytes(), args.mapping.read_bytes())
    graph = json.loads(args.graph.read_bytes())
    if args.graph.read_bytes() != graph_bytes(graph):
        raise ValueError("noncanonical graph bytes")
    receipt = run(graph, expected, args.output_dir)
    receipt["elapsed_seconds"] = time.perf_counter() - start
    (args.output_dir / "evaluation.json").write_bytes(graph_bytes(receipt))
    print(json.dumps({"graph_sha256": receipt["graph_sha256"], "statements": receipt["statements"],
                      "sparql": receipt["sparql"], "elapsed_seconds": receipt["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
