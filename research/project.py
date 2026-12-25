"""Project the fixed Akita observation into ONTO's graph contract, not an inference engine."""

import argparse, hashlib, json, sys
from pathlib import Path

from ontolib import knowledgegraph, ontology

HERE = Path(__file__).resolve().parent / "akita-library-ontology"
SCHEMA = "akita-library-ontology/1"
VISIBILITY = {"direct": "直接サービス", "partly_visible": "部分的に見える", "indirect": "間接サービス"}
BASIS = {"source_interpretation", "design_interpretation", "hypothesis"}
# Aoi owns this case vocabulary; ONTO owns class/domain/range validation.
SEMANTIC_TYPES = ("Activity", "ActivityConcept", "Context", "Visibility", "Agent", "Role",
                  "Resource", "Location", "Policy", "Objective", "ActivityAssignment")
RELATIONS = {
    "is-a": (("Activity",), "ActivityConcept"),
    "hasPart": (("Context", "Activity"), "Activity"),
    "hasVisibility": (("Activity",), "Visibility"),
    "dependsOn": (("Activity",), "Activity"),
    "precedes": (("Activity",), "Activity"),
    "performs": (("Agent",), "Activity"),
    "participatesIn": (("Agent",), "Activity"),
    "produces": (("Activity",), "Resource"),
    "uses": (("Activity",), "Resource"),
    "hasTarget": (("Activity",), "Agent"),
    "governedBy": (("Activity",), "Policy"),
    "supports": (("Activity",), "Objective"),
    "holds": (("Agent",), "Resource"),
    "describes": (("Resource",), "Resource"),
    "editionOf": (("Resource",), "Resource"),
    "copyOf": (("Resource",), "Resource"),
    "atLocation": (("Context", "ActivityAssignment"), "Location"),
    "assignedRole": (("ActivityAssignment",), "Role"),
    "assignmentFor": (("ActivityAssignment",), "Activity"),
    "describedBy": (SEMANTIC_TYPES, "Observation"),
    "fromSource": (("Observation",), "Source"),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def provider_receipt(mapping):
    """Refuse to label other installed code as the pinned provider."""
    receipt = {"commit": mapping["onto_commit"]}
    for name, module in (("knowledgegraph", knowledgegraph), ("ontology", ontology)):
        digest = sha(Path(module.__file__).read_bytes())
        require(digest == mapping["onto_" + name + "_sha256"], f"ONTO {name} bytes differ from mapping pin")
        receipt[name + "_sha256"] = digest
    return receipt


def project(payload, mapping_bytes):
    """Accept only the exact reviewed observation bytes and require complete mappings."""
    if str(HERE.parents[1]) not in sys.path:  # 📜 mapping.toon is read with Ironmate's parse_toon (Aoi's vendor copy)
        sys.path.insert(0, str(HERE.parents[1]))
    from aoi_paths import parse_toon

    mapping = parse_toon(mapping_bytes)
    require(mapping["schema"] == "akita-library-mapping/1", "unknown mapping schema")
    require(sha(payload) == mapping["observation_sha256"], "observation JSONL SHA mismatch; re-align mapping")
    provider = provider_receipt(mapping)
    rows = [json.loads(line) for line in payload.splitlines()]
    source_sha, url = mapping["source_sha256"], mapping["source_url"]
    key_fields = ("source_sha256", "ordinal")
    require(ontology.identity(rows, [key_fields])["key"] == list(key_fields), "observation identity missing or repeated")
    for i, row in enumerate(rows):
        require(type(row["ordinal"]) is int and row["ordinal"] == i, "observation order/ordinal mismatch")
        require(row["source_sha256"] == source_sha and row["source_url"] == url and
                row["key"] == f"{source_sha}:{i:06d}", "observation source/key mismatch")
    rows = {row["ordinal"]: row for row in rows}
    eligible = {i for i, row in rows.items() if row["kind"] == "text" and
                row["tag"] == "li" and row["section"] in VISIBILITY}
    mapped = {int(i): concepts for i, concepts in mapping["activities"].items()}
    require(set(mapped) == eligible and len(mapped) == len(mapping["activities"]), "work-list mapping coverage mismatch")
    require(all(concepts and len(concepts) == len(set(concepts)) for concepts in mapped.values()),
            "empty or duplicate concept mapping")
    require(set(mapping["concepts"]) == {c for cs in mapped.values() for c in cs}, "unknown or unused concept")
    nodes, edges, activities = {}, [], {}
    source = "source:" + source_sha
    observation_sha = mapping["observation_sha256"]

    def node(id_, typ, name, **props):
        data = {"id": id_, "type": typ, "name": name, **props}
        require(id_ not in nodes or nodes[id_] == data, f"conflicting node: {id_}")
        nodes[id_] = data

    def edge(src, rel, target, evidence, basis="source_interpretation"):
        require(basis in BASIS, "unknown assertion basis")
        require(bool(evidence) and all(type(i) is int and i in rows for i in evidence),
                "unknown/missing evidence ordinal")
        refs = sorted(set(evidence))
        for i in refs:
            observation(i)
        edges.append({"source": src, "relation": rel, "target": target, "basis": basis,
                      "evidence": [rows[i]["key"] for i in refs]})

    def observation(i):
        row = rows[i]
        id_ = row["key"]
        if id_ in nodes:
            return id_
        # Reference the immutable original and extraction location; do not copy raw text to Git.
        node(id_, "Observation", f"観測 {i}", ordinal=i, dom_node=row["node"],
             section=row["section"], tag=row["tag"], text_sha256=sha(row["text"].encode("utf-8")))
        # These are observed provenance links, not semantic assertions.
        edges.append({"source": id_, "relation": "fromSource", "target": source,
                      "basis": "observed", "evidence": [id_]})
        return id_

    def describe(id_, evidence, basis="source_interpretation"):
        require(bool(evidence) and all(type(i) is int and i in rows for i in evidence),
                "unknown/missing evidence ordinal")
        for i in sorted(set(evidence)):
            edge(id_, "describedBy", observation(i), [i], basis)

    node(source, "Source", "図書館のしごと", url=url, source_sha256=source_sha,
         observation_sha256=observation_sha, published_update=mapping["published_update"],
         scope=mapping["source_scope"], current_effective_date=None)

    members = {}
    for context, spec in mapping["contexts"].items():
        group = "context:" + context
        section, heading, name = spec["section"], spec["heading"], spec["name"]
        require(section in VISIBILITY and heading in rows, "unknown context visibility or heading")
        h = rows[heading]
        require((h["tag"], h["kind"], h["section"], h["text"]) == ("h3", "text", section, name),
                f"context heading mismatch: {context}")
        node(group, "Context", name, published_section=section)
        describe(group, [heading])
        for i in spec["rows"]:
            require(i in eligible and i not in members and
                    (rows[i]["section"], rows[i]["subsection"]) == (section, name),
                    f"context membership mismatch: {context} / {i}")
            members[i] = context
            for concept in mapped[i]:
                id_ = f"activity:{context}:{concept}"
                activities.setdefault(id_, []).append(i)
    require(set(members) == eligible, "context coverage mismatch")

    modes = {}
    for mode, concepts in mapping["mobile_mode"].items():
        require(mode in {"public_facing", "back_office", "unspecified"}, "unknown interaction mode")
        for c in concepts:
            require(c not in modes, "duplicate mobile interaction mode")
            modes[c] = mode
    require(set(modes) == {c for i, cs in mapped.items() if members[i] == "mobile" for c in cs},
            "mobile interaction mode coverage mismatch")

    for id_, evidence in sorted(activities.items()):
        _, context, concept = id_.split(":")
        spec = mapping["contexts"][context]
        section, name = spec["section"], mapping["concepts"][concept]
        concept_id, group, vis = "concept:" + concept, "context:" + context, "visibility:" + section
        node(concept_id, "ActivityConcept", name)
        node(vis, "Visibility", VISIBILITY[section])
        props = {"interaction_mode": modes[concept], "interaction_mode_basis": "design_interpretation"} if context == "mobile" else {}
        node(id_, "Activity", name, **props)
        edge(id_, "is-a", concept_id, evidence, "design_interpretation")
        edge(group, "hasPart", id_, evidence)
        edge(id_, "hasVisibility", vis, [spec["heading"], *evidence])
        describe(id_, evidence)
    # A label is not evidence that an activity in a different context was performed.
    def resolve(ref):
        if isinstance(ref, str):
            require(ref in nodes, f"unknown named reference: {ref}")
            return ref
        i, concept = ref
        require(i in mapped and concept in mapped[i], f"unmapped activity reference: {ref}")
        return f"activity:{members[i]}:{concept}"

    for plural, typ, prefix in (("resources", "Resource", "resource"), ("agents", "Agent", "agent"),
                                ("objectives", "Objective", "objective"), ("locations", "Location", "location")):
        for k, spec in mapping[plural].items():
            id_ = prefix + ":" + k
            basis = spec.get("basis", "source_interpretation")
            node(id_, typ, spec["name"], basis=basis, **({"resource_kind": True} if typ == "Resource" else {}))
            describe(id_, spec["evidence"], basis)

    for concept, spec in mapping["policies"].items():
        evidence = spec["evidence"]
        require(bool(evidence), "missing policy evidence")
        activity = resolve([evidence[0], concept])
        id_ = "policy:" + activity.removeprefix("activity:")
        # Policy is historical published condition, not a current legal rule.
        node(id_, "Policy", mapping["concepts"][concept], published_update=mapping["published_update"],
             effective_date=None, **{k: v for k, v in spec.items() if k != "evidence"})
        describe(id_, evidence)
        edge(activity, "governedBy", id_, evidence)

    assignment = mapping["assignment"]
    role, location, context = "role:meitokukan_supervisor", "location:meitokukan", "context:meitokukan_assignment"
    evidence = assignment["evidence"]
    node(role, "Role", assignment["role"])
    node(location, "Location", assignment["location"])
    node(context, "Context", "明徳館の業務分担例", published_section=None)
    for id_ in (role, location, context):
        describe(id_, evidence)
    edge(context, "atLocation", location, evidence)
    for field, chief in (("chief", True), ("unknown_chief", None)):
        for k, (name, concept) in assignment[field].items():
            a, act = "assignment:" + k, "activity:meitokukan_assignment:" + k
            node(a, "ActivityAssignment", name, chief=chief, scope="published_example")
            node(act, "Activity", name)
            describe(a, evidence)
            describe(act, evidence)
            edge(a, "assignedRole", role, evidence)
            edge(a, "assignmentFor", act, evidence)
            edge(a, "atLocation", location, evidence)
            edge(context, "hasPart", act, evidence)
            if concept:
                edge(act, "is-a", "concept:" + concept, evidence, "design_interpretation")

    for spec in mapping["dependencies"]:
        activity, prerequisite = resolve(spec["activity"]), resolve(spec["requires"])
        edge(activity, "dependsOn", prerequisite, spec["evidence"], spec["basis"])
        if spec.get("precedes"):
            edge(prerequisite, "precedes", activity, spec["evidence"], spec["basis"])
    for spec in mapping["relations"]:
        edge(resolve(spec["source"]), spec["relation"], resolve(spec["target"]),
             spec["evidence"], spec.get("basis", "source_interpretation"))

    graph = knowledgegraph.build_graph(sorted(nodes.values(), key=lambda n: n["id"]),
                                        sorted(edges, key=lambda e: (e["source"], e["relation"], e["target"], e["evidence"])),
                                        schema=SCHEMA)
    findings = ontology.violations(graph, RELATIONS)
    require(not findings, f"ONTO vocabulary violations: {findings}")
    graph["provenance"] = {"source_sha256": source_sha, "observation_sha256": observation_sha,
                           "mapping_sha256": sha(mapping_bytes), "adapter_sha256": sha(Path(__file__).read_bytes()),
                           "onto": provider, "work_list_rows": len(eligible), "observation_rows": len(rows)}
    return graph


def graph_bytes(graph):
    return (json.dumps(graph, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observation", type=Path)
    parser.add_argument("--mapping", type=Path, default=HERE / "mapping.toon")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    graph = project(args.observation.read_bytes(), args.mapping.read_bytes())
    raw = graph_bytes(graph)
    args.output.write_bytes(raw)
    print(json.dumps({"nodes": len(graph["nodes"]), "edges": len(graph["edges"]),
                      "bytes": len(raw), "graph_sha256": sha(raw), **graph["provenance"]},
                     ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
