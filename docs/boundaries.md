# Boundaries of responsibility: BlueProbe / QueRyu / web-ui

> A proposal. web-ui and Aoi code are not moved here. Whatever is agreed is moved within each repository.

| | Responsible for | Not responsible for |
|---|---|---|
| **QueRyu** (Aoi/queryu) | Fetching (intervals, conditional GET, recording 404s), caching, provenance (manifest), writing datasets | How to read the body (parser), judging notation |
| **BlueProbe** | **Looking at** saved bodies: observing HTML/CSS/DOM structure, extraction, notation normalization, the report contract, the format of observation evidence | Fetching, caching, network, judging wins/losses or causes |
| **web-ui** | The side that **emits** HTML from Python: `web_ui.render_document`, shared CSS/JS, the HTML structure contract (contract/v1) | Methodology for observing and extracting external pages |

## Seams

- QueRyu → BlueProbe: the supplier contract ([snapshot contract](contract/v1/README.md#suppliers-and-snapshot-records-v1)). QueRyu is one supplier
- BlueProbe → QueRyu / SakAnalytics: the report contract ([report contract](contract/v1/README.md#report-v1))
- web-ui → BlueProbe: HTML emitted by web-ui has the contract/v1 structure, so to BlueProbe it is "one of the things to read"

## What we'd like to move to BlueProbe (proposal)

| Current location | Contents | Proposal |
|---|---|---|
| web-ui `docs/evidence/*-dom.json` | Evidence of observed DOM (listing `source_url`, `observed_date`, `http_response.sha256`, `region`, `raw_html` / `dom_html` / `text_content` / `inner_text` / `page_text`) | BlueProbe holds the format definition as a contract (e.g. `dom-evidence/1`). web-ui's evidence follows that format |
| web-ui `docs/local-dom-lab.md`, `tests/integration/test_gradio_dom.py` | Comparing rendered `innerText` with extraction results from saved DOM | The idea of "comparing observations" goes in BlueProbe's docs. Serving with Gradio and launching browsers stay in web-ui |
| browser-test-kit `scripts/page_text.py` | Body text extraction | Don't copy. Reference it at a pinned SHA and keep the comparison observations on the BlueProbe side |

What stays in web-ui: serving (generating Gradio/HTML), CSS/themes, the HTML structure contract.

## Open: owner of the "looking" side

The "fetching and looking" side (supplying saved bodies, and generating and checking MAKIMONO's snapshot evidence = `html-snapshot/1`)
may be more naturally owned by QueRyu than BlueProbe, since QueRyu already has fetching, provenance, and `Cache.snapshot()`.
In that case BlueProbe narrows to "reading and reporting observations" and holds only the supplier contract ([snapshot contract](contract/v1/README.md#suppliers-and-snapshot-records-v1)).
Where to put it is undecided (open question).

## BrowserTestKit: real execution and static observation

BrowserTestKit owns navigation, browser-rendered DOM, accessible names, layout and interaction evidence. BlueProbe owns the offline structure, names, headings, ID reference, asset and structure-diff observations. Reuse the existing `btk-browser-dom/1` capture rather than launching another browser or copying a static parser. The saved HTML, URL and `source_kind: dom` must be present; BlueProbe checks the UTF-8 SHA-256 against `html_sha256` before parsing. An invalid capture is an input error, not a negative observation. `html-snapshot/1` is a separate acquisition contract: its response hash describes source bytes, not necessarily UTF-8 re-encoded HTML.

A valid HTML hash establishes byte consistency only. It does not authenticate the producer, verify the captured page's contents, or prove that the ARIA snapshot or rendered text is simultaneous with the HTML. Static findings are browser-test candidates, not claims of runtime behavior. Browser receipts can in turn become BlueProbe's offline regression inputs.

For a BrowserTestKit consumer needing both static accessible-name comparison and heading/landmark observations, use `blueprobe.observe_accessibility(capture)`. It validates the receipt once and shares one static tree and ID index; the `names` and `headings` entries are the existing complete reports, including optional ARIA comparison. There is no global DOM cache, new receipt schema or live-browser dependency. Independent observers remain for callers that need only one report. The existing five real browser captures verify complete report parity and one tree construction.

Likewise, `blueprobe.observe_resources(capture, declared_urls=..., max_records=...)` reuses one light-tree scope for the existing ID-reference and asset-inventory reports. It validates a browser receipt's HTML checksum once and uses that same digest in both reports. Each report retains its own record and byte budget, counts after the output cutoff, inert/SVG/base semantics, and unknown statuses. The two accessibility observers and resource observers deliberately retain their different static tree scopes; they must not be collapsed into a single tree without a separate parity proof. Asset declarations are not evidence of actual network loading.

For HTML generated locally (for example by PSWB), use the same API as `blueprobe.observe_resources(html, document_url, declared_urls=...)`. It computes the UTF-8 digest once and returns the same two bounded static reports without pretending that a browser or HTTP supplier captured the HTML. A saved capture's URL cannot be overridden. The caller still owns the generated input and manifest; BrowserTestKit owns any separate live network evidence.
