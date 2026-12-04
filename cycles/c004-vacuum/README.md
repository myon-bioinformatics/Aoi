# C004: vacuum interaction and evidence pipeline (synthetic)

This small example uses **NagoyAction as the experiment executor** instead
of adding a second runner to Aoi. The pipeline invokes a chemistry-specific
SSIS evaluator via Aoi's thin adapter, then calls the canonical OnTautoLogy
validator directly from the explicitly selected checkout. No Aoi launcher
or copied evidence validation is needed.

Requirements: Python >=3.12 and local checkouts of Aoi, SciSeqInfSuites
and OnTautoLogy that contain the C004 implementation. The real integration lane
pins OnTautoLogy at [`0d19eea070c459b0cf28e236ab09a209f6549f7e`](https://github.com/myon-bioinformatics/OnTautoLogy/commit/0d19eea070c459b0cf28e236ab09a209f6549f7e), which supports direct isolated CLI invocation.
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
- **PythDRagoras** owns `minimize_gradient()`. The Aoi adapter uses the
  existing PythDRagoras subtree; there is no separate implementation,
  package installation or runtime checkout.
- **NagoyAction** executes the TOML sequence, stops on a failing step and
  records its own JSONL receipt.
- **OnTautoLogy** checks the saved model and source/parameter evidence.
- **DRAgoWing** renders the final coordinates as Plotly.js 3D HTML.

This is not a molecular dynamics simulation, a validated force field
or a sequence-to-3D protein prediction.
