#!/usr/bin/env python3
"""Evaluate the pinned MAKIMONO browser recipes as an ontology graph.

MAKIMONO owns the recipe catalog. ONTO owns the typed graph, centrality,
vector neighbors and vocabulary checks. This cycle records one reading of
those recipes: capability, runtime, companion and fallback. Delivery,
license and upstream stay on the recipe. Centrality ranks the graph that
was declared. It is not a usage ranking and not a reason to load a module.
"""

from __future__ import annotations

import argparse, hashlib, json, math, runpy, sys
from pathlib import Path


HERE = Path(__file__).resolve().parent / "makimono-library-ontology"
ROOT = HERE.parents[1]
SCHEMA = "makimono-library-ontology/1"
MAKIMONO_COMMIT = "f305779e602a5d0abc633c24a8de308ec3afb685"
MAKIMONO_BUILD_SHA256 = "1094874985d8e28d8e10a78e11552efa982198afa9150a8db37cbd467645924f"
ONTO_COMMIT = "8a7a2877305d2c0d288da0030e6361c275044459"
ONTO_FILES = {
    "onto.py": "874eb6b5174c8cebde69d83f001ed90458cbaed7e417c39828fc8550a4f45efa",
    "ontolib/graph_algorithms.py": "496042def14f6c4d88d15f9c98d83cd52085ad0a54664de528d543fd37cc243e",
    "ontolib/ontology.py": "30a31fb7e9a580603517fc705ae3443737f0482cd83d869b91c3ba4221282a23",
    "ontolib/knowledgegraph.py": "677470c28178306b30abb13ee9f4a8617e5210a98d4cbad6648b060db7445ef8",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dump_toon(value):
    return runpy.run_path(str(ROOT / "vendor/json_structure.py"))["dump_toon"](value)


def parse_toon(source):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from aoi_paths import parse_toon as read
    return read(source)


def load_onto(onto_root):
    root = Path(onto_root).resolve()
    for relative, digest in ONTO_FILES.items():
        path = root / relative
        require(path.is_file() and sha(path.read_bytes()) == digest, f"ONTO {relative} differs from the pin")
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from onto import Graph
    from ontolib import graph_algorithms, knowledgegraph, ontology
    require(Path(graph_algorithms.__file__).resolve().parent == root / "ontolib", "unexpected ONTO import")
    return Graph, graph_algorithms, knowledgegraph, ontology


def load_catalog(makimono_root):
    root = Path(makimono_root).resolve()
    build = root / "tools/build/browser-modules/build.py"
    require(build.is_file() and sha(build.read_bytes()) == MAKIMONO_BUILD_SHA256,
            "MAKIMONO build.py differs from the pin")
    module = runpy.run_path(str(build))
    catalog = {}
    for name in ("tone", "shiki", "webgpu"):
        catalog[name] = {
            "license": "MIT",
            "upstream": "myon-bioinformatics/MAKIMONO",
            "delivery": "local",
            "route": "esm",
        }
    for name, row in module["ADOPTED"].items():
        origin = row["origin"]
        if row.get("folder"):
            delivery, route = "folder", "asset-only"
        elif row.get("external_execution"):
            delivery, route = "bundle", "esm-job-only"
        elif row.get("runtime_assets"):
            delivery = "native" if row.get("native") else "bundle"
            route = "esm-plus-assets"
        elif row.get("native"):
            delivery, route = "native", "esm"
        else:
            delivery, route = "bundle", "esm"
        catalog[name] = {
            "license": origin["license"],
            "upstream": origin.get("repository") or origin["package"],
            "delivery": delivery,
            "route": route,
        }
    return catalog


def load_mapping():
    document = parse_toon((HERE / "mapping.toon").read_text(encoding="utf-8"))
    require(document["schema"] == "makimono-library-mapping/1", "unknown mapping schema")
    rows = {row["id"]: row for row in document["library"]}
    require(len(rows) == len(document["library"]), "repeated library id")
    return rows


def load_relations():
    """📜 The vocabulary as ONTO's ``violations`` takes it; ontology.toon is the only place it is written."""
    document = parse_toon((HERE / "ontology.toon").read_text(encoding="utf-8"))
    require(document["schema"] == SCHEMA, "unknown ontology schema")
    relations = {row["id"]: ((row["from"],), row["to"]) for row in document["relation"]}
    require({kind for (source,), target in relations.values() for kind in (source, target)} == set(document["kind"]),
            "ontology.toon lists a kind no relation joins, or joins one it does not list")
    return relations


def build_graph(Graph, catalog, mapping):
    require(set(catalog) == set(mapping), "mapping and recipe catalog name different libraries")
    graph = Graph()
    graph.add("makimono", "Scroll")
    nodes = [{"id": "makimono", "type": "Scroll"}]
    edges = []

    def add(nid, kind):
        if nid not in graph.nodes:
            graph.add(nid, kind)
            nodes.append({"id": nid, "type": kind})

    def link(source, relation, target):
        graph.link(source, relation, target)
        edges.append({"source": source, "relation": relation, "target": target})

    for name in sorted(catalog):
        recipe, row = catalog[name], mapping[name]
        add(name, "Library")
        link("makimono", "summons", name)
        for capability in row["capability"]:
            add("capability:" + capability, "Capability")
            link(name, "hasCapability", "capability:" + capability)
        for runtime in row["runtime"]:
            add("runtime:" + runtime, "Runtime")
            link(name, "runsOn", "runtime:" + runtime)
        add("license:" + recipe["license"], "License")
        link(name, "licensedAs", "license:" + recipe["license"])
        add("delivery:" + recipe["delivery"], "Delivery")
        link(name, "deliveredAs", "delivery:" + recipe["delivery"])
        add("upstream:" + recipe["upstream"], "Upstream")
        link(name, "fromUpstream", "upstream:" + recipe["upstream"])
        for companion in row["companion"]:
            require(companion in catalog, f"{name} companion {companion} is not a recipe")
            link(name, "dependsOn", companion)
        for fallback in row["fallback"]:
            add("runtime:" + fallback, "Runtime")
            link(name, "fallsBackTo", "runtime:" + fallback)
    graph.validate()
    payload = {"nodes": nodes, "edges": edges}
    return graph, payload


def attribute_vectors(catalog, mapping):
    capabilities = sorted({item for row in mapping.values() for item in row["capability"]})
    runtimes = sorted({item for row in mapping.values() for item in (*row["runtime"], *row["fallback"])})
    licenses = sorted({row["license"] for row in catalog.values()})
    deliveries = sorted({row["delivery"] for row in catalog.values()})
    axes = ([("capability", name) for name in capabilities]
            + [("runtime", name) for name in runtimes]
            + [("license", name) for name in licenses]
            + [("delivery", name) for name in deliveries])
    vectors = {}
    for name, recipe in catalog.items():
        row = mapping[name]
        flags = {
            ("capability", item) for item in row["capability"]
        } | {
            ("runtime", item) for item in (*row["runtime"], *row["fallback"])
        } | {
            ("license", recipe["license"]),
            ("delivery", recipe["delivery"]),
        }
        vectors[name] = [1.0 if axis in flags else 0.0 for axis in axes]
    return axes, vectors


def library_projection(Graph, mapping):
    graph = Graph()
    names = sorted(mapping)
    for name in names:
        graph.add(name, "Library")
    for index, left in enumerate(names):
        left_caps = set(mapping[left]["capability"])
        for right in names[index + 1:]:
            if left_caps & set(mapping[right]["capability"]):
                graph.link(left, "sharesCapability", right)
                graph.link(right, "sharesCapability", left)
    graph.validate()
    return graph


def rounded(scores):
    return {name: round(value, 6) for name, value in scores.items()}


def evaluate(makimono_root, onto_root):
    Graph, algorithms, knowledgegraph, ontology = load_onto(onto_root)
    catalog = load_catalog(makimono_root)
    mapping = load_mapping()
    graph, payload = build_graph(Graph, catalog, mapping)
    findings = ontology.violations(payload, load_relations())
    require(findings == [], f"ontology violations: {findings}")
    projection = library_projection(Graph, mapping)
    axes, vectors = attribute_vectors(catalog, mapping)
    attribute_neighbors = algorithms.neighbors(vectors, k=3, floor=0.0)
    texts = {
        name: " ".join((name, catalog[name]["upstream"], catalog[name]["license"], catalog[name]["delivery"],
                        *mapping[name]["capability"], *mapping[name]["runtime"], *mapping[name]["fallback"]))
        for name in catalog
    }
    index = knowledgegraph.vector_index(texts)
    embedded = algorithms.fast_random_projection(projection, 8, seed=0)
    embedded_neighbors = algorithms.neighbors(embedded, k=3, floor=0.0)
    full_page = algorithms.pagerank(graph, direction="both")
    require(full_page["converged"], "full-graph PageRank did not converge")
    projection_page = algorithms.pagerank(projection, direction="both")
    require(projection_page["converged"], "projection PageRank did not converge")
    eigen = algorithms.eigenvector_centrality(projection, direction="both")
    require(eigen["converged"], "eigenvector centrality did not converge")
    libraries = sorted(catalog)
    report = {
        "schema": SCHEMA,
        "makimono_commit": MAKIMONO_COMMIT,
        "makimono_build_sha256": MAKIMONO_BUILD_SHA256,
        "onto_commit": ONTO_COMMIT,
        "library_count": len(libraries),
        "node_count": len(payload["nodes"]),
        "edge_count": len(payload["edges"]),
        "ontology_violations": findings,
        "pagerank_sum": round(math.fsum(full_page["scores"].values()), 12),
        "attribute_axes": [f"{kind}:{name}" for kind, name in axes],
        "full_pagerank": algorithms.centrality_ranking(full_page["scores"], limit=8),
        "projection_pagerank": algorithms.centrality_ranking(
            {name: projection_page["scores"][name] for name in libraries}, limit=5),
        "projection_betweenness": algorithms.centrality_ranking(
            algorithms.betweenness_centrality(projection, direction="both"), limit=5),
        "projection_degree": algorithms.centrality_ranking(
            algorithms.degree_centrality(projection, direction="both"), limit=5),
        "projection_eigenvector": algorithms.centrality_ranking(eigen["scores"], limit=5),
        "attribute_neighbors": {name: attribute_neighbors[name] for name in libraries},
        "embedding_neighbors": {name: embedded_neighbors[name] for name in libraries},
        "text_search": {
            query: knowledgegraph.search(index, query, k=5)
            for query in ("webgpu 3d", "audio sample", "wasm inference", "document")
        },
        "scores": {
            "projection_pagerank": rounded({name: projection_page["scores"][name] for name in libraries}),
            "projection_betweenness": rounded(algorithms.betweenness_centrality(projection, direction="both")),
            "full_pagerank_library": rounded({name: full_page["scores"][name] for name in libraries}),
        },
    }
    return report, payload, catalog, mapping


def write_records(out, report, payload):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    graph = {
        "schema": SCHEMA,
        "nodes": payload["nodes"],
        "edges": payload["edges"],
    }
    (out / "graph.toon").write_text(dump_toon(json.loads(json.dumps(graph))), encoding="utf-8")
    (out / "evaluation.toon").write_text(dump_toon(json.loads(json.dumps(report))), encoding="utf-8")
    return report


def check(report, stored):
    require(report["ontology_violations"] == [], "stored evaluation must have no ontology violations")
    require(abs(report["pagerank_sum"] - 1) < 1e-9, "PageRank scores must sum to 1")
    require(report["library_count"] == 67, "pinned catalog must list 67 recipes")
    require(stored["schema"] == SCHEMA, "stored evaluation schema")
    require(stored["library_count"] == report["library_count"], "stored library count")
    require(stored["node_count"] == report["node_count"] and stored["edge_count"] == report["edge_count"],
            "stored graph size")
    require(stored["full_pagerank"] == report["full_pagerank"], "stored full PageRank ranking")
    require(stored["projection_betweenness"] == report["projection_betweenness"], "stored betweenness ranking")
    require(stored["attribute_neighbors"]["three"] == report["attribute_neighbors"]["three"],
            "stored Three.js attribute neighbors")
    require(stored["attribute_neighbors"]["webgpu"] == report["attribute_neighbors"]["webgpu"],
            "stored WebGPU attribute neighbors")
    require(stored["text_search"]["webgpu 3d"] == report["text_search"]["webgpu 3d"], "stored WebGPU text search")
    three = {name for name, _score in report["attribute_neighbors"]["three-webgpu"]}
    require("three" in three or "webgpu" in three, "Three.js WebGPU neighbors should include a 3D or WebGPU recipe")
    print(f"OK libraries={report['library_count']} nodes={report['node_count']} edges={report['edge_count']}")
    print("OK pagerank", report["pagerank_sum"])
    print("OK projection", ", ".join(row["node"] for row in report["projection_pagerank"][:5]))
    print("OK betweenness", ", ".join(row["node"] for row in report["projection_betweenness"][:5]))
    print("OK webgpu-neighbors", report["attribute_neighbors"]["webgpu"])
    print("OK three-webgpu-neighbors", report["attribute_neighbors"]["three-webgpu"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--makimono", type=Path, required=True)
    parser.add_argument("--onto", type=Path, required=True)
    parser.add_argument("--write", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    report, payload, _catalog, _mapping = evaluate(args.makimono, args.onto)
    if args.write:
        write_records(args.write, report, payload)
    if args.check:
        stored = parse_toon((HERE / "evaluation.toon").read_text(encoding="utf-8"))
        graph = parse_toon((HERE / "graph.toon").read_text(encoding="utf-8"))
        require(graph["nodes"] == payload["nodes"] and graph["edges"] == payload["edges"], "stored graph differs")
        check(json.loads(json.dumps(report)), stored)
    elif not args.write:
        json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
