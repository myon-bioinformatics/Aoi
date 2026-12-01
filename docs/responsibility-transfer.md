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
