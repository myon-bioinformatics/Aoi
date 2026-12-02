# Original-byte acquisition and storage (QueRyu)

QueRyu owns **fetching, local storage, verification and acquisition history**
for general source files, including PDB/mmCIF. The format-specific parsing and
scientific meaning remain in SSIS. For research execution use NagoyAction;
for graph/evidence interpretation use OnTautoLogy.

The existing `queryulib.cache_core.Cache` already provided SHA256-verified,
immutable compressed storage of original bytes. This change makes the
**generic-byte** contract explicit: `Cache.put_bytes`,
`PoliteFetcher.get_bytes` and a `queryu.py blob` CLI.

## CLI

~~~sh
python -S queryu.py blob https://files.rcsb.org/download/1CRN.cif \
  --key pdb:1CRN:cif --group rcsb \
  --cache .cache/queryu-structures --out .cache/inputs/1CRN.cif \
  --max-bytes 8388608 --media-type chemical/x-cif

# Reuse verified original bytes without network, in a NEW output path:
python -S queryu.py blob https://files.rcsb.org/download/1CRN.cif \
  --key pdb:1CRN:cif --group rcsb \
  --cache .cache/queryu-structures --out .cache/inputs/1CRN-replay.cif \
  --offline --media-type chemical/x-cif
~~~

The commands **do not run** during CI or import. The example URL is a
reference to an external source, not a claim about a successfully obtained
real-world structure or its scientific fitness.

The cache entry retains source URL, key, group, status (including 304 checks),
fetch timestamp, original-byte SHA256, byte count, ETag, Last-Modified,
and known code version (otherwise null). Binary entries additionally
have `format=binary` and `media_type`. Bodies are stored in the
`blobs/<sha256>.bin.gz` namespace and verified when read.
HTML's existing `.html.gz` entries, `get`, `Cache.body` and
`html-snapshot/1` stay unchanged. Binary blobs intentionally cannot
be exported as `html-snapshot/1`.

`PoliteFetcher.get_bytes` reuses the existing cache-first, conditional GET,
serial wait, 304 history and offline behavior. Each live request has a
bounded response read, max 8 MiB by default, configurable up to 64 MiB.
An HTTP 404 for a binary input is an **error**, not a valid empty
molecule. A corrupt cache is never silently refetched.
Explicit URLs must be HTTPS without credentials or fragments. The
underlying urllib transport retains standard proxy and redirect behavior;
the caller must choose trusted source URLs.

## CCCC (CaChereCyCle) is an optional separate publication store

**Do not** treat CCCC as the owner of HTTP acquisition history. QueRyu
owns original-byte cache records, while CCCC is suitable for publishing
small, deliberately selected shared assets as Base64 in its public
`store.jsonl`. Only move data to CCCC when its publication/license
conditions are satisfied. Example, **after** obtaining a small approved file:

~~~sh
python ../CaChereCyCle/cacherecycle.py put .cache/inputs/1CRN.cif \
  --id QueRyu.example_cif --mime chemical/x-cif
~~~

The CCCC command uses its own default 1 MiB size ceiling and
public repository. Do not place private/restricted raw inputs there.
No CCCC import, vendor sync, or new runtime dependency is required
for QueRyu's fetch-and-cache path.

## Programmatic API

~~~python
from pathlib import Path
from queryu import Cache, PoliteFetcher
cache = Cache(Path(".cache/queryu-structures"))
fetcher = PoliteFetcher(cache, wait=3, offline=True)
payload = fetcher.get_bytes("pdb:1CRN:cif",
                            "https://files.rcsb.org/download/1CRN.cif",
                            "rcsb", media_type="chemical/x-cif")
# SSIS parse_structure(payload.decode("utf-8"), format="cif") is separate.
~~~

No implicit parser, scientific model inference, automatic network call
at import, or background fetch is added. Tests use injected HTTP responses
and a fake urllib opener, so they do not depend on the network.
