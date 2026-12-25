"""🕸️ dragolib.relation_mermaid: typed graphs and RDF graphs as Mermaid flowcharts (moved from ONTO knowledgegraph)."""
import json
import shutil
import subprocess

import pytest

from dragolib.relation_mermaid import graph_mermaid, mermaid_renderer_js, rdf_graph_mermaid

GRAPH = {"nodes": [{"id": "A", "name": "動物"}, {"id": "B", "name": "犬 (dog)"}, {"id": "C"}],
         "edges": [{"source": "B", "target": "A", "relation": "is-a"},
                   {"source": "C", "target": "B", "kind": "eats", "basis": "obs#1"}]}


def test_nodes_edges_with_names_kinds_and_basis():
    assert graph_mermaid(GRAPH) == (
        "```mermaid\nflowchart TD\n"
        '  n0["動物"]\n  n1["犬 #40;dog#41;"]\n  n2["C"]\n'
        '  n1 -->|"is-a"| n0\n'
        '  n2 -->|"eats #40;obs#35;1#41;"| n1\n'
        "```\n")


def test_focus_keeps_the_node_and_its_neighbours():
    assert graph_mermaid(GRAPH, focus="A") == (
        "```mermaid\nflowchart TD\n"
        '  n0["動物"]\n  n1["犬 #40;dog#41;"]\n'
        '  n1 -->|"is-a"| n0\n'
        "```\n")
    with pytest.raises(ValueError, match="Unknown focus node: Z"):
        graph_mermaid(GRAPH, focus="Z")


def test_otl_rels_carry_the_rdf_predicate():
    data = {"nodes": [{"id": "x", "name": "X"}, {"id": "y"}],
            "rels": [{"start": {"id": "x"}, "end": {"id": "y"}, "properties": {"predicate": "rdfs:subClassOf"}}]}
    assert graph_mermaid(data) == ('```mermaid\nflowchart TD\n  n0["X"]\n  n1["y"]\n'
                                   '  n0 -->|"rdfs:subClassOf"| n1\n```\n')


def test_rdf_graph_uses_namespace_labels():
    class Term(str):
        def n3(self, manager):
            return manager[self]

    class Graph(list):
        namespace_manager = {"s": "ex:s", "p": "ex:p<>", "o": '"o"@en'}

    rdf = Graph([(Term("s"), Term("p"), Term("o"))])
    assert rdf_graph_mermaid(rdf) == ('```mermaid\nflowchart TD\n  n0["#34;o#34;#64;en"]\n  n1["ex:s"]\n'
                                      '  n1 -->|"ex:p#60;#62;"| n0\n```\n')


@pytest.mark.skipif(not shutil.which("node"), reason="Node required for module execution")
def test_lazy_shared_renderer():
    # Substitute an in-memory module so verification works without the CDN.
    source = mermaid_renderer_js()
    url = "https://cdn.jsdelivr.net/npm/mermaid@11.12.1/dist/mermaid.esm.min.mjs"
    assert source.count(url) == 1
    script = """
import assert from 'node:assert/strict';
const moduleURL = text => 'data:text/javascript;base64,' + Buffer.from(text).toString('base64');
globalThis.events = [];
const stub = moduleURL(`events.push('loaded'); export default {
  initialize(options) { events.push(options); },
  render(id, source) { return {svg: id + ':' + source}; }
};`);
const {renderDiagram} = await import(moduleURL(SOURCE.replace(URL_LITERAL, stub)));
assert.deepEqual(events, []);
assert.deepEqual(await Promise.all([renderDiagram('a','A'), renderDiagram('b','B')]), ['a:A','b:B']);
assert.deepEqual(events, ['loaded', {startOnLoad:false, securityLevel:'strict'}]);
"""
    script = script.replace("SOURCE", json.dumps(source)).replace("URL_LITERAL", json.dumps(url))
    subprocess.run(["node", "--input-type=module", "-"], input=script, text=True, check=True)
