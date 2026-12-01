"""Food graph identity, provenance and lossless Cypher value boundaries."""

import copy
import importlib.util
import json
from pathlib import Path

import unittest

SPEC = importlib.util.spec_from_file_location(
    "food_nutrition_graph_export",
    Path(__file__).resolve().parents[1] / "research" / "food-nutrition-graph" / "graph_export.py",
)
export = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(export)


def _dataset():
    return {
        "schema_version": 1,
        "source": {"id": "mext-2023-20260327", "sha256": "a" * 64, "title": "八訂",
                   "url": "https://example.invalid/source.xlsx", "attribution": "文部科学省"},
        "nutrients": [
            {"id": "ENERC_KCAL", "label": "エネルギー", "unit": "kcal"},
            {"id": "PROT-", "label": "たんぱく質", "unit": "g"},
            {"id": "FAT-", "label": "脂質", "unit": "g"},
            {"id": "REFUSE", "label": "廃棄率", "unit": "%"},
        ],
        "foods": [
            {"id": "mext:01001", "code": "01001", "name": "同名食品", "group_code": "01",
             "group_name": "穀類", "basis_g": 100, "source_row": 10, "note": "注記",
             "nutrients": {
                 "ENERC_KCAL": {"value": 156.0, "raw": "156", "status": "numeric"},
                 "PROT-": {"value": 2.5, "raw": "(2.5)", "status": "estimated", "annotation": "推定"},
                 "FAT-": {"value": None, "raw": "Tr", "status": "trace"},
                 "REFUSE": {"value": 0.0, "raw": "0", "status": "numeric"},
             }},
            {"id": "mext:01002", "code": "01002", "name": "同名食品", "group_code": "01",
             "group_name": "穀類", "basis_g": 100, "source_row": 11,
             "nutrients": {"PROT-": {"value": None, "raw": "-", "status": "missing"}}},
        ],
    }


def comparison(dataset, mode="100g"):
    return {
        "target": {"id": "mext:01001"},
        "results": [{"id": "mext:01002", "rank": 1, "distance": 0.12, "amount_g": 100.0}],
        "method": {"id": "weighted-rms/1", "mode": mode, "weights": [1.0, 1.0, 1.0, 1.0],
                   "scales": [100.0, 10.0, 10.0, 25.0], "trace_policy": "midpoint",
                   "source_sha256": dataset["source"]["sha256"]},
    }


