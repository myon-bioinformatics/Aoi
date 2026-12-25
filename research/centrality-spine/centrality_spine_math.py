#!/usr/bin/env python3
"""Rank several existing graphs and keep the reading line apart from paths.

The graphs come from this research tree and, when a checkout is given,
from FluidFullSpeedSimulation circuits. Betweenness and shortest paths
come from ONTO. A cutoff keeps every node tied at that score. The
reading line of the high nodes is not an edge. A path is drawn only
when the two nodes can reach each other. DRAgoWing draws the still
figures. No animation.
"""

from __future__ import annotations

import argparse, sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BRIDGE_NODES = tuple("abcdefghijz")
BRIDGE_EDGES = (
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


def _graph(Graph, nodes, edges):
    graph = Graph()
    for node in nodes:
        graph.add(node, "Concept")
    for left, right in edges:
        graph.link(left, "r", right)
    return graph


def cube_graph():
    faces = ("U", "D", "N", "S", "E", "W")
    opposite = {frozenset(pair) for pair in (("U", "D"), ("N", "S"), ("E", "W"))}
    edges = [
        (left, right)
        for index, left in enumerate(faces)
        for right in faces[index + 1:]
        if frozenset((left, right)) not in opposite
    ]
    return faces, tuple(edges)


def music_graph():
    folder = str(ROOT / "research/music-network")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import music_network_math

    demo = music_network_math.demo_graph()
    ports = {port["id"]: port["endpoint_id"] for port in demo["ports"]}
    nodes = tuple(endpoint["id"] for endpoint in demo["endpoints"])
    edges = tuple((ports[route["from_port"]], ports[route["to_port"]]) for route in demo["routes"])
    return nodes, edges


def _network_graph(name, network):
    return (
        name,
        tuple(network.nodes),
        tuple((link["src"], link["dst"]) for link in network.links),
    )


def ffss_graphs(ffss_root: Path):
    text = str(ffss_root)
    if text not in sys.path:
        sys.path.insert(0, text)
    import ffss

    graphs = []
    for kind in ("money", "gold", "rare-metal"):
        spec = ffss.hub_spec(kind)
        nodes = tuple(tank["name"] for tank in spec["tanks"])
        edges = tuple((link["src"], link["dst"]) for link in spec["links"])
        graphs.append((f"ffss-{kind}", nodes, edges))
    outlets = ffss.OUTLETS
    graphs.extend((
        _network_graph("ffss-circulation", ffss.circulation_network()),
        _network_graph("ffss-still", ffss.still_network(1.0, 1.0)),
        _network_graph("ffss-thermal-coal", ffss.thermal_network("coal")),
        _network_graph("ffss-thermal-lng", ffss.thermal_network("lng")),
        _network_graph("ffss-metal", ffss.metal_network("coal")),
        _network_graph("ffss-steam", ffss.steam_loop_network("coal")),
        _network_graph("ffss-r32", ffss.steam_loop_network("r32")),
        _network_graph("ffss-house", ffss.house_network()),
        _network_graph("ffss-heat-pump", ffss.heat_pump_network()),
        _network_graph("ffss-csf", ffss.csf_network()),
        _network_graph(
            "ffss-outlets",
            ffss.outlet_network(
                [[1.0 / n] * n for n in outlets["counts"]],
                tau=outlets["tau"],
                dt=outlets["dt"],
            ),
        ),
    ))
    return graphs


def catalog(ffss_root: Path | None):
    rows = [
        ("bridge", BRIDGE_NODES, BRIDGE_EDGES),
        ("aoi-cube", *cube_graph()),
        ("aoi-music", *music_graph()),
    ]
    if ffss_root is not None:
        rows.extend(ffss_graphs(ffss_root))
    return rows


def choose_path(algorithms, graph, top):
    chosen = None
    for index, left in enumerate(top):
        for right in top[index + 1:]:
            path = algorithms.shortest_path(graph, left, right, direction="both")
            if path is None:
                continue
            if chosen is None or len(path) > len(chosen):
                chosen = path
    return chosen


def observe(onto_root: Path, ffss_root: Path | None) -> list[dict]:
    Graph, algorithms = load_onto(onto_root)
    observed = []
    for name, nodes, edges in catalog(ffss_root):
        graph = _graph(Graph, nodes, edges)
        between = algorithms.betweenness_centrality(graph, direction="both")
        top_rows = algorithms.centrality_ranking(between, limit=3)
        top = [row["node"] for row in top_rows]
        path = choose_path(algorithms, graph, top)
        edge_set = {frozenset(edge) for edge in edges}
        path_ok = path is None or all(frozenset(pair) in edge_set for pair in zip(path, path[1:]))
        observed.append({
            "name": name,
            "nodes": list(nodes),
            "edges": [list(edge) for edge in edges],
            "top": top,
            "path": path,
            "path_ok": path_ok,
            "tied_cutoff": len(top_rows) > 3,
        })
    return observed


def write_figures(rows: list[dict], out_dir: Path) -> None:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from dragowing.dragowing import figure_svg, graph_figure

    out_dir.mkdir(parents=True, exist_ok=True)
    for row in rows:
        rank = graph_figure(
            row["nodes"],
            row["edges"],
            spine=row["top"],
            labels="spine",
            title=f"{row['name']} の上位",
        )
        (out_dir / f"{row['name']}-rank.svg").write_bytes(figure_svg(rank))
        if row["path"] is not None:
            route = graph_figure(
                row["nodes"],
                row["edges"],
                spine=row["path"],
                labels="spine",
                title=f"{row['name']} の最短経路",
            )
            (out_dir / f"{row['name']}-path.svg").write_bytes(figure_svg(route))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--onto", type=Path, required=True)
    parser.add_argument("--ffss", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--figures", type=Path)
    args = parser.parse_args(argv)
    if not (args.onto / "ontolib" / "graph_algorithms.py").is_file():
        print("ONTO graph algorithms are missing", file=sys.stderr)
        return 1
    if args.ffss is not None and not (args.ffss / "ffss.py").is_file():
        print("FFSS checkout is missing", file=sys.stderr)
        return 1
    rows = observe(args.onto, args.ffss)
    failed = []
    expected = {
        "bridge": (["c", "a", "d"], ["a", "c", "d"]),
        "aoi-cube": (["D", "E", "N", "S", "U", "W"], ["D", "N", "U"]),
        "aoi-music": (["hw", "pad", "part", "tone", "track"], ["hw", "pad"]),
        "ffss-money": (
            ["town", "central-bank", "bank-a", "bank-b", "bank-c"],
            ["bank-a", "central-bank", "bank-b"],
        ),
        "ffss-gold": (
            ["town", "vault", "bank-a", "bank-b", "bank-c"],
            ["bank-a", "vault", "bank-b"],
        ),
        "ffss-rare-metal": (
            ["market", "mine", "maker-a"],
            ["market", "maker-a", "refiner-a", "mine"],
        ),
        "ffss-circulation": (
            ["artery", "vein", "heart", "lung"],
            ["artery", "brain", "vein"],
        ),
        "ffss-still": (["pot", "receiver"], ["pot", "receiver"]),
        "ffss-thermal-coal": (
            ["steam", "boiler", "aux", "fuel", "grid", "sea", "stack"],
            ["aux", "steam", "boiler", "fuel"],
        ),
        "ffss-thermal-lng": (["steam", "gt", "hrsg"], ["steam", "hrsg", "gt"]),
        "ffss-metal": (
            ["air", "burner", "off-48h", "off-8h"],
            ["air", "off-8h", "burner"],
        ),
        "ffss-steam": (["feed", "furnace", "boiler"], ["feed", "boiler", "furnace"]),
        "ffss-r32": (
            ["compressor", "condenser", "evaporator"],
            ["compressor", "condenser"],
        ),
        "ffss-house": (
            ["heat", "outdoor", "room+2", "room-15"],
            ["heat", "room+2", "outdoor"],
        ),
        "ffss-heat-pump": (
            ["compressor", "condenser", "evaporator"],
            ["condenser", "compressor", "evaporator"],
        ),
        "ffss-csf": (
            ["blood", "subarachnoid-1", "ventricles-1"],
            ["blood", "subarachnoid-1"],
        ),
        "ffss-outlets": (["pool-5", "pool-4", "pool-3"], None),
    }
    if args.ffss is None:
        expected = {name: value for name, value in expected.items() if not name.startswith("ffss-")}
    if [row["name"] for row in rows] != list(expected):
        failed.append("CS0")
        print("FAIL CS0 graph count")
    else:
        print(f"OK CS0 graphs={len(rows)}")
    for row in rows:
        want_top, want_path = expected.get(row["name"], (None, None))
        ok = row["top"] == want_top and row["path"] == want_path and row["path_ok"]
        print(f"{'OK' if ok else 'FAIL'} {row['name']} top={','.join(row['top'])} path={','.join(row['path'] or [])}")
        if not ok:
            failed.append(row["name"])
    if args.figures is not None:
        write_figures(rows, args.figures)
        drawn = all((args.figures / f"{row['name']}-rank.svg").is_file() for row in rows)
        print(f"{'OK' if drawn else 'FAIL'} CS7 figures written")
        if not drawn:
            failed.append("CS7")
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
