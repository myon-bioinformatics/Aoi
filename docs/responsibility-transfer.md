# QueRyu responsibility transfer gates

This records the migration in [QueRyu #97](https://github.com/myon-bioinformatics/QueRyu/issues/97). A transfer is complete when the recipient and the existing consumers work from the new owner and the old implementation has been removed. Publishing a second implementation is not a completed transfer.

## Verified current boundary

- [`graph_query.py`](../graph_query.py) keeps explicit Cypher and SPARQL query construction and execution in QueRyu. General graph building, slicing, masking, perturbation, display, and numeric vector indexing are owned by [ONTO's knowledgegraph.py](https://github.com/myon-bioinformatics/ONTO/blob/main/knowledgegraph.py). The generic expected-link audit is owned by [the parent repository's mottainai.py](https://github.com/myon-bioinformatics/myon-bioinformatics/blob/main/tools/mottainai.py).
- [Binary acquisition](binary-acquisition.md) and the existing HTML snapshot contract retain QueRyu's polite HTTP transport, original bytes, SHA-256 verification, versioned acquisition history, and offline replay. CaChereCyCle's separately selected published assets must not replace raw acquisition receipts.

## Remaining transfers

| Surface | Transfer boundary | Removal gate |
| --- | --- | --- |
| [Deterministic query and answer](../ask/ask.py) | Move the domain grammar and projection of pre-judged evidence to the domain owner. This is not a model or MCP client. | Migrate [Aoi feedback](https://github.com/myon-bioinformatics/Aoi/blob/main/research_loop/feedback.py), [NagoyAction's inbox](https://github.com/myon-bioinformatics/Aoi/blob/main/nagoyaction/inbox/inbox.py), and DRAgoWing callers/fixtures first. Verify parsed forms, unread spans, answer output, unknown queries, and freshness-manifest code paths from pinned inputs. |
| [Suggestion index](../ask/suggest.py) | Reuse ONTO's generic vector operations only to the extent they match the existing retrieval contract. Keep domain labels and thresholds with the caller. | Compare float and binary modes on the saved Aoi holdouts: ordered top-k, explicit-ID selection, below/above-threshold cases, empty/no-token queries, index bytes, build time, and query time. ONTO's lexical index is not a drop-in replacement for centered SVD or its packed-sign rankings. |
| [Acquisition cache](../core/cache_core.py) and [answer bank](../ask/bank.py) | Separate generic verified-storage primitives from QueRyu's HTTP and capture provenance; move the cycle/result/code fingerprint with deterministic answers. | Run BlueProbe's v1 HTML-snapshot consumer and [the standalone entry build](../scripts/build_single_file.py), including SHA mismatch rejection, 304 history, offline replay, snapshot identity and stale-bank rejection. Do not send private source data to the public asset store. |
| [Emoji names](../emoji_names.json) | Make CaChereCyCle the owner of the selected shared table only after its source provenance and license are retained. | Verify a digest-pinned `queryu.emoji-names/1` table can be used offline by [xprobe](https://github.com/myon-bioinformatics/xprobe/blob/main/xprobe.py), its BrowserTestKit snapshot, and QueRyu's standalone consumer. No required network access at import and no duplicate producer. |

Use a recipient change first, then pinned consumer changes and parity evidence, then remove the old authoritative implementation. Aoi's subtree and vendor/source checks must continue to pass. Reuse existing CI and avoid introducing runtime dependencies solely for the transition.

## Retention check: existing ID-suggestion index

One local run compared QueRyu's vendored `numpy_min` LAPACK backend (rank 32, the existing test baseline) with ONTO's unchanged lexical defaults (`keep=48`, character 2- and 3-grams). Inputs: QueRyu `aeb377443d1be4d97fbc3786440f36404c24014f` [35 labeled questions](../tests/fixtures/id_suggest_questions.jsonl), ONTO `9fd767ff5cf8a12ad0092c3ea15de4245b0ab812`, and Aoi `b57a71cc178dbc145bd0eb81a52c2225ea026b5a` cycle c001 `outputs` (145 indexed proposition/set IDs).

| Ranking | Top-1 / top-5 (14 eligible paraphrases) | Build | Median query |
| --- | --- | --- | --- |
| QueRyu SVD float | 7 / 14 | 1.875 s (shared SVD build) | 9.59 ms |
| QueRyu SVD binary | 4 / 14 | same build | 10.93 ms |
| ONTO lexical | 8 / 13 | 0.032 s | 0.43 ms |

There are 23 plain paraphrases, but the expected IDs for 9 do not exist in this fixed source snapshot; this affects all three rankings. On the full 23, top-5 is 14, 14, and 13 respectively. ONTO newly loses **E25** from the top five. The all-unmatched probe returned no ONTO candidates, while legacy ranking returned a list. Explicit-ID selection still belongs to `suggest.written_id` (4/4 on this fixture), not either ranking. Do not reuse the existing SVD score threshold for lexical scores. The ONTO serializable index was 163,584 UTF-8 JSON bytes; legacy float/binary figures 18,560/1,288 cover only projected document vectors, not their projection or dictionary, and are not directly comparable. Times are single-host observations, not a steady-state performance guarantee.

To reproduce the ranking counts with the listed checkouts, from QueRyu:

```sh
PYTHONPATH="ask:../ONTO" python -B - <<'PY'
import json
from pathlib import Path
import knowledgegraph as kg
import suggest

docs = suggest.load_docs(Path("../Aoi/cycles/c001-chunichi/outputs"))
cases = [json.loads(line) for line in
         Path("tests/fixtures/id_suggest_questions.jsonl").read_text().splitlines()
         if line.strip()]
ids = set(dict(docs))
eligible = [case for case in cases
            if case["type"] == "paraphrase" and case["expect"] in ids]
svd = suggest.Index(docs, dim=32)
lexical = kg.vector_index(dict(docs))
rankers = {
    "SVD float": lambda query: svd.query(query, "float", 5),
    "SVD binary": lambda query: svd.query(query, "binary", 5),
    "ONTO lexical": lambda query: kg.search(lexical, query, k=5),
}
for name, rank in rankers.items():
    ranked = [(case["expect"], [key for key, _ in rank(case["q"])])
              for case in eligible]
    print(name, sum(keys[:1] == [wanted] for wanted, keys in ranked),
          sum(wanted in keys for wanted, keys in ranked), len(ranked))
PY
```

**Decision:** retain the current ID-suggestion backend. A narrower future transfer can move only storage or math that reproduces ranking and score behavior, or use the lexical engine in a separately calibrated mode without removing the old path.
