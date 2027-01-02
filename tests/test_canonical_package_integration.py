"""Verify actual cross-repository package imports without site packages or aliases."""
import itertools
import json
import os
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor"))
from cli_args import Command, build_env, run_command  # noqa: E402


def _isolated_python(case, *args, cwd=ROOT, timeout=60):
    # Only Aoi's isolation policy and assertion belong here; cli_args owns execution.
    env = build_env()
    for key in ("PYTHONPATH", "PYTHONHOME", "AOI_ROOT", "AOI_RESEARCH_CYCLE"):
        env.pop(key, None)
    command = Command((sys.executable, "-I", "-S", *args))
    result = run_command(command, cwd=cwd, env=env, timeout=timeout,
                         max_output_bytes=1_000_000)
    case.assertTrue(result.executed)
    case.assertFalse(result.timed_out, result.stdout + result.stderr)
    case.assertFalse(result.output_limited, result.stdout + result.stderr)
    case.assertEqual(result.returncode, 0, result.stdout + result.stderr)
    return result.stdout


class CanonicalPackages(unittest.TestCase):
    def test_ci_targets_current_ubuntu_and_python_boundaries(self):
        workflow = (ROOT / ".github/workflows/canonical-package-integration.yml").read_text(encoding="utf-8")
        self.assertIn("runs-on: ubuntu-26.04", workflow)
        self.assertNotIn("ubuntu-24.04", workflow)
        self.assertIn("python: ['3.12', '3.15']", workflow)

    def test_portfolio_browser_check_is_executed_in_existing_integration_lane(self):
        workflow = (ROOT / ".github/workflows/canonical-package-integration.yml").read_text(encoding="utf-8")
        self.assertIn("- 'tests/test_portfolio_gradio.py'", workflow)
        for repo in ("myon-bioinformatics.github.io", "PySaiyanWeBoo", "BrowserTestKit"):
            self.assertRegex(workflow, rf"repository: myon-bioinformatics/{repo}\n +ref: [0-9a-f]{{40}}(?: +# 📌 reviewed fixture)?\n")
        start = workflow.index("- name: Run actual Gradio, Chromium and Portfolio operations")
        end = workflow.index("- name: Preserve actual Portfolio integration evidence", start)
        step = workflow[start:end]
        for contract in ("if: matrix.python == '3.12'", "AOI_PORTFOLIO:", "AOI_STAGE:",
                         "AOI_PORTFOLIO_LIVE: '1'", "AOI_PYODIDE_MIRROR:",
                         "tests/test_portfolio_gradio.py --junitxml="):
            self.assertIn(contract, step)
        self.assertNotIn("continue-on-error", step)
        self.assertIn("repository: myon-bioinformatics/ONTO\n          ref: 41d1400cb9a75762343408e4e7e5077f8abc2f67", workflow)
        self.assertIn("AOI_GRAPH_REPLAY_ONTO_ROOT: ${{ github.workspace }}/.test-deps/graph-replay-onto", workflow)
        self.assertIn("repository: myon-bioinformatics/SciSeqInfSuites\n          ref: 68c3aa5d1cd327a62955dae5432859454fff9fe8", workflow)
        self.assertIn("AOI_MATH_REPLAY_SSIS_ROOT: ${{ github.workspace }}/.test-deps/math-replay-ssis", workflow)

    def run_python(self, *args, cwd=ROOT):
        return _isolated_python(self, *args, cwd=cwd)

    def test_context_ram_budget_with_actual_talkcompress_and_ssis(self):
        talk = os.environ.get("AOI_RAM_TALKCOMPRESS_ROOT")
        ssis = os.environ.get("AOI_ROTOR_REPLAY_SSIS_ROOT")
        if not talk or not ssis:
            self.skipTest("requires reviewed TalkCompress and SSIS providers")
        self.run_python("-c", r"""
import hashlib, sys
from pathlib import Path
root, talk, ssis = map(Path, sys.argv[1:])
for path, expected in (
    (talk / "talkcompress.py", "7f76538fd9f92b05fa00c05ef60a036466565e6e613251129752c406dc5dc42e"),
    (talk / "TokenCostHeuristic/token_cost_heuristic.py", "1e9ebcaecd9d04ea267b26af0a8df5a66ae4ec486e2727c0cdf995cf71c3b0b4"),
    (talk / "TokenCostHeuristic/fixtures/o200k_calib.json", "e5e0add0aa3795ca7e4dfc49dbf3fa4fa7474d61486836367994fcd20964de22"),
    (talk / "TokenCostHeuristic/fixtures/en_wordlist.txt", "15c9d8d29571d13f5e14cde864d3a8a7ccf36a2b78552358dd9f3d34a70f1387"),
    (ssis / "ssislib/circuit_law_reference.py", "31fbdb0840e8b3548cd0b53ad5145790113f7cfc6d0533987fd2be7509a412a5"),
):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, path
sys.path[:0] = [str(talk), str(ssis), str(root)]
import talkcompress
from ssislib.circuit_law_reference import electric_energy
from scripts.workshop_benchmark import attention_kv_bytes_per_token, inference_ram_budget
assert Path(talkcompress.__file__).resolve() == talk / "talkcompress.py"
question = "ジュールのSI基本単位は？"
short = "日本語で短く答える。確認できないことは不明とする。\n" + question
full = short + "\n" + "資料: 関係するリポジトリと説明を参照する。 " * 20
n_full, n_short = map(talkcompress.estimate_tokens, (full, short))
assert n_full > n_short > 0
# Qwen3.5-0.8B (six full-attention layers only), FP16 KV is assumed.
per_token = attention_kv_bytes_per_token(6, 2, 256)
args = dict(token_source="estimated", template_tokens=32, output_tokens=128,
            context_tokens=2048, weight_bytes=563036064, kv_bytes_per_token=per_token,
            available_bytes=8_000_000_000, available_source="device_spec")
a = inference_ram_budget(prompt_tokens=n_full, **args)
b = inference_ram_budget(prompt_tokens=n_short, **args)
c = inference_ram_budget(prompt_tokens=n_short, **dict(args, context_tokens=1024))
assert a["kv_payload_bytes"] == b["kv_payload_bytes"] == 24 * 2**20
assert c["kv_payload_bytes"] == 12 * 2**20
assert all(row["estimated_required_ram_bytes"] is None and row["ram_status"] == "unverified" for row in (a,b,c))
assert electric_energy(5, .5, 4) == 10  # illustrative constant electrical power, not measured phone energy
""", str(ROOT), talk, ssis)

    def test_reviewed_graph_replay_uses_actual_onto_toon_and_draw(self):
        provider = os.environ.get("AOI_GRAPH_REPLAY_ONTO_ROOT")
        if not provider:
            self.skipTest("set AOI_GRAPH_REPLAY_ONTO_ROOT to the reviewed ONTO checkout")
        self.run_python("-c", r'''
import hashlib, sys
from pathlib import Path
from xml.etree import ElementTree as ET
root, provider = map(lambda value: Path(value).resolve(), sys.argv[1:])
for relative, expected in (
    ("onto.py", "063d2472ffba2096e32df61154a5fddfb29de6e86d0ed4a430e578c711954cff"),
    ("ontolib/graph_algorithms.py", "687207de774a7857f6250f744bfbd64ad72c3dc2e18b4c05c36851796d29ca9a"),
    ("ontolib/__init__.py", "bac919d9cda3bcd68c9c72bf73ea37418d3f7cfac50af6afd351b1e4b6e4335b"),
):
    assert hashlib.sha256((provider / relative).read_bytes()).hexdigest() == expected, relative
sys.path[:0] = [str(root / "dragowing"), str(provider), str(root)]
from onto import Graph
from ontolib import graph_algorithms as ga
import dragowing
from aoi_paths import load_cli_args
assert Path(ga.__file__).resolve() == provider / "ontolib/graph_algorithms.py"
assert Path(dragowing.__file__).resolve() == root / "dragowing/dragowing.py"
codec = load_cli_args().load_vendored("aoi_graph_replay_toon", root / "vendor/json_structure.py")
g = Graph()
for node in "SABGZ":
    g.add(node, "Concept")
edges = [("S", "heavy", "A"), ("S", "light", "A"), ("S", "link", "B"),
         ("B", "link", "A"), ("B", "link", "G"), ("A", "link", "G")]
for edge in edges:
    g.link(*edge)
weights = dict(zip(edges, (9, 4, 1, 1, 3, 2)))
original = ga.dijkstra_trace(g, "S", weights=weights)
trace = codec.parse_toon(codec.dump_toon(original))
assert trace == original
assert trace["result"] == ga.dijkstra(g, "S", weights=weights)
assert ga.shortest_path(g, "S", "G", weights=weights) == ["S", "B", "G"]
assert trace["result"]["predecessor"] == dict(zip("SABGZ", (None, "B", "S", "B", None)))
assert [(e["source"], e["target"], e["weight"]) for e in trace["edges"]] == [
    ("S", "A", 4), ("S", "B", 1), ("A", "G", 2), ("B", "A", 1), ("B", "G", 3)]
expected = [
    ("settle", (0, None, None, None, None), "S"),
    ("relax", (0, 4, None, None, None), "S"),
    ("relax", (0, 4, 1, None, None), "S"),
    ("settle", (0, 4, 1, None, None), "SB"),
    ("relax", (0, 2, 1, None, None), "SB"),
    ("relax", (0, 2, 1, 4, None), "SB"),
    ("settle", (0, 2, 1, 4, None), "SBA"),
    ("relax", (0, 2, 1, 4, None), "SBA"),
    ("stale", (0, 2, 1, 4, None), "SBA"),
    ("settle", (0, 2, 1, 4, None), "SBAG"),
]
dist, settled = dict.fromkeys(trace["nodes"]), []
dist["S"] = 0
for event, (kind, distances, visits) in zip(trace["events"], expected, strict=True):
    assert event["kind"] == kind
    if kind == "relax" and event["improved"]:
        dist[event["target"]] = event["candidate"]
    if kind == "settle":
        settled.append(event["node"])
    assert tuple(dist.values()) == distances and "".join(settled) == visits
    labels = {n: f"{n}: {dist[n] if dist[n] is not None else '未到達'}" for n in trace["nodes"]}
    spec = dragowing.graph_figure(
        trace["nodes"], [(e["source"], e["target"]) for e in trace["edges"]],
        directed=True, node_labels=labels, edge_labels=[str(e["weight"]) for e in trace["edges"]],
        node_colors=["#26834A" if n in settled else "#A0A0A0" for n in trace["nodes"]])
    texts = " ".join(ET.fromstring(dragowing.figure_svg(spec)).itertext())
    assert all(label in texts for label in labels.values()), texts
assert dist == trace["result"]["distance"]
assert trace["events"][7]["improved"] is False
assert trace["events"][8]["node"] == "A" and trace["events"][8]["cost"] == 4
''', str(ROOT), provider)

    def test_canonical_toon_definition_graph_reuses_implementations(self):
        onto = os.environ.get("AOI_GRAPH_REPLAY_ONTO_ROOT")
        otl = os.environ.get("AOI_KG_OTL_ROOT")
        maki = os.environ.get("AOI_KG_MAKIMONO_ROOT")
        if not all((onto, otl, maki)):
            self.skipTest("requires reviewed ONTO, OnTautoLogy and MAKIMONO definition sources")
        self.run_python("-c", r'''
import hashlib, json, re, sys, zlib
from pathlib import Path
root, onto_root, otl_root, maki_root = map(lambda value: Path(value).resolve(), sys.argv[1:])
sys.path[:0] = [str(onto_root), str(otl_root), str(root)]
from ontolib import knowledgegraph as kg
from ontolib import graph_algorithms as ga
from onto import Graph
import ontautology as otl
from research import unitcalc
from ontolib.ontology import turtle
from aoi_paths import load_cli_args
assert Path(kg.__file__).resolve() == onto_root / "ontolib/knowledgegraph.py"
for name, expected in (("knowledgegraph.py", "9c1b3e4c689cec50fa7c8bac43164f81b7f246a2cd8b91d8736ba09d8aafe43b"), ("ontology.py", "420b6e0ddd32b691c1da0e572b49b66bd7972fd871ede81910ebac54d671fb4f")):
    assert hashlib.sha256((onto_root / "ontolib" / name).read_bytes()).hexdigest() == expected
assert Path(otl.__file__).resolve() == otl_root / "ontautology.py"
codec = load_cli_args().load_vendored("aoi_kg_definition_toon", root / "vendor/json_structure.py")
def digest(raw): return hashlib.sha256(raw).hexdigest()
def source(identifier, raw, **extra): return {"id": identifier, "sha256": digest(raw), **extra}
# One author-supplied TOON, both real calculation and graph projection.
power = """calculation:
  symbols[2]{symbol,label,value,unit}:
    P,送る電力,1000,W
    V,電圧,100,V
  results[1]{symbol,label,expression,unit}:
    I,電流,P / V,A
"""
# A different V (volume), a declared T that shadows a unit, and a result depending on the previous unrounded result.
readme = (root / "research/unitcalc/README.md").read_bytes()
blocks = re.findall(r"^```toon\n(calculation:\n.*?)^```[ \t]*$", readme.decode(), re.M | re.S)
gas, = [block for block in blocks if codec.parse_toon(block)["calculation"].get("title") == "理想気体の体積"]
energy, = [block for block in blocks if codec.parse_toon(block)["calculation"].get("title") == "電力量と有効なエネルギー"]
results = []
for definition, origin in [(power, source("power-example", power.encode())),
                           (gas, source("Aoi/research/unitcalc/README.md#calculation", readme,
                                        block_sha256=digest(gas.encode()))),
                           (energy, source("energy-example", readme, block_sha256=digest(energy.encode())))]:
    record = codec.parse_toon(definition)
    structural = kg.record_graph(record, source=origin)
    assert kg.record_from_graph(codec.parse_toon(codec.dump_toon(structural))) == record
    checked = unitcalc.calculate(record["calculation"])
    graph = kg.table_graph(checked, scope=origin["id"])
    assert codec.parse_toon(codec.dump_toon(graph)) == graph
    nodes = {n["id"]: n for n in graph["nodes"]}
    for row in checked["results"]:
        n = nodes[origin["id"] + "/" + row.get("id", row["symbol"])]
        assert (n["shown"], n["kind"], n["ok"]) == (row["shown"], row["kind"], row["ok"])
        assert {e["target"] for e in graph["edges"] if e["source"] == n["id"] and e["relation"] == "uses"} == {origin["id"] + "/" + x for x in row["uses"]} | {"Constant:" + x for x in row["constants"]}
    assert 'urn:onto:' in turtle(graph)
    results.append(graph)
joined = kg.join_graphs(results)
assert len({n["id"] for n in joined["nodes"]}) == len(joined["nodes"])
assert any(n["id"] == "power-example/I" and n["shown"] == "= 10 A" for n in joined["nodes"])
by_id = {n["id"]: n for n in joined["nodes"]}
assert by_id["energy-example/efficiency"]["symbol"] == "η" and by_id["energy-example/efficiency"]["role"] == "constant"
assert by_id["energy-example/useful_energy"]["shown"] == "= 576000 J"
assert by_id["energy-example/energy_loss"]["shown"] == "= 144000 J"
assert any(e["source"] == "energy-example/useful_energy" and e["target"] == "energy-example/efficiency" and e["relation"] == "uses" for e in joined["edges"])
assert any(n["id"] == "power-example/V" and n["name"] == "電圧" for n in joined["nodes"])
assert any(n["id"] == "Aoi/research/unitcalc/README.md#calculation/V" and n["name"] == "体積" for n in joined["nodes"])
assert any(e["relation"] == "uses" and e["source"].endswith("#calculation/m") and e["target"].endswith("#calculation/V") for e in joined["edges"])
# An expected rejection is a successful check, not an asserted numerical answer.
bad = {"results": [{"symbol":"X", "expression": "1 m + 1 s", "expect": "rejected"}]}
negative = kg.table_graph(unitcalc.calculate(bad), scope="negative")
n = next(n for n in negative["nodes"] if n["id"] == "negative/X")
assert n["kind"] == "rejected" and n["ok"] is True and "shown" not in n and "value" not in n
assert not any(e["relation"] == "measuredIn" for e in negative["edges"])
assert all(n["id"] != "power-example/V" for n in kg.slice_graph(joined, "Aoi/research/unitcalc/README.md#calculation/m", direction="out", depth=2)["nodes"])
# Existing non-calculation implementation definition: no new ontology registry or exports table.
raw = (maki_root / "makimonolib/render_sources.toon").read_bytes()
assert digest(raw) == "bc8e7c1f5760b06e41042af8a8eac5825faae7860d47f91b8eb688c9c771937e"
manifest = codec.parse_toon(raw)
provider_graph = kg.record_graph(manifest, source=source("MAKIMONO/makimonolib/render_sources.toon", raw))
assert kg.record_from_graph(codec.parse_toon(codec.dump_toon(provider_graph))) == manifest
assert manifest["providers"]["markdown"]["repository"] == "myon-bioinformatics/markdown"
assert "toon_fence_renderer" in manifest["providers"]["markdown"]["exports"]
# Existing actual concept ledger: graph generation, source identity and binary roundtrip.
raw = (otl_root / "examples/concepts.jsonl").read_bytes()
assert digest(raw) == "ee0f616ddeb774ffea2e33379fca0891abfaec9fbd51a4007c69e1ff3f280071"
corpus = otl.concept_view(otl.parse_concept_corpora(raw.decode()))
concepts = otl.concept_edges(corpus)
assert len(concepts["nodes"]) == 731 and len(concepts["edges"]) == 1469
assert kg.build_graph(concepts["nodes"], concepts["edges"], schema=concepts["schema"]) == concepts
serialized = codec.dump_toon(concepts).encode(); binary = zlib.compress(serialized, 9)
assert codec.parse_toon(zlib.decompress(binary)) == concepts
# Source-derived graph vectors compare neighbors, never promote hypothesis edges into facts.
typed = Graph()
for node in concepts["nodes"]:
    typed.add(node["id"], node["type"])
for edge in concepts["edges"]:
    if edge.get("basis") == "observed" and edge["kind"] in {"hasName", "hasElement", "narrower", "similarTo"}:
        typed.link(edge["source"], edge["kind"], edge["target"])
vectors = ga.fast_random_projection(typed, 64, seed=42, self_influence=1, iteration_weights=(0,1,1))
selected = {n["id"]: vectors[n["id"]] for n in concepts["nodes"] if n["type"] == "Concept"}
packed = {key: kg.pack_vector(v) for key,v in selected.items()}
normal, reduced = ga.neighbors(selected,k=5), ga.neighbors(packed,k=5)
assert len(selected) == 85 and sum(normal[k][0][0] == reduced[k][0][0] for k in normal) == 85
assert sum(len({x[0] for x in normal[k]} & {x[0] for x in reduced[k]}) for k in normal) >= 415
# The ledger does not contain Joule. Similarity can only nominate candidates.
assert "ジュール" not in corpus["concepts"]
''', str(ROOT), onto, otl, maki)

    def test_graph_rag_retrieves_source_through_canonical_mcp(self):
        onto = os.environ.get("AOI_GRAPH_REPLAY_ONTO_ROOT")
        maki = os.environ.get("AOI_KG_MAKIMONO_ROOT")
        if not onto or not maki:
            self.skipTest("requires reviewed ONTO and MAKIMONO")
        self.run_python("-c", r'''
import hashlib, re, sys
from pathlib import Path
root, onto, maki = map(Path, sys.argv[1:])
sys.path[:0] = [str(onto), str(maki), str(root)]
from ontolib import knowledgegraph as kg
from research import graph_rag_evaluate as rag, unitcalc
from makimonolib.mcp_inprocess import Session
from aoi_paths import load_cli_args
codec = load_cli_args().load_vendored("aoi_rag_toon", root / "vendor/json_structure.py")
sha = lambda raw: hashlib.sha256(raw).hexdigest()
assert sha((maki / "makimonolib/mcp_inprocess.py").read_bytes()) == "d48287919b3113225f9da9441cbbae05e61dd6acdd17e3abab8d9aecd40486da"
readme = (root / "research/unitcalc/README.md").read_text()
gas, = [block for block in re.findall(r"^```toon\n(calculation:\n.*?)^```[ \t]*$", readme, re.M | re.S)
        if codec.parse_toon(block)["calculation"].get("title") == "理想気体の体積"]
sources = {"gas": gas.encode(), "maki": (maki / "makimonolib/render_sources.toon").read_bytes(),
           "fixture": b"note: QZX9_NONEXISTENT_12345"}
entries, graphs = [], {}
for key, raw in sources.items():
    g = kg.record_graph(codec.parse_toon(raw), source={"id": key, "sha256": sha(raw)})
    graphs[key] = codec.dump_toon(g).encode()
    entries.append({"id":key,"repository":"myon-bioinformatics/Aoi" if key=="gas" else "myon-bioinformatics/MAKIMONO",
                    "commit":("ab632c7af9fe937187b1a7f2b257e400b70b4c55" if key=="gas" else "b586f3b9c1248b0223d778f88980199dab1c5364" if key=="maki" else "synthetic"),
                    "path":"research/unitcalc/README.md" if key=="gas" else "makimonolib/render_sources.toon",
                    "content_sha256":sha(raw),"graph_sha256":sha(graphs[key]),"status":"projected_structure",
                    "scope":"fixture" if key=="fixture" else "source_or_data"})
read_source = lambda row: sources[row["id"]]
read_graph = lambda row: graphs[row["id"]]
index = rag.build_index(entries, read_graph, codec=codec, kg=kg)
assert set(index["docs"]) == {"gas", "maki"}
packed = rag.pack_index(index)
assert rag.unpack_index(packed, sha256=sha(packed)) == index
try:
    rag.unpack_index(packed+b"!", sha256=sha(packed))
except ValueError:
    pass
else:
    raise AssertionError("corrupt binary accepted")
kwargs = dict(codec=codec, kg=kg)
run = rag.mcp_runner(index, entries, read_source, read_graph, **kwargs)
session = Session(rag.mcp_tools(), run, calls=2, clip=1200)
assert session.request("tools/list")["result"]["tools"][0]["name"] == "rag_lookup"
q = "理想気体の体積"
assert session.ask(q)["offered"] == ["rag_lookup"]
assert session.openai_tools()[0]["function"]["name"] == "rag_lookup"
response = session.request("tools/call", {"name":"rag_lookup", "arguments":{"query":q}})["result"]
result = response["structuredContent"]
assert result["status"] == "verified_source" and result["source"]["id"] == "gas"
assert result["toon"].encode() == sources["gas"]
assert not response["content"][0]["text"].splitlines()[0].endswith(":1")  # no invented source line
natural = "理想気体の体積のTOON定義で、圧力 p の値と単位は何と書かれていますか？"
answer = rag.lookup(natural, index, entries, read_source, read_graph, **kwargs)
assert answer["status"] == "verified_source", answer
assert answer["source"]["id"] == "gas" and "理想気体の体積" in answer["source"]["matched_anchors"]
# Another definition has exactly the same title but a distinct pressure: the
# graph's lexical score does not make one of those factual contexts canonical.
raw = sources["gas"].replace(b"101325", b"202650")
assert raw != sources["gas"]
sources["other-gas"] = raw
graphs["other-gas"] = codec.dump_toon(kg.record_graph(codec.parse_toon(raw), source={"id":"other-gas","sha256":sha(raw)})).encode()
other = {**entries[0], "id":"other-gas", "content_sha256":sha(raw), "graph_sha256":sha(graphs["other-gas"]), "commit":"synthetic", "line":12}
with_other = [*entries, other]
other_index = rag.build_index(with_other, read_graph, **kwargs)
ambiguous = rag.lookup(natural, other_index, with_other, read_source, read_graph, **kwargs)
assert ambiguous["status"] == "ambiguous", ambiguous
assert {r["id"] for r in ambiguous["matched_sources"]} == {"gas", "other-gas"}
assert "toon" not in ambiguous
# A short Latin label embedded inside an unrelated identifier must not count as evidence.
axis = b"axis:\n  title: Arrow direction\n  rows[1]{label}:\n    none"
sources["axis"] = axis
graphs["axis"] = codec.dump_toon(kg.record_graph(codec.parse_toon(axis), source={"id":"axis","sha256":sha(axis)})).encode()
axis_row = {**entries[0], "id":"axis", "content_sha256":sha(axis), "graph_sha256":sha(graphs["axis"]), "commit":"synthetic"}
axis_index = rag.build_index([axis_row], read_graph, **kwargs)
assert rag.lookup("QZX9_NONEXISTENT_12345", axis_index, [axis_row], read_source, read_graph, **kwargs)["status"] == "unverified"
assert unitcalc.calculate(codec.parse_toon(result["toon"])["calculation"])["results"][0]["shown"] == "≈ 48.9308 L"
assert session.call("rag_lookup", {"query":q})["ok"]
assert session.call("rag_lookup", {"query":q})["ok"]
assert not session.call("rag_lookup", {"query":q})["ok"]
assert "error" in session.request("tools/call", {"name":"rag_lookup", "arguments":{"query":q,"path":"../private"}})
assert "error" in session.request("tools/call", {"name":"rag_lookup", "arguments":{"query":"a"*201}})
assert rag.lookup("QZX9_NONEXISTENT_12345", index, entries, read_source, read_graph, **kwargs)["status"] == "unverified"
for bad_source, bad_graph in ((lambda r: b"changed", read_graph), (read_source, lambda r: b"changed")):
    assert rag.lookup(q, index, entries, bad_source, bad_graph, **kwargs)["status"] == "unverified"
assert rag.lookup(q, index, entries, read_source, read_graph, max_source_chars=1, **kwargs)["status"] == "unverified"
''', str(ROOT), onto, maki)

    def test_math_replay_uses_actual_expression_matrix_ising_toon_and_draw(self):
        provider = os.environ.get("AOI_MATH_REPLAY_SSIS_ROOT")
        if not provider:
            self.skipTest("set AOI_MATH_REPLAY_SSIS_ROOT to reviewed SSIS checkout")
        self.run_python("-c", r'''
import collections, copy, hashlib, math, sys
from pathlib import Path
from xml.etree import ElementTree as ET
root, provider = map(lambda value: Path(value).resolve(), sys.argv[1:])
for relative, expected in (
    ("__init__.py", "1fdcb60d0d896046dd754dad4a0156e522840523c06ad01fd2f0275eedffa945"),
    ("ising_chain_reference.py", "9cb287bce07345a83545b8802c617d8d57a1f1a35eb3cc49d1bf1a63e31f110e"),
    ("kinetic_theory_reference.py", "5d7f5c65d2b66b25b83df1fad4f878d0a5e6adbebd40243d790a470784274cde"),
    ("vacuum_validation.py", "a73f8471538f55ce219314da5f9da549027211a2ac9014867d8cf1ae4a81340a"),
    ("optimization_primitives.py", "eafe1e89f647640ba0801511aa4e5a1e6c6f1a4b8a3a0b5a76995e301c58883a"),
    ("exam_science_common.py", "672f29f6bec867fdd14ed139ef1820a1166a599ed845f0d794754c8a0c81bc0f"),
):
    assert hashlib.sha256((provider / "ssislib" / relative).read_bytes()).hexdigest() == expected, relative
sys.path[:0] = [str(root / "pythdragoras"), str(root / "dragowing"), str(provider), str(root)]
from research.math_replay import build_cases, cumulative_case, limit_case, _chain_energy
from funclib import expressions
from pythlib import matrix_factors
from ssislib import ising_chain_reference, optimization_primitives
import dragowing
from aoi_paths import load_cli_args
assert Path(expressions.__file__).resolve() == root / "funclib/expressions.py"
assert Path(matrix_factors.__file__).resolve() == root / "pythdragoras/pythlib/matrix_factors.py"
assert Path(ising_chain_reference.__file__).resolve() == provider / "ssislib/ising_chain_reference.py"
assert Path(optimization_primitives.__file__).resolve() == provider / "ssislib/optimization_primitives.py"
assert Path(dragowing.__file__).resolve() == root / "dragowing/dragowing.py"
codec = load_cli_args().load_vendored("aoi_math_replay_toon", root / "vendor/json_structure.py")
original = build_cases()
data = codec.parse_toon(codec.dump_toon(original))
assert data == original
# Stored Markdown+TOON is an observed example, not a second calculator. Keep
# exact discrete structure and allow only tiny cross-platform float variation.
stored = codec.parse_toon((root / "research/math_replay.md").read_text(encoding="utf-8").split("```toon\n", 1)[1].split("\n```", 1)[0])
def same(observed, expected):
    if type(expected) is float or type(observed) is float:
        return type(observed) in (float, int) and type(expected) in (float, int) and math.isclose(
            observed, expected, rel_tol=1e-12, abs_tol=1e-300)
    if type(observed) is not type(expected):
        return False
    if type(expected) is dict:
        return set(observed) == set(expected) and all(same(observed[k], expected[k]) for k in expected)
    if type(expected) is list:
        return len(observed) == len(expected) and all(same(a,b) for a,b in zip(observed,expected))
    return observed == expected
assert same(data, stored), "record differs from independently verified fixture"
add, mul = data["cumulative"]
assert [r["value"] for r in add["rows"]] == [0, 3, 1, 6, 10]
assert [r["value"] for r in mul["rows"]] == [1, 2, -6, -24, 0]
assert cumulative_case("sum", [1e16, 1, -1e16])["result"] == 1
for operation, terms in (("sum", []), ("product", [1, float("inf")]), ("bad", [1, 2])):
    try:
        cumulative_case(operation, terms)
    except ValueError:
        pass
    else:
        raise AssertionError((operation, terms))
matrix = data["matrix"]
assert [r["requested_rank"] for r in matrix["rows"]] == [1, 2, 3]
assert [r["max_abs_error"] for r in matrix["rows"]] == [2, 1, 0]
assert [r["accepted"] for r in matrix["rows"]] == [False, True, True]
assert matrix["rows"][-1]["approximation"] == matrix["source"]
bad = matrix_factors.matrix_approximation(matrix["source"], rank=1, max_abs_error=1)
bad["accepted"] = True
try:
    matrix_factors.matrix_approximation_view(matrix["source"], bad)
except ValueError:
    pass
else:
    raise AssertionError("over-budget matrix was accepted")
limit = data["limit"]
lim = limit["rows"]
assert limit["natural_log_reference"] == 1 and limit["reference"] == math.e
assert limit["scope"] == "numerical_samples_not_proof"
assert [r["n"] for r in lim] == [1, 2, 4, 8, 16, 32, 64, 128, 1024, 1048576]
assert all(r["natural_log_n"] == math.log(r["n"]) for r in lim)
assert all(math.isclose(r["scaled_natural_log"], r["n"] * math.log1p(1/r["n"]), rel_tol=1e-15) for r in lim)
assert all(r["value"] == math.exp(r["scaled_natural_log"]) for r in lim)
assert all(r["natural_log_error"] == abs(1 - r["scaled_natural_log"]) for r in lim)
assert all(r["absolute_error"] == abs(math.e - r["value"]) for r in lim)
assert all(a["absolute_error"] > b["absolute_error"] and a["natural_log_error"] > b["natural_log_error"]
           for a, b in zip(lim, lim[1:]))
assert all(r["value"] < math.e and r["scaled_natural_log"] < 1 for r in lim)
# Independent high-precision Decimal calculation, including the n where float(1 + 1/n) collapses to 1.
from decimal import Decimal, localcontext
with localcontext() as ctx:
    ctx.prec = 70
    for row in limit_case([1, 2, 128, 1048576, 10**16])["rows"]:
        n = Decimal(row["n"])
        exact_log = n * (1 + 1/n).ln()
        assert math.isclose(row["scaled_natural_log"], float(exact_log), rel_tol=1e-15)
        assert math.isclose(row["value"], float(exact_log.exp()), rel_tol=1e-15)
assert (1 + 1/10**16)**10**16 == 1.0
assert math.isclose(limit_case([10**16])["rows"][0]["value"], math.e, rel_tol=1e-15)
for invalid in (0, -1, True):
    try:
        limit_case([invalid])
    except ValueError:
        pass
    else:
        raise AssertionError(invalid)
ising = data["ising"]
premises = ising["premises"]
j, t = premises["coupling_j"], premises["temperature_k"]
assert (premises["spins"], t, premises["boundary"], premises["field"]) == (4, 300, "periodic", "zero")
finite = ising["finite_partition"]
rows = finite["rows"]
assert len(rows) == 16 and len({tuple(r["spins"]) for r in rows}) == 16
assert collections.Counter(round(r["energy_j"]/j) for r in rows) == {-4: 2, 0: 12, 4: 2}
expected = 2*math.exp(4) + 12 + 2*math.exp(-4)
assert math.isclose(expected, (2*math.cosh(1))**4 + (2*math.sinh(1))**4, rel_tol=1e-14)
assert math.isclose(finite["partition"], expected, rel_tol=1e-14)
assert all(math.isclose(r["product_weight"], r["weight"], rel_tol=1e-14) for r in rows)
assert finite["bond_product_example"]["result"] == rows[0]["product_weight"]
assert all(math.isclose(r["partition_partial"], math.fsum(x["weight"] for x in rows[:i]), rel_tol=1e-14)
           for i, r in enumerate(rows, 1))
# Independent negatives catch omitted closure and incorrect absolute coupling.
open_z = math.fsum(math.exp(sum(a*b for a,b in zip(r["spins"], r["spins"][1:]))) for r in rows)
assert not math.isclose(open_z, expected, rel_tol=1e-3)
odd = list(__import__("itertools").product((-1, 1), repeat=3))
for sign in (-1, 1):
    z = math.fsum(math.exp(-_chain_energy(s, sign*j)/j) for s in odd)
    assert math.isclose(z, (2*math.cosh(sign))**3 + (2*math.sinh(sign))**3, rel_tol=1e-14)
assert _chain_energy((1, 1, 1, 1), 0.0) == 0
phys = ising["physical_reference"]
assert phys["scope"] == "thermodynamic_limit" and phys["energy_scale_j"] == 1e-21
assert math.isclose(phys["rows"][1]["energy_per_spin_j"], -j*math.tanh(1), rel_tol=1e-14)
assert all(a["energy_per_spin_j"] < b["energy_per_spin_j"] for a,b in zip(phys["rows"], phys["rows"][1:]))
met = ising["metropolis"]
assert met["scope"] == "fixed_temperature_short_trace_not_equilibrium_estimate"
assert (met["accepted_count"], met["rejected_count"]) == (4, 28)
assert len(met["rows"]) == premises["steps"]
for index, row in enumerate(met["rows"]):
    assert row["step"] == index + 1
    before, candidate, after = map(tuple, (row["before"], row["candidate"], row["after"]))
    assert sum(a != b for a,b in zip(before,candidate)) == 1
    assert after == (candidate if row["accepted"] else before)
    assert row["energy_j"] == _chain_energy(after, j)
    if index:
        assert row["before"] == met["rows"][index-1]["after"]
    if row["delta_energy_j"] <= 0:
        assert row["accepted"]
assert any(r["accepted"] and r["delta_energy_j"] > 0 for r in met["rows"])
assert any(not r["accepted"] for r in met["rows"])
# Render the same numeric records through DRAW, never a second renderer.
specs = [
    (dragowing.series_figure([r["step"] for r in add["rows"]], [r["value"] for r in add["rows"]],
                            title="Cumulative sum", x_title="term", y_title="sum"), "Cumulative sum"),
    (dragowing.series_figure([r["step"] for r in mul["rows"]], [r["value"] for r in mul["rows"]],
                            title="Cumulative product", x_title="term", y_title="product"), "Cumulative product"),
    (dragowing.matrix_figure(["1","2","3"], ["1","2","3"], matrix["rows"][0]["approximation"],
                            title="Rank 1", color_range=(0,4)), "Rank 1"),
    (dragowing.series_figure([r["natural_log_n"] for r in lim], [r["scaled_natural_log"] for r in lim],
                            title="Natural-log limit", x_title="ln n", y_title="n ln(1+1/n)",
                            y_guides=[1, 1, 1]), "Natural-log limit"),
    (dragowing.series_figure([r["natural_log_n"] for r in lim], [r["value"] for r in lim],
                            title="Exponentiated limit", x_title="ln n", y_title="exp",
                            y_guides=[math.e, math.e, math.e]), "Exponentiated limit"),
    (dragowing.series_figure([r["temperature_k"] for r in phys["rows"]],
                            [r["energy_per_spin_j"]/phys["energy_scale_j"] for r in phys["rows"]],
                            title="Ising energy", x_title="T [K]", y_title="U/N [10^-21 J]"), "U/N [10^-21 J]"),
    (dragowing.series_figure([r["step"] for r in met["rows"]], [r["magnetization_per_spin"] for r in met["rows"]],
                            title="Metropolis trace", x_title="attempt", y_title="m"), "Metropolis trace"),
]
for spec, label in specs:
    svg = ET.fromstring(dragowing.figure_svg(spec))
    assert svg.tag.endswith("svg") and label in " ".join(svg.itertext()), label
''', str(ROOT), provider)

    def test_cyclotomic_replay_uses_actual_group_and_provider_observations(self):
        ssis = os.environ.get("AOI_ROTOR_REPLAY_SSIS_ROOT")
        ffss = os.environ.get("AOI_ROTOR_REPLAY_FFSS_ROOT")
        if not ssis and not ffss:
            self.skipTest("requires both reviewed replay providers")
        self.assertTrue(ssis and ffss)
        self.run_python("-c", r"""
import hashlib, math, sys
from pathlib import Path
root, ssis, ffss = map(lambda value: Path(value).resolve(), sys.argv[1:])
for path, expected in (
    (ssis/"ssislib/crystal_lattice_reference.py", "adf0decf1fdd422cae7cf39a047744f4ee2ee236164d8e3d4c6b3148f423e9be"),
    (ffss/"fluidlib/cyclotomic_orbit_sim.py", "d9510309f22bfe8c97f857e430f9e2af7e1669002da23f6c2a5055c094c31b33"),
    (ffss/"fluidlib/observation_axis.py", "18367c6595e12b756aa0c246aa6f83e6b84e313913ef161a672438172de23d7b"),
    (ffss/"fluidlib/simulation_inputs.py", "be51c93732423d64250fdfdb39df05539c0fb672a979c83242af8704e405c690"),
):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, path
sys.path[:0] = [str(root), str(ssis), str(ffss)]
from research.cyclotomic_replay import build_record, cyclic_projection
from grouplib import cyclotomic
from ssislib import crystal_lattice_reference
from fluidlib import cyclotomic_orbit_sim
from aoi_paths import load_cli_args
assert Path(cyclotomic.__file__).resolve() == root/"grouplib/cyclotomic.py"
assert Path(crystal_lattice_reference.__file__).resolve() == ssis/"ssislib/crystal_lattice_reference.py"
assert Path(cyclotomic_orbit_sim.__file__).resolve() == ffss/"fluidlib/cyclotomic_orbit_sim.py"
codec = load_cli_args().load_vendored("cyclotomic_replay_toon", root/"vendor/json_structure.py")
data = build_record()
assert data == codec.parse_toon(codec.dump_toon(data))
stored = codec.parse_toon((root/"research/cyclotomic_replay.md").read_text(encoding="utf-8").split("```toon\n", 1)[1].split("\n```", 1)[0])
# Numerical libm/RK4 roundoff is allowed, but no missing keys/rows or
# arbitrary absolute clipping of tiny coordinates/levels.
def same(a, b):
    if type(a) in (int, float) and type(b) in (int, float):
        return math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-14)
    if type(a) is not type(b): return False
    if type(a) is list: return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    if type(a) is dict: return a.keys()==b.keys() and all(same(a[k], b[k]) for k in a)
    return a==b
assert same(data, stored)
assert data["schema"] == "aoi-cyclotomic-replay/2"
assert [a["order"] for a in data["angles"]] == list(range(1,17))
assert [a["order"] for a in data["angles"] if a["restriction"]["allowed"]] == [1,2,3,4,6]
assert data["angles"][0]["angle_deg"] == 0 and data["angles"][0]["angle_step_deg"] == 360
assert data["angles"][0]["phase_indices"] == [0,0]
for row, saved in zip(data["angles"], stored["angles"], strict=True):
    n = row["order"]
    assert row["phase_indices"] == saved["phase_indices"] == list(range(n)) + [0]
    assert all(type(k) is int for k in saved["phase_indices"])
    assert math.isclose(row["angle_step_deg"] * n, 360.0, abs_tol=1e-12)
    assert row["points"][0] == row["points"][-1] == [1,0]
    assert len(row["points"]) == n + 1 and len(set(map(tuple, row["points"][:-1]))) == n
    assert row["character_orthogonality_error"] < 1e-12
    if n in (1,2,3,4,6):
        assert len(row["integer_points"]) == n + 1
        assert len(set(map(tuple, row["integer_points"][:-1]))) == n
        assert row["integer_points"][0] == row["integer_points"][-1] == [1,0]
        assert row["integer_points"] == saved["integer_points"]
        assert all(type(v) is int for p in saved["integer_points"] for v in p)
    else:
        assert "integer_points" not in row and row["ring"] == "cyclotomic"
    for k, (x,y) in zip(row["phase_indices"], row["points"], strict=True):
        expected = complex(math.cos(math.tau*k/n), math.sin(math.tau*k/n))
        assert abs(complex(x,y) - expected) < 1e-12
for n in range(1,65):
    row = cyclic_projection(n)
    assert row["order"] == n and row["phase_indices"] == list(range(n)) + [0]
    assert row["points"][0] == row["points"][-1] == [1,0]
for bad in (0, -1, True, 1.0, 65):
    try:
        cyclic_projection(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"invalid cyclic order accepted: {bad}")
m = data["monomial"]
assert m["operator_order"] == 4
assert [case["return_step"] for case in m["cases"]] == [4,1,4]
for case, stored_case in zip(m["cases"], stored["monomial"]["cases"], strict=True):
    initial = list(map(lambda p: complex(*p), case["initial"]))
    assert len(case["observations"]) == 9
    for row in case["observations"]:
        k = row["step"]
        expected = ((1j**k)*initial[0], initial[1])
        for value, z in zip(row["z"], expected, strict=True):
            scale = max(abs(z), 1e-30)
            assert abs(complex(*value)-z)/scale < 1e-12
    assert case["initial"] == stored_case["initial"]  # retain 1e-12 input exactly
assert m["cases"][2]["observations"][1]["z"][0][1] == 1e-12
assert stored["monomial"]["cases"][2]["observations"][1]["z"][0][1] == 1e-12
for record in data["bloch"]:
    n = record["sites"]
    ref, walk = record["reference"], record["walk"]
    expected = sorted((-2., 0., 0., 2.) if n==4 else (-2., -1., -1., 1., 1., 2.))
    assert all(abs(a-b)<1e-12 for a,b in zip(ref["sorted_levels_ev"], expected, strict=True))
    assert walk["max_norm_error"] < 1e-6 and walk["max_bloch_error"] < 1e-5
    assert all(abs(sum(row["probabilities"])-1)<1e-6 for row in walk["observations"])
    if n == 4:
        c,s=math.cos(walk["duration_s"]), math.sin(walk["duration_s"])
        assert all(abs(a-b)<1e-8 for a,b in zip(walk["final_probabilities"], (c**4,c*c*s*s,s**4,c*c*s*s), strict=True))
""", str(ROOT), ssis, ffss)

    def test_serial_transfer_provider_precision_matrix(self):
        """Broad FFSS/SSIS numerical integration, independent of Portfolio UI and authored prose."""
        ssis = os.environ.get("AOI_ROTOR_REPLAY_SSIS_ROOT")
        ffss = os.environ.get("AOI_ROTOR_REPLAY_FFSS_ROOT")
        if not ssis and not ffss:
            self.skipTest("set both reviewed rotor provider checkouts")
        self.assertTrue(ssis and ffss, "serial transfer integration needs both reviewed providers")
        result = _isolated_python(self, "-c", r'''
import hashlib, math, sys
from decimal import Decimal, localcontext
from itertools import product
from pathlib import Path
ssis, ffss = map(lambda value: Path(value).resolve(), sys.argv[1:])
# These are the actual transitive files used by the Portfolio lock; the
# already-reviewed Aoi checkout contains the identical bytes.
for provider, relative, expected in (
    (ffss, "fluidlib/three_box_sim.py", "cfe1ffa16d9f81520bbae4f8341799b556c7b4e87441c0889bbe9c5a57aa82cb"),
    (ffss, "fluidlib/rk4.py", "0484a3b8d9d1b8440f936ce10c1ad9876188ea209323c5cc5e1733ec7845748d"),
    (ffss, "fluidlib/observation_axis.py", "18367c6595e12b756aa0c246aa6f83e6b84e313913ef161a672438172de23d7b"),
    (ffss, "fluidlib/simulation_inputs.py", "be51c93732423d64250fdfdb39df05539c0fb672a979c83242af8704e405c690"),
    (ffss, "fluidlib/__init__.py", "7fdbe9de6a9706ba5aad6bf5d19664d1e7d62e90808d0fa85fbfceea12f10a1e"),
    (ssis, "ssislib/math_primitives.py", "253a5eaa519f7881c9805b29dd6cef4b5794c3808ef4c152350b345c8bc9744e"),
    (ssis, "ssislib/vacuum_validation.py", "a73f8471538f55ce219314da5f9da549027211a2ac9014867d8cf1ae4a81340a"),
    (ssis, "ssislib/__init__.py", "b0305d1e8e0f522d586975e1f7bb9e53d26ac146518a14f31c06cb36c1195125"),
):
    assert hashlib.sha256((provider / relative).read_bytes()).hexdigest() == expected, relative
sys.path[:0] = [str(ssis), str(ffss)]
from fluidlib import three_box_sim as sim
from ssislib import math_primitives as ref
assert Path(sim.__file__).resolve() == ffss / "fluidlib/three_box_sim.py"
assert Path(ref.__file__).resolve() == ssis / "ssislib/math_primitives.py"

def run(a, b, end, initial=100):
    data = sim.simulate_three_box(duration=end, steps=9600, a0=initial,
                                  k_ab=a, k_bc=b, sample_count=241)
    rows = data["samples"]
    assert len(rows) == 241 and data["initial_total"] == initial
    assert rows[0]["t"] == 0 and rows[-1]["t"] == end
    assert data["max_total_error"] <= 1e-8
    for i, row in enumerate(rows):
        assert abs(row["t"] - i * end / 240) <= 1e-10
        assert abs(sum(row[key] for key in ("a", "b", "c")) - initial) <= 1e-8
    return rows

# All previously exercised boundary/equal/interior conditions, at all 241
# displayed samples. This reference does not call SSIS's divided difference.
grid = set(product((1, 2, 6, 48, 66, 100), (.5, 1, 3, 6, 47.5, 48), (12, 96, 180, 240)))
grid.update((half, half, 240) for half in (1, 2, 6, 24, 48))
grid.add((1, 3, 180))
assert len(grid) == 146
for ta, tb, end in sorted(grid):
    a, b = math.log(2)/ta, math.log(2)/tb
    peak_t = ref.log_ratio_over_diff(b, a)
    peak_y = 100 * math.exp(-b*peak_t)
    assert math.isfinite(peak_t) and math.isfinite(peak_y)
    for i,row in enumerate(run(a,b,end)):
        t = row["t"]
        parent = 100 * math.exp(-a*t)
        daughter = (100*a*t*math.exp(-a*t) if a == b else
                    100*a*math.exp(-min(a,b)*t)*(-math.expm1(-abs(b-a)*t))/abs(b-a))
        stable = 100*a*ref.exp_diff_ratio(a,b,t)
        assert abs(stable - daughter) <= 1e-10, (ta,tb,end,i)
        for field, target in zip(("a","b","c"),(parent,daughter,100-parent-daughter), strict=True):
            assert abs(row[field] - target) <= 1e-6, (ta,tb,end,i,field,row[field],target)
        assert abs(row["b"]-stable) <= 1e-6, (ta,tb,end,i)

# Adjacent floats, near-equal values, and scaled educational transfer model.
# Decimal independently evaluates the textbook quotient at 80 digits, with
# no dependence on SSIS's Taylor/expm1 algorithm or Portfolio's chart code.
close = [(math.log(2)/6, math.log(2)/h, 96,100,1,1e-6)
         for h in (6, math.nextafter(6.,0.),math.nextafter(6.,math.inf),6*(1-1e-10),6*(1+1e-10),
                   6*(1-1e-6),6*(1+1e-6),1,48)]
close += [(math.log(2)/48,math.log(2)/48,12,100,1,1e-6)]
k=math.log(2)
close += [(rate,k,96,100,40,1e-5)
          for rate in (k,math.nextafter(k,0.),math.nextafter(k,math.inf),k*(1-1e-10),k*(1+1e-10),
                       k*(1-1e-6),k*(1+1e-6),.3,5)]
close += [(rate,k/half,end,500,5,1e-5) for rate,half,end in product((.3,5),(1,24),(12,96))]
assert len(close)==27
with localcontext() as ctx:
    ctx.prec=80
    for a,b,end,initial,volume,limit in close:
        da,db=map(Decimal.from_float,(a,b))
        t_ref=1/da if da==db else (db/da).ln()/(db-da)
        y_ref=Decimal(initial)/Decimal(volume)*(-db*t_ref).exp()
        t=ref.log_ratio_over_diff(a,b); y=initial/volume*math.exp(-b*t)
        assert math.isclose(t,float(t_ref),rel_tol=2e-13,abs_tol=0)
        assert math.isclose(y,float(y_ref),rel_tol=2e-13,abs_tol=0)
        rows=run(a,b,end,initial)
        exact=[]
        for row in rows:
            dt=Decimal.from_float(row["t"])
            parent=Decimal(initial)*(-da*dt).exp()
            daughter=Decimal(initial)*da*(dt*(-da*dt).exp() if da==db else ((-da*dt).exp()-(-db*dt).exp())/(db-da))
            concentration=float(daughter/Decimal(volume)); exact.append(concentration)
            assert math.isclose(initial/volume*a*ref.exp_diff_ratio(a,b,row["t"]),concentration,rel_tol=2e-13,abs_tol=1e-12)
            assert abs(row["a"]-float(parent)) <= limit*volume
            assert abs(row["b"]/volume-concentration) <= limit
            assert abs(row["c"]-float(Decimal(initial)-parent-daughter)) <= 2*limit*volume
        sampled=max(row["b"]/volume for row in rows)
        assert abs(sampled-max(exact))<=limit and sampled<=y+limit

# Fail closed on invalid provider domains; no UI-specific conditions here.
for args in ({"duration":-1},{"duration":float("nan")},{"steps":0},{"sample_count":-1},
             {"k_ab":-1},{"k_bc":float("inf")},{"a0":-1},{"duration":24,"steps":1}):
    try: sim.simulate_three_box(**args)
    except ValueError: pass
    else: raise AssertionError(args)
for fn,args in ((ref.exp_diff_ratio,(1,2,-1)),(ref.exp_diff_ratio,(float("nan"),2,1)),
                (ref.log_ratio_over_diff,(0,1)),(ref.log_ratio_over_diff,(1,float("inf")))):
    try: fn(*args)
    except ValueError: pass
    else: raise AssertionError((fn,args))
print("serial-transfer: 146 boundary + 27 near-equal/scaled = 173 cases, 41693 samples, 12 invalid inputs")
''', ssis, ffss, timeout=180)
        self.assertIn("173 cases, 41693 samples, 12 invalid inputs", result)

    def test_rotor_replay_uses_actual_ffss_ssis_toon_and_draw(self):
        ssis = os.environ.get("AOI_ROTOR_REPLAY_SSIS_ROOT")
        ffss = os.environ.get("AOI_ROTOR_REPLAY_FFSS_ROOT")
        if not ssis and not ffss:
            self.skipTest("set both reviewed rotor provider checkouts")
        self.assertTrue(ssis and ffss, "rotor integration needs both reviewed providers")
        self.run_python("-c", r'''
import copy, hashlib, math, sys
from pathlib import Path
from xml.etree import ElementTree as ET
root, ssis, ffss = map(lambda value: Path(value).resolve(), sys.argv[1:])
for provider, relative, expected in (
    (ssis, "ssislib/rigid_rotor_linear_drag_reference.py", "c1356b838ac48d60783a43cdebb40bffc3d2b32a0d3e93c61ed9a501405554c6"),
    (ssis, "ssislib/rotational_dynamics_reference.py", "052de43a326c0cb5f2a1bde1cdc442d05b49cdfe6ffc86779504a59a86ae5d0f"),
    (ssis, "ssislib/math_primitives.py", "253a5eaa519f7881c9805b29dd6cef4b5794c3808ef4c152350b345c8bc9744e"),
    (ffss, "fluidlib/rotational_drag_sim.py", "705505841e261cc3a57b49c643a4cce17080230ec7c6a82357bbd65c668b2403"),
    (ffss, "fluidlib/rk4.py", "0484a3b8d9d1b8440f936ce10c1ad9876188ea209323c5cc5e1733ec7845748d"),
    (ffss, "vendor/ssis_rigid_rotor_linear_drag_reference.py", "c1356b838ac48d60783a43cdebb40bffc3d2b32a0d3e93c61ed9a501405554c6"),
):
    assert hashlib.sha256((provider / relative).read_bytes()).hexdigest() == expected, relative
sys.path[:0] = [str(ssis), str(ffss), str(root / "dragowing"), str(root)]
from research.rotor_replay import build_cases, replay_case
from ssislib import rigid_rotor_linear_drag_reference as ref
from fluidlib import rotational_drag_sim as sim
from aoi_paths import load_cli_args
import dragowing
assert Path(ref.__file__).resolve() == ssis / "ssislib/rigid_rotor_linear_drag_reference.py"
assert Path(sim.__file__).resolve() == ffss / "fluidlib/rotational_drag_sim.py"
assert Path(sim._ssis().__file__).resolve() == ffss / "vendor/ssis_rigid_rotor_linear_drag_reference.py"
assert Path(dragowing.__file__).resolve() == root / "dragowing/dragowing.py"

codec = load_cli_args().load_vendored("aoi_rotor_replay_toon", root / "vendor/json_structure.py")
original = build_cases()
data = codec.parse_toon(codec.dump_toon(original))
assert original == data
stored = codec.parse_toon((root / "research/rotor_replay.md").read_text(encoding="utf-8").split("```toon\n", 1)[1].split("\n```", 1)[0])
def same(a, b):
    if type(a) in (float, int) and type(b) in (float, int):
        return math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-14)
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x,y) for x,y in zip(a,b))
    return a == b
assert same(original, stored), "record differs from provider observations"
assert data["schema"] == "aoi-rotor-replay/1"
assert [m["assumptions"]["id"] for m in data["models"]] == ["ball", "spinner", "custom"]

def independent(case):
    I, drag, w0 = (case[key] for key in ("inertia_kg_m2", "drag_b", "omega0_rad_s"))
    E0 = I*w0*w0/2
    rows = case["rows"]
    assert len(rows) == 61 and rows[0]["time_s"] == 0 and rows[-1]["time_s"] == case["duration_s"]
    assert all(a["time_s"] < b["time_s"] for a,b in zip(rows, rows[1:]))
    assert math.isclose(E0, case["energy0_j"], rel_tol=1e-14, abs_tol=1e-15)
    for row in rows:
        t = row["time_s"]
        x = drag*t/I
        expected = (w0*math.exp(-x), E0*math.exp(-2*x),
                    w0*t if drag == 0 else w0*(I/drag)*(-math.expm1(-x)),
                    E0*(-math.expm1(-2*x)), drag*(w0*math.exp(-x))**2)
        for field, value in zip(("omega_rad_s", "kinetic_energy_j", "angle_rad", "energy_lost_j", "loss_power_w"), expected):
            assert math.isclose(row[field], value, rel_tol=1e-8, abs_tol=1e-13), (field, row, value)
        assert math.isclose(row["kinetic_energy_j"] + row["energy_lost_j"], E0, rel_tol=1e-8, abs_tol=1e-13)
    if drag == 0:
        assert all(r["omega_rad_s"] == w0 and r["energy_lost_j"] == 0 for r in rows)
    elif w0 != 0:
        assert rows[-1]["energy_lost_j"] > 0
        assert rows[-1]["kinetic_energy_j"] < E0 or drag < 1e-12
    assert case["max_energy_rel_err"] < 1e-8

for model, inertia in zip(data["models"], (0.4*0.10*0.025**2, 3*0.02*0.03**2, 5e-5), strict=True):
    assert math.isclose(model["assumptions"]["inertia_kg_m2"], inertia, rel_tol=1e-14)
    cases = model["cases"]
    assert [c["id"] for c in cases] == ["ideal", "near", "damped", "fast"]
    assert [c["drag_rate_s_inv"] for c in cases] == [0, 0.001, 0.4, 2]
    assert all(a["rows"][-1]["energy_lost_j"] < b["rows"][-1]["energy_lost_j"] for a,b in zip(cases,cases[1:]))
    for case in cases:
        assert math.isclose(case["drag_b"]/case["inertia_kg_m2"], case["drag_rate_s_inv"], abs_tol=1e-14)
        independent(case)
    for field, label in (("kinetic_energy_j", "Kinetic energy [J]"), ("energy_lost_j", "Dissipated energy [J]")):
        spec = dragowing.multi_series_figure(
            [{"x":[r["time_s"] for r in c["rows"]], "y":[r[field] for r in c["rows"]], "name":c["id"]} for c in cases],
            title=label, x_title="t [s]", y_title=label)
        assert all(trace["y"] == [r[field] for r in c["rows"]] for trace,c in zip(spec["data"],cases,strict=True))
        svg = ET.fromstring(dragowing.figure_svg(spec))
        assert svg.tag.endswith("svg") and label in " ".join(svg.itertext())
for w0 in (-10., 0., 10.):
    for drag in (0., 1e-14, .2, 2.):
        independent(replay_case(.4, drag, w0))
for field in ("angle_rad", "energy_lost_j"):
    bad = copy.deepcopy(data["models"][0]["cases"][-1])
    bad["rows"][-1][field] += 1
    try:
        independent(bad)
    except AssertionError:
        pass
    else:
        raise AssertionError("corrupted " + field + " accepted")
for args in ((0, .1, 2), (1, -.1, 2), (1, 0, math.inf)):
    try:
        replay_case(*args)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid rotor input accepted")
''', str(ROOT), ssis, ffss)

    def test_stick_experience_uses_actual_ssis_sound_and_draw(self):
        ssis = os.environ.get("AOI_ROTOR_REPLAY_SSIS_ROOT")
        if not ssis:
            self.skipTest("requires existing reviewed SSIS provider")
        self.run_python("-c", r'''
import copy, hashlib, math, sys
from pathlib import Path
from xml.etree import ElementTree as ET
root, ssis = map(Path, sys.argv[1:])
for path, expected in (
    ("ssislib/sound_intensity_reference.py", "35dda02a6e2d01cc3f2f8985aaaa78c9a4a102055eec467125a5269ce3e4ce7c"),
    ("ssislib/vacuum_validation.py", "a73f8471538f55ce219314da5f9da549027211a2ac9014867d8cf1ae4a81340a"),
):
    assert hashlib.sha256((ssis/path).read_bytes()).hexdigest() == expected, path
sys.path[:0] = [str(ssis), str(root/"dragowing"), str(root)]
from ssislib import sound_intensity_reference
from research.stick_layout import project_experience, move_experience, apply_experience, render_experience
from aoi_paths import load_cli_args
import dragowing
assert Path(sound_intensity_reference.__file__).resolve() == ssis.resolve()/"ssislib/sound_intensity_reference.py"
codec = load_cli_args().load_vendored("aoi_stick_experience_toon",root/"vendor/json_structure.py")
original = codec.parse_toon((root/"research/stick_experience.md").read_text(encoding="utf-8").split("```toon\n",1)[1].split("\n```",1)[0])["experience"]
assert codec.parse_toon(codec.dump_toon(original)) == original
before = copy.deepcopy(original)
for i, step in enumerate(original["steps"]):
    for actor in original["actors"]:
        state = {**original,"selected":actor["id"],"step":i}
        result = project_experience(state)
        if step["speaker"] is None:
            assert result["sound"]["level_db"] is None and result["sound"]["status"] == "no_source"
            assert result["attention"]["focus"] == step["focus"]
        else:
            speaker = next(a for a in state["actors"] if a["id"] == step["speaker"])
            distance = math.hypot(actor["x_m"]-speaker["x_m"],actor["y_m"]-speaker["y_m"])
            if actor["id"] == speaker["id"]:
                assert result["sound"]["level_db"] is None and result["sound"]["status"] == "self"
            else:
                expected = 10*math.log10(step["power_w"]/(4*math.pi*distance**2*1e-12))
                assert math.isclose(result["sound"]["level_db"],expected,abs_tol=1e-12)
        assert len(result["view"]) == 2
        spec = dragowing.spatial_figure(**result["spatial"])
        svg = ET.fromstring(dragowing.figure_svg(spec))
        assert svg.tag.endswith("svg")
        assert actor["role"] in "".join(svg.itertext())
moved = move_experience(original,-1,.5,90)
a,b = project_experience(original),project_experience(moved)
assert a["view"][0]["in_view"] is True and b["view"][0]["in_view"] is False
assert b["sound"]["level_db"] > a["sound"]["level_db"]
visual = apply_experience(moved, {"kind":"step","index":1})
assert project_experience(visual)["attention"]["in_view"] is False
turned = render_experience(visual, {"kind":"focus"})
assert turned["attention"]["in_view"] is True and turned["sound"]["level_db"] is None
assert "スポットライト" in turned["svg"]
assert original == before
coincident = copy.deepcopy(original)
speaker = coincident["actors"][2]
coincident["actors"][1].update(x_m=speaker["x_m"],y_m=speaker["y_m"])
check = project_experience(coincident)
assert check["sound"]["status"] == "too_near" and check["sound"]["level_db"] is None
assert check["view"][1]["in_view"] is None
# In the same ideal free field, doubling distance subtracts 6.0206 dB.
s = copy.deepcopy(original)
s["actors"][1].update(x_m=2,y_m=1)
near = project_experience(s)["sound"]["level_db"]
s["actors"][1]["x_m"] = 3
far = project_experience(s)["sound"]["level_db"]
assert math.isclose(near-far,20*math.log10(2),abs_tol=1e-12)
''', str(ROOT), ssis)

    def test_estimate_transition_scrolls_reuse_reviewed_ssis_ffss_and_draw(self):
        ssis = os.environ.get("AOI_ROTOR_REPLAY_SSIS_ROOT")
        ffss = os.environ.get("AOI_ROTOR_REPLAY_FFSS_ROOT")
        if not ssis and not ffss:
            self.skipTest("set existing reviewed SSIS and FFSS checkouts")
        self.assertTrue(ssis and ffss)
        self.run_python("-c", r'''
import copy, hashlib, math, re, sys
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree as ET
root, ssis, ffss = map(lambda x: Path(x).resolve(), sys.argv[1:])
for path, expected in (
    (ssis/"ssislib/thin_lens_reference.py", "8ac3421c0da228f17d0aa3b0e6086078793c46da38ee7c9333a8d43c06e551df"),
    (ssis/"ssislib/bernoulli_potential_flow_reference.py", "4ed592b503f3a4370bfdd3c142fc77210ca92d28a71157c483d06938080e2e09"),
    (ssis/"ssislib/activation_reference.py", "7826124b2aac9a3142b3bf5ea648009ced159fd2a64c90b5f55c1048f1433613"),
    (ssis/"ssislib/exam_science_common.py", "c7057f14decd2222a14ee58e5712a0a859fa079333170b4a39a5ae7c34b245da"),
    (ssis/"ssislib/vacuum_validation.py", "a73f8471538f55ce219314da5f9da549027211a2ac9014867d8cf1ae4a81340a"),
    (ffss/"fluidlib/generalized_exam_suite.py", "ac295150adff9368fec52e14d5548701283407f40c5de9f550f4be1adb16e70e"),
    (ffss/"fluidlib/generalized_exam_engine.py", "715939417bf96bc88798ca2e927e7897fc67e463dce5f65c75e29125363b81b1"),
    (ffss/"fluidlib/rk4.py", "0484a3b8d9d1b8440f936ce10c1ad9876188ea209323c5cc5e1733ec7845748d"),
    (ffss/"fluidlib/__init__.py", "7fdbe9de6a9706ba5aad6bf5d19664d1e7d62e90808d0fa85fbfceea12f10a1e"),
):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, path
sys.path[:0] = [str(ssis), str(ffss), str(root/"dragowing"), str(root)]
from aoi_paths import load_cli_args
from research.estimate_transition_scrolls import build_record, projection, manuscript
from ssislib import thin_lens_reference, activation_reference, bernoulli_potential_flow_reference
from fluidlib import generalized_exam_suite
import dragowing
assert Path(thin_lens_reference.__file__).resolve() == ssis/"ssislib/thin_lens_reference.py"
assert Path(activation_reference.__file__).resolve() == ssis/"ssislib/activation_reference.py"
assert Path(bernoulli_potential_flow_reference.__file__).resolve() == ssis/"ssislib/bernoulli_potential_flow_reference.py"
assert Path(generalized_exam_suite.__file__).resolve() == ffss/"fluidlib/generalized_exam_suite.py"
load = load_cli_args().load_vendored
codec = load("estimate_scroll_toon", root/"vendor/json_structure.py")
md = load("estimate_scroll_markdown", root/"vendor/markdown.py")
written = (root/"research/estimate_transition_scrolls.md").read_text(encoding="utf-8")
record = codec.parse_toon(written.split("```toon\n",1)[1].split("\n```",1)[0])
assert record == codec.parse_toon(codec.dump_toon(record))
def same(a,b):
    if type(a) in (int,float) and type(b) in (int,float):
        return math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-14)
    if type(a) is not type(b): return False
    if isinstance(a,dict): return a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
    if isinstance(a,list): return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    return a==b
assert same(record,build_record())
assert manuscript(record,dump_toon=codec.dump_toon,table=md.table)==written
def independent(data):
    for row, expected in zip(data["thin_lens"], ((Fraction(3,20),Fraction(-1,2)),(Fraction(-1,5),2),(Fraction(-1,10),Fraction(1,2))), strict=True):
        f,a = (Fraction(str(row[k])) for k in ("f","a"))
        b = a*f/(a-f)
        assert (b, -b/a)==expected
        assert math.isclose(row["image_dist_m"],float(b),abs_tol=1e-14)
        assert math.isclose(row["magnification"],float(-b/a),abs_tol=1e-14)
        assert bool(row["is_real_image"]) == (b>0)
    for row,drop in zip(data["bernoulli"], (1500,6000,0),strict=True):
        assert row["pressure_drop"] == drop == row["p"]-row["q"] == row["rho"]*(row["v"]**2-row["u"]**2)/2
        assert row["head"] == row["head_after"] == row["p"] + row["rho"]*row["u"]**2/2
    arr = data["arrhenius"]
    for case in arr["cases"]:
        def rate(t):
            # Independently integrate the scalar analytical identity with composite Simpson.
            return 1e8*math.exp(-65000/(8.31446261815324*(290+case["ramp"]*t)))
        for row in case["rows"]:
            t=row["time_s"]
            n=2000
            h=t/n
            integral=h/3*(rate(0)+rate(t)+sum((4 if j%2 else 2)*rate(j*h) for j in range(1,n)))
            assert math.isclose(row["temperature_k"],290+case["ramp"]*t,abs_tol=1e-12)
            assert math.isclose(row["rate_s_inv"],rate(t),rel_tol=1e-12)
            assert math.isclose(row["reactant"],math.exp(-integral),rel_tol=2e-9,abs_tol=1e-12)
            assert math.isclose(row["product"],1-row["reactant"],abs_tol=2e-12)
            assert 0<=row["reactant"]<=1 and 0<=row["product"]<=1
        assert case["max_invariant_error"]<2e-12
independent(record)
for bad in (("thin_lens","magnification"),("bernoulli","pressure_drop")):
    changed=copy.deepcopy(record);changed[bad[0]][0][bad[1]]+=1
    try: independent(changed)
    except AssertionError: pass
    else: raise AssertionError("corrupt projection accepted")
changed=copy.deepcopy(record);changed["arrhenius"]["cases"][1]["rows"][-1]["reactant"]+=.01
try: independent(changed)
except AssertionError: pass
else: raise AssertionError("corrupt reaction record accepted")
try: thin_lens_reference.thin_lens_image(.1,.1)
except ValueError: pass
else: raise AssertionError("infinite image assigned a finite point")
for key,item in projection(record).items():
    for kind,spec in item["charts"]:
        figure=dragowing.bar_figure(**spec) if kind=="bar" else dragowing.multi_series_figure(**spec)
        if kind=="bar":
            assert figure["data"][0]["x"]==spec["values"] and figure["data"][0]["y"]==spec["labels"]
        else:
            for trace,series in zip(figure["data"],spec["series"],strict=True):
                assert trace["x"]==series["x"] and trace["y"]==series["y"] and trace["name"]==series["name"]
        svg=ET.fromstring(dragowing.figure_svg(figure))
        assert svg.tag.endswith("svg") and spec["title"] in " ".join(svg.itertext())
''', str(ROOT), ssis, ffss)

    def test_mermaid_full_registry_and_draw_toon_with_actual_ascii_artist(self):
        """Optional real Node provider, independent of the browser's limited Mermaid bundle."""
        ascii_root = os.environ.get("AOI_MERMAID_ASCII_ROOT")
        makimono_root = os.environ.get("AOI_MERMAID_MAKIMONO_ROOT")
        executable = os.environ.get("AOI_MERMAID_CLI")
        if not all((ascii_root, makimono_root, executable)):
            self.skipTest("set AOI_MERMAID_ASCII_ROOT, AOI_MERMAID_MAKIMONO_ROOT and AOI_MERMAID_CLI")
        _isolated_python(self, "-c", r'''
import ast, hashlib, runpy, sys
from pathlib import Path
from xml.etree import ElementTree as ET
root, ascii_root, makimono_root, executable = map(lambda x: Path(x).resolve(), sys.argv[1:])
for path, expected in (
    (ascii_root / "ascii_artist.py", "4d0cb656241a77869eb19903a3eaac0120f8f29477e41db642b52383420c11b7"),
    (ascii_root / "tests/test_mermaid_render.py", "5e0c2f60f8d5c982be52c8f371b56fe375d206ce72ac7d2c1a125f04a3ad45fa"),
    (makimono_root / "makimonolib/mermaid.py", "2f273026bee26db494957b2c95dce983f967a1475e25fb22087b4d908d66a649"),
    (root / "dragowing/dragolib/relation_mermaid.py", "fe1b7af1cfa9aadb8970eedd616ce061af4bfeccaa47f38b2c79b103548a6dff"),
):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, path
sys.path[:0] = [str(ascii_root), str(root / "dragowing"), str(root)]
import ascii_artist as aa
from dragolib.relation_mermaid import graph_mermaid
from aoi_paths import load_cli_args
assert Path(aa.__file__).resolve() == ascii_root / "ascii_artist.py"
registry = runpy.run_path(str(makimono_root / "makimonolib/mermaid.py"))["read"]
full, limited = registry("full", {}), registry("portfolio-esm", {})
assert full["version"] == aa.MERMAID_VERSION and full["license"] == "MIT"
assert full["package"] == "mermaid@" + aa.MERMAID_VERSION
# Read the exact declared test cases rather than duplicating them or importing pytest.
tree = ast.parse((ascii_root / "tests/test_mermaid_render.py").read_text(encoding="utf-8"))
sources, = [ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "SOURCES" for target in node.targets)]
assert len(sources) == 34 and set(sources) == set(full["diagrams"])
assert set(limited["diagrams"]) < set(full["diagrams"])
assert set(limited["excluded_diagrams"]) == set(full["diagrams"]) - set(limited["diagrams"])
for name, source in sources.items():
    text = aa.render_mermaid(source, executable=str(executable))
    assert text.text.strip(), name
    assert text.version == full["version"], name
codec = load_cli_args().load_vendored("aoi_mermaid_toon", root / "vendor/json_structure.py")
graph = {
    "nodes": [{"id": "a", "name": "発生"}, {"id": "b", "name": "変化"}, {"id": "c", "name": "観測"}],
    "edges": [{"source": "a", "target": "b", "kind": "原因"}, {"source": "b", "target": "c", "kind": "結果"}],
}
original = codec.dump_toon(graph)
assert codec.parse_toon(original) == graph
fenced = graph_mermaid(codec.parse_toon(original))
lines = fenced.strip().splitlines()
assert lines[0] == "```mermaid" and lines[-1] == "```"
source = "\n".join(lines[1:-1])
assert source.count("-->") == 2
text = aa.render_mermaid(source, executable=str(executable))
svg = aa.render_mermaid(source, executable=str(executable), format="svg")
assert all(label in text.text for label in ("発生", "変化", "観測", "原因", "結果"))
assert ET.fromstring(svg.text).tag == "{http://www.w3.org/2000/svg}svg"
assert graph_mermaid(codec.parse_toon(original), focus="b") == fenced
assert codec.dump_toon(graph) == original  # presentation never changes source records
try:
    aa.render_mermaid("unsupported diagram", executable=str(executable))
except RuntimeError:
    pass
else:
    raise AssertionError("invalid input must be rejected")
''', str(ROOT), ascii_root, makimono_root, executable, timeout=120)

    def test_real_modules_and_evidence(self):
        self.run_python("-c", r'''
import hashlib, importlib.util, sys
from pathlib import Path
from tempfile import TemporaryDirectory
root = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(root / d) for d in ("queryu", "blueprobe", "nagoyaction", ".")]
import aoi, blueprobe, queryu
import dragowing
from pythlib import registration_audit
assert Path(registration_audit.__file__).resolve() == root / "pythdragoras/pythlib/registration_audit.py"
assert importlib.util.find_spec("registration_audit") is None
from queryulib import ask, bank, suggest
from probelib import npb_calendar, npb_team_annual
from nagoyalib import inbox
for mod, rel in ((ask, "queryu/queryulib/ask.py"), (bank, "queryu/queryulib/bank.py"),
                 (suggest, "queryu/queryulib/suggest.py"), (queryu, "queryu/queryu.py"),
                 (npb_calendar, "blueprobe/probelib/npb_calendar.py"),
                 (npb_team_annual, "blueprobe/probelib/npb_team_annual.py"),
                 (inbox, "nagoyaction/nagoyalib/inbox.py"),
                 (dragowing, "dragowing/dragowing.py")):
    assert Path(mod.__file__).resolve() == root / rel, mod.__file__
assert callable(queryu.Cache) and issubclass(queryu.CacheIntegrityError, ValueError)
assert inbox.answer_results is ask.answer_results
assert inbox.cache_key is bank.cache_key
assert blueprobe.load_source("probelib.npb_calendar") is npb_calendar
for name in ("ask", "bank", "suggest", "cache_core", "npb_calendar", "inbox"):
    assert name not in sys.modules, name
    assert importlib.util.find_spec(name) is None, name
assert not hasattr(dragowing, "__path__")
assert dragowing.load_overlap.__module__ == "dragowing"
assert Path(dragowing.load_overlap.__code__.co_filename).resolve() == root / "dragowing/dragowing.py"
assert "dragolib.overlap" not in sys.modules
for name in ("dragowing.overlap", "dragowing.dragolib", "dragowing.dragowing", "_dragowing_alpha"):
    assert name not in sys.modules, name
for paths in aoi.SIBLINGS.values():
    assert not set(paths) & {"queryu/ask", "queryu/core", "blueprobe/npb", "nagoyaction/inbox", "nagoyaction/npb"}
with TemporaryDirectory() as directory:
    cycle = Path(directory)
    out = cycle / "outputs"
    out.mkdir()
    data = (root / "cycles/c001-chunichi/outputs/sets.jsonl").read_bytes()
    (out / "sets.jsonl").write_bytes(data)
    snapshot = inbox.snapshot(root, cycle)
    for rel in ("queryu/queryulib/ask.py", "queryu/queryulib/bank.py", "queryu/queryulib/suggest.py",
                "nagoyaction/nagoyalib/inbox.py", "aoi_npb.py"):
        assert snapshot[rel] == hashlib.sha256((root / rel).read_bytes()).hexdigest()
    assert snapshot["results/outputs/sets.jsonl"] == hashlib.sha256(data).hexdigest()
    changed_data = data + b"\n"
    (out / "sets.jsonl").write_bytes(changed_data)
    changed = inbox.snapshot(root, cycle)
    assert changed.keys() == snapshot.keys()
    assert {key for key in snapshot if snapshot[key] != changed[key]} == {"results/outputs/sets.jsonl"}
    assert changed["results/outputs/sets.jsonl"] == hashlib.sha256(changed_data).hexdigest()
    (out / "sets.jsonl").unlink()
    try:
        inbox.snapshot(root, cycle)
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("missing result accepted")
''', str(ROOT))

    def test_pinned_toon_wrappers_share_one_live_codec_in_every_order(self):
        # The root pytest fixture isolates child tests. Fresh interpreters prove
        # that the actual synced wrappers can instead share one codec without
        # clearing sys.modules mid-process.
        paths = (
            "dragowing/vendor/ironmate/ironlib/json_structure.py",
            "nagoyaction/vendor/ironlib/json_structure.py",
            "blueprobe/vendor/ironlib/json_structure.py",
            "queryu/vendor/json_structure.py",
        )
        for order in itertools.permutations(paths):
            with self.subTest(order=order):
                self.run_python("-c", r'''
import importlib.util, json, sys
from pathlib import Path
root = Path(sys.argv[1]).resolve()
value = {"label": "同じ値", "rows": [{"x": 1, "ok": True, "note": "a,b"},
                                      {"x": -2.5, "ok": False, "note": None}],
         "nested": {"empty": [], "items": [1, "2", None, False]}}
assert "toon_format" not in sys.modules
first_codec = first_text = None
for i, relative in enumerate(sys.argv[2:]):
    spec = importlib.util.spec_from_file_location(f"actual_wrapper_{i}", root / relative)
    wrapper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrapper)
    text = wrapper.dump_toon(value)
    decoded = wrapper.parse_toon(text)
    assert json.dumps(decoded, ensure_ascii=False, sort_keys=True) == json.dumps(
        value, ensure_ascii=False, sort_keys=True), relative
    codec = sys.modules["toon_format"]
    if first_codec is None:
        first_codec, first_text = codec, text
    else:
        assert codec is first_codec and text == first_text, relative
    for name, child in tuple(sys.modules.items()):
        if name.startswith("toon_format."):
            assert Path(child.__file__).resolve().parent == Path(codec.__file__).resolve().parent, name
''', str(ROOT), *order)

    def test_launcher_from_clean_directory(self):
        for owner, old in (("queryu", "ask"), ("queryu", "core"), ("blueprobe", "npb"),
                           ("nagoyaction", "inbox"), ("nagoyaction", "npb"),
                           ("pythdragoras", "core"), ("pythdragoras", "npb")):
            self.assertFalse((ROOT / owner / old).exists(), f"obsolete path {owner}/{old}")
        with tempfile.TemporaryDirectory() as work:
            self.assertIn("usage:", self.run_python(str(ROOT / "aoi.py"), "-m", "pythlib.season_sensitivity", "--help", cwd=work).lower())
            self.assertIn("intake", self.run_python(str(ROOT / "aoi.py"), "-m", "nagoyalib.inbox", "--help", cwd=work))
            self.assertIn("worker", self.run_python(str(ROOT / "aoi.py"), "-m", "nagoyalib.inbox", "worker", "--help", cwd=work))
            for module in ("probelib.npb_calendar", "probelib.npb_team_batting"):
                with self.subTest(module=module):
                    self.run_python(str(ROOT / "aoi.py"), "queryu", "--source", module,
                                    "--years", "2024", "--cache", str(Path(work) / "cache"),
                                    "--offline", "--plan", cwd=work)

    @unittest.skipUnless(os.environ.get("AOI_MIA_V2_ROOT") or os.environ.get("AOI_BLENDER_BINARY"),
                         "optional separately provisioned Make-It-Animatable/Blender witness")
    def test_native_mia_v2_blender_rig_and_glb_roundtrip(self):
        """Use the original MIT Blender helpers; no model weights or training data."""
        import hashlib
        sys.path.insert(0, str(ROOT / "scripts"))
        from ci_checks import verify_checkout
        source = Path(os.environ["AOI_MIA_V2_ROOT"]).resolve(strict=True)
        binary = Path(os.environ["AOI_BLENDER_BINARY"]).resolve(strict=True)
        verify_checkout(source, "10d2f2a05452f44c9e757745e4311090810d0d55")
        helper = source / "util/blender_utils.py"
        with tempfile.TemporaryDirectory(prefix="aoi-mia-blender-") as directory:
            work = Path(directory)
            script = work / "probe.py"
            script.write_text(r'''
import bpy, numpy as np, importlib.util, hashlib, json, math, pathlib, sys
helper, path = map(pathlib.Path, sys.argv[sys.argv.index("--")+1:])
spec = importlib.util.spec_from_file_location("mia_blender", helper)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
m.reset()
arm_data = bpy.data.armatures.new("RigData")
arm = bpy.data.objects.new("Rig", arm_data)
bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
with m.Mode("EDIT", arm):
    root_bone = arm_data.edit_bones.new("root")
    root_bone.head, root_bone.tail = (0,0,0), (0,1,0)
    tip = arm_data.edit_bones.new("tip")
    tip.head, tip.tail, tip.parent = (0,1,0), (0,2,0), root_bone
head, tail, ids = m.get_rest_bones(arm)
assert ids == {"root":0, "tip":1}
assert np.allclose(head, [[0,0,0],[0,1,0]]) and np.allclose(tail, [[0,1,0],[0,2,0]])
assert m.get_bones_idx_dict(arm) == ids
m.set_rest_bones(arm, head, tail, ids)
assert np.allclose(m.get_rest_bones(arm)[0], head)
vertices = [(-.2,.2,0),(.2,.2,0),(-.2,1.8,0),(.2,1.8,0)]
mesh = bpy.data.meshes.new("Quad")
mesh.from_pydata(vertices, [], [(0,1,2),(1,3,2)])
mesh.update()
obj = bpy.data.objects.new("Skin", mesh)
bpy.context.collection.objects.link(obj)
m.set_armature_parent([obj], arm)
weights = np.array([[1,0],[1,0],[0,1],[.5,.5]], dtype=float)
for invalid in (np.zeros((3,2)), np.zeros((5,2))):
    try:
        m.set_weights([obj], invalid, ids)
    except AssertionError:
        pass
    else:
        raise AssertionError("wrong number of weight rows accepted")
m.set_weights([obj], weights, ids)
assert len(obj.vertex_groups) == 2
for vertex,row in zip(obj.data.vertices, weights):
    out = [0.,0.]
    for group in vertex.groups:
        out[group.group] = group.weight
    assert np.allclose(out,row) and abs(sum(out)-1)<1e-7
before = m.get_pose_vertices([obj])
assert before.shape == (4,3)
identity = np.array([[1,0,0,0],[1,0,0,0]],dtype=float)
pose = identity.copy()
pose[1] = [math.sqrt(.5),0,0,math.sqrt(.5)]
m.set_bone_pose(arm, pose, ids, local=True)
after = m.get_pose_vertices([obj])
# Independent rotation about the tip origin (0,1,0), root-only vertices fixed.
expected = before.copy()
for i, v in enumerate(before):
    x, y, z = v
    rotated = np.array([1-y,1+x,z])
    expected[i] = weights[i,0]*v + weights[i,1]*rotated
assert np.max(np.abs(after-expected)) < 1e-6, (after,expected)
m.set_bone_pose(arm, identity, ids, local=True)
returned = m.get_pose_vertices([obj])
assert np.max(np.abs(returned-before)) < 1e-6
bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_animations=False,
                          export_draco_mesh_compression_enable=False)
assert path.stat().st_size > 0
m.reset()
imported = m.load_file(str(path))
arm2 = m.get_armature_obj(imported)
# Blender GLB import can create a custom bone shape; select the actual skin.
meshes = [o for o in m.get_all_mesh_obj(imported) if o.name=="Skin"]
assert arm2 is not None and len(meshes)==1
bones = m.get_bones_idx_dict(arm2)
assert set(bones)==set(ids) and arm2.data.bones["tip"].parent.name=="root"
skin = meshes[0]
assert len(skin.data.vertices)==4
for v in skin.data.vertices:
    coordinate = np.array(skin.matrix_world @ v.co)
    distances = np.linalg.norm(np.array(vertices)-coordinate,axis=1)
    i = int(distances.argmin())
    assert distances[i]<1e-6
    got = {skin.vertex_groups[g.group].name:g.weight for g in v.groups}
    row = [got.get(bone,0.) for bone in ids]
    assert abs(sum(row)-1)<1e-6 and np.allclose(row,weights[i],atol=1e-6)
print("MIA_BLENDER_WITNESS", json.dumps({
    "blender":bpy.app.version_string, "vertices":len(skin.data.vertices), "bones":bones,
    "pose_displacement":np.linalg.norm(after-before,axis=1).tolist(),
    "pose_max_error":float(np.max(np.abs(after-expected))),
    "rest_max_error":float(np.max(np.abs(returned-before))),
    "glb_bytes":path.stat().st_size, "glb_sha256":hashlib.sha256(path.read_bytes()).hexdigest()}))
''', encoding="utf-8")
            path = work / "fixture.glb"
            env = build_env()
            env["XDG_CONFIG_HOME"] = str(work / "config")
            command = Command((str(binary), "-b", "-noaudio", "--factory-startup",
                               "--python-exit-code", "1", "--python", str(script),
                               "--", str(helper), str(path)))
            result = run_command(command, cwd=work, env=env, timeout=120, max_output_bytes=1_000_000)
            self.assertTrue(result.executed)
            self.assertFalse(result.timed_out or result.output_limited)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            witness, = [line.removeprefix("MIA_BLENDER_WITNESS ") for line in result.stdout.splitlines()
                        if line.startswith("MIA_BLENDER_WITNESS ")]
            report = json.loads(witness)
            self.assertEqual(report["vertices"], 4)
            self.assertEqual(set(report["bones"]), {"root", "tip"})
            self.assertLess(report["pose_max_error"], 1e-6)
            self.assertLess(report["rest_max_error"], 1e-6)
            data = path.read_bytes()
            self.assertEqual(report["glb_sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(report["glb_bytes"], len(data))
            self.run_python("-c", r'''
import hashlib, sys, tempfile
from pathlib import Path
root, artifact = map(Path, sys.argv[1:3])
sys.path.insert(0, str(root / "queryu"))
import queryu
cccc = queryu._cccc()
payload = artifact.read_bytes()
digest = hashlib.sha256(payload).hexdigest()
with tempfile.TemporaryDirectory() as directory:
    cache = cccc.BinaryCache(Path(directory))
    cache[digest] = payload
    assert cache.restore_verified(digest, sha256=digest, size=len(payload)) == payload
''', str(ROOT), str(path))
            report["source_sha256"] = hashlib.sha256(helper.read_bytes()).hexdigest()
            print("native Blender evidence:", json.dumps(report, ensure_ascii=False))

    def test_pipeline(self):
        with (ROOT / "cycles/c001-chunichi/pipeline.toml").open("rb") as stream:
            steps = {step["name"]: step["run"] for step in tomllib.load(stream)["step"]}
        for name, module in (("inspect", "probelib.npb_calendar"),
                             ("fetch_batting", "probelib.npb_team_batting"),
                             ("observe_batting", "probelib.npb_team_batting"),
                             ("inspect_batting", "probelib.npb_team_batting")):
            self.assertEqual(steps[name][steps[name].index("--source") + 1], module)
        self.assertEqual(steps["digest"][3:6], ["aoi.py", "-m", "nagoyalib.research_digest"])
        with (ROOT / "nagoyaction/pipelines/inbox.toml").open("rb") as stream:
            self.assertEqual(tomllib.load(stream)["step"][0]["run"],
                             ["python", "aoi.py", "-m", "nagoyalib.inbox", "intake"])
        for pipeline in ("cycles/c001-chunichi/pipeline.toml",
                         "cycles/c001-chunichi/from-cycle-001/pipeline.toml"):
            with self.subTest(pipeline=pipeline):
                with (ROOT / pipeline).open("rb") as stream:
                    by_name = {step["name"]: step["run"] for step in tomllib.load(stream)["step"]}
                for name, module in (("question", "pythlib.season"), ("search", "pythlib.rule_search"),
                                     ("search_r21", "pythlib.rule_search"), ("judge", "pythlib.propositions")):
                    self.assertEqual(by_name[name][3:6], ["aoi.py", "-m", module])
                self.run_python(str(ROOT / "aoi.py"), "nagoyaction", "doctor", pipeline)
                self.run_python(str(ROOT / "aoi.py"), "nagoyaction", "run", pipeline, "--dry-run")


@unittest.skipUnless(os.environ.get("AOI_C004_REAL_INTEGRATION") == "1",
                     "the C004 lane supplies the pinned TalkCompress checkout")
class NumericCacheIntegration(unittest.TestCase):
    """Display-independent numeric/cache handoff moved from PSWB (Aoi #535).

    Providers own their algorithms and exhaustive formats: TalkCompress
    numeric_rows, PythDRagoras matrix_factors, CaChereCyCle BinaryCache (QueRyu's
    locked copy) and DRAgoWing's figure data. Aoi only checks that one source
    array survives the real handoff between them, and that changes, budget
    misses and corrupt entries are rejected rather than accepted.
    """

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "scripts"))
        from ci_checks import C004_SOURCES, verify_checkout
        cls.talk_root = Path(os.environ["AOI_C004_TALK_ROOT"]).resolve(strict=True)
        # The same fixed revision the C004 producer receipts are matched to.
        verify_checkout(cls.talk_root, C004_SOURCES["TALK"][1])

    def test_one_source_array_through_numeric_packet_factors_and_verified_cache(self):
        lock = json.loads((ROOT / "queryu/vendor.lock.json").read_text(encoding="utf-8"))
        cccc, = [row for row in lock["files"] if row["destination"] == "vendor/cacherecycle.py"]
        report = json.loads(self.run_python("-c", r'''
import copy, hashlib, json, random, subprocess, sys, tempfile
from pathlib import Path
root, talk, lock = Path(sys.argv[1]), Path(sys.argv[2]), json.loads(sys.argv[3])
sys.path[:0] = [str(talk), str(root / "pythdragoras"), str(root / "dragowing"), str(root / "queryu")]
from RulePeerCodec import numeric_rows
from pythlib import matrix_factors
import dragowing as dw
import queryu
cccc = queryu._cccc()  # QueRyu's own route to its locked CaChereCyCle copy
for module, path in ((numeric_rows, talk / "RulePeerCodec/numeric_rows.py"),
                     (matrix_factors, root / "pythdragoras/pythlib/matrix_factors.py"),
                     (dw, root / "dragowing/dragowing.py"),
                     (cccc, root / "queryu/vendor/cacherecycle.py")):
    assert Path(module.__file__).resolve() == path, (module.__name__, module.__file__)
data = (root / "queryu" / lock["destination"]).read_bytes()
assert hashlib.sha256(data).hexdigest() == lock["sha256"]
blob = subprocess.run(["git", "hash-object", "--stdin"], input=data, capture_output=True, check=True)
assert blob.stdout.decode().strip() == lock["blob_sha"]

def key(payload):
    return hashlib.sha256(payload).hexdigest()

def encoded(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()

def expect(error, call):
    try:
        call()
    except error:
        return True
    raise AssertionError(f"{error.__name__} not raised")

# Error budgets are A x 10^-N with seeded A and N, not round human steps.
seed = 535
rng = random.Random(seed)
tiny = [rng.randint(1, 9) * 10.0 ** -rng.randint(9, 12) for _ in range(3)]
cases = [
    # name, source, rank, budget, expected acceptance
    ("rank1-exact", [[1.0, 2.0, 3.0], [2.0, 4.0, 6.0]], 1, tiny[0], True),
    ("rank1-approximate", [[1, 2, 3], [2, 4, 6], [3, 6, 9.05]], 1, rng.randint(1, 9) * 10.0 ** -rng.randint(1, 2), None),
    ("full-rank-signed", [[-1.5, 0.0, 2.25], [0.5, 8.0, -0.0]], 2, tiny[1], True),
    ("over-budget-kept-apart", [[1, 2, 3], [2, 4, 6], [3, 6, 9.05]], 1, tiny[2], False),
]
rows = []
with tempfile.TemporaryDirectory() as directory:
    cache = cccc.BinaryCache(Path(directory))
    for name, source, rank, budget, accepted in cases:
        original = copy.deepcopy(source)
        m, n = len(source), len(source[0])
        figure = dw.matrix_figure(list(range(n)), list(range(m)), source)
        exact = encoded(figure)
        packet = numeric_rows.pack_numeric_rows(source, columns=n)
        trial = matrix_factors.matrix_approximation(source, rank=rank, max_abs_error=budget)
        if accepted is None:  # budget drawn above the observed error of this case
            accepted = trial["max_abs_error"] <= budget
            assert accepted, (name, trial["max_abs_error"], budget)
        assert trial["accepted"] is accepted, (name, trial["max_abs_error"], budget)
        factors = encoded(trial)
        keys = {role: key(payload) for role, payload in
                (("exact", exact), ("packet", packet), ("factors", factors))}
        for role, payload in (("exact", exact), ("packet", packet), ("factors", factors)):
            cache[keys[role]] = payload
            assert cache[keys[role]] == payload, (name, role)
        # Original values: exact structure and lossless binary64 rows.
        restored = json.loads(cache[keys["exact"]])
        assert restored["data"][0]["z"] == source, name
        columns, unpacked = numeric_rows.unpack_numeric_rows(cache[keys["packet"]])
        assert columns == n and unpacked == source, name
        assert [[float(v) for v in row] for row in unpacked] == [[float(v) for v in row] for row in source]
        # Approximation only from its own factor record, with its own error and verdict.
        recovered = json.loads(cache[keys["factors"]])
        view = matrix_factors.matrix_approximation_view(source, recovered)
        approx = view["approximation"]
        observed = max(abs(a - b) for row, other in zip(source, approx) for a, b in zip(row, other))
        assert observed == view["max_abs_error"] == recovered["max_abs_error"], name
        assert view["accepted"] is accepted and (observed <= budget) is accepted, name
        assert dw.grid_height_figure(approx)["data"][-1]["z"] == [v for row in approx for v in row]
        if accepted:
            assert all(abs(a - b) <= budget for row, other in zip(source, approx) for a, b in zip(row, other))
        # The source was not changed by any provider.
        assert source == original, name
        # Abnormal: a changed source is a different key and no longer matches the stored trial.
        changed = copy.deepcopy(source)
        changed[0][0] += 1
        assert key(encoded(dw.matrix_figure(list(range(n)), list(range(m)), changed))) != keys["exact"]
        expect(ValueError, lambda: matrix_factors.matrix_approximation_view(changed, recovered))
        # Abnormal: well-formed JSON whose recorded error was edited is rejected.
        edited = copy.deepcopy(recovered)
        edited["max_abs_error"] = edited["max_abs_error"] + 1.0
        expect(ValueError, lambda: matrix_factors.matrix_approximation_view(source, edited))
        # Abnormal: a packet cut short is not restored as a smaller array.
        expect(ValueError, lambda: numeric_rows.unpack_numeric_rows(cache[keys["packet"]][:-8]))
        rows.append({"case": name, "shape": [m, n], "rank": view["rank"], "accepted": accepted,
                     "max_abs_error": observed, "budget": budget, "keys": keys})
    # Abnormal: corrupt and truncated entries are errors, never misses or stale bytes.
    for row in rows:
        for role, digest in row["keys"].items():
            path = Path(directory) / (digest + ".ccz")
            frame = path.read_bytes()
            for label, broken in (("corrupt", b"corrupt"), ("truncated", frame[:-1])):
                path.write_bytes(broken)
                expect(cccc.IntegrityError, lambda: cache[digest])
            path.write_bytes(frame)
    expect(KeyError, lambda: cache[key(b"never stored")])
print(json.dumps({"seed": seed, "cases": rows}, sort_keys=True))
''', str(ROOT), str(self.talk_root), json.dumps(cccc)))
        self.assertEqual([row["case"] for row in report["cases"]],
                         ["rank1-exact", "rank1-approximate", "full-rank-signed", "over-budget-kept-apart"])
        self.assertEqual([row["accepted"] for row in report["cases"]], [True, True, True, False])


    def test_modular_coefficient_replay_and_exact_numeric_cache(self):
        """Bounded synthetic gate; source-specific CPU observations are separate."""
        from ci_checks import C004_SOURCES
        report = json.loads(self.run_python("-c", r'''
import hashlib, json, math, random, struct, sys, tempfile
from pathlib import Path
root, talk = map(Path, sys.argv[1:3])
sys.path[:0] = [str(talk), str(root/"queryu"), str(root/"sakanalytics")]
from RulePeerCodec import numeric_rows
import talkcompress
from sakalib.league_laboratory import confusion
import queryu
cccc, toon = queryu._cccc(), queryu.json_structure()
assert Path(numeric_rows.__file__).resolve() == talk/"RulePeerCodec/numeric_rows.py"
assert Path(talkcompress.__file__).resolve() == talk/"talkcompress.py"
assert Path(cccc.__file__).resolve() == root/"queryu/vendor/cacherecycle.py"
assert Path(toon.__file__).resolve() == root/"queryu/vendor/json_structure.py"

def sha(data):
    return hashlib.sha256(data).hexdigest()

lock = json.loads((root/"queryu/vendor.lock.json").read_text())
locked, = [r for r in lock["files"] if r["destination"] == "vendor/cacherecycle.py"]
assert sha(Path(cccc.__file__).read_bytes()) == locked["sha256"]
record = toon.parse_toon((root/"research/modular_coefficient_replay.md").read_text(
    encoding="utf-8").split("```toon\n", 1)[1].split("\n```", 1)[0])
assert toon.parse_toon(toon.dump_toon(record)) == record
config, obs = record["synthetic"], record["observation"]
assert config["word_bits"] == 64
assert obs["scope"] == "previous_cpu_replay_not_ci" and obs["production_approved"] is False
periodic = record["synthetic_periodic"]
mod = 1 << config["word_bits"]

def raw(rows):
    return b"".join(struct.pack("<q", v) for row in rows for v in row)

# Independent arbitrary-precision power and unsigned low-word packing.
def reference(seed, start, count):
    return b"".join(struct.pack("<Q", (b**e)&(mod-1))
                    for e in range(start,start+count) for b in seed)

reports = []
periodic_error = None
profiles = [(width, config) for width in config["widths"]] + [(periodic["width"], periodic)]
for width, profile in profiles:
    start, count = profile["exponent_first"], profile["exponent_count"]
    options = dict(exponent_first=start, exponent_count=count)
    pattern = config["seed_pattern"]
    seed = [pattern[i % len(pattern)] for i in range(width)]
    original = reference(seed, start, count)
    matrix = [list(row) for row in struct.iter_unpack("<"+"q"*width, original)]
    assert raw(matrix) == original
    reconstructed = talkcompress.pack_modular_power_rows(matrix, columns=width, **options)
    cols, reconstructed_rows = talkcompress.unpack_modular_power_rows(reconstructed, **options)
    assert cols == width and raw(reconstructed_rows) == original
    assert len(original) == 8*count*width
    if profile is periodic:
        # Synthetic time-only signal, no simulator, device, or actuator semantics.
        # Compare one cycle of restored coefficients with independent DC and
        # sine/cosine evaluation of the original matrix.
        omega, samples = periodic["omega"], periodic["time_samples"]
        assert count == 3 and omega > 0 and samples > 1
        period = math.tau/omega
        error = shift_error = 0.0
        def signal(time, values):
            t = omega*time
            return [math.fsum((3*values[0][k], math.sin(t)*values[1][k],
                               math.cos(t)*values[2][k]))*3e-20 + .5 for k in range(width)]
        for sample in range(samples):
            time = period*sample/(samples-1)
            got = signal(time, reconstructed_rows)
            want = [.5+3*3e-20*matrix[0][k]+3e-20*matrix[1][k]*math.sin(omega*time)
                    +3e-20*matrix[2][k]*math.cos(omega*time) for k in range(width)]
            assert all(math.isfinite(v) for v in got)
            error = max(error, max(abs(a-b) for a,b in zip(got,want,strict=True)))
            shift_error = max(shift_error,max(abs(a-b) for a,b in
                zip(got,signal(time+period,reconstructed_rows),strict=True)))
        assert error < 2e-15 and shift_error < 2e-15
        periodic_error = {"samples":samples,"columns":width,"formula_error":error,
                          "periodic_error":shift_error}
    changed = [row[:] for row in matrix]
    changed[0][0] ^= 1
    rng = random.Random(config["random_seed"] + width)
    arbitrary = [[rng.randrange(-mod//2,mod//2) for _ in seed] for _ in range(count)]
    for label, rows in (("structured", matrix), ("one_bit_changed", changed), ("arbitrary", arbitrary)):
        payload = raw(rows)
        found = talkcompress.pack_modular_power_rows(rows, columns=width, **options)
        assert (found is not None) == (label == "structured")
        identity = numeric_rows.pack_integer_rows(rows, columns=width)
        columns, decoded = numeric_rows.unpack_integer_rows(identity)
        assert columns == width and raw(decoded) == payload
        def receipt(method, packet):
            return toon.dump_toon({"method":method,"rows":count,"columns":width,
                "dtype":"int64le","exponent_first":start,"word_bits":64,
                "source_sha256":sha(payload),"packet_sha256":sha(packet)}).encode()
        candidates = {"identity":identity}
        if found is not None:
            candidates["modular_seed"] = found
        measurements = {}
        with tempfile.TemporaryDirectory() as directory:
            cache = cccc.BinaryCache(Path(directory))
            for method, packet in candidates.items():
                meta = receipt(method,packet)
                measurements[method] = cccc.measure_binary_cache(
                    {"packet":packet}, receipt=meta)["total_bytes"]
                for part in (packet,meta):
                    key = sha(part); cache[key] = part
                    assert cache.restore_verified(key,sha256=key,size=len(part)) == part
                evidence = toon.parse_toon(meta.decode())
                assert evidence["source_sha256"] == sha(payload)
                assert evidence["packet_sha256"] == sha(packet)
                if method == "modular_seed":
                    cols, values = talkcompress.unpack_modular_power_rows(cache[sha(packet)], **options)
                else:
                    cols, values = numeric_rows.unpack_integer_rows(cache[sha(packet)])
                restored = raw(values)
                assert cols == width and restored == payload
                try:
                    cache.restore_verified(sha(packet),sha256=sha(b"wrong"),size=len(packet))
                except cccc.IntegrityError:
                    pass
                else:
                    raise AssertionError("wrong independent digest accepted")
                try:
                    if method == "modular_seed":
                        talkcompress.unpack_modular_power_rows(packet[:-1], **options)
                    else:
                        numeric_rows.unpack_integer_rows(packet[:-1])
                except ValueError:
                    pass
                else:
                    raise AssertionError("truncated packet accepted")
            selected = min(measurements,key=measurements.get)
            assert measurements[selected] <= measurements["identity"]
            if label != "structured":
                assert selected == "identity"
            else:
                assert selected == "modular_seed" and measurements[selected] < measurements["identity"]
        reports.append({"width":width,"exponent_first":start,"exponent_count":count,
                        "case":label,"selected":selected,
                        "measurements":measurements,"source_sha256":sha(payload)})

# Recompute observed contingency arithmetic, but do NOT claim we reran images.
count = config["exponent_count"]
a,b = obs["models"]
p = obs["paired"]
n = obs["samples"]
both, first, second, wrong = (p[k] for k in ("both_correct","first_only_correct",
                                             "second_only_correct","both_wrong"))
assert both+first+second+wrong==n
assert a["correct"]==both+first and b["correct"]==both+second
assert p["same_wrong"]+p["different_wrong"]==wrong
assert all(m["matrix_bytes"]==m["columns"]*count*8 and m["seed_bytes"]==m["columns"]
           for m in obs["models"])
# The second recorded independent CPU replay used the exact merged provider.
# CI validates its bindings and paired arithmetic; images are not CI inputs.
strict = record["fixed_provider_replay"]
assert strict["scope"] == "fixed_provider_labelled_cpu_replay_not_ci"
assert strict["samples"] == n
assert sha(Path(numeric_rows.__file__).read_bytes()) == strict["numeric_rows_sha256"]
assert sha(Path(talkcompress.__file__).read_bytes()) == strict["facade_sha256"]
assert strict["revision"] == sys.argv[3]
assert strict["packet_header_bytes"] == 14 and strict["raw_digest_receipt_bytes"] == 32
for prior, observed in zip(obs["models"], strict["models"], strict=True):
    assert all(prior[key] == observed[key] for key in
               ("source_bytes","matrix_sha256","prediction_sha256","correct"))
    assert observed["packet_bytes"] == prior["seed_bytes"] + strict["packet_header_bytes"]
    assert strict["raw_digest_receipt_bytes"] < observed["ccz_raw_sha_receipt_bytes"] < prior["canonical_ccz_receipt_bytes"]
assert strict["paired"] == {"both_correct":both,"agreement":both+p["same_wrong"],
                             "same_wrong":p["same_wrong"]}
# Source-specific periodic observation is distinct from the synthetic CI run.
# No native scene or actuator test is claimed.
observed = record["periodic_numeric_observation"]
assert observed["scope"] == "arithmetic_only_no_native_scene_or_hardware"
assert observed["scene_executed"] is False and observed["provider_commit"] == strict["revision"]
assert observed["rows"] == periodic["exponent_count"] and observed["columns"] == periodic["width"]
assert observed["exponent_first"] == periodic["exponent_first"]
assert observed["matrix_bytes"] == 8*observed["rows"]*observed["columns"]
assert observed["packet_header_bytes"] == strict["packet_header_bytes"]
assert observed["seed_bytes"] == observed["columns"]
old, candidate = observed["cases"]
assert old["representation"] == "TNI1" and candidate["representation"] == "TNB1_seed"
assert candidate["packet_bytes"] == observed["seed_bytes"] + observed["packet_header_bytes"]
assert candidate["ccz_digest_total"] < old["ccz_digest_total"]
assert candidate["ccz_full_total"] < old["ccz_full_total"]
assert all(m["ccz_full_total"] - m["full_json_receipt_bytes"] ==
           m["ccz_digest_total"] - observed["raw_digest_receipt_bytes"] for m in observed["cases"])
assert observed["observations"] == observed["time_samples"]*observed["columns"]
assert observed["packed_replay_bit_exact"] is True
assert observed["one_bit_change_rejected"] is True and observed["random_matrix_rejected"] is True
assert periodic_error is not None
# Actual provider's confusion metrics: agreeing wrong classifications are
# false accepts; disagreement with a correct first/second label is not proof
# of a bad input. Use a tiny labelled synthetic cohort, not the MNIST data.
truth = [1,1,1,1,1]
pred1 = [1,1,2,2,2]
pred2 = [1,2,1,2,3]
rows = [{"unit_id":i} for i in range(len(truth))]
result = confusion(rows,[x==y for x,y in zip(pred1,pred2)],
                   truth=[x==t and y==t for x,y,t in zip(pred1,pred2,truth)])
assert (result["tp"],result["fp"],result["fn"],result["tn"]) == (1,1,0,3)
assert result["precision"] == .5
print(json.dumps({"cases":reports,"synthetic_periodic":periodic_error,"observed_only":{"agreement":both+p["same_wrong"],
    "false_accept":p["same_wrong"],"at_least_one_wrong":n-both},
    "production_approved":False},allow_nan=False))
''', str(ROOT), str(self.talk_root), C004_SOURCES["TALK"][1]))
        self.assertEqual(len(report["cases"]), 9)
        self.assertEqual(report["synthetic_periodic"]["samples"], 257)
        self.assertEqual(report["synthetic_periodic"]["columns"], 21)
        self.assertEqual(report["observed_only"], {
            "agreement": 9547, "false_accept": 223, "at_least_one_wrong": 676})
        self.assertFalse(report["production_approved"])
        print("modular coefficient screening evidence:", json.dumps(report, ensure_ascii=False))


    def test_pixel_art_material_recipe_fourier_and_lossless_storage(self):
        """A derived spectrum/material view never replaces the editable grid."""
        from ci_checks import C004_SOURCES, verify_checkout
        ssis_root = Path(os.environ["AOI_SSIS_ROOT"]).resolve(strict=True)
        verify_checkout(ssis_root, C004_SOURCES["SSIS"][1])
        report = json.loads(self.run_python("-c", r'''
import copy, hashlib, json, math, sys, tempfile
from pathlib import Path
root, talk, ssis = map(Path, sys.argv[1:4])
sys.path[:0] = [str(p) for p in (talk, ssis, root/"pythdragoras", root/"dragowing", root/"queryu")]
from RulePeerCodec import numeric_rows
from ssislib import signal, wave
from pythlib.pixel_arcade_engine import ReversiblePixelGrid
import dragowing, queryu
cccc, toon, png = queryu._cccc(), queryu.json_structure(), dragowing.png()
for module, expected in (
    (signal, ssis/"ssislib/signal.py"), (wave, ssis/"ssislib/wave.py"),
    (numeric_rows, talk/"RulePeerCodec/numeric_rows.py"),
    (cccc, root/"queryu/vendor/cacherecycle.py"),
    (toon, root/"queryu/vendor/json_structure.py"),
):
    assert Path(module.__file__).resolve() == expected, module.__file__

def digest(data):
    return hashlib.sha256(data).hexdigest()

def encode(value):
    return toon.dump_toon(value).encode("utf-8")

def expect(error, call):
    try:
        call()
    except error:
        return
    raise AssertionError(f"{error.__name__} not raised")

# Test-only separable spatial DFT: reuse SSIS's real single-channel FFT on
# real and imaginary parts of each column; no duplicate FFT kernel.
def spatial_fft(rows):
    row_bins = [signal.fft(row) for row in rows]
    columns = []
    for column in zip(*row_bins):
        real = signal.fft([p[0] for p in column])
        imag = signal.fft([p[1] for p in column])
        columns.append([[a[0]-b[1], a[1]+b[0]] for a,b in zip(real,imag)])
    return [list(row) for row in zip(*columns)]

def spatial_ifft(bins):
    cols = [signal.ifft(col) for col in zip(*bins)]
    return [signal.ifft(row) for row in zip(*cols)]

def energy(rows):
    return sum((a-b)**2 for row in rows for a,b in zip(row,row[1:])) + sum(
        (a-b)**2 for above,below in zip(rows,rows[1:]) for a,b in zip(above,below))

transforms = {
    "haar": (signal.integer_haar, signal.inverse_integer_haar),
    "cdf53": (signal.integer_cdf53, signal.inverse_integer_cdf53),
}
inverses = {"identity": tuple, **{name: pair[1] for name,pair in transforms.items()}}
# A bounded synthetic pixel-art fixture, including an invisible nonzero RGB
# color and repeated palette color. Palette IDs are categorical, not light.
colors = ["#e8304000", "#b47b40ff", "#403020ff", "#b47b40ff"]
cases = [("checker",16,16), ("stripes",32,16), ("odd",17,9)]
reports = []
with tempfile.TemporaryDirectory() as work:
    cache = cccc.BinaryCache(Path(work))
    def keep(payload):
        key = digest(payload)
        cache[key] = payload
        return key

    def restore(key, payload):
        return cache.restore_verified(key, sha256=digest(payload), size=len(payload))

    for name,w,h in cases:
        rows = [[0 if x in (0,w-1) or y in (0,h-1)
                 else 1+((x//2+y//2 if name=="checker" else x//4) % 3)
                 for x in range(w)] for y in range(h)]
        artifact = {"schema":"ironmate-pixel-grid/1","width":w,"height":h,
                    "colors":colors,"pixels":rows}
        editable = ReversiblePixelGrid.from_artifact(artifact)
        assert editable.to_artifact() == artifact
        vals = tuple(editable.pixels)
        # Material/wave parameters are explicit metadata, not generated image.
        recipe = {"grid":artifact, "material":{"provider":"xirtus/Matsynth",
                   "revision":"43de6b6ff9ce85756360b4a750c2d28e41ec39f0",
                   "name":"bark","seed":7,"size":256},
                  "wave":{"frequency_hz":2,"amplitude":0.125,"phase_rad":0.3,
                          "sample_rate_hz":32,"samples":32}}
        original = encode(recipe)
        source_key = keep(original)
        assert toon.parse_toon(restore(source_key, original).decode()) == recipe
        other = copy.deepcopy(recipe)
        other["material"]["size"] = 1024
        assert encode(other) != original and other["grid"] == artifact
        source_packet = numeric_rows.pack_integer_rows(([x] for x in vals),columns=1)
        def receipt_for(method, encoding, source, packet):
            assert source == source_packet
            return encode({"method":method, "encoding":encoding, "width":w,"height":h,
                           "source_sha256":digest(source), "recipe_sha256":source_key,
                           "packet_sha256":digest(packet)})
        choice = numeric_rows.select_integer_transform(vals, transforms=transforms,
                    measure=cccc.measure_binary_cache,receipt_for=receipt_for)
        candidates, selected = choice["candidates"],choice["selected"]
        assert len(candidates)==6 and all(r["status"]=="verified" for r in candidates)
        assert selected["total_bytes"] == min(r["total_bytes"] for r in candidates)
        packet, receipt = selected["packet"],selected["receipt"]
        packet_key, receipt_key = keep(packet),keep(receipt)
        meta = toon.parse_toon(restore(receipt_key,receipt).decode())
        assert meta["recipe_sha256"] == source_key and meta["packet_sha256"] == packet_key
        n, data = numeric_rows.unpack_integer_rows(restore(packet_key,packet))
        restored = tuple(inverses[meta["method"]]([row[0] for row in data]))
        assert n==1 and restored==vals
        new_rows = [list(restored[i:i+w]) for i in range(0,len(restored),w)]
        saved_grid = {**artifact,"pixels":new_rows}
        assert ReversiblePixelGrid.from_artifact(saved_grid).to_artifact() == artifact
        # Independently compare canonical PNG bytes and all RGBA channels,
        # including invisible RGB at alpha=0.
        rgba = bytes(b for i in vals for b in bytes.fromhex(colors[i][1:]))
        rgba2 = bytes(b for i in restored for b in bytes.fromhex(colors[i][1:]))
        image = png.encode_png(png.Image.frombytes("RGBA",(w,h),rgba))
        image2 = png.encode_png(png.Image.frombytes("RGBA",(w,h),rgba2))
        assert image==image2 and png.open_bytes(image).tobytes()==rgba
        image_key = keep(image)
        assert restore(image_key,image)==image
        # A separate wave and image spectrum prove phase-preserving recovery
        # and low-pass smoothness without touching the grid, palette or mask.
        params = recipe["wave"]
        samples = wave.sample_wave([{"frequency_hz":params["frequency_hz"],
                    "amplitude":params["amplitude"],"phase_rad":params["phase_rad"]}],
                    sample_rate_hz=params["sample_rate_hz"],samples=params["samples"])["values"]
        recovered = signal.ifft(signal.fft(samples))
        wave_error = max(abs(a-b[0]) for a,b in zip(samples,recovered))
        assert wave_error < 1e-12 and max(abs(b[1]) for b in recovered)<1e-12
        fft_error = smooth_ratio = None
        if name != "odd":
            # RGB and alpha are distinct numeric channels. Only use red for
            # the illustrative low-pass comparison; no interpolated alpha.
            channel_errors = []
            for channel in range(4):
                plane = [[rgba[(y*w+x)*4+channel] for x in range(w)] for y in range(h)]
                bins = spatial_fft(plane)
                full = spatial_ifft(bins)
                err = max(abs(v-complex(*p)) for row,back in zip(plane,full) for v,p in zip(row,back))
                assert err<1e-9
                assert all(round(p[0])==v for row,back in zip(plane,full) for v,p in zip(row,back))
                channel_errors.append(err)
                if channel == 0:
                    filtered = [[p if min(x,w-x)<=2 and min(y,h-y)<=2 else [0,0]
                                 for x,p in enumerate(row)] for y,row in enumerate(bins)]
                    low = spatial_ifft(filtered)
                    assert max(abs(p[1]) for row in low for p in row)<1e-9
                    smooth = [[p[0] for p in row] for row in low]
                    smooth_ratio = energy(smooth)/energy(plane)
                    assert 0 <= smooth_ratio < 1
            fft_error=max(channel_errors)
        else:
            expect(ValueError,lambda: signal.fft(rows[0]))
        assert encode(recipe)==original and editable.to_artifact()==artifact
        expect(ValueError,lambda: numeric_rows.unpack_integer_rows(packet[:-1]))
        expect(cccc.IntegrityError,lambda: cache.restore_verified(packet_key,sha256=digest(b"other"),size=len(packet)))
        path = Path(work)/(packet_key+".ccz")
        frame = path.read_bytes()
        path.write_bytes(frame[:-1])
        expect(cccc.IntegrityError,lambda: restore(packet_key,packet))
        path.write_bytes(frame)
        assert restore(source_key,original)==original
        baseline = min(r["total_bytes"] for r in candidates if r["method"]=="identity")
        reports.append({"case":name,"shape":[w,h],"pixels":w*h,"png_sha256":image_key,
                        "method":selected["method"],"identity_bytes":baseline,
                        "selected_bytes":selected["total_bytes"],"fft_error":fft_error,
                        "smooth_energy_ratio":smooth_ratio,"wave_error":wave_error})
print(json.dumps(reports,allow_nan=False))
''', str(ROOT), str(self.talk_root), str(ssis_root)))
        self.assertEqual([row["case"] for row in report], ["checker", "stripes", "odd"])
        self.assertTrue(all(row["selected_bytes"] <= row["identity_bytes"] for row in report))
        self.assertIsNone(report[-1]["fft_error"])  # no implicit padding
        print("pixel material evidence:", json.dumps(report, ensure_ascii=False))


    @unittest.skipUnless(os.environ.get("AOI_MATSYNTH_BINARY"),
                         "optional separately built Matsynth binary not provisioned")
    def test_native_matsynth_maps_and_masked_pixel_preview(self):
        """Optional native witness; never downloads or builds a runtime in CI."""
        from ci_checks import verify_checkout
        native = Path(os.environ["AOI_MATSYNTH_ROOT"]).resolve(strict=True)
        binary = Path(os.environ["AOI_MATSYNTH_BINARY"]).resolve(strict=True)
        verify_checkout(native, "43de6b6ff9ce85756360b4a750c2d28e41ec39f0")
        report = json.loads(self.run_python("-c", r'''
import hashlib, json, resource, subprocess, sys, tempfile, time
from pathlib import Path
root, native, binary = map(Path,sys.argv[1:4])
sys.path[:0] = [str(root/p) for p in ("pythdragoras","dragowing","queryu")]
from pythlib.pixel_arcade_engine import ReversiblePixelGrid
import dragowing, queryu
png, cccc, toon = dragowing.png(), queryu._cccc(), queryu.json_structure()
def sha(data): return hashlib.sha256(data).hexdigest()
with tempfile.TemporaryDirectory() as work:
    work = Path(work)
    cache = cccc.BinaryCache(work/"cache")
    maps, times = {}, {}
    for name,size,seed in (("a",256,7),("repeat",256,7),("other",256,8),("large",1024,7)):
        out = work/name
        start = time.perf_counter()
        subprocess.run([str(binary),"gen","--mats","bark","--size",str(size),"--seed",str(seed),
                        "--out",str(out)],check=True,capture_output=True,timeout=30,cwd=native)
        times[name] = time.perf_counter()-start
        files = list(out.glob("*.png"))
        assert len(files)==4
        result = {}
        for suffix,mode,depth in (("diff","RGB",8),("nor_gl","RGB",8),("rough","L",8),("disp","I;16",16)):
            path, = [p for p in files if f"_{suffix}_" in p.name]
            data = path.read_bytes()
            # PNG's standard IHDR is checked independently from the decoder.
            assert data[:8]==b"\x89PNG\r\n\x1a\n" and data[12:16]==b"IHDR" and data[24]==depth
            decoded = png.Image.open(data)
            assert decoded.mode==mode and decoded.size==(size,size)
            raw = decoded.tobytes()
            assert len(raw)==size*size*({"RGB":3,"L":1,"I;16":2}[mode])
            key = sha(data)
            cache[key] = data
            assert cache.restore_verified(key,sha256=key,size=len(data))==data
            result[suffix] = (data,decoded)
        maps[name] = result
    assert all(maps["a"][k][0]==maps["repeat"][k][0] for k in maps["a"])
    assert any(maps["a"][k][0]!=maps["other"][k][0] for k in maps["a"])
    # The same UV crop at two resolutions, without claiming exact features
    # persist across sizes. Upscale the low-res crop only for comparison.
    low = maps["a"]["diff"][1].crop((64,64,128,128)).resize((256,256),png.Image.NEAREST)
    high = maps["large"]["diff"][1].crop((256,256,512,512))
    lowrgb, highrgb = low.tobytes(),high.tobytes()
    assert len(lowrgb)==len(highrgb)
    mae = sum(abs(a-b) for a,b in zip(lowrgb,highrgb))/len(highrgb)
    texture = maps["large"]["diff"][1]
    # 2×2 tiling's joining edges, measured without silently correcting them.
    n=texture.width
    seams = {axis: sum(sum(abs(a-b) for a,b in zip(
          texture.getpixel((0,j) if axis=="x" else (j,0)),
          texture.getpixel((n-1,j) if axis=="x" else (j,n-1)))) for j in range(n))/(n*3)
          for axis in ("x","y")}
    # Derived albedo preview from a tiny original material-mask grid. This
    # is an Aoi pixel handoff, not a shader, renderer, or new editor.
    grid = {"schema":"ironmate-pixel-grid/1","width":8,"height":8,
            "colors":["#00000000","#ffffffff"],
            "pixels":[[int(0<x<7 and 0<y<7 and (x+y)%3!=0) for x in range(8)] for y in range(8)]}
    editable = ReversiblePixelGrid.from_artifact(grid)
    original = toon.dump_toon(grid).encode()
    key = sha(original); cache[key] = original
    preview = bytes(channel for i in range(256*256)
                    for channel in (*lowrgb[i*3:i*3+3],255*grid["pixels"][(i//256)//32][(i%256)//32]))
    derived = png.encode_png(png.Image.frombytes("RGBA",(256,256),preview))
    assert png.open_bytes(derived).tobytes()==preview
    assert all(preview[(y*256+x)*4+3]==255*grid["pixels"][y//32][x//32]
               for y in range(256) for x in range(256))
    assert toon.parse_toon(cache.restore_verified(key,sha256=key,size=len(original)).decode())==grid
    assert editable.to_artifact()==grid
    print(json.dumps({"maps":{name:{k:sha(v[0]) for k,v in r.items()} for name,r in maps.items()},
       "bytes":{name:sum(len(v[0]) for v in r.values()) for name,r in maps.items()},
       "seconds":times,"child_maxrss_kib":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
       "cargo_lock_sha256":sha((native/"Cargo.lock").read_bytes()),
       "binary_sha256":sha(binary.read_bytes()),"crop_mae":mae,"seam_mean_absolute_rgb":seams,
       "preview_sha256":sha(derived),"original_sha256":key},allow_nan=False))
''', str(ROOT), str(native), str(binary)))
        self.assertEqual(report["maps"]["a"], report["maps"]["repeat"])
        self.assertNotEqual(report["maps"]["a"], report["maps"]["other"])
        print("native Matsynth evidence:", json.dumps(report, ensure_ascii=False))

    def run_python(self, *args):
        return _isolated_python(self, *args)
