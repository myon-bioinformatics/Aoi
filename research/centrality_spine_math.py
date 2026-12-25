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

import argparse, math, sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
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
    folder = str(ROOT / "research")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import music_network_math

    demo = music_network_math.demo_graph()
    ports = {port["id"]: port["endpoint_id"] for port in demo["ports"]}
    nodes = tuple(endpoint["id"] for endpoint in demo["endpoints"])
    edges = tuple((ports[route["from_port"]], ports[route["to_port"]]) for route in demo["routes"])
    return nodes, edges


def kirchhoff_ladder_graph():
    # Names from research/kirchhoff-linear: Vs -- R1 -- n1 -- R2 -- gnd, load R3 at n1.
    return ("vs", "n1", "gnd"), (("vs", "n1"), ("n1", "gnd"))


def kirchhoff_wheatstone_graph():
    # Names from the same package: va and vb are the two divider midpoints.
    return ("vs", "va", "vb", "gnd"), (("vs", "va"), ("va", "gnd"), ("vs", "vb"), ("vb", "gnd"))


def kirchhoff_opamp_graph():
    # Names from the same package: Vin, the divider node Vn, and Vout.
    return ("vin", "vn", "vout"), (("vin", "vn"), ("vn", "vout"))


def food_graph_all():
    folder = str(ROOT / "research")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import nutrition_graph
    from graph_export import make_graph

    graph = make_graph(nutrition_graph.load_dataset())
    nodes = tuple(node["id"] for node in graph["nodes"])
    edges = tuple((edge["source"], edge["target"]) for edge in graph["edges"])
    return nodes, edges


def food_graph(code="11288"):
    folder = str(ROOT / "research")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import nutrition_graph
    from graph_export import make_graph

    dataset = nutrition_graph.load_dataset()
    comparison = nutrition_graph.closest(dataset, code)
    ids = {row["id"] for row in [comparison["target"], *comparison["results"]]}
    neighborhood = dict(dataset, foods=[food for food in dataset["foods"] if food["id"] in ids])
    graph = make_graph(neighborhood, comparisons=[comparison])
    nodes = tuple(node["id"] for node in graph["nodes"])
    edges = tuple((edge["source"], edge["target"]) for edge in graph["edges"])
    return nodes, edges


def music_ontology_graph():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from aoi_paths import parse_toon

    document = parse_toon((ROOT / "research/music-network/ontology.toon").read_text(encoding="utf-8"))
    nodes = tuple(kind["id"] for kind in document["kind"])
    edges = tuple((row["from"], row["to"]) for row in document["relation"])
    return nodes, edges


