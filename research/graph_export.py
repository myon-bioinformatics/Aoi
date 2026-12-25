"""Build provenance-preserving food graphs and standalone Neo4j 5+ imports.

The JSON graph is accepted by DRAgoWing's ``dragolib.relation_mermaid.graph_mermaid``. Cypher
uses only standard constraints, UNWIND, MERGE and SET; it does not need APOC.
https://neo4j.com/docs/cypher-manual/5/clauses/merge/
https://neo4j.com/docs/cypher-manual/5/constraints/syntax/
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import defaultdict
from itertools import batched

__all__ = ["make_graph", "to_cypher"]


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def make_graph(dataset, *, comparisons=()):
    """Keep raw measurements separate from directed, method-specific similarity.

    Food IDs survive a source revision; profile and source IDs include its hash.
    Each comparison must have been calculated from this exact source SHA256.
    Missing/trace values remain null with their original status and text.
    """
    source = dataset["source"]
    sha = source["sha256"]
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError("source.sha256 must be a lowercase SHA256 digest")
    revision = sha[:12]
    nodes, edges = {}, {}

    def node(identifier, kind, name, **properties):
        item = {"id": identifier, "kind": kind, "name": name, "properties": properties}
        if identifier in nodes and nodes[identifier] != item:
            raise ValueError(f"conflicting node: {identifier}")
        nodes[identifier] = item
        return identifier

    def edge(start, kind, end, *, identity="", basis="", **properties):
        identifier = hashlib.sha256(_json([start, kind, end, identity]).encode()).hexdigest()
        item = {"id": identifier, "source": start, "target": end, "kind": kind, "properties": properties}
        if basis:
            item["basis"] = basis
        if identifier in edges and edges[identifier] != item:
            raise ValueError(f"conflicting edge: {identifier}")
        edges[identifier] = item

    source_id = node(
        f"source:{source['id']}:{revision}", "Source", source["title"],
        source_id=source["id"], **{key: value for key, value in source.items() if key != "id"},
    )
    nutrients = {}
    for nutrient in dataset["nutrients"]:
        code = nutrient["id"]
        kind = "FoodMeasure" if code == "REFUSE" else "Nutrient"
        identifier = node(
            f"nutrient:{code}", kind, nutrient["label"], code=code,
            **{key: value for key, value in nutrient.items() if key not in {"id", "label"}},
        )
        if code in nutrients:
            raise ValueError(f"duplicate nutrient: {code}")
        nutrients[code] = (identifier, nutrient["unit"])

    profiles = {}
    for food in dataset["foods"]:
        identifier = food["id"]
        if identifier in profiles:
            raise ValueError(f"duplicate food: {identifier}")
        node(identifier, "Food", food["name"], code=food["code"])
        group = node(
            f"mext:group:{food['group_code']}", "FoodGroup", food["group_name"], code=food["group_code"],
        )
        profile = node(
            f"profile:{identifier}:{revision}", "NutrientProfile", food["name"],
            food_id=identifier, source_sha256=sha, basis_g=food["basis_g"],
            basis="edible_portion", source_row=food["source_row"], note=food.get("note", ""),
        )
        profiles[identifier] = profile
        edge(identifier, "HAS_PROFILE", profile)
        edge(identifier, "IN_GROUP", group)
        edge(profile, "FROM_SOURCE", source_id)
        for code, measurement in food["nutrients"].items():
            if code not in nutrients:
                raise ValueError(f"undefined nutrient: {code}")
            nutrient_id, unit = nutrients[code]
            relation = "HAS_MEASURE" if code == "REFUSE" else "HAS_NUTRIENT"
            raw = measurement["raw"] or "データなし"
            basis = (f"{raw} %（購入重量比）" if code == "REFUSE" else
                     f"{raw} {unit} / {food['basis_g']:g} g")
            edge(profile, relation, nutrient_id, basis=basis, unit=unit, **measurement)

    methods = {}
    for comparison in comparisons:
        method = comparison["method"]
        if method["source_sha256"] != sha:
            raise ValueError("comparison source SHA256 differs from the dataset")
        method_json = _json(method)
        method_hash = hashlib.sha256(method_json.encode()).hexdigest()
        methods[method_hash] = method
        start = comparison["target"]["id"]
        if start not in profiles:
            raise ValueError(f"comparison target is absent: {start}")
        for result in comparison["results"]:
            end = result["id"]
            if end not in profiles:
                raise ValueError(f"comparison result is absent: {end}")
            edge(
                profiles[start], "SIMILAR_TO", profiles[end], identity=method_hash,
                basis=f"{method['mode']}; distance={result['distance']:.6g}",
                rank=result["rank"], distance=result["distance"], amount_g=result["amount_g"],
                method_id=method["id"], method_hash=method_hash, method_json=method_json,
                mode=method["mode"], weights=method["weights"], scales=method["scales"],
                trace_policy=method["trace_policy"], source_sha256=sha,
            )

    return {
        "nodes": sorted(nodes.values(), key=lambda item: item["id"]),
        "edges": sorted(edges.values(), key=lambda item: item["id"]),
        "metadata": {
            "schema": "food-nutrition-graph/1", "source_sha256": sha,
            "attribution": source.get("attribution", ""),
            "comparison_methods": [methods[key] for key in sorted(methods)],
        },
    }


def _identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise ValueError(f"invalid Cypher label/property identifier: {value!r}")
    return f"`{value}`"


def _literal(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("Cypher values must be finite")
        return str(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ",".join(map(_literal, value)) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(f"{_identifier(key)}:{_literal(item)}" for key, item in value.items()) + "}"
    raise TypeError(f"unsupported Cypher value: {type(value).__name__}")


def _properties(properties):
    """Neo4j properties cannot contain nested maps or heterogeneous lists.

    Preserve structured annotations as explicitly named JSON strings; ordinary
    scalar values and homogeneous arrays retain their types. Null is SET-only.
    """
    result = {}
    for key, value in properties.items():
        if key == "id":
            raise ValueError("properties must not overwrite the graph ID")
        nested = isinstance(value, dict) or isinstance(value, list) and (
            any(item is None or isinstance(item, (dict, list)) for item in value)
            or len({type(item) for item in value}) > 1
        )
        if nested:
            key, value = key + "_json", _json(value)
        if key in result:
            raise ValueError(f"duplicate exported property: {key}")
        result[key] = value
    return result


def to_cypher(graph):
    """Return an idempotent, bounded-batch upsert script without opening a DB.

    Null properties disappear in Neo4j; measurement status/raw remain intact.
    Structured properties use a ``_json`` suffix. Existing unrelated nodes and
    relationships are retained: this is an upsert, not database synchronization.
    """
    node_groups, edge_groups = defaultdict(list), defaultdict(list)
    ids, edge_ids = set(), set()
    for node in graph["nodes"]:
        identifier = node["id"]
        if not isinstance(identifier, str) or not identifier or identifier in ids:
            raise ValueError(f"empty or duplicate node ID: {identifier!r}")
        ids.add(identifier)
        node_groups[_identifier(node["kind"])].append({
            "id": identifier, "properties": _properties({"name": node["name"], **node["properties"]}),
        })
    for edge in graph["edges"]:
        if edge["source"] not in ids or edge["target"] not in ids:
            raise ValueError("edge refers to an absent node")
        identifier = edge["id"]
        if not isinstance(identifier, str) or not identifier or identifier in edge_ids:
            raise ValueError(f"empty or duplicate edge ID: {identifier!r}")
        edge_ids.add(identifier)
        edge_groups[_identifier(edge["kind"])].append({
            "id": identifier, "source": edge["source"], "target": edge["target"],
            "properties": _properties(edge["properties"]),
        })
    lines = [
        "// Neo4j 5+; no APOC. Re-running upserts the same IDs; unrelated data is retained.",
        "CREATE CONSTRAINT food_nutrition_entity_id IF NOT EXISTS "
        "FOR (n:FoodNutritionEntity) REQUIRE n.id IS UNIQUE;",
    ]
    for kind, rows in sorted(node_groups.items()):
        for batch in batched(sorted(rows, key=lambda row: row["id"]), 500):
            lines.extend([
                f"UNWIND {_literal(list(batch))} AS row",
                "MERGE (n:FoodNutritionEntity {id: row.id})",
                f"SET n:{kind}, n += row.properties;",
            ])
    for kind, rows in sorted(edge_groups.items()):
        for batch in batched(sorted(rows, key=lambda row: row["id"]), 500):
            lines.extend([
                f"UNWIND {_literal(list(batch))} AS row",
                "MATCH (a:FoodNutritionEntity {id: row.source})",
                "MATCH (b:FoodNutritionEntity {id: row.target})",
                f"MERGE (a)-[r:{kind} {{id: row.id}}]->(b)",
                "SET r += row.properties;",
            ])
    return "\n".join(lines) + "\n"
