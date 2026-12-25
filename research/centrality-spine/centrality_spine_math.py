#!/usr/bin/env python3
"""Judge a model graph's centrality ranking and the paths between high nodes.

The graph is a model, not an operational network. Two triangles meet at a
bridge, a hub holds three leaves, and one node stands alone. Betweenness
and degree come from ONTO. The high betweenness nodes are kept with their
ties, then placed on a reading line. That line is not an edge. The path
between two high nodes is the shortest path in the model, and one of
those paths uses an intermediate node. Degree leaders and betweenness
leaders differ. DRAgoWing draws the two still figures. No animation.
"""

from __future__ import annotations

import argparse, sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
NODES = tuple("abcdefghijz")
EDGES = (
    ("a", "b"), ("b", "c"), ("c", "a"),
    ("c", "d"), ("d", "e"),
    ("e", "f"), ("f", "g"), ("g", "e"),
    ("h", "a"), ("h", "i"), ("h", "j"),
)


def load_onto(onto_root: Path):
    text = str(onto_root)
    if text not in sys.path:
        sys.path.insert(0, text)
    from onto import Graph
    from ontolib import graph_algorithms
    return Graph, graph_algorithms


def model_graph(onto_root: Path):
    Graph, algorithms = load_onto(onto_root)
    graph = Graph()
    for node in NODES:
        graph.add(node, "Concept")
    for left, right in EDGES:
        graph.link(left, "r", right)
    return graph, algorithms


def unit_row(onto_root: Path) -> dict[str, float]:
    graph, algorithms = model_graph(onto_root)
    between = algorithms.betweenness_centrality(graph, direction="both")
    degree = algorithms.degree_centrality(graph, direction="both")
    ranked = algorithms.centrality_ranking(between)
    top = algorithms.centrality_ranking(between, limit=3)
    degree_top = algorithms.centrality_ranking(degree, limit=1)
    names = [row["node"] for row in top]
    path = algorithms.shortest_path(graph, "a", "d", direction="both")
    edge_set = {frozenset(edge) for edge in EDGES}
    path_error = 0.0
    if path != ["a", "c", "d"]:
        path_error = 1.0
    elif any(frozenset(pair) not in edge_set for pair in zip(path, path[1:])):
        path_error = 1.0
    invented = 0.0 if frozenset(("a", "d")) not in edge_set else 1.0
    tie_error = 0.0 if len(top) == 3 and top[1]["rank"] == top[2]["rank"] else 1.0
    order_error = 0.0 if names == ["c", "a", "d"] else 1.0
    leader_error = 0.0 if len(degree_top) > 1 and names[0] == "c" else 1.0
    isolated_error = 0.0 if between.get("z") == 0 and any(row["node"] == "z" for row in ranked) else 1.0
    return {
        "order_error": order_error,
        "tie_error": tie_error,
        "path_error": path_error,
        "invented_error": invented,
        "leader_error": leader_error,
        "isolated_error": isolated_error,
        "top": names,
        "path": path,
    }


CHECKS = (
    ("CS1", "order_error", 1e-12),
    ("CS2", "tie_error", 1e-12),
    ("CS3", "path_error", 1e-12),
    ("CS4", "invented_error", 1e-12),
    ("CS5", "leader_error", 1e-12),
    ("CS6", "isolated_error", 1e-12),
)


def write_figures(onto_root: Path, out_dir: Path) -> None:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from dragowing.dragowing import figure_svg, graph_figure

    graph, algorithms = model_graph(onto_root)
    between = algorithms.betweenness_centrality(graph, direction="both")
    top = [row["node"] for row in algorithms.centrality_ranking(between, limit=3)]
    path = algorithms.shortest_path(graph, "a", "d", direction="both")
    edges = [list(edge) for edge in EDGES]
    rank = graph_figure(
        list(NODES),
        edges,
        spine=top,
        labels="spine",
        title="媒介中心性の上位",
    )
    route = graph_figure(
        list(NODES),
        edges,
        spine=path,
        labels="spine",
        title="上位ノード間の最短経路",
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rank-spine.svg").write_bytes(figure_svg(rank))
    (out_dir / "shortest-path.svg").write_bytes(figure_svg(route))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--onto", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--figures", type=Path)
    args = parser.parse_args(argv)
    if not (args.onto / "ontolib" / "graph_algorithms.py").is_file():
        print("ONTO graph algorithms are missing", file=sys.stderr)
        return 1
    row = unit_row(args.onto)
    failed = []
    for pid, column, limit in CHECKS:
        value = row[column]
        ok = value < limit
        print(f"{'OK' if ok else 'FAIL'} {pid} {column}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    print("top", ",".join(row["top"]), "path", ",".join(row["path"] or []))
    if args.figures is not None:
        write_figures(args.onto, args.figures)
        rank_svg = (args.figures / "rank-spine.svg").read_text(encoding="utf-8")
        path_svg = (args.figures / "shortest-path.svg").read_text(encoding="utf-8")
        drawn = "c" in rank_svg and "a" in path_svg and "d" in path_svg
        print(f"{'OK' if drawn else 'FAIL'} CS7 figures written")
        if not drawn:
            failed.append("CS7")
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