def akita_fixture_graph():
    import hashlib
    import importlib.util
    import json

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from aoi_paths import parse_toon

    case = ROOT / "research/akita-library-ontology"
    mapping_bytes = (case / "mapping.toon").read_bytes()
    declared = parse_toon(mapping_bytes)
    source_sha = hashlib.sha256(b"synthetic source").hexdigest()
    url = "https://example.invalid/synthetic"
    size = max(
        [i for spec in declared["contexts"].values() for i in spec["rows"]]
        + [i for spec in declared["resources"].values() for i in spec["evidence"]]
    )
    rows = [
        {
            "kind": "text", "tag": "p", "node": i, "text": f"synthetic {i}", "ordinal": i,
            "section": "outside", "subsection": None, "source_sha256": source_sha,
            "source_url": url, "key": f"{source_sha}:{i:06d}",
        }
        for i in range(size + 1)
    ]
    for spec in declared["contexts"].values():
        rows[spec["heading"]].update(tag="h3", section=spec["section"], text=spec["name"])
        for i in spec["rows"]:
            rows[i].update(tag="li", section=spec["section"], subsection=spec["name"])
    selected = mapping_bytes.replace(declared["source_sha256"].encode(), source_sha.encode())
    selected = selected.replace(declared["source_url"].encode(), url.encode())
    selected = selected.replace(declared["source_scope"].encode(), b"synthetic CI observation")
    payload = b"".join((json.dumps(row, ensure_ascii=False) + "\n").encode() for row in rows)
    mapping = selected.replace(
        declared["observation_sha256"].encode(),
        hashlib.sha256(payload).hexdigest().encode(),
    )
    spec = importlib.util.spec_from_file_location("akita_library_project", ROOT / "research/project.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    graph = module.project(payload, mapping)
    nodes = tuple(node["id"] for node in graph["nodes"])
    edges = tuple((edge["source"], edge["target"]) for edge in graph["edges"])
    return nodes, edges


def tetromino_graph(name):
    folder = str(ROOT / "research")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import tetromino_group_math

    cells = tetromino_group_math.SHAPES[name]
    nodes = tuple(f"{x},{y}" for x, y in sorted(cells))
    edges = []
    for x, y in sorted(cells):
        for dx, dy in ((1, 0), (0, 1)):
            if (x + dx, y + dy) in cells:
                edges.append((f"{x},{y}", f"{x + dx},{y + dy}"))
    return nodes, tuple(edges)


def walk_graph(span=1):
    # Bounded window of the integer lattice used by random-walk-recurrence.
    nodes = tuple(f"{x},{y}" for y in range(-span, span + 1) for x in range(-span, span + 1))
    edges = []
    for x in range(-span, span + 1):
        for y in range(-span, span + 1):
            if x < span:
                edges.extend(((f"{x},{y}", f"{x + 1},{y}"), (f"{x + 1},{y}", f"{x},{y}")))
            if y < span:
                edges.extend(((f"{x},{y}", f"{x},{y + 1}"), (f"{x},{y + 1}", f"{x},{y}")))
    return nodes, tuple(edges)


def mlp_graph():
    # Layer sizes from research/neural-architectures unit_row: 3 inputs, 2 hidden, 1 output.
    inputs = ("x0", "x1", "x2")
    hidden = ("h0", "h1")
    edges = tuple((src, dst) for src in inputs for dst in hidden) + tuple((src, "z") for src in hidden)
    return inputs + hidden + ("z",), edges


def red_blue_graph():
    # Showcase size from research/red-blue-matching: every red point may pair with every blue point.
    red = tuple(f"red:{i}" for i in range(6))
    blue = tuple(f"blue:{i}" for i in range(6))
    edges = tuple((left, right) for left in red for right in blue)
    return red + blue, edges


def _packet_graph(name, nodes, edges):
    return (name, tuple(nodes), tuple(edges))


def offline_ffss_graphs(ffss):
    def net(network):
        return tuple(network.nodes), tuple((link["src"], link["dst"]) for link in network.links)

    coal = net(ffss.thermal_network("coal", willans=True))
    lng = net(ffss.thermal_network("lng", willans=True))
    return [
        ("ffss-willans-coal", *coal),
        ("ffss-willans-lng", *lng),
        _packet_graph("ffss-predator", ("prey", "predator"), (("prey", "predator"), ("predator", "prey"))),
        _packet_graph("ffss-compete", ("n1", "n2"), (("n1", "n2"), ("n2", "n1"))),
        _packet_graph("ffss-toggle", ("u", "v"), (("u", "v"), ("v", "u"))),
        _packet_graph(
            "ffss-pk",
            ("central", "peripheral", "eliminated"),
            (("central", "peripheral"), ("peripheral", "central"), ("central", "eliminated")),
        ),
        _packet_graph("ffss-bateman", ("A", "B", "C"), (("A", "B"), ("B", "C"))),
        _packet_graph("ffss-consecutive", ("A", "B", "C"), (("A", "B"), ("B", "C"))),
        _packet_graph("ffss-reversible", ("A", "B"), (("A", "B"), ("B", "A"))),
        _packet_graph("ffss-thermal2", ("body1", "body2"), (("body1", "body2"), ("body2", "body1"))),
        _packet_graph("ffss-gene", ("mrna", "protein"), (("mrna", "protein"),)),
        _packet_graph(
            "ffss-nephron",
            ("plasma", "medulla", "urine"),
            (("plasma", "medulla"), ("medulla", "plasma"), ("plasma", "urine")),
        ),
        _packet_graph("ffss-chemostat", ("feed", "substrate", "biomass"), (("feed", "substrate"), ("substrate", "biomass"))),
        _packet_graph(
            "ffss-brusselator",
            ("A", "B", "X", "Y"),
            (("A", "X"), ("B", "Y"), ("X", "Y"), ("Y", "X")),
        ),
        _packet_graph("ffss-facilitated", ("outside", "inside"), (("outside", "inside"), ("inside", "outside"))),
        _packet_graph("ffss-henry", ("gas", "liquid"), (("gas", "liquid"), ("liquid", "gas"))),
        _packet_graph("ffss-donnan", ("outside", "inside"), (("outside", "inside"), ("inside", "outside"))),
        _packet_graph("ffss-immune", ("effector", "cytokine"), (("effector", "cytokine"), ("cytokine", "effector"))),
        _packet_graph(
            "ffss-wheatstone-bridge",
            ("vs", "va", "vb", "gnd"),
            (("vs", "va"), ("va", "gnd"), ("vs", "vb"), ("vb", "gnd"), ("va", "vb")),
        ),
        *remaining_ffss_graphs(ffss),
        _packet_graph('ffss-oldham', ('input', 'mid', 'output'), (('input', 'mid'), ('mid', 'input'), ('mid', 'output'), ('output', 'mid'))),
        _packet_graph('ffss-hoeken', ('A', 'B', 'P', 'C', 'D'), (('A', 'B'), ('B', 'A'), ('B', 'P'), ('P', 'B'), ('P', 'C'), ('C', 'P'), ('C', 'D'), ('D', 'C'), ('D', 'A'), ('A', 'D'))),
        _packet_graph('ffss-cardan', ('ring', 'pinion', 'rim'), (('ring', 'pinion'), ('pinion', 'ring'), ('pinion', 'rim'), ('rim', 'pinion'))),
        _packet_graph('ffss-scissor', ('base', 'stage:0', 'stage:1', 'platform'), (('base', 'stage:0'), ('stage:0', 'base'), ('stage:0', 'stage:1'), ('stage:1', 'stage:0'), ('stage:1', 'platform'), ('platform', 'stage:1'))),
        _packet_graph('ffss-allele', ('AA', 'AB', 'BB'), (('AA', 'AB'), ('AB', 'AA'), ('AB', 'BB'), ('BB', 'AB'))),
        _packet_graph('ffss-belt', ('magazine', 'belt', 'shot'), (('magazine', 'belt'), ('belt', 'shot'))),
        _packet_graph('ffss-typewriter', ('magazine', 'tile', 'board'), (('magazine', 'tile'), ('tile', 'board'))),
        _packet_graph('ffss-lif', ('input', 'membrane', 'spike'), (('input', 'membrane'), ('membrane', 'spike'))),
        _packet_graph('ffss-chain', ('air', 'links', 'scale'), (('air', 'links'), ('links', 'scale'))),
        _packet_graph('ffss-rectifier', ('vin', 'diodes', 'vout'), (('vin', 'diodes'), ('diodes', 'vout'))),
        _packet_graph('ffss-lattice', ('-1,-1', '0,-1', '1,-1', '-1,0', '0,0', '1,0', '-1,1', '0,1', '1,1'), (('-1,-1', '0,-1'), ('0,-1', '-1,-1'), ('-1,-1', '-1,0'), ('-1,0', '-1,-1'), ('-1,0', '0,0'), ('0,0', '-1,0'), ('-1,0', '-1,1'), ('-1,1', '-1,0'), ('-1,1', '0,1'), ('0,1', '-1,1'), ('0,-1', '1,-1'), ('1,-1', '0,-1'), ('0,-1', '0,0'), ('0,0', '0,-1'), ('0,0', '1,0'), ('1,0', '0,0'), ('0,0', '0,1'), ('0,1', '0,0'), ('0,1', '1,1'), ('1,1', '0,1'), ('1,-1', '1,0'), ('1,0', '1,-1'), ('1,0', '1,1'), ('1,1', '1,0'))),
        _packet_graph('ffss-logistic', ('population',), (('population', 'population'),)),
        _packet_graph('ffss-bounce', ('height', 'velocity'), (('height', 'velocity'), ('velocity', 'height'))),
        _packet_graph('ffss-pendulum', ('theta', 'omega'), (('theta', 'omega'), ('omega', 'theta'))),
        _packet_graph('ffss-van-der-pol', ('x', 'v'), (('v', 'x'), ('x', 'v'), ('v', 'v'))),
        _packet_graph('ffss-driven-oscillator', ('t', 'x', 'v'), (('v', 'x'), ('x', 'v'), ('v', 'v'), ('t', 'v'))),
        _packet_graph('ffss-cart-pendulum', ('x', 'vx', 'theta', 'omega'), (('vx', 'x'), ('theta', 'vx'), ('omega', 'vx'), ('omega', 'theta'), ('theta', 'omega'), ('omega', 'omega'))),
        _packet_graph('ffss-charged-particle', ('x', 'y', 'z', 'vx', 'vy', 'vz'), (('vx', 'x'), ('vy', 'y'), ('vz', 'z'), ('vy', 'vx'), ('vx', 'vy'), ('vy', 'vz'))),
        _packet_graph('ffss-coriolis', ('x', 'y', 'vx', 'vy'), (('vx', 'x'), ('vy', 'y'), ('vy', 'vx'), ('vx', 'vy'))),
        _packet_graph('ffss-kepler', ('x', 'y', 'vx', 'vy'), (('vx', 'x'), ('vy', 'y'), ('x', 'vx'), ('y', 'vx'), ('x', 'vy'), ('y', 'vy'))),
        _packet_graph('ffss-rocket', ('t', 'height', 'velocity', 'mass'), (('velocity', 'height'), ('t', 'velocity'), ('mass', 'velocity'), ('t', 'mass'))),
        _packet_graph('ffss-projectile', ('x', 'y', 'vx', 'vy'), (('vx', 'x'), ('vy', 'y'), ('vx', 'vx'), ('vy', 'vy'))),
        _packet_graph('ffss-spin', ('mx', 'my', 'mz'), (('mx', 'my'), ('my', 'mx'), ('my', 'mz'), ('mz', 'my'), ('mz', 'mx'), ('mx', 'mz'))),
        _packet_graph('ffss-foucault', ('x', 'y', 'vx', 'vy'), (('vx', 'x'), ('vy', 'y'), ('x', 'vx'), ('vy', 'vx'), ('y', 'vy'), ('vx', 'vy'))),
        _packet_graph('ffss-geostrophic', ('u', 'v'), (('u', 'v'), ('v', 'u'))),
        _packet_graph('ffss-atmosphere', ('altitude', 'pressure', 'column'), (('altitude', 'pressure'), ('pressure', 'pressure'), ('altitude', 'column'), ('pressure', 'column'))),
        _packet_graph('ffss-hall', ('hall',), (('hall', 'hall'),)),
        _packet_graph('ffss-hawk-dove', ('hawk', 'dove'), (('hawk', 'dove'), ('dove', 'hawk'), ('hawk', 'hawk'))),
        _packet_graph('ffss-isostatic', ('depression', 'uplift'), (('depression', 'uplift'), ('uplift', 'depression'), ('depression', 'depression'))),
        _packet_graph('ffss-centrifuge', ('radius',), (('radius', 'radius'),)),
        _packet_graph('ffss-osmosis', ('height',), (('height', 'height'),)),
        _packet_graph('ffss-stokes', ('distance', 'velocity'), (('velocity', 'distance'), ('velocity', 'velocity'))),
        _packet_graph('ffss-rotor-drag', ('omega',), (('omega', 'omega'),)),
        _packet_graph('ffss-torsion', ('theta', 'omega'), (('omega', 'theta'), ('theta', 'omega'), ('omega', 'omega'))),
        _packet_graph('ffss-plasma', ('x', 'v'), (('x', 'v'), ('v', 'x'))),
        _packet_graph('ffss-mirror', ('z', 'vz'), (('z', 'vz'), ('vz', 'z'))),
        _packet_graph('ffss-piston', ('x', 'v'), (('x', 'v'), ('v', 'x'))),
        _packet_graph('ffss-dielectric-slab', ('x', 'v'), (('x', 'v'), ('v', 'x'))),
        _packet_graph('ffss-eddy-brake', ('x', 'v'), (('v', 'x'), ('x', 'v'), ('v', 'v'))),
        _packet_graph('ffss-joint', ('angle', 'speed'), (('speed', 'angle'), ('angle', 'speed'), ('speed', 'speed'))),
        _packet_graph('ffss-photoelectric', ('x', 'v'), (('v', 'x'),)),
        _packet_graph('ffss-rolling', ('distance', 'speed', 'spin'), (('speed', 'distance'), ('speed', 'spin'))),
        _packet_graph('ffss-rutherford', ('x', 'y', 'vx', 'vy'), (('vx', 'x'), ('vy', 'y'), ('x', 'vx'), ('y', 'vx'), ('x', 'vy'), ('y', 'vy'))),
        _packet_graph('ffss-tennis', ('w1', 'w2', 'w3'), (('w1', 'w2'), ('w2', 'w1'), ('w2', 'w3'), ('w3', 'w2'), ('w3', 'w1'), ('w1', 'w3'))),
        _packet_graph('ffss-elastic-wall', ('x-small', 'x-big', 'v-small', 'v-big'), (('v-small', 'x-small'), ('v-big', 'x-big'), ('x-small', 'x-big'), ('x-big', 'x-small'), ('v-small', 'v-big'), ('v-big', 'v-small'))),
        _packet_graph('ffss-afir', ('x',), (('x', 'x'),)),
        _packet_graph('ffss-disk-bowl', ('x', 'phi', 'xd', 'pd'), (('xd', 'x'), ('pd', 'phi'), ('x', 'xd'), ('phi', 'xd'), ('pd', 'xd'), ('phi', 'pd'), ('xd', 'pd'))),
        _packet_graph('ffss-adiabatic-piston', ('x', 'v'), (('x', 'v'), ('v', 'x'))),
        _packet_graph('ffss-apollonius', ('focus-a', 'focus-b', 'circle'), (('focus-a', 'circle'), ('circle', 'focus-a'), ('focus-b', 'circle'), ('circle', 'focus-b'), ('focus-a', 'focus-b'), ('focus-b', 'focus-a'))),
        _packet_graph('ffss-bragg', ('source', 'planes', 'detector'), (('source', 'planes'), ('planes', 'detector'))),
        _packet_graph('ffss-concentration', ('solute', 'solvent', 'solution'), (('solute', 'solution'), ('solvent', 'solution'))),
        _packet_graph('ffss-breakdown', ('anode', 'gap', 'cathode'), (('anode', 'gap'), ('gap', 'cathode'))),
        _packet_graph('ffss-doppler', ('source', 'wavefront', 'observer'), (('source', 'wavefront'), ('wavefront', 'observer'))),
        _packet_graph('ffss-double-slit', ('source', 'slit-a', 'slit-b', 'screen'), (('source', 'slit-a'), ('source', 'slit-b'), ('slit-a', 'screen'), ('slit-b', 'screen'))),
        _packet_graph('ffss-einstein', ('clock', 'observer', 'horizon', 'shadow'), (('clock', 'observer'), ('horizon', 'shadow'))),
        _packet_graph('ffss-epicycle', ('deferent', 'epicycle', 'mars'), (('deferent', 'epicycle'), ('epicycle', 'mars'))),
        _packet_graph('ffss-etch', ('dial-x', 'stylus', 'dial-y'), (('dial-x', 'stylus'), ('stylus', 'dial-x'), ('dial-y', 'stylus'), ('stylus', 'dial-y'))),
        _packet_graph('ffss-faraday', ('magnet', 'coil', 'current'), (('magnet', 'coil'), ('coil', 'current'))),
        _packet_graph('ffss-fermat', ('source', 'interface', 'observer'), (('source', 'interface'), ('interface', 'observer'))),
        _packet_graph('ffss-wave-return', ('outward', 'jolt', 'refocus'), (('outward', 'jolt'), ('jolt', 'refocus'))),
        _packet_graph('ffss-salt-crystal', ('brine', 'crystal', 'cube'), (('brine', 'crystal'), ('crystal', 'cube'))),
        _packet_graph('ffss-tear', ('tool', 'crack'), (('tool', 'crack'),)),
        _packet_graph('ffss-snap', ('relaxing', 'released'), (('relaxing', 'released'),)),
        _packet_graph('ffss-fourier-square', ('mode-1', 'mode-3', 'square'), (('mode-1', 'square'), ('mode-3', 'square'))),
        _packet_graph('ffss-fresnel', ('source', 'edge', 'screen'), (('source', 'edge'), ('edge', 'screen'))),
        _packet_graph('ffss-gamma', ('integrand', 'panels', 'value'), (('integrand', 'panels'), ('panels', 'value'))),
        _packet_graph('ffss-golden-spiral', ('seed', 'turn', 'radius'), (('seed', 'turn'), ('turn', 'radius'))),
        _packet_graph('ffss-gorkov', ('wave', 'trap', 'particle'), (('wave', 'trap'), ('trap', 'particle'))),
        _packet_graph('ffss-harmonic', ('tone-a', 'tone-b', 'sum'), (('tone-a', 'sum'), ('tone-b', 'sum'))),
        _packet_graph('ffss-hydrogen', ('nucleus', 'orbital'), (('nucleus', 'orbital'),)),
        _packet_graph('ffss-jacobian', ('start', 'iterate', 'minimum'), (('start', 'iterate'), ('iterate', 'minimum'))),
        _packet_graph('ffss-klein-gordon', ('packet', 'medium'), (('packet', 'medium'), ('medium', 'packet'))),
        _packet_graph('ffss-maxwell', ('source', 'e-field', 'b-field', 'observer'), (('source', 'e-field'), ('source', 'b-field'), ('e-field', 'b-field'), ('e-field', 'observer'), ('b-field', 'observer'))),
        _packet_graph('ffss-auxetic', ('lattice', 'load'), (('lattice', 'load'), ('load', 'lattice'))),
        _packet_graph('ffss-pickup', ('bed', 'wake', 'tailgate'), (('bed', 'wake'), ('wake', 'tailgate'))),
        _packet_graph('ffss-radar', ('transmitter', 'target', 'echo'), (('transmitter', 'target'), ('target', 'echo'))),
        _packet_graph('ffss-residue', ('contour', 'pole'), (('contour', 'pole'),)),
        _packet_graph('ffss-rigid-body', ('body', 'force', 'torque'), (('force', 'body'), ('torque', 'body'))),
        _packet_graph('ffss-schrodinger', ('psi:0', 'psi:1', 'psi:2', 'psi:3', 'psi:4'), (('psi:0', 'psi:1'), ('psi:1', 'psi:0'), ('psi:1', 'psi:2'), ('psi:2', 'psi:1'), ('psi:2', 'psi:3'), ('psi:3', 'psi:2'), ('psi:3', 'psi:4'), ('psi:4', 'psi:3'))),
        _packet_graph('ffss-single-slit', ('source', 'slit', 'screen'), (('source', 'slit'), ('slit', 'screen'))),
        _packet_graph('ffss-sphere-area', ('pole', 'patch', 'sphere'), (('pole', 'patch'), ('patch', 'sphere'))),
        _packet_graph('ffss-swing-pump', ('handle', 'pump', 'tank'), (('handle', 'pump'), ('pump', 'tank'))),
        _packet_graph('ffss-symbolic-wave', ('wavelength', 'wave-number', 'phase'), (('wavelength', 'wave-number'), ('wave-number', 'phase'))),
        _packet_graph('ffss-higgs', ('minus-vev', 'origin', 'plus-vev'), (('minus-vev', 'origin'), ('origin', 'plus-vev'))),
        _packet_graph('ffss-taut-string', ('left', 'ball', 'right'), (('left', 'ball'), ('ball', 'left'), ('ball', 'right'), ('right', 'ball'))),
        _packet_graph('ffss-tetris', ('board', 'piece'), (('piece', 'board'),)),
        _packet_graph('ffss-ultracentrifuge', ('axis', 'particle', 'wall'), (('axis', 'particle'), ('particle', 'wall'))),
        _packet_graph('ffss-unit-circle', ('angle', 'cosine', 'sine'), (('angle', 'cosine'), ('angle', 'sine'))),
        _packet_graph('ffss-van-der-waals', ('piston', 'gas'), (('piston', 'gas'), ('gas', 'piston'))),
        _packet_graph('ffss-vicsek', ('particle', 'neighbors'), (('particle', 'neighbors'), ('neighbors', 'particle'))),
        _packet_graph('ffss-watt', ('coil', 'weight', 'current'), (('current', 'coil'), ('coil', 'weight'))),
        _packet_graph('ffss-stokes-rim', ('rim', 'field'), (('rim', 'field'),)),
        _packet_graph('ffss-gauss', ('volume', 'boundary'), (('volume', 'boundary'),)),
        _packet_graph('ffss-laplace', ('line', 'integral'), (('line', 'integral'),)),
        _packet_graph('ffss-triangle-wave', ('harmonic', 'triangle'), (('harmonic', 'triangle'),)),
        _packet_graph('ffss-guide-vanes', ('vanes', 'runner'), (('vanes', 'runner'),)),
        _packet_graph('ffss-root-chamber', ('root', 'chamber'), (('root', 'chamber'),)),
        _packet_graph('ffss-flux', ('loop', 'flux'), (('loop', 'flux'),)),
        _packet_graph('ffss-light-bend', ('mass', 'ray'), (('mass', 'ray'),)),
        _packet_graph('ffss-cam-train', ('ring', 'cam'), (('ring', 'cam'),)),
        _packet_graph('ffss-quintic', ('start', 'mid', 'end'), (('start', 'mid'), ('mid', 'end'))),
        _packet_graph('ffss-softmax', ('logit', 'probability'), (('logit', 'probability'),)),
        _packet_graph('ffss-attention', ('query', 'key', 'value'), (('query', 'key'), ('key', 'value'))),
        _packet_graph('ffss-synapse', ('pre', 'synapse', 'post'), (('pre', 'synapse'), ('synapse', 'post'))),
        _packet_graph('ffss-boot', ('power', 'cpu', 'memory', 'desktop'), (('power', 'cpu'), ('cpu', 'memory'), ('memory', 'desktop'))),
        _packet_graph('ffss-line-hop', ('phone', 'wifi', 'fiber', 'server', 'screen'), (('phone', 'wifi'), ('wifi', 'fiber'), ('fiber', 'server'), ('server', 'screen'))),
        _packet_graph('ffss-ic-card', ('approach', 'flux', 'gate', 'fare'), (('approach', 'flux'), ('flux', 'gate'), ('gate', 'fare'))),
        _packet_graph('ffss-stave-frame', ('stone', 'beam', 'post'), (('stone', 'beam'), ('beam', 'post'))),
        _packet_graph('ffss-stave-wall', ('board', 'seam', 'scale'), (('board', 'seam'), ('scale', 'seam'))),
        _packet_graph('ffss-stave-roof', ('snow', 'pitch', 'friction'), (('snow', 'pitch'), ('pitch', 'friction'))),
    ]


def _chain(prefix, count):
    nodes = tuple(f"{prefix}{i}" for i in range(count))
    edges = []
    for left, right in zip(nodes, nodes[1:]):
        edges.extend(((left, right), (right, left)))
    return nodes, tuple(edges)


def _named_flow(nodes, links):
    names = tuple(node[0] for node in nodes)
    edges = tuple((names[src], names[dst]) for src, dst, _amount in links)
    return names, edges


def _experiment_network(ffss, build):
    net = build(ffss)
    return tuple(net.nodes), tuple((link["src"], link["dst"]) for link in net.links)


def remaining_ffss_graphs(ffss):
    def fill(mod):
        net = mod._sea(mod.Network(0.5)).tank("tank", 0.01)
        net.pump("sea", "tank", rate=1e-4)
        return net

    def drain(mod):
        net = mod._sea(mod.Network(2.0)).tank("tank", 0.01, head=0.30)
        net.pipe("tank", "sea", radius=0.75e-3, length=0.50)
        return net

    def orifice(mod):
        net = mod._sea(mod.Network(0.1)).tank("tank", 0.01, head=0.30)
        net.orifice("tank", "sea", area=math.pi * (4e-3 / 2) ** 2, cd=0.61)
        return net

    def delay(mod):
        net = mod.Network(0.01).tank("A", 0.01, head=0.30).tank("B", 0.01)
        net.pipe("A", "B", radius=0.75e-3, length=0.50, delay=1.0)
        return net

    def weir(mod):
        net = mod._sea(mod.Network(0.01)).tank("tank", 0.05)
        net.pump("sea", "tank", rate=2e-4)
        net.weir("tank", "sea", shape="rect", width=0.02)
        return net

    def valve(mod):
        net = mod._sea(mod.Network(0.02)).tank("tank", 0.01)
        net.float_valve("sea", "tank", sensor="tank", setpoint=0.20, gain=2e-3, qmax=5e-3, stages=1, tau=2.0)
        net.pipe("tank", "sea", radius=1e-3, length=0.5)
        return net

    def loop(mod):
        net = mod.Network(0.1).tank("A", 0.01, head=0.05).tank("B", 0.01)
        net.pipe("A", "B", radius=2e-3, length=0.5, delay=5.0)
        net.pipe("B", "A", radius=2e-3, length=1.0, delay=10.0)
        return net

    def hammer(mod):
        net = mod.Network(0.01).tank("up", 0.05, head=0.5).tank("down", 0.05)
        net.pump("up", "down", rate=1e-4, until=1.0)
        return net

    heat = _chain("heat:", 31)
    acoustic = _chain("pipe:", 41)
    shallow = _chain("eta:", 81)
    shells = _chain("shell:", 80)
    string_nodes = ("end-left", *(f"bead:{i}" for i in range(16)), "end-right")
    string_edges = []
    for left, right in zip(string_nodes, string_nodes[1:]):
        string_edges.extend(((left, right), (right, left)))
    ladder = _chain("cw:", 7)
    lead = _chain("lead:", 6)
    neutron = _chain("scatter:", 5)
    links = _chain("link:", 6)
    graphs = [
        ("ffss-fill", *_experiment_network(ffss, fill)),
        ("ffss-drain", *_experiment_network(ffss, drain)),
        ("ffss-orifice", *_experiment_network(ffss, orifice)),
        ("ffss-delay", *_experiment_network(ffss, delay)),
        ("ffss-weir", *_experiment_network(ffss, weir)),
        ("ffss-valve", *_experiment_network(ffss, valve)),
        ("ffss-loop", *_experiment_network(ffss, loop)),
        ("ffss-hammer", *_experiment_network(ffss, hammer)),
        ("ffss-energy-coal", *_named_flow(*ffss.energy_links("coal"))),
        ("ffss-energy-lng", *_named_flow(*ffss.energy_links("lng"))),
        ("ffss-blood-links", *_named_flow(*ffss.blood_links())),
        _packet_graph("ffss-heat", *heat),
        _packet_graph("ffss-acoustic", *acoustic),
        _packet_graph("ffss-shallow", *shallow),
        _packet_graph("ffss-poiseuille", *shells),
        _packet_graph("ffss-string", string_nodes, tuple(string_edges)),
        _packet_graph("ffss-link-chain", *links),
        _packet_graph("ffss-cockcroft", *ladder),
        _packet_graph("ffss-lead", *lead),
        _packet_graph("ffss-neutron", *neutron),
        _packet_graph(
            "ffss-gait",
            ("stance_foot", "stance_knee", "hip", "swing_knee", "swing_foot", "trunk_tip"),
            (
                ("stance_foot", "stance_knee"), ("stance_knee", "hip"),
                ("hip", "swing_knee"), ("swing_knee", "swing_foot"), ("hip", "trunk_tip"),
            ),
        ),
        _packet_graph(
            "ffss-governor",
            ("pivot", "left-ball", "right-ball", "sleeve"),
            (("pivot", "left-ball"), ("pivot", "right-ball"), ("left-ball", "sleeve"), ("right-ball", "sleeve")),
        ),
        _packet_graph(
            "ffss-rack",
            ("crank", "arm", "sector", "rack"),
            (("crank", "arm"), ("arm", "sector"), ("sector", "rack")),
        ),
        _packet_graph(
            "ffss-treadle",
            ("treadle", "rod", "crank", "flywheel"),
            (("treadle", "rod"), ("rod", "crank"), ("crank", "flywheel")),
        ),
        _packet_graph("ffss-balance", ("load", "beam", "rider"), (("load", "beam"), ("beam", "rider"))),
        _packet_graph(
            "ffss-five-bar",
            ("left-pivot", "right-pivot", "left-crank", "right-crank", "left-coupler", "right-coupler", "pen"),
            (
                ("left-pivot", "right-pivot"),
                ("left-pivot", "left-crank"), ("right-pivot", "right-crank"),
                ("left-crank", "left-coupler"), ("right-crank", "right-coupler"),
                ("left-coupler", "pen"), ("right-coupler", "pen"),
            ),
        ),
        _packet_graph("ffss-pendulum2", ("pivot", "bob1", "bob2"), (("pivot", "bob1"), ("bob1", "bob2"))),
        _packet_graph(
            "ffss-rail",
            ("rod", "rail", "resistor", "capacitor"),
            (("rod", "rail"), ("rail", "resistor"), ("resistor", "capacitor"), ("capacitor", "rod")),
        ),
        _packet_graph("ffss-mm", ("substrate", "product"), (("substrate", "product"),)),
        _packet_graph("ffss-hill", ("substrate", "product"), (("substrate", "product"),)),
        _packet_graph("ffss-substrate-inhibition", ("substrate", "product"), (("substrate", "product"),)),
        _packet_graph(
            "ffss-competitive",
            ("substrate", "inhibitor", "product"),
            (("substrate", "product"), ("inhibitor", "substrate")),
        ),
        _packet_graph("ffss-second-order", ("A", "B", "C"), (("A", "C"), ("B", "C"))),
        _packet_graph("ffss-autocatalytic", ("A", "B"), (("A", "B"), ("B", "A"))),
        _packet_graph(
            "ffss-weak-acid",
            ("HA", "H+", "A-"),
            (("HA", "H+"), ("HA", "A-"), ("H+", "HA"), ("A-", "HA")),
        ),
        _packet_graph("ffss-nernst", ("cathode", "anode"), (("cathode", "anode"),)),
        _packet_graph(
            "ffss-cytokine",
            ("cytokine", "complex", "internalized"),
            (("cytokine", "complex"), ("complex", "cytokine"), ("complex", "internalized")),
        ),
        _packet_graph(
            "ffss-nephron-urea",
            ("plasma", "medulla", "excreted"),
            (("plasma", "medulla"), ("medulla", "plasma"), ("plasma", "excreted")),
        ),
        _packet_graph("ffss-langmuir", ("vacant", "adsorbed"), (("vacant", "adsorbed"), ("adsorbed", "vacant"))),
        _packet_graph("ffss-harvest", ("population", "harvested"), (("population", "harvested"),)),
        _packet_graph("ffss-mutual", ("loop1", "loop2"), (("loop1", "loop2"), ("loop2", "loop1"))),
        _packet_graph(
            "ffss-coupled",
            ("left", "mass1", "mass2", "right"),
            (("left", "mass1"), ("mass1", "mass2"), ("mass2", "right")),
        ),
        _packet_graph("ffss-spring2", ("mass1", "mass2"), (("mass1", "mass2"),)),
        _packet_graph(
            "ffss-rlc",
            ("emf", "resistor", "inductor", "capacitor"),
            (("emf", "resistor"), ("resistor", "inductor"), ("inductor", "capacitor"), ("capacitor", "emf")),
        ),
        _packet_graph(
            "ffss-rl",
            ("emf", "resistor", "inductor"),
            (("emf", "resistor"), ("resistor", "inductor"), ("inductor", "emf")),
        ),
        _packet_graph(
            "ffss-lorenz",
            ("x", "y", "z"),
            (("x", "y"), ("y", "x"), ("y", "z"), ("z", "y"), ("x", "z"), ("z", "x")),
        ),
        _packet_graph("ffss-fitzhugh", ("v", "w"), (("v", "w"), ("w", "v"))),
        _packet_graph("ffss-hemoglobin", ("arterial", "tissue"), (("arterial", "tissue"),)),
        _packet_graph("ffss-rabi", ("u", "v", "w"), (("u", "v"), ("v", "u"), ("v", "w"), ("w", "v"))),
        _packet_graph("ffss-vacuum", ("ambient", "tank"), (("ambient", "tank"),)),
        _packet_graph("ffss-joule", ("filament", "ambient"), (("filament", "ambient"), ("ambient", "filament"))),
        _packet_graph("ffss-radiative", ("body", "environment"), (("body", "environment"),)),
        _packet_graph(
            "ffss-planet",
            ("sun", "surface", "space"),
            (("sun", "surface"), ("surface", "space")),
        ),
        _packet_graph("ffss-runaway", ("vessel", "ambient"), (("vessel", "ambient"), ("ambient", "vessel"))),
        _packet_graph(
            "ffss-titration",
            ("acid", "base", "vessel"),
            (("acid", "vessel"), ("base", "vessel")),
        ),
    ]
    return graphs


def _link_edges(network):
    edges = []
    for link in network.links:
        cuts = link.get("cuts")
        if cuts:
            edges.extend((link["src"], cut["to"]) for cut in cuts)
        else:
            edges.append((link["src"], link["dst"]))
    return tuple(edges)


def _network_graph(name, network):
    return (name, tuple(network.nodes), _link_edges(network))


def _cask_network(ffss):
    rates = ffss.angel_rates()
    climates = {
        key: {**climate, "f": 1.0 if key == "scotland" else ffss.fit_temperature(rates, climate["rh"], climate["loss"])}
        for key, climate in ffss.CLIMATES.items()
    }
    return ffss.angel_cask(rates, climates)


def _still_cuts(ffss):
    ethanol, water = ffss.moles_for_abv(ffss.STILL["wine_abv"], ffss.STILL["wine_volume"])
    return ffss.still_network(
        ethanol,
        water,
        receivers=("brouillis", "tails1"),
        cuts=[{"to": "brouillis", "abv_below": ffss.STILL["brouillis_cut"]}, {"to": "tails1"}],
    )


def _still_bonne(ffss):
    return ffss.still_network(
        1.0,
        1.0,
        receivers=("heads", "heart", "secondes", "tails"),
        cuts=[
            {"to": "heads", "volume": 0.01},
            {"to": "heart", "abv_below": ffss.STILL["heart_cut"]},
            {"to": "secondes", "abv_below": ffss.STILL["secondes_cut"]},
            {"to": "tails"},
        ],
    )


def _organ_graph():
    from fluidlib.organ_system_network import default_human_organ_network

    organs = tuple(sorted(default_human_organ_network()))
    nodes = ("plasma", *organs, "cleared")
    edges = []
    for name in organs:
        edges.extend((("plasma", name), (name, "plasma"), (name, "cleared")))
    return nodes, tuple(edges)


def _speed_network(ffss):
    net = ffss._sea(ffss.Network(0.5)).tank("t1", 0.01).tank("t2", 0.01)
    net.pump("sea", "t1", rate=2e-6)
    net.pipe("t1", "t2", radius=1.2e-3, length=0.5)
    net.pipe("t2", "sea", radius=1.2e-3, length=0.5)
    return net


def _flume_network(ffss):
    net = ffss._sea(ffss.Network(0.05))
    net.channel(
        "flume", "sea", length=2.0, cells=20, slope=0.05,
        section={"shape": "rect", "size": 0.05}, law="laminar",
        n_manning=0.010, max_depth=0.005,
    )
    net.pump("sea", "flume:0", rate=2e-6)
    return net


def _flume_hopper_network(ffss):
    net = ffss.Network(0.05).tank("sea", 1.0, volume=1.0)
    net.channel(
        "flume", "sea", length=2.0, cells=20, slope=0.05,
        section={"shape": "rect", "size": 0.05}, law="laminar", max_depth=0.005,
    )
    net.tank("hopper", 1e-4)
    net.pump("sea", "hopper", rate=2e-6)
    net.pipe("hopper", "flume:0", radius=1e-3, length=0.5, delay=3.0)
    return net


def _clock_shapes_network(ffss):
    h0, r_top = ffss.CLOCK["h0"], ffss.CLOCK["r_top"]
    area = math.pi * (ffss.CLOCK["orifice_d"] / 2) ** 2
    rate = ffss.clock_rate(h0, r_top, ffss.CLOCK["orifice_d"], ffss.CLOCK["cd"])
    net = ffss.Network((h0 / rate) / 400.0).tank("sea", 1.0)
    net.tank("clepsydra", h0, head=h0, profile=ffss.clepsydra_area(h0, r_top))
    net.tank("cylinder", math.pi * r_top * r_top, head=h0)
    net.tank("cone", h0, head=h0, profile=ffss.cone_area(h0, r_top, 0.5 * r_top))
    for name in ("clepsydra", "cylinder", "cone"):
        net.orifice(name, "sea", area=area, cd=ffss.CLOCK["cd"])
    return net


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
        _network_graph("ffss-moniac", ffss.moniac_rig()),
        _network_graph("ffss-cask", _cask_network(ffss)),
        _network_graph("ffss-still-cuts", _still_cuts(ffss)),
        _network_graph("ffss-still-bonne", _still_bonne(ffss)),
        _network_graph("ffss-shishi", ffss.shishi_layout(2e-6)),
        _network_graph("ffss-cup", ffss.cup_layout(5e-6)),
        _network_graph("ffss-utube", ffss.utube(0.01, 0.75e-3, 0.5, 0.1, 0.05, 20.0)[0]),
        _network_graph("ffss-bottle", ffss.bottle_layout(ffss.BOTTLE["h_air"])),
        ("ffss-organ", *_organ_graph()),
        _network_graph("ffss-somen", ffss.somen_layout(5e-5)),
        _network_graph("ffss-bamboo", ffss.bamboo_layout(5e-5)),
        _network_graph("ffss-drape", ffss.drape_flume()),
        _network_graph("ffss-steam-lng", ffss.steam_loop_network("lng")),
        _network_graph("ffss-clock", ffss.water_clock()),
        _network_graph("ffss-rain", ffss.rain_plane(ffss.RAIN["manning"], 20)[0]),
        _network_graph("ffss-csf-blocked", ffss.csf_network((0.0,))),
        _network_graph("ffss-csf-paired", ffss.csf_network((1.0, 0.0))),
        _network_graph(
            "ffss-cask-soak",
            ffss.angel_cask(
                ffss.angel_rates(),
                {"scotland": {"rh": ffss.SCOTLAND["rh"], "f": 1.0}},
                soak={"capacity": 1.0, "tau_years": ffss.SOAK["tau_years"]},
            ),
        ),
        _network_graph("ffss-dam", ffss.dam_break()[0]),
        _network_graph("ffss-rna-turnover", ffss.rna_turnover_network()[0]),
        _network_graph("ffss-rna-competition", ffss.rna_competition_network()[0]),
        _packet_graph(
            "ffss-coupling-filled",
            ("drive", "chamber", "turbine", "load"),
            (("drive", "chamber"), ("chamber", "turbine"), ("turbine", "load")),
        ),
        _packet_graph("ffss-coupling-locked", ("drive", "chamber", "turbine", "load"), (("drive", "load"),)),
        _packet_graph("ffss-coupling-empty", ("drive", "chamber", "turbine", "load"), ()),
        _packet_graph(
            "ffss-daniell-none",
            ("zn_metal", "cu_metal", "cu_on_zn", "zn2_anode", "so4_anode", "cu2_anode", "cu2_cathode", "so4_cathode", "zn2_cathode"),
            (("cu2_cathode", "cu2_anode"), ("so4_cathode", "so4_anode")),
        ),
        _packet_graph(
            "ffss-daniell-porous",
            ("zn_metal", "cu_metal", "cu_on_zn", "zn2_anode", "so4_anode", "cu2_anode", "cu2_cathode", "so4_cathode", "zn2_cathode"),
            (("so4_cathode", "so4_anode"), ("zn2_anode", "zn2_cathode")),
        ),
        _packet_graph(
            "ffss-daniell-wall",
            ("zn_metal", "cu_metal", "cu_on_zn", "zn2_anode", "so4_anode", "cu2_anode", "cu2_cathode", "so4_cathode", "zn2_cathode"),
            (),
        ),
        _packet_graph(
            "ffss-atom",
            ("free", "K", "L", "M"),
            (("M", "L"), ("L", "K"), ("free", "K"), ("free", "L"), ("free", "M")),
        ),
        _packet_graph("ffss-sir", ("S", "I", "R"), (("S", "I"), ("I", "R"))),
        _packet_graph(
            "ffss-rc2",
            ("vin", "v1", "v2", "gnd"),
            (("vin", "v1"), ("v1", "v2"), ("v1", "gnd"), ("v2", "gnd")),
        ),
        _packet_graph("ffss-traffic", ("in", "queue", "out"), (("in", "queue"), ("queue", "out"))),
        _packet_graph(
            "ffss-packet",
            ("in", "buffer", "out", "drop"),
            (("in", "buffer"), ("buffer", "out"), ("buffer", "drop")),
        ),
        _packet_graph("ffss-supply", ("factory", "store"), (("factory", "store"),)),
        _packet_graph("ffss-settlement", ("bank-a", "bank-b"), (("bank-a", "bank-b"), ("bank-b", "bank-a"))),
        _network_graph("ffss-speed", _speed_network(ffss)),
        _network_graph("ffss-flume", _flume_network(ffss)),
        _network_graph("ffss-flume-hopper", _flume_hopper_network(ffss)),
        _network_graph("ffss-clock-shapes", _clock_shapes_network(ffss)),
        _packet_graph(
            "ffss-bernoulli",
            ("upstream", "upper", "lower", "downstream"),
            (("upstream", "upper"), ("upstream", "lower"), ("upper", "downstream"), ("lower", "downstream")),
        ),
        _packet_graph("ffss-gripper", ("supply", "gap", "ambient"), (("supply", "gap"), ("gap", "ambient"))),
        *offline_ffss_graphs(ffss),
    ))
    return graphs


