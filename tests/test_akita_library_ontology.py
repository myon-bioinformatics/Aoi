"""Real ONTO integration with a synthetic observation; the private cache is not a CI fixture."""

import copy, hashlib, importlib.util, json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

from aoi_paths import parse_toon

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "research/akita-library-ontology"
PROVIDER = os.environ.get("AOI_AKITA_ONTO_ROOT")
MAPPING = (CASE / "mapping.toon").read_bytes()
DECLARED = parse_toon(MAPPING)


def fixture():
    """Exercise every declared row without republishing the original extraction.

    Only heading and pointer metadata come from the mapping; text is synthetic.
    The source and observation digests/URL are different from the real ones.
    """
    source_sha = hashlib.sha256(b"synthetic source").hexdigest()
    url = "https://example.invalid/synthetic"
    size = max([i for v in DECLARED["contexts"].values() for i in v["rows"]] +
               [i for v in DECLARED["resources"].values() for i in v["evidence"]])
    rows = [{"kind": "text", "tag": "p", "node": i, "text": f"synthetic {i}", "ordinal": i,
             "section": "outside", "subsection": None, "source_sha256": source_sha,
             "source_url": url, "key": f"{source_sha}:{i:06d}"} for i in range(size + 1)]
    for spec in DECLARED["contexts"].values():
        rows[spec["heading"]].update(tag="h3", section=spec["section"], text=spec["name"])
        for i in spec["rows"]:
            rows[i].update(tag="li", section=spec["section"], subsection=spec["name"])
    selected = MAPPING.replace(DECLARED["source_sha256"].encode(), source_sha.encode())
    selected = selected.replace(DECLARED["source_url"].encode(), url.encode())
    selected = selected.replace(DECLARED["source_scope"].encode(), b"synthetic CI observation")
    return rows, selected


def observation(rows, mapping):
    payload = b"".join((json.dumps(row, ensure_ascii=False) + "\n").encode() for row in rows)
    return payload, mapping.replace(DECLARED["observation_sha256"].encode(),
                                    hashlib.sha256(payload).hexdigest().encode())


class MappingDeclarationTests(unittest.TestCase):
    def test_all_published_groups_and_work_rows_declared(self):
        members = [i for spec in DECLARED["contexts"].values() for i in spec["rows"]]
        self.assertEqual(len(DECLARED["contexts"]), 15)
        self.assertEqual(len(members), 75)
        self.assertEqual(len(set(members)), 75)
        self.assertEqual(set(map(str, members)), set(DECLARED["activities"]))
        self.assertEqual(set(DECLARED["concepts"]), {c for v in DECLARED["activities"].values() for c in v})
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("repository: myon-bioinformatics/ONTO\n          ref: " + DECLARED["onto_commit"], workflow)