class FoodNutritionExportTests(unittest.TestCase):
    def test_graph_keeps_measurement_states_and_has_no_dangling_edges(self):
        dataset = _dataset()
        graph = export.make_graph(dataset)
        nodes = {node["id"]: node for node in graph["nodes"]}
        assert all(edge["source"] in nodes and edge["target"] in nodes for edge in graph["edges"])
        assert len([node for node in nodes.values() if node["kind"] == "Food"]) == 2
        assert nodes["mext:01001"]["name"] == nodes["mext:01002"]["name"]
        assert nodes["nutrient:REFUSE"]["kind"] == "FoodMeasure"
        assert [edge["kind"] for edge in graph["edges"] if edge["target"] == "nutrient:REFUSE"] == ["HAS_MEASURE"]
        assert next(edge["basis"] for edge in graph["edges"] if edge["target"] == "nutrient:REFUSE") == "0 %（購入重量比）"
        assert next(edge["basis"] for edge in graph["edges"] if edge["target"] == "nutrient:ENERC_KCAL") == "156 kcal / 100 g"
        trace = next(edge["properties"] for edge in graph["edges"] if edge["target"] == "nutrient:FAT-")
        assert trace == {"unit": "g", "value": None, "raw": "Tr", "status": "trace"}
        values = [edge["properties"] for edge in graph["edges"] if edge["target"] == "nutrient:PROT-"]
        assert {value["status"] for value in values} == {"missing", "estimated"}
        assert next(value for value in values if value["status"] == "estimated")["value"] == 2.5
        assert json.loads(json.dumps(graph, ensure_ascii=False)) == graph


    def test_source_revision_keeps_food_identity_and_separates_profiles(self):
        dataset = _dataset()
        before = export.make_graph(dataset)
        dataset["source"]["sha256"] = "b" * 64
        dataset["foods"][0]["nutrients"]["PROT-"]["value"] = 9.0
        after = export.make_graph(dataset)
        for kind in ("NutrientProfile", "Source"):
            old = {node["id"] for node in before["nodes"] if node["kind"] == kind}
            new = {node["id"] for node in after["nodes"] if node["kind"] == kind}
            assert old.isdisjoint(new)
            assert all("a" * 12 in identifier for identifier in old)
        assert {node["id"] for node in before["nodes"] if node["kind"] == "Food"} == {
            node["id"] for node in after["nodes"] if node["kind"] == "Food"
        }
        assert any(edge["properties"].get("value") == 2.5 for edge in before["edges"])


    def test_similarity_relations_are_directed_and_method_specific(self):
        dataset = _dataset()
        first, second = comparison(dataset), comparison(dataset, "100kcal")
        third = copy.deepcopy(first)
        third["method"]["weights"][1] = 2.0
        graph = export.make_graph(dataset, comparisons=[first, second, third, first])
        similar = [edge for edge in graph["edges"] if edge["kind"] == "SIMILAR_TO"]
        assert len(similar) == 3
        assert len({edge["id"] for edge in similar}) == 3
        for edge in similar:
            assert edge["source"].startswith("profile:mext:01001:")
            assert edge["target"].startswith("profile:mext:01002:")
            props = edge["properties"]
            assert props["source_sha256"] == dataset["source"]["sha256"]
            assert props["rank"] == 1 and props["distance"] == 0.12
            assert json.loads(props["method_json"])["weights"] == props["weights"]


    def test_wrong_source_or_missing_comparison_node_is_rejected(self):
        dataset = _dataset()
        item = comparison(dataset)
        item["method"]["source_sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "source SHA256"):
            export.make_graph(dataset, comparisons=[item])
        item = comparison(dataset)
        item["results"][0]["id"] = "mext:99999"
        with self.assertRaisesRegex(ValueError, "result is absent"):
            export.make_graph(dataset, comparisons=[item])


    def test_cypher_quotes_strings_and_keeps_numeric_null_and_status_types(self):
        dataset = _dataset()
        text = '食品 "quote" \\ path\n\t\'; MATCH (n) DETACH DELETE n; //'
        dataset["foods"][0]["name"] = text
        graph = export.make_graph(dataset)
        cypher = export.to_cypher(graph)
        assert '`name`:' + json.dumps(text, ensure_ascii=False) in cypher
        assert '`value`:156.0' in cypher
        assert '`value`:null' in cypher
        assert '`status`:"missing"' in cypher
        assert 'CREATE CONSTRAINT food_nutrition_entity_id IF NOT EXISTS' in cypher
        assert 'REQUIRE n.id IS UNIQUE;' in cypher
        assert 'MERGE (n:FoodNutritionEntity {id: row.id})' in cypher
        assert 'SET r += row.properties;' in cypher
        assert all("null" not in line for line in cypher.splitlines() if line.startswith("MERGE"))
        assert cypher == export.to_cypher(graph)


    def test_structured_annotations_are_explicit_json_properties(self):
        dataset = _dataset()
        annotation = {"method": "推定", "bounds": [None, 0.05]}
        dataset["foods"][0]["nutrients"]["FAT-"]["annotation"] = annotation
        graph = export.make_graph(dataset)
        cypher = export.to_cypher(graph)
        encoded = json.dumps(annotation, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        assert '`annotation_json`:' + json.dumps(encoded, ensure_ascii=False) in cypher


    def test_invalid_graph_references_identifiers_and_nonfinite_values_are_rejected(self):
        dataset = _dataset()
        graph = export.make_graph(dataset)
        graph["edges"][0]["target"] = "absent"
        with self.assertRaisesRegex(ValueError, "absent node"):
            export.to_cypher(graph)
        graph = export.make_graph(dataset)
        graph["nodes"][0]["kind"] = 'Food`) DETACH DELETE n //'
        with self.assertRaisesRegex(ValueError, "identifier"):
            export.to_cypher(graph)
        graph = export.make_graph(dataset)
        graph["nodes"][0]["properties"]["bad"] = float("nan")
        with self.assertRaisesRegex(ValueError, "finite"):
            export.to_cypher(graph)


if __name__ == "__main__":
    unittest.main()
