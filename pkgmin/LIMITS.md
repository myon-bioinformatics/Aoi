# requests, tqdm, biopython: the used surface is empty

The separate static survey is retired: its measured surface was empty, and
the general Aoi third-party inventory already covers third-party imports and
declarations. The original [survey implementation at 926e912f](https://github.com/myon-bioinformatics/Aoi/blob/926e912f9d28567ffa489288195a52b749005f75/pkgmin/survey.py)
and the recorded `evidence/used-surface.json` retain the historical experiment.
Its static fields are no longer refreshed or asserted against the moving
tree. The dynamic experiment and enrolled stand-ins remain pending
coordinated removal of their parent vendor registrations.

Draft PR #93's description lists `requests`, `tqdm`, and `biopython` as class (b): shrink the used surface to a stdlib module. The inventory that PR actually measured (`docs/evidence/third-party-survey.json` on that branch) does not contain them. They are not declared in any `pyproject.toml` or requirements file, and no file in Aoi or the six child subtrees imports them.

This change measures that again, with an AST walk plus the same three dynamic modes as `scripts/stdlib_min.py trace-surface` (absent, stub, wrap). It does not edit `shrink/` or `scripts/`. Those directories are already touched by open PRs #91, #92, #93, and #94.

## What was run

AST (`pkgmin/survey.py`), every `.py` file except this harness:

- `import` / `from`, including `import requests.sessions` and `from Bio.SeqIO import parse`
- string literals passed to `import_module` or `__import__`
- `alias.attr` chains and uses of names brought in with `from pkg import`

Dynamic (`pkgmin/trace_used.py`), on `pkgmin/run_paths.py`:

- **absent** blocks `requests`, `tqdm`, `Bio`, and `biopython`. A real import raises `ModuleNotFoundError` at the project's line. The c001 / BlueProbe / QueRyu / R001 paths finish with no hit and no traceback.
- **stub** lets the import succeed. The first attribute is logged. Those paths never import, so the log stays empty.
- **wrap** (CI, after the real wheels are installed) delegates to the installed packages. Project code does not touch them.

`run_paths.py` calls NagoyAction `show` and `doctor` on `cycles/c001-chunichi/pipeline.toml`, BlueProbe `classify_document` on the hand-written fixtures, QueRyu `acquisition_plan` plus `UrllibClient.get` against `127.0.0.1`, and imports the R001 module `fetch` (`fetch.py`; it was `collect`, `verify`, `observe`, and `inning_pilot` until 2026-11-14) without calling `main` (that hits the network).

The committed result is `pkgmin/evidence/used-surface.json`. Import sites, attributes, and declarations are empty for all three. Twelve `import_module` / `__import__` calls take a non-literal argument (`blueprobe.py`, the five `dist/*_min.py` bundles, `dragowing/forms.py`, `queryu/conftest.py`, `scripts/fetch_module.py` and `scripts/shrink_polars.py`, and the copies of those two that DRAgoWing and NagoyAction vendor). None of them is these packages. A non-literal import inside a function this driver does not call would still be invisible; the AST would see it if the module name were a literal.

The survey skips a file it cannot parse instead of recording a version-specific hole. Until 2026-11-14 one file was skipped on 3.11: `r35_reference.py` used nested f-string quotes, which `ast.parse` accepts on Python 3.12 and rejects on 3.11. It is now the `r35` command of `cycles/c001-chunichi/from-cycle-001/research/research.py`, with quotes that 3.11 also parses, so no file is skipped. It does not import `requests`, `tqdm`, or `Bio`.

## The modules

| File | Loaded as | Exports |
|---|---|---|
| `pkgmin/requests_min.py` | `requests` | nothing |
| `pkgmin/tqdm_min.py` | `tqdm` | nothing |
| `pkgmin/biopython_min.py` | `Bio` (the import name; the wheel is `biopython`) | nothing |

Reading any attribute raises `UsedSurfaceError`. That is the whole stand-in: the used surface is the empty tuple `SURFACE`. Putting a `get` or a FASTA parser in these files would be a new API, not a shrink of a call.

`--inject min` loads them before the real paths. The JSON matches a run where the real packages import successfully, because those paths never ask for the names.

## Infeasible, and why

**There is no call to be equivalent to.** Class (b) in the #93 note means one entry point uses a small surface the standard library can reproduce and check against the real package. The precondition is the entry point. It is missing for all three. The CI job still installs the real wheels, runs the paths, uninstalls the wheels, runs the paths on the stand-ins, and compares the bytes. The bytes match because both runs are the project's own stdlib code.

**requests.** A shrink would be `urllib.request`, which QueRyu already uses as `UrllibClient`. With the wheels installed, a local `200` returns the same body from `requests.get` (`trust_env` off) and from `UrllibClient`. Observed on 2026-10-20, Python 3.12: requests 2.34.2, tqdm 4.70.1, biopython 1.88. The CI job does not pin those versions; the lower bounds are `requests>=2.31.0`, `tqdm>=4.66.0`, `biopython>=1.83`. That one GET is not a call site. Not reproduced, because nothing calls them: `Session`, cookies, auth, adapters, multipart, streaming, retries, `PreparedRequest`, timeout tuples, and `requests`-specific exceptions. Connection errors would be `urllib.error.URLError`, not `requests.exceptions.ConnectionError`. `fetch_module` would also reject the wheel: requests depends on urllib3, certifi, charset-normalizer, and idna.

**tqdm.** A shrink of a result-bearing progress wrapper is an iterator:

```python
def tqdm(iterable, **_unused):
    yield from iterable
```

There is no loop wrapped in `tqdm`, so there is no project output to compare. Terminal width, nested bars, `notebook`, and the pandas accessors are display, not a result. The real `tqdm.tqdm(range(3), disable=True)` yields `0, 1, 2` in the equivalence test. The stand-in does not define `tqdm`, because defining it would not be covering a used surface.

**biopython.** The import name is `Bio`. No file imports `Bio` or `biopython`, and no sequence file is parsed by project code. `Bio.SeqIO.parse` of a two-base FASTA works on the real wheel in the equivalence test (`id == "a"`, sequence `AT`). Copying that into `biopython_min.py` would be a new parser. SeqIO's other formats, `Align` (C aligners), SearchIO, Phylo, PDB, and Entrez are not on any call. The C extensions are not a stdlib subset. Entrez is network. There is no output to diff.

**PR #93's tracer, used as-is, rejects this result.** Its absent mode exits non-zero when the driver finishes without a traceback, because its drivers are supposed to import the package. These paths do not. `pkgmin/trace_used.py` keeps the absent / stub / wrap hooks and records "no hit" as the observation. It does not import `scripts/stdlib_min.py trace-surface`, which is not on `main`.

**Uninstall does not scrub the dependency tree.** The absence check is `import requests`, `import tqdm`, and `import Bio`. urllib3, certifi, and idna can remain; httpx from the lock uses certifi and idna. Removing those would change the locked environment and make the second run differ for a reason that is not these three packages.

## CI

The `surface` job of `.github/workflows/stdlib-min.yml` runs the project-path tests once in the locked environment, installs the three distributions from the hash-pinned `real-packages.txt`, captures real project output and wrap observations, restores the locked environment, checks actual package absence, and compares the injected project output byte-for-byte. The old standalone GET, tqdm iteration and FASTA demonstrations are historical observations, not project call sites; repeating the same pytest suite with the unused upstream APIs installed is no longer a live check. The absent/stub negative cases, exact saved traces, stand-in surface, and absence-check failure case remain tested. Coordinated parent vendor retirement remains a separate change.