def catalog(ffss_root: Path | None):
    rows = [
        ("bridge", BRIDGE_NODES, BRIDGE_EDGES),
        ("aoi-cube", *cube_graph()),
        ("aoi-music", *music_graph()),
        ("aoi-kirchhoff-ladder", *kirchhoff_ladder_graph()),
        ("aoi-kirchhoff-wheatstone", *kirchhoff_wheatstone_graph()),
        ("aoi-kirchhoff-opamp", *kirchhoff_opamp_graph()),
        ("aoi-food-11288", *food_graph()),
        ("aoi-food-01088", *food_graph("01088")),
        ("aoi-food-18050", *food_graph("18050")),
        ("aoi-food", *food_graph_all()),
        ("aoi-music-ontology", *music_ontology_graph()),
        ("aoi-akita-fixture", *akita_fixture_graph()),
        *( (f"aoi-tetromino-{name}", *tetromino_graph(name)) for name in ("O", "I", "T", "S", "Z", "J", "L") ),
        ("aoi-walk", *walk_graph()),
        ("aoi-mlp", *mlp_graph()),
        ("aoi-red-blue", *red_blue_graph()),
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
        "aoi-kirchhoff-ladder": (["n1", "gnd", "vs"], ["gnd", "n1", "vs"]),
        "aoi-kirchhoff-wheatstone": (["gnd", "va", "vb", "vs"], ["gnd", "va", "vs"]),
        "aoi-kirchhoff-opamp": (["vn", "vin", "vout"], ["vin", "vn", "vout"]),
        "aoi-food-11288": (
            ["profile:mext:11288:0d5a77077dd6", "profile:mext:10056:0d5a77077dd6", "profile:mext:10090:0d5a77077dd6"],
            ["profile:mext:10056:0d5a77077dd6", "nutrient:VITB6A", "profile:mext:10090:0d5a77077dd6"],
        ),
        "aoi-food-01088": (
            ["profile:mext:05010:0d5a77077dd6", "profile:mext:01088:0d5a77077dd6", "profile:mext:01085:0d5a77077dd6", "profile:mext:01089:0d5a77077dd6"],
            ["profile:mext:05010:0d5a77077dd6", "nutrient:FIB-", "profile:mext:01085:0d5a77077dd6"],
        ),
        "aoi-food-18050": (
            ["profile:mext:10165:0d5a77077dd6", "profile:mext:11191:0d5a77077dd6", "profile:mext:18050:0d5a77077dd6"],
            ["profile:mext:10165:0d5a77077dd6", "nutrient:ENERC", "profile:mext:11191:0d5a77077dd6"],
        ),
        "aoi-food": (
            [
                "nutrient:ALC", "nutrient:ASH", "nutrient:BIOT", "nutrient:CA", "nutrient:CARTA", "nutrient:CARTB",
                "nutrient:CARTBEQ", "nutrient:CHOAVL", "nutrient:CHOAVLDF-", "nutrient:CHOAVLM", "nutrient:CHOCDF-",
                "nutrient:CHOLE", "nutrient:CR", "nutrient:CRYPXB", "nutrient:CU", "nutrient:ENERC", "nutrient:ENERC_KCAL",
                "nutrient:FAT-", "nutrient:FATNLEA", "nutrient:FE", "nutrient:FIB-", "nutrient:FOL", "nutrient:ID",
                "nutrient:K", "nutrient:MG", "nutrient:MN", "nutrient:MO", "nutrient:NA", "nutrient:NACL_EQ", "nutrient:NE",
                "nutrient:NIA", "nutrient:OA", "nutrient:P", "nutrient:PANTAC", "nutrient:POLYL", "nutrient:PROT-",
                "nutrient:PROTCAA", "nutrient:REFUSE", "nutrient:RETOL", "nutrient:RIBF", "nutrient:SE", "nutrient:THIA",
                "nutrient:TOCPHA", "nutrient:TOCPHB", "nutrient:TOCPHD", "nutrient:TOCPHG", "nutrient:VITA_RAE",
                "nutrient:VITB12", "nutrient:VITB6A", "nutrient:VITC", "nutrient:VITD", "nutrient:VITK", "nutrient:WATER",
                "nutrient:ZN", "source:mext-2023-20260327:0d5a77077dd6",
            ],
            ["nutrient:ALC", "profile:mext:11097:0d5a77077dd6", "nutrient:ASH"],
        ),
        "aoi-music-ontology": (
            ["Port", "Plan", "Assignment", "Endpoint", "Lease", "Probe", "Route", "Score", "Transfer"],
            ["Assignment", "Plan", "Score"],
        ),
        "aoi-akita-fixture": (
            [
                "source:39631bb5e5dc9326b23f8c00bf43440a84ce711315c6b799de554c56aa04d133",
                "visibility:indirect",
                "39631bb5e5dc9326b23f8c00bf43440a84ce711315c6b799de554c56aa04d133:000108",
                "39631bb5e5dc9326b23f8c00bf43440a84ce711315c6b799de554c56aa04d133:000109",
                "39631bb5e5dc9326b23f8c00bf43440a84ce711315c6b799de554c56aa04d133:000110",
                "39631bb5e5dc9326b23f8c00bf43440a84ce711315c6b799de554c56aa04d133:000111",
            ],
            [
                "visibility:indirect",
                "activity:av:av_equipment_management",
                "39631bb5e5dc9326b23f8c00bf43440a84ce711315c6b799de554c56aa04d133:000076",
                "source:39631bb5e5dc9326b23f8c00bf43440a84ce711315c6b799de554c56aa04d133",
                "39631bb5e5dc9326b23f8c00bf43440a84ce711315c6b799de554c56aa04d133:000108",
            ],
        ),
        "aoi-tetromino-O": (["0,0", "0,1", "1,0", "1,1"], ["0,0", "1,0", "1,1"]),
        "aoi-tetromino-I": (["1,0", "2,0", "0,0", "3,0"], ["0,0", "1,0", "2,0", "3,0"]),
        "aoi-tetromino-T": (["1,0", "0,0", "1,1", "2,0"], ["0,0", "1,0", "1,1"]),
        "aoi-tetromino-S": (["1,0", "1,1", "0,1", "2,0"], ["0,1", "1,1", "1,0", "2,0"]),
        "aoi-tetromino-Z": (["1,0", "1,1", "0,0", "2,1"], ["0,0", "1,0", "1,1", "2,1"]),
        "aoi-tetromino-J": (["0,1", "1,1", "0,0", "2,1"], ["0,0", "0,1", "1,1", "2,1"]),
        "aoi-tetromino-L": (["1,1", "2,1", "0,1", "2,0"], ["0,1", "1,1", "2,1", "2,0"]),
        "aoi-walk": (["0,0", "0,-1", "0,1", "1,0"], ["0,-1", "0,0", "0,1"]),
        "aoi-mlp": (["h0", "h1", "x0", "x1", "x2", "z"], ["h0", "x0", "h1"]),
        "aoi-red-blue": (
            ["blue:0", "blue:1", "blue:2", "blue:3", "blue:4", "blue:5", "red:0", "red:1", "red:2", "red:3", "red:4", "red:5"],
            ["blue:0", "red:0", "blue:1"],
        ),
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
        "ffss-moniac": (
            ["header", "sump", "side", "store"],
            ["side", "header", "store"],
        ),
        "ffss-cask": (
            ["air", "kentucky-ground", "kentucky-top", "scotland", "taiwan"],
            ["kentucky-ground", "air", "kentucky-top"],
        ),
        "ffss-still-cuts": (["pot", "brouillis", "tails1"], ["brouillis", "pot", "tails1"]),
        "ffss-still-bonne": (
            ["pot", "heads", "heart", "secondes", "tails"],
            ["heads", "pot", "heart"],
        ),
        "ffss-shishi": (["tube", "basin", "bucket"], ["basin", "tube", "bucket"]),
        "ffss-cup": (["cup", "bowl", "bucket"], ["bowl", "cup", "bucket"]),
        "ffss-utube": (["left", "right"], ["left", "right"]),
        "ffss-bottle": (["basin", "bottle"], ["basin", "bottle"]),
        "ffss-organ": (
            ["cleared", "plasma", "kidney", "liver", "lung", "skin"],
            ["cleared", "kidney", "plasma"],
        ),
        "ffss-somen": (
            ["floor", "take/1:0", "take/1:9"],
            ["take/1:0", "floor", "take/1:9"],
        ),
        "ffss-bamboo": (
            ["take/0:9", "take/0:8", "take/0:7"],
            ["take/0:9", "take/0:8", "take/0:7"],
        ),
        "ffss-drape": (
            [
                "basin", "bucket", "take/0:0", "take/0:1", "take/0:10", "take/0:11",
                "take/0:12", "take/0:13", "take/0:14", "take/0:15", "take/0:16",
                "take/0:17", "take/0:18", "take/0:19", "take/0:2", "take/0:20",
                "take/0:21", "take/0:22", "take/0:23", "take/0:24", "take/0:25",
                "take/0:26", "take/0:27", "take/0:28", "take/0:29", "take/0:3",
                "take/0:30", "take/0:31", "take/0:32", "take/0:33", "take/0:34",
                "take/0:35", "take/0:36", "take/0:37", "take/0:38", "take/0:39",
                "take/0:4", "take/0:5", "take/0:6", "take/0:7", "take/0:8",
                "take/0:9", "take/1:0", "take/1:1", "take/1:10", "take/1:11",
                "take/1:12", "take/1:13", "take/1:14", "take/1:15", "take/1:16",
                "take/1:17", "take/1:18", "take/1:19", "take/1:2", "take/1:3",
                "take/1:4", "take/1:5", "take/1:6", "take/1:7", "take/1:8",
                "take/1:9",
            ],
            [
                "basin", "take/1:19", "take/1:18", "take/1:17", "take/1:16",
                "take/1:15", "take/1:14", "take/1:13", "take/1:12", "take/1:11",
                "take/1:10", "take/1:9", "take/1:8", "take/1:7", "take/1:6",
                "take/1:5", "take/1:4", "take/1:3", "take/1:2", "take/1:1",
                "take/1:0", "take/0:39", "take/0:38", "take/0:37", "take/0:36",
                "take/0:35", "take/0:34", "take/0:33", "take/0:32", "take/0:31",
                "take/0:30", "take/0:29",
            ],
        ),
        "ffss-steam-lng": (["exhaust", "gt", "grid"], ["exhaust", "gt", "grid"]),
        "ffss-clock": (["clock", "sea"], ["clock", "sea"]),
        "ffss-rain": (["sky", "plane:19", "plane:18"], ["sky", "plane:19"]),
        "ffss-csf-blocked": (
            ["ventricles-1", "blood", "subarachnoid-1"],
            ["blood", "ventricles-1", "subarachnoid-1"],
        ),
        "ffss-csf-paired": (
            ["blood", "ventricles-2", "subarachnoid-1", "subarachnoid-2", "ventricles-1"],
            ["subarachnoid-1", "blood", "ventricles-2", "subarachnoid-2"],
        ),
        "ffss-cask-soak": (
            ["scotland", "air", "scotland:wood"],
            ["air", "scotland", "scotland:wood"],
        ),
        "ffss-dam": (["bed:15", "bed:14", "bed:16"], ["bed:14", "bed:15", "bed:16"]),
        "ffss-rna-turnover": (
            ["degraded", "supply", "baseline", "double-half-life", "double-synthesis"],
            ["degraded", "baseline", "supply"],
        ),
        "ffss-rna-competition": (
            ["shared-B", "shared-A", "unshared-A", "unshared-B"],
            None,
        ),
        "ffss-coupling-filled": (
            ["chamber", "turbine", "drive", "load"],
            ["drive", "chamber", "turbine", "load"],
        ),
        "ffss-coupling-locked": (
            ["chamber", "drive", "load", "turbine"],
            ["drive", "load"],
        ),
        "ffss-coupling-empty": (["chamber", "drive", "load", "turbine"], None),
        "ffss-daniell-none": (
            ["cu2_anode", "cu2_cathode", "cu_metal", "cu_on_zn", "so4_anode", "so4_cathode", "zn2_anode", "zn2_cathode", "zn_metal"],
            ["cu2_anode", "cu2_cathode"],
        ),
        "ffss-daniell-porous": (
            ["cu2_anode", "cu2_cathode", "cu_metal", "cu_on_zn", "so4_anode", "so4_cathode", "zn2_anode", "zn2_cathode", "zn_metal"],
            ["so4_anode", "so4_cathode"],
        ),
        "ffss-daniell-wall": (
            ["cu2_anode", "cu2_cathode", "cu_metal", "cu_on_zn", "so4_anode", "so4_cathode", "zn2_anode", "zn2_cathode", "zn_metal"],
            None,
        ),
        "ffss-atom": (["L", "free", "K", "M"], ["K", "L", "M"]),
        "ffss-sir": (["I", "R", "S"], ["R", "I", "S"]),
        "ffss-rc2": (["v1", "gnd", "v2", "vin"], ["gnd", "v1", "vin"]),
        "ffss-traffic": (["queue", "in", "out"], ["in", "queue", "out"]),
        "ffss-packet": (["buffer", "drop", "in", "out"], ["drop", "buffer", "in"]),
        "ffss-supply": (["factory", "store"], ["factory", "store"]),
        "ffss-settlement": (["bank-a", "bank-b"], ["bank-a", "bank-b"]),
        "ffss-speed": (["sea", "t1", "t2"], ["sea", "t1"]),
        "ffss-flume": (
            [
                "flume:0", "flume:1", "flume:10", "flume:11", "flume:12", "flume:13",
                "flume:14", "flume:15", "flume:16", "flume:17", "flume:18", "flume:19",
                "flume:2", "flume:3", "flume:4", "flume:5", "flume:6", "flume:7",
                "flume:8", "flume:9", "sea",
            ],
            [
                "flume:0", "flume:1", "flume:2", "flume:3", "flume:4", "flume:5",
                "flume:6", "flume:7", "flume:8", "flume:9", "flume:10",
            ],
        ),
        "ffss-flume-hopper": (
            [
                "flume:0", "flume:1", "flume:10", "flume:11", "flume:12", "flume:13",
                "flume:14", "flume:15", "flume:16", "flume:17", "flume:18", "flume:19",
                "flume:2", "flume:3", "flume:4", "flume:5", "flume:6", "flume:7",
                "flume:8", "flume:9", "hopper", "sea",
            ],
            [
                "flume:0", "flume:1", "flume:2", "flume:3", "flume:4", "flume:5",
                "flume:6", "flume:7", "flume:8", "flume:9", "flume:10", "flume:11",
            ],
        ),
        "ffss-clock-shapes": (
            ["sea", "clepsydra", "cone", "cylinder"],
            ["clepsydra", "sea", "cone"],
        ),
        "ffss-bernoulli": (
            ["downstream", "lower", "upper", "upstream"],
            ["downstream", "upper", "upstream"],
        ),
        "ffss-gripper": (["gap", "ambient", "supply"], ["ambient", "gap", "supply"]),
        "ffss-willans-coal": (["steam", "boiler", "fuel", "sea"], ["steam", "boiler", "fuel"]),
        "ffss-willans-lng": (["gt", "steam", "fuel"], ["gt", "grid", "steam"]),
        "ffss-predator": (["predator", "prey"], ["predator", "prey"]),
        "ffss-compete": (["n1", "n2"], ["n1", "n2"]),
        "ffss-toggle": (["u", "v"], ["u", "v"]),
        "ffss-pk": (["central", "eliminated", "peripheral"], ["eliminated", "central", "peripheral"]),
        "ffss-bateman": (["B", "A", "C"], ["A", "B", "C"]),
        "ffss-consecutive": (["B", "A", "C"], ["A", "B", "C"]),
        "ffss-reversible": (["A", "B"], ["A", "B"]),
        "ffss-thermal2": (["body1", "body2"], ["body1", "body2"]),
        "ffss-gene": (["mrna", "protein"], ["mrna", "protein"]),
        "ffss-nephron": (["plasma", "medulla", "urine"], ["medulla", "plasma", "urine"]),
        "ffss-chemostat": (["substrate", "biomass", "feed"], ["biomass", "substrate", "feed"]),
        "ffss-brusselator": (["X", "Y", "A", "B"], ["A", "X", "Y", "B"]),
        "ffss-facilitated": (["inside", "outside"], ["inside", "outside"]),
        "ffss-henry": (["gas", "liquid"], ["gas", "liquid"]),
        "ffss-donnan": (["inside", "outside"], ["inside", "outside"]),
        "ffss-immune": (["cytokine", "effector"], ["cytokine", "effector"]),
        "ffss-wheatstone-bridge": (["va", "vb", "gnd", "vs"], ["gnd", "va", "vs"]),
        "ffss-fill": (["sea", "tank"], ["sea", "tank"]),
        "ffss-drain": (["sea", "tank"], ["sea", "tank"]),
        "ffss-orifice": (["sea", "tank"], ["sea", "tank"]),
        "ffss-delay": (["A", "B"], ["A", "B"]),
        "ffss-weir": (["sea", "tank"], ["sea", "tank"]),
        "ffss-valve": (["sea", "tank"], ["sea", "tank"]),
        "ffss-loop": (["A", "B"], ["A", "B"]),
        "ffss-hammer": (["down", "up"], ["down", "up"]),
        "ffss-energy-coal": (["蒸気", "ボイラ", "発電端"], ["ボイラ", "蒸気", "発電端"]),
        "ffss-energy-lng": (["発電端", "ガスタービン", "蒸気"], ["ガスタービン", "発電端", "蒸気"]),
        "ffss-blood-links": (
            ["静脈", "心臓（左）", "その他", "冠動脈", "消化管・肝臓", "皮膚", "筋肉", "脳", "腎臓"],
            ["静脈", "脳", "心臓（左）"],
        ),
        "ffss-heat": (["heat:15", "heat:14", "heat:16"], ["heat:14", "heat:15", "heat:16"]),
        "ffss-acoustic": (["pipe:20", "pipe:19", "pipe:21"], ["pipe:19", "pipe:20", "pipe:21"]),
        "ffss-shallow": (["eta:40", "eta:39", "eta:41"], ["eta:39", "eta:40", "eta:41"]),
        "ffss-poiseuille": (
            ["shell:39", "shell:40", "shell:38", "shell:41"],
            ["shell:38", "shell:39", "shell:40", "shell:41"],
        ),
        "ffss-string": (["bead:7", "bead:8", "bead:6", "bead:9"], ["bead:6", "bead:7", "bead:8", "bead:9"]),
        "ffss-link-chain": (["link:2", "link:3", "link:1", "link:4"], ["link:1", "link:2", "link:3", "link:4"]),
        "ffss-cockcroft": (["cw:3", "cw:2", "cw:4"], ["cw:2", "cw:3", "cw:4"]),
        "ffss-lead": (["lead:2", "lead:3", "lead:1", "lead:4"], ["lead:1", "lead:2", "lead:3", "lead:4"]),
        "ffss-neutron": (["scatter:2", "scatter:1", "scatter:3"], ["scatter:1", "scatter:2", "scatter:3"]),
        "ffss-gait": (["hip", "stance_knee", "swing_knee"], ["stance_knee", "hip", "swing_knee"]),
        "ffss-governor": (
            ["left-ball", "pivot", "right-ball", "sleeve"],
            ["left-ball", "pivot", "right-ball"],
        ),
        "ffss-rack": (["arm", "sector", "crank", "rack"], ["crank", "arm", "sector", "rack"]),
        "ffss-treadle": (["crank", "rod", "flywheel", "treadle"], ["flywheel", "crank", "rod", "treadle"]),
        "ffss-balance": (["beam", "load", "rider"], ["load", "beam", "rider"]),
        "ffss-five-bar": (
            ["left-coupler", "left-crank", "left-pivot", "pen", "right-coupler", "right-crank", "right-pivot"],
            ["left-coupler", "pen", "right-coupler", "right-crank"],
        ),
        "ffss-pendulum2": (["bob1", "bob2", "pivot"], ["bob2", "bob1", "pivot"]),
        "ffss-rail": (["capacitor", "rail", "resistor", "rod"], ["capacitor", "resistor", "rail"]),
        "ffss-mm": (["product", "substrate"], ["product", "substrate"]),
        "ffss-hill": (["product", "substrate"], ["product", "substrate"]),
        "ffss-substrate-inhibition": (["product", "substrate"], ["product", "substrate"]),
        "ffss-competitive": (["substrate", "inhibitor", "product"], ["inhibitor", "substrate", "product"]),
        "ffss-second-order": (["C", "A", "B"], ["A", "C", "B"]),
        "ffss-autocatalytic": (["A", "B"], ["A", "B"]),
        "ffss-weak-acid": (["HA", "A-", "H+"], ["A-", "HA", "H+"]),
        "ffss-nernst": (["anode", "cathode"], ["anode", "cathode"]),
        "ffss-cytokine": (["complex", "cytokine", "internalized"], ["cytokine", "complex", "internalized"]),
        "ffss-nephron-urea": (["plasma", "excreted", "medulla"], ["excreted", "plasma", "medulla"]),
        "ffss-langmuir": (["adsorbed", "vacant"], ["adsorbed", "vacant"]),
        "ffss-harvest": (["harvested", "population"], ["harvested", "population"]),
        "ffss-mutual": (["loop1", "loop2"], ["loop1", "loop2"]),
        "ffss-coupled": (["mass1", "mass2", "left", "right"], ["left", "mass1", "mass2", "right"]),
        "ffss-spring2": (["mass1", "mass2"], ["mass1", "mass2"]),
        "ffss-rlc": (["capacitor", "emf", "inductor", "resistor"], ["capacitor", "inductor", "resistor"]),
        "ffss-rl": (["emf", "inductor", "resistor"], ["emf", "inductor"]),
        "ffss-lorenz": (["x", "y", "z"], ["x", "y"]),
        "ffss-fitzhugh": (["v", "w"], ["v", "w"]),
        "ffss-hemoglobin": (["arterial", "tissue"], ["arterial", "tissue"]),
        "ffss-rabi": (["v", "u", "w"], ["u", "v", "w"]),
        "ffss-vacuum": (["ambient", "tank"], ["ambient", "tank"]),
        "ffss-joule": (["ambient", "filament"], ["ambient", "filament"]),
        "ffss-radiative": (["body", "environment"], ["body", "environment"]),
        "ffss-planet": (["surface", "space", "sun"], ["space", "surface", "sun"]),
        "ffss-runaway": (["ambient", "vessel"], ["ambient", "vessel"]),
        "ffss-titration": (["vessel", "acid", "base"], ["acid", "vessel", "base"]),
        'ffss-oldham': (['mid', 'input', 'output'], ['input', 'mid', 'output']),
        'ffss-hoeken': (['A', 'B', 'C', 'D', 'P'], ['A', 'D', 'C']),
        'ffss-cardan': (['pinion', 'rim', 'ring'], ['rim', 'pinion', 'ring']),
        'ffss-scissor': (['stage:0', 'stage:1', 'base', 'platform'], ['base', 'stage:0', 'stage:1', 'platform']),
        'ffss-allele': (['AB', 'AA', 'BB'], ['AA', 'AB', 'BB']),
        'ffss-belt': (['belt', 'magazine', 'shot'], ['magazine', 'belt', 'shot']),
        'ffss-typewriter': (['tile', 'board', 'magazine'], ['board', 'tile', 'magazine']),
        'ffss-lif': (['membrane', 'input', 'spike'], ['input', 'membrane', 'spike']),
        'ffss-chain': (['links', 'air', 'scale'], ['air', 'links', 'scale']),
        'ffss-rectifier': (['diodes', 'vin', 'vout'], ['vin', 'diodes', 'vout']),
        'ffss-lattice': (['0,0', '0,-1', '0,1', '1,0'], ['0,-1', '0,0', '0,1']),
        'ffss-logistic': (['population'], None),
        'ffss-bounce': (['height', 'velocity'], ['height', 'velocity']),
        'ffss-pendulum': (['omega', 'theta'], ['omega', 'theta']),
        'ffss-van-der-pol': (['v', 'x'], ['v', 'x']),
        'ffss-driven-oscillator': (['v', 't', 'x'], ['t', 'v', 'x']),
        'ffss-cart-pendulum': (['vx', 'omega', 'theta', 'x'], ['omega', 'vx', 'x']),
        'ffss-charged-particle': (['vy', 'vx', 'vz'], ['vx', 'vy', 'vz']),
        'ffss-coriolis': (['vx', 'vy', 'x', 'y'], ['x', 'vx', 'vy', 'y']),
        'ffss-kepler': (['vx', 'vy', 'x', 'y'], ['vx', 'x', 'vy']),
        'ffss-rocket': (['velocity', 'height', 'mass', 't'], ['height', 'velocity', 'mass']),
        'ffss-projectile': (['vx', 'vy', 'x', 'y'], ['vx', 'x']),
        'ffss-spin': (['mx', 'my', 'mz'], ['mx', 'my']),
        'ffss-foucault': (['vx', 'vy', 'x', 'y'], ['x', 'vx', 'vy', 'y']),
        'ffss-geostrophic': (['u', 'v'], ['u', 'v']),
        'ffss-atmosphere': (['altitude', 'column', 'pressure'], ['altitude', 'column']),
        'ffss-hall': (['hall'], None),
        'ffss-hawk-dove': (['dove', 'hawk'], ['dove', 'hawk']),
        'ffss-isostatic': (['depression', 'uplift'], ['depression', 'uplift']),
        'ffss-centrifuge': (['radius'], None),
        'ffss-osmosis': (['height'], None),
        'ffss-stokes': (['distance', 'velocity'], ['distance', 'velocity']),
        'ffss-rotor-drag': (['omega'], None),
        'ffss-torsion': (['omega', 'theta'], ['omega', 'theta']),
        'ffss-plasma': (['v', 'x'], ['v', 'x']),
        'ffss-mirror': (['vz', 'z'], ['vz', 'z']),
        'ffss-piston': (['v', 'x'], ['v', 'x']),
        'ffss-dielectric-slab': (['v', 'x'], ['v', 'x']),
        'ffss-eddy-brake': (['v', 'x'], ['v', 'x']),
        'ffss-joint': (['angle', 'speed'], ['angle', 'speed']),
        'ffss-photoelectric': (['v', 'x'], ['v', 'x']),
        'ffss-rolling': (['speed', 'distance', 'spin'], ['distance', 'speed', 'spin']),
        'ffss-rutherford': (['vx', 'vy', 'x', 'y'], ['vx', 'x', 'vy']),
        'ffss-tennis': (['w1', 'w2', 'w3'], ['w1', 'w2']),
        'ffss-elastic-wall': (['v-big', 'v-small', 'x-big', 'x-small'], ['v-big', 'x-big', 'x-small']),
        'ffss-afir': (['x'], None),
        'ffss-disk-bowl': (['xd', 'pd', 'phi', 'x'], ['pd', 'xd', 'x']),
        'ffss-adiabatic-piston': (['v', 'x'], ['v', 'x']),
        'ffss-apollonius': (['circle', 'focus-a', 'focus-b'], ['circle', 'focus-a']),
        'ffss-bragg': (['planes', 'detector', 'source'], ['detector', 'planes', 'source']),
        'ffss-concentration': (['solution', 'solute', 'solvent'], ['solute', 'solution', 'solvent']),
        'ffss-breakdown': (['gap', 'anode', 'cathode'], ['anode', 'gap', 'cathode']),
        'ffss-doppler': (['wavefront', 'observer', 'source'], ['observer', 'wavefront', 'source']),
        'ffss-double-slit': (['screen', 'slit-a', 'slit-b', 'source'], ['screen', 'slit-a', 'source']),
        'ffss-einstein': (['clock', 'horizon', 'observer', 'shadow'], ['clock', 'observer']),
        'ffss-epicycle': (['epicycle', 'deferent', 'mars'], ['deferent', 'epicycle', 'mars']),
        'ffss-etch': (['stylus', 'dial-x', 'dial-y'], ['dial-x', 'stylus', 'dial-y']),
        'ffss-faraday': (['coil', 'current', 'magnet'], ['current', 'coil', 'magnet']),
        'ffss-fermat': (['interface', 'observer', 'source'], ['observer', 'interface', 'source']),
        'ffss-wave-return': (['jolt', 'outward', 'refocus'], ['outward', 'jolt', 'refocus']),
        'ffss-salt-crystal': (['crystal', 'brine', 'cube'], ['brine', 'crystal', 'cube']),
        'ffss-tear': (['crack', 'tool'], ['crack', 'tool']),
        'ffss-snap': (['relaxing', 'released'], ['relaxing', 'released']),
        'ffss-fourier-square': (['square', 'mode-1', 'mode-3'], ['mode-1', 'square', 'mode-3']),
        'ffss-fresnel': (['edge', 'screen', 'source'], ['screen', 'edge', 'source']),
        'ffss-gamma': (['panels', 'integrand', 'value'], ['integrand', 'panels', 'value']),
        'ffss-golden-spiral': (['turn', 'radius', 'seed'], ['radius', 'turn', 'seed']),
        'ffss-gorkov': (['trap', 'particle', 'wave'], ['particle', 'trap', 'wave']),
        'ffss-harmonic': (['sum', 'tone-a', 'tone-b'], ['tone-a', 'sum', 'tone-b']),
        'ffss-hydrogen': (['nucleus', 'orbital'], ['nucleus', 'orbital']),
        'ffss-jacobian': (['iterate', 'minimum', 'start'], ['minimum', 'iterate', 'start']),
        'ffss-klein-gordon': (['medium', 'packet'], ['medium', 'packet']),
        'ffss-maxwell': (['b-field', 'e-field', 'observer', 'source'], ['observer', 'e-field', 'source']),
        'ffss-auxetic': (['lattice', 'load'], ['lattice', 'load']),
        'ffss-pickup': (['wake', 'bed', 'tailgate'], ['bed', 'wake', 'tailgate']),
        'ffss-radar': (['target', 'echo', 'transmitter'], ['echo', 'target', 'transmitter']),
        'ffss-residue': (['contour', 'pole'], ['contour', 'pole']),
        'ffss-rigid-body': (['body', 'force', 'torque'], ['force', 'body', 'torque']),
        'ffss-schrodinger': (['psi:2', 'psi:1', 'psi:3'], ['psi:1', 'psi:2', 'psi:3']),
        'ffss-single-slit': (['slit', 'screen', 'source'], ['screen', 'slit', 'source']),
        'ffss-sphere-area': (['patch', 'pole', 'sphere'], ['pole', 'patch', 'sphere']),
        'ffss-swing-pump': (['pump', 'handle', 'tank'], ['handle', 'pump', 'tank']),
        'ffss-symbolic-wave': (['wave-number', 'phase', 'wavelength'], ['phase', 'wave-number', 'wavelength']),
        'ffss-higgs': (['origin', 'minus-vev', 'plus-vev'], ['minus-vev', 'origin', 'plus-vev']),
        'ffss-taut-string': (['ball', 'left', 'right'], ['left', 'ball', 'right']),
        'ffss-tetris': (['board', 'piece'], ['board', 'piece']),
        'ffss-ultracentrifuge': (['particle', 'axis', 'wall'], ['axis', 'particle', 'wall']),
        'ffss-unit-circle': (['angle', 'cosine', 'sine'], ['cosine', 'angle', 'sine']),
        'ffss-van-der-waals': (['gas', 'piston'], ['gas', 'piston']),
        'ffss-vicsek': (['neighbors', 'particle'], ['neighbors', 'particle']),
        'ffss-watt': (['coil', 'current', 'weight'], ['current', 'coil', 'weight']),
        'ffss-stokes-rim': (['field', 'rim'], ['field', 'rim']),
        'ffss-gauss': (['boundary', 'volume'], ['boundary', 'volume']),
        'ffss-laplace': (['integral', 'line'], ['integral', 'line']),
        'ffss-triangle-wave': (['harmonic', 'triangle'], ['harmonic', 'triangle']),
        'ffss-guide-vanes': (['runner', 'vanes'], ['runner', 'vanes']),
        'ffss-root-chamber': (['chamber', 'root'], ['chamber', 'root']),
        'ffss-flux': (['flux', 'loop'], ['flux', 'loop']),
        'ffss-light-bend': (['mass', 'ray'], ['mass', 'ray']),
        'ffss-cam-train': (['cam', 'ring'], ['cam', 'ring']),
        'ffss-quintic': (['mid', 'end', 'start'], ['end', 'mid', 'start']),
        'ffss-softmax': (['logit', 'probability'], ['logit', 'probability']),
        'ffss-attention': (['key', 'query', 'value'], ['query', 'key', 'value']),
        'ffss-synapse': (['synapse', 'post', 'pre'], ['post', 'synapse', 'pre']),
        'ffss-boot': (['cpu', 'memory', 'desktop', 'power'], ['desktop', 'memory', 'cpu', 'power']),
        'ffss-line-hop': (['fiber', 'server', 'wifi'], ['server', 'fiber', 'wifi']),
        'ffss-ic-card': (['flux', 'gate', 'approach', 'fare'], ['approach', 'flux', 'gate', 'fare']),
        'ffss-stave-frame': (['beam', 'post', 'stone'], ['post', 'beam', 'stone']),
        'ffss-stave-wall': (['seam', 'board', 'scale'], ['board', 'seam', 'scale']),
        'ffss-stave-roof': (['pitch', 'friction', 'snow'], ['friction', 'pitch', 'snow']),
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
