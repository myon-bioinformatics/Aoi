"""Evaluate graph-guided retrieval of TOON originals without a second authored definition.

Aoi owns the comparison/host; ONTO owns vector search and graph restoration,
Ironmate owns the codec, MAKIMONO owns the MCP protocol. The supplied loaders
resolve only manifest records; none of the model's words are paths or URLs.
"""
from __future__ import annotations
import hashlib
import json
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
    candidates = []
    words = _fold(query).split()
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
            if not all(term in _fold(source) for term in words):
                continue
            if len(source) > max_source_chars:
                candidate["status"] = "too_large"
                continue
        except (ValueError, KeyError, OSError, TypeError) as exc:
            candidate["status"] = "unverified"
            candidate["error"] = type(exc).__name__
            continue
        return {"status": "verified_source", "source": candidate, "toon": source, "candidates": candidates}
    return {"status": "unverified", "candidates": candidates}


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
            return f"Verified source: {src['repository']}/{src['path']}:{src.get('line') or 1}\n" + result["toon"], result
        return "No verified matching source. Similarity alone is not evidence; use full-text search or state unknown.", result
    return run