@unittest.skipUnless(PROVIDER, "set AOI_AKITA_ONTO_ROOT to pinned ONTO checkout for real integration")
class OntologyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # CI explicitly supplies this path; an absent or altered provider fails.
        root = Path(PROVIDER).resolve()
        spec = importlib.util.spec_from_file_location("akita_library_project", ROOT / "research/project.py")
        cls.mod = importlib.util.module_from_spec(spec)
        with patch.object(sys, "path", [str(root), *sys.path]):
            spec.loader.exec_module(cls.mod)
        mod = cls.mod
        mod.provider_receipt(DECLARED)
        if Path(mod.knowledgegraph.__file__).resolve().parent != root / "ontolib":
            raise RuntimeError("unexpected ONTO import location")
        if Path(mod.ontology.__file__).resolve().parent != root / "ontolib":
            raise RuntimeError("unexpected ontology import location")

    def setUp(self):
        self.rows, self.mapping = fixture()
        self.payload, fixed = observation(self.rows, self.mapping)
        self.fixed = fixed
        self.graph = self.mod.project(self.payload, self.fixed)
        self.nodes = {n["id"]: n for n in self.graph["nodes"]}
        self.edges = {(e["source"], e["relation"], e["target"]) for e in self.graph["edges"]}

    def test_canonical_provider_and_provenance(self):
        self.assertEqual(self.mod.ontology.violations(self.graph, self.mod.RELATIONS), [])
        self.assertEqual(len(self.edges), len(self.graph["edges"]))
        self.assertEqual(self.graph["provenance"]["work_list_rows"], 75)
        self.assertEqual(self.graph["provenance"]["observation_sha256"], self.mod.sha(self.payload))
        self.assertEqual(self.graph["provenance"]["mapping_sha256"], self.mod.sha(self.fixed))
        self.assertEqual(self.mod.graph_bytes(self.graph), self.mod.graph_bytes(self.mod.project(self.payload, self.fixed)))
        for edge in self.graph["edges"]:
            self.assertTrue(edge["evidence"])
            self.assertTrue(all(self.nodes[key]["type"] == "Observation" for key in edge["evidence"]))
            self.assertTrue(all((k, "fromSource", "source:" + self.graph["provenance"]["source_sha256"]) in self.edges
                                for k in edge["evidence"]))
        self.assertEqual({n["type"] for n in self.nodes.values()}, {*self.mod.SEMANTIC_TYPES, "Observation", "Source"})

    def test_context_visibility_and_shared_concept(self):
        kg = self.mod.knowledgegraph
        subset = kg.slice_graph(self.graph, "concept:holdings_search", direction="in", relations="is-a")
        self.assertEqual({n["id"] for n in subset["nodes"]}, {"concept:holdings_search",
            "activity:counter:holdings_search", "activity:request:holdings_search", "activity:mobile:holdings_search"})
        for context, visibility in (("counter", "direct"), ("request", "indirect"), ("mobile", "indirect")):
            activity = f"activity:{context}:holdings_search"
            self.assertIn((f"context:{context}", "hasPart", activity), self.edges)
            self.assertIn((activity, "hasVisibility", f"visibility:{visibility}"), self.edges)
        self.assertEqual(self.nodes["activity:mobile:loan"]["interaction_mode"], "public_facing")
        self.assertEqual(self.nodes["activity:mobile:batch_sync"]["interaction_mode"], "back_office")
        self.assertEqual(self.nodes["activity:mobile:holdings_search"]["interaction_mode"], "unspecified")
        self.assertEqual(self.nodes["activity:mobile:loan"]["interaction_mode_basis"], "design_interpretation")

    def test_donation_does_not_imply_order_and_inverse_dependency(self):
        kg = self.mod.knowledgegraph
        for context in ("new", "existing"):
            self.assertIn((f"activity:{context}:ordering", "dependsOn", f"activity:{context}:selection"), self.edges)
            self.assertIn((f"activity:{context}:selection", "precedes", f"activity:{context}:ordering"), self.edges)
        self.assertNotIn("activity:donation:ordering", self.nodes)
        view = kg.slice_graph(self.graph, "activity:donation:selection", direction="in", relations="dependsOn")
        self.assertEqual({n["id"] for n in view["nodes"]}, {"activity:donation:selection"})
        view = kg.slice_graph(self.graph, "activity:secondary:catalog_maintenance", direction="in", relations="dependsOn")
        self.assertIn("activity:counter:reference", {n["id"] for n in view["nodes"]})

    def test_policy_scope_roles_resources(self):
        p = self.nodes["policy:community:group_loan"]
        self.assertEqual((p["max_books"], p["duration_value"], p["duration_unit"]), (50, 1, "calendar_month"))
        self.assertIsNone(p["effective_date"])
        self.assertIs(p["registration_required"], True)
        self.assertIn(("activity:community:group_loan", "governedBy", p["id"]), self.edges)
        p = self.nodes["policy:community:community_delivery"]
        self.assertEqual((p["interval_value"], p["interval_unit"]), (2, "calendar_month"))
        self.assertIsNone(p["effective_date"])
        self.assertIn(("activity:request:ordering", "governedBy", "policy:request:ordering"), self.edges)
        self.assertIs(self.nodes["policy:request:ordering"]["purchase_review_required"], True)
        self.assertEqual(self.nodes["policy:request:reservation"]["required_holdings"], "held")
        self.assertIs(self.nodes["policy:request:interlibrary_loan"]["required_out_of_print"], True)
        self.assertNotIn(("activity:mobile:ordering", "governedBy", "policy:request:ordering"), self.edges)
        chief = [n for n in self.nodes.values() if n["type"] == "ActivityAssignment" and n["chief"] is True]
        unknown = [n for n in self.nodes.values() if n["type"] == "ActivityAssignment" and n["chief"] is None]
        self.assertEqual((len(chief), len(unknown)), (7, 11))
        for a in chief + unknown:
            self.assertIn((a["id"], "assignedRole", "role:meitokukan_supervisor"), self.edges)
            self.assertIn((a["id"], "atLocation", "location:meitokukan"), self.edges)
        for k in ("work", "edition", "item", "bibliography", "catalog", "index", "pathfinder"):
            self.assertEqual(self.nodes["resource:" + k]["type"], "Resource")
        self.assertNotIn(("resource:bibliography", "describes", "resource:item"), self.edges)
        self.assertIn(("resource:catalog", "describes", "resource:item"), self.edges)

    def test_mismatched_digest_source_ordinal_and_missing_mapping_fail(self):
        with self.assertRaisesRegex(ValueError, "JSONL SHA mismatch"):
            self.mod.project(b"\n".join(reversed(self.payload.splitlines())) + b"\n", self.fixed)
        edits = [
            (0, "ordinal", 1, "identity"),
            (0, "source_url", "https://bad.invalid", "source/key"),
            (19, "tag", "p", "coverage"),
            (82, "subsection", "カウンター業務", "context membership"),
        ]
        for index, key, value, expected in edits:
            with self.subTest(key=key):
                rows = copy.deepcopy(self.rows)
                rows[index][key] = value
                with self.assertRaisesRegex(ValueError, expected):
                    self.mod.project(*observation(rows, self.mapping))
        with self.assertRaisesRegex(ValueError, "provider|ONTO"):
            self.mod.project(self.payload, self.fixed.replace(DECLARED["onto_ontology_sha256"].encode(), b"0"*64))

    def test_canonical_violations_on_bad_edge(self):
        graph = copy.deepcopy(self.graph)
        graph["edges"].append({"source": "activity:counter:loan", "relation": "governedBy",
                               "target": "resource:item"})
        self.assertIn("domain-range", {f["kind"] for f in self.mod.ontology.violations(graph, self.mod.RELATIONS)})
        graph["edges"].append({"source": "missing", "relation": "uses", "target": "resource:item"})
        self.assertIn("missing-reference", {f["kind"] for f in self.mod.ontology.violations(graph, self.mod.RELATIONS)})


    def evaluation_module(self):
        spec = importlib.util.spec_from_file_location("akita_library_evaluate", ROOT / "research/akita_library_ontology_evaluate.py")
        mod = importlib.util.module_from_spec(spec)
        with patch.object(sys, "path", [str(ROOT / "research"), str(Path(PROVIDER).resolve()),
                                      str(ROOT / "pythdragoras"), str(ROOT / "queryu"), *sys.path]), \
                patch.dict(sys.modules, {"project": self.mod}):
            spec.loader.exec_module(mod)
        self.assertEqual(Path(mod.graph_algorithms.__file__).resolve().parent, Path(PROVIDER).resolve() / "ontolib")
        self.assertEqual(Path(mod.graph_query.__file__).resolve().parent, ROOT / "queryu/queryulib")
        self.assertEqual(Path(mod.compare_conditions.__code__.co_filename).resolve().parent, ROOT / "pythdragoras/pythlib")
        return mod

    def test_request_candidates_known_missing_and_invalid(self):
        m = self.evaluation_module()
        for name, facts, wanted in m.CASES:
            with self.subTest(case=name):
                result = m.candidates(self.graph, facts)
                self.assertEqual(tuple(result["actions"][a]["candidate"] for a in m.ACTIONS), wanted)
                self.assertIs(result["holdings_investigation"], facts.get("holdings") is None)
        for bad in ({"holdings": "unknown"}, {"purchase_approved": 1}, {"out_of_print": "false"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                m.candidates(self.graph, bad)

    def test_projection_graph_perturbations(self):
        m = self.evaluation_module()
        self.assertEqual(m.graph_findings(self.graph, self.graph), [])
        index = next(i for i, e in enumerate(self.graph["edges"]) if e["relation"] == "dependsOn")
        for mode, kind in (("remove-edge", "missing-edges"), ("reverse-edge", "unexpected-edges"),
                           ("dangling-edge", "missing-reference")):
            with self.subTest(mode=mode):
                bad = m.knowledgegraph.perturb_graph(self.graph, mode=mode, edge_index=index)
                self.assertIn(kind, {f["kind"] for f in m.graph_findings(bad, self.graph)})
        bad = copy.deepcopy(self.graph)
        bad["nodes"].append({"id": "synthetic:isolate", "type": "Activity", "name": "isolate"})
        self.assertIn("isolated-node", {f["kind"] for f in m.graph_findings(bad, self.graph)})
        for relation in m.ACYCLIC:
            with self.subTest(relation=relation):
                bad = copy.deepcopy(self.graph)
                edge = next(e for e in bad["edges"] if e["relation"] == relation)
                bad["edges"].append({**edge, "source": edge["target"], "target": edge["source"]})
                self.assertIn(relation, {f["relation"] for f in m.graph_findings(bad, self.graph)
                                         if f["kind"] == "cycle"})
        # A reverse prerequisite may still satisfy the same domain/range; exact
        # projection comparison must detect the change, not call it absent in reality.
        self.assertFalse(m.graph_findings(self.graph, self.graph))

    def test_inverse_queries_and_exchange_receipts(self):
        m = self.evaluation_module()
        v, diagram = m.inverse(self.graph)
        self.assertEqual(v["catalogue_impact"], ["activity:counter:reference"])
        self.assertEqual(set(v["holdings_contexts"]), {"activity:counter:holdings_search",
                         "activity:request:holdings_search", "activity:mobile:holdings_search"})
        self.assertEqual({k: len(v) for k, v in v["mobile_interaction"].items()},
                         {"public_facing": 6, "back_office": 5, "unspecified": 3})
        self.assertEqual({k: len(v) for k, v in v["chief"].items()}, {"explicit": 7, "unknown": 11})
        self.assertIn("assignment:archive", v["chief"]["explicit"])
        self.assertIn("assignment:counter", v["chief"]["unknown"])
        self.assertTrue(diagram.startswith("```mermaid\nflowchart"))
        plan = m.query_plan(self.graph)
        scope = plan["write"]["params"]["scope"]
        self.assertEqual(scope, "akita-library:" + m.sha(m.graph_bytes(self.graph)))
        self.assertEqual(plan["read"]["params"], {"scope": scope})
        self.assertNotIn(scope, plan["write"]["command"])
        self.assertNotIn(scope, plan["read"]["command"])
        rows = plan["write"]["params"]["rows"]
        self.assertEqual(len(rows), len({tuple(row.values()) for row in rows}))
        records = [json.loads(json.loads(row["object"])) for row in rows
                   if row["predicate"] == m.iri("property", "record")]
        self.assertCountEqual(records, self.graph["nodes"] + self.graph["edges"])
        self.assertEqual(m.query_plan(self.graph), plan)
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            result = m.run(self.graph, self.graph, out)
            self.assertEqual(result["cases"][0]["case"], "held")
            self.assertEqual(result["cypher_db"]["state"], "unmeasured")
            expected_rdf = "passed" if importlib.util.find_spec("rdflib") is not None else "unmeasured"
            self.assertEqual(result["sparql"]["state"], expected_rdf)
            self.assertEqual(result["statements"], len(rows))
            for name, receipt in result["outputs"].items():
                payload = (out / name).read_bytes()
                self.assertEqual((len(payload), m.sha(payload)), (receipt["bytes"], receipt["sha256"]))


if __name__ == "__main__":
    unittest.main()
