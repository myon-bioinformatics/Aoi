# C004: vacuum interaction and evidence pipeline (synthetic)

This small example uses **NagoyAction as the experiment executor** instead
of adding a second runner to Aoi. The pipeline invokes a chemistry-specific
SSIS evaluator via Aoi's thin adapter, then calls the canonical OnTautoLogy
validator directly from the explicitly selected checkout. A final step
links the saved report and typed graph before PythDRagoras evaluates the
recorded initial and final frame energies.

Requirements: Python >=3.12 and local checkouts of Aoi, SciSeqInfSuites
and OnTautoLogy that contain the C004 implementation. The real integration lane
and the full synchronization check use the same SciSeqInfSuites, OnTautoLogy
and TalkCompress revisions in `scripts/ci_checks.py` (C004_SOURCES).
The dedicated matrix owns real cases in primary CI. The synchronization
gate executes those cases in the full suite on the candidate itself.
Its receipts travel in follow-main-attempts, separately from matrix artifacts.
Both paths require each of the eight real cases exactly once in the native
JUnit report. The check matches the evidence indexes to the run, attempt,
actual checkout and source revisions, then verifies original files by size
and SHA-256. An unchanged sync with no candidate has no test result.
After successful compression replay only identical restored inputs are removed.
**No package installation, network fetch
or new runtime dependency is performed by this experiment.**

## Reproduce

Run from the Aoi repository root. If the sibling checkouts are not already
available, clone their main branches before starting the offline experiment:

~~~sh
git clone --branch main https://github.com/myon-bioinformatics/SciSeqInfSuites.git ../SciSeqInfSuites
git clone --branch main https://github.com/myon-bioinformatics/OnTautoLogy.git ../OnTautoLogy

python -S nagoyaction/nagoyaction.py show cycles/c004-vacuum/pipeline.toml
python -S nagoyaction/nagoyaction.py doctor cycles/c004-vacuum/pipeline.toml
python -S nagoyaction/nagoyaction.py run cycles/c004-vacuum/pipeline.toml \
  --offline --receipt cycles/c004-vacuum/receipt.jsonl
~~~

The default sample is **two carbon-labelled toy sites** with explicit
small opposite charges and Lennard-Jones parameters, not a valid protein.
The additional `angular-four-points.pdb` and
`angular-four-points-forcefield.json` regression fixtures exercise SSIS
harmonic angle, multi-harmonic proper torsion and improper forces in an
offline NagoyAction → OnTautoLogy run. These are synthetic test parameters,
not chemically calibrated protein parameters. Aoi never computes
angular forces itself. Coordinates are supplied, not predicted.
Run outputs are ignored by Git.

The real two-site analytic regression explicitly uses `frame_stride=1` and
requires steps `0..accepted_steps` without gaps. It compares every accepted
state to the independent SSIS energy and gradient, links each observation to
its OnTautoLogy frame and checks both the 3Dmol frame input and the
DRAgoWing energy series (step order, values and kJ/mol) in the HTML. The
pair midpoint and monotone optimization energy are checked; this is not a
physical-time energy-conservation test. The default sample remains stride 10.

The existing C004 CI artifact retains original receipts, analysis and failure
cases for up to 90 days (subject to repository retention policy). The run and
attempt are observed through the existing gh_identity provider. This extends
retention, not permanent archival; a durable evidence destination remains
necessary before expiry. A successful upload is not independent digest
verification or a browser-rendered frame check.

The real CI lane uses the existing locked pytest development group (no new
runtime dependency), with unrelated conftest and plugin autoload disabled.
The scientific pipeline remains offline with its existing isolated Python
invocations. Both Python matrix legs emit raw C004 JUnit, also included in
their attempt-specific evidence bundles. The stable `junit-c004-py*` names
feed the existing parent failure-identity collector when the lane was
selected, even if a leg fails before producing XML. Missing reports remain
missing, not fabricated successes. On retries the stable report may be
replaced; the attempt-specific bundles retain the earlier originals.

`proposition.json` reports whether the final recorded energy is strictly
lower than the initial one. The report SHA-256 binds the existing graph to
the report, including the execution ID assigned when relaxation ran. A graph
from another execution yields `verdict: null` with `reason: "different_run"`,
even when the numerical results are identical. A matched older pair without
an execution ID yields `missing_execution_id`. Equal recorded energies yield
`false`.

To evaluate a saved pair without running the simulation again:

~~~sh
python -I -S scripts/ssis_vacuum_proposition.py --onto-root ../OnTautoLogy \
  --report cycles/c004-vacuum/relaxation.json --evidence cycles/c004-vacuum/evidence.json
~~~

To run a different initial coordinate set and force field, override
the TOML variables using `-v structure=...`,
`-v parameters=...`, `-v ssis_root=...`, etc.
Use a fresh output path for each experiment: the underlying Aoi/OnTautoLogy
adapters use exclusive output file creation. Do not interpret
`--offline` as cache validation of external downloads; it only
disables NagoyAction steps declared network=true (none here).

## Responsibilities

- **QueRyu is intentionally absent** from this completely local, fixed-input
  run. When reference structures are acquired externally, QueRyu should
  provide retrieved raw bytes, source URL, retrieval time, digest and cache
  verification, with an appropriate PDB/mmCIF bytes contract. Its current
  HTML snapshot schema must not be passed off as a molecule parser.
- **SSIS** provides the force field energy/force; no chemistry logic resides in Aoi.
- **PythDRagoras** owns `minimize_gradient()` and the three-valued
  `compare_condition()`. The Aoi adapters use the
  existing PythDRagoras subtree; there is no separate implementation,
  package installation or runtime checkout.
- **NagoyAction** executes the TOML sequence, stops on a failing step and
  records its own JSONL receipt.
- **OnTautoLogy** checks the saved model and source/parameter evidence.
- **DRAgoWing** renders the final coordinates as Plotly.js 3D HTML.

This is not a molecular dynamics simulation, a validated force field
or a sequence-to-3D protein prediction.
