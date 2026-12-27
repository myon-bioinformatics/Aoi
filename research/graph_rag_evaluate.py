"""Evaluate graph-guided retrieval of TOON originals without a second authored definition.

Aoi owns the comparison/host; ONTO owns vector search and graph restoration,
Ironmate owns the codec, MAKIMONO owns the MCP protocol. The supplied loaders
resolve only manifest records; none of the model's words are paths or URLs.
"""
from __future__ import annotations
import hashlib
import json
import re
import unicodedata
import zlib


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _checked(raw, expected):
    if not isinstance(raw, bytes) or _sha(raw) != expected:
        raise ValueError("source or graph bytes differ from the manifest")
    return raw


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def build_index(entries, read_graph, *, codec, kg, keep=128):
    """Index actual node names and values, retaining source IDs; examples are not assertions."""
    docs = {}
    for row in entries:
        if row.get("status") not in ("projected_structure", "existing_graph") or row.get("scope") not in (
            "source_or_data", "markdown_definition_or_example"
        ):
            continue
        if row["id"] in docs:
            raise ValueError("duplicate source ID")
        graph = codec.parse_toon(_checked(read_graph(row), row["graph_sha256"]))
        values = [node[k] for g in graph.get("graphs") or [graph] for node in g.get("nodes", [])
                  for k in ("name", "label", "value", "type") if isinstance(node.get(k), str) and len(node[k]) <= 2048]
        docs[row["id"]] = row["path"] + "\n" + "\n".join(dict.fromkeys(values))
    return kg.vector_index(docs, keep=keep, doc_tf_cap=2)


def pack_index(index):
    return zlib.compress(_json(index), 9)


def unpack_index(blob, *, sha256):
    return json.loads(zlib.decompress(_checked(blob, sha256)))


def _fold(text):
    return unicodedata.normalize("NFKC", text).casefold()


def _anchors(graph, question):
    """The author's title/label/name, not invented keyword-to-answer pairs."""
    result = set()
    for g in graph.get("graphs") or [graph]:
        for node in g.get("nodes", []):
            if node.get("type") == "String" and node.get("name") in ("title", "label", "name"):
                anchor = node.get("value")
            elif graph.get("schema") != "kg-record-graph/1":
                anchor = node.get("name", node.get("label"))
            else:
                anchor = None
            if isinstance(anchor, str):
                folded = _fold(anchor).strip()
                if len(folded) >= 3:
                    found = (re.search(r"(?<![a-z0-9_])" + re.escape(folded) + r"(?![a-z0-9_])", question)
                             if folded.isascii() else folded in question)
                    if found:
                        result.add(anchor)
    return sorted(result, key=lambda value: (-len(_fold(value)), value))


def lookup(query, index, entries, read_source, read_graph, *, codec, kg, k=3, max_source_chars=1000):
    """Search candidates, confirm the exact source bytes, and supply the original TOON.

    A matching string or similarity score is not fact validation. On an unresolved
    query the caller can run its existing full-text search or report uncertainty.
    """
    if not isinstance(query, str) or not query.strip() or len(query) > 200:
        raise ValueError("query must be nonempty")
    if type(k) is not int or k < 1 or type(max_source_chars) is not int or max_source_chars < 1:
        raise ValueError("positive candidate and source limits required")
    rows = {r["id"]: r for r in entries if r.get("status") in ("projected_structure", "existing_graph")
            and r.get("scope") in ("source_or_data", "markdown_definition_or_example")}
    if set(index["docs"]) - rows.keys():
        raise ValueError("index has a source outside the manifest")
    candidates, matches = [], []
    question = _fold(query)
    words = question.split()
    for identity, score in kg.search(index, query, k=k):
        row = rows[identity]
        candidate = {key: row[key] for key in ("id", "repository", "commit", "path", "content_sha256", "scope")}
        candidate.update(score=score, line=row.get("line"))
        candidates.append(candidate)
        try:
            raw = _checked(read_source(row), row["content_sha256"])
            source = raw.decode("utf-8")
            graph = codec.parse_toon(_checked(read_graph(row), row["graph_sha256"]))
            if row.get("projection_kind") == "literal_only_unparsed":
                continue
            if row["status"] == "projected_structure":
                value = kg.record_from_graph(graph)
                if row.get("projection_kind") == "canonical_formula_line":
                    if value.get("expression") != source:
                        raise ValueError("formula original differs")
                elif _json(value) != _json(codec.parse_toon(raw)):
                    raise ValueError("source and structural graph differ")
            elif _json(graph) != _json(codec.parse_toon(raw)):
                raise ValueError("existing source graph differs")
            literal = all(term in _fold(source) for term in words)
            anchors = _anchors(graph, question)
            if not literal and not anchors:
                continue
            if len(source) > max_source_chars:
                candidate["status"] = "too_large"
                continue
        except (ValueError, KeyError, OSError, TypeError) as exc:
            candidate["status"] = "unverified"
            candidate["error"] = type(exc).__name__
            continue
        candidate["matched_anchors"] = anchors
        # An exact short-term match, or a title/label embedded in the full question.
        # Distinct equally supported originals remain ambiguous; cosine is only a shortlist.
        strength = (literal, len(_fold(anchors[0])) if anchors else 0)
        matches.append((strength, candidate, source))
    if not matches:
        return {"status": "unverified", "candidates": candidates}
    highest = max(row[0] for row in matches)
    best = [row for row in matches if row[0] == highest]
    if len({row[1]["content_sha256"] for row in best}) != 1:
        return {"status": "ambiguous", "candidates": candidates,
                "matched_sources": [row[1] for row in best]}
    _, candidate, source = best[0]
    return {"status": "verified_source", "source": candidate, "toon": source, "candidates": candidates}


def mcp_tools():
    return {"rag_lookup": {"name": "rag_lookup", "description": "Find a matching local TOON definition. Similarity is not proof; use short search terms.",
                            "inputSchema": {"type": "object", "properties": {"query": {"type": "string", "pattern": "(?s)^.{1,200}$"}},
                                            "required": ["query"], "additionalProperties": False}}}


def mcp_runner(index, entries, read_source, read_graph, *, codec, kg, max_source_chars=1000):
    """The host passes this to the existing MAKIMONO Session, not a new MCP server."""
    def run(name, args):
        if name != "rag_lookup":
            raise ValueError("unknown RAG tool")
        result = lookup(args["query"], index, entries, read_source, read_graph, codec=codec, kg=kg, max_source_chars=max_source_chars)
        if result["status"] == "verified_source":
            src = result["source"]
            at = f":{src['line']}" if src.get("line") is not None else ""
            return f"Verified source: {src['repository']}/{src['path']}{at}\n" + result["toon"], result
        if result["status"] == "ambiguous":
            return "Several verified definitions match. Do not select an answer without distinguishing the sources.", result
        return "No verified matching source. Similarity alone is not evidence; use full-text search or state unknown.", result
    return run
