# SSIS × Aoi vacuum-coordinate relaxation (experimental)

This adapter joins the **already separate** responsibilities:

| Component | Responsibility |
|---|---|
| SSIS / SciSeqInfSuites | PDB/mmCIF, explicit charges and force field, vacuum energy and analytic forces |
| PythDRagoras `minimize_gradient()` | General numerical gradient descent, backtracking, trace and convergence criteria (from the synced subtree) |
| Aoi | Optional adapter and trajectory/evidence assembly |
| OnTautoLogy | Separate interpretation/provenance review; not a force-field solver |
| DRAgoWing `graph_figure` | Actual 3D Plotly.js output (no new Python visualization dependency) |

This is a **geometry-relaxation proof of concept**, not de novo sequence folding,
molecular dynamics, quantum chemistry or a validated protein force field.

## Run with the existing SSIS PR checkout

~~~sh
# Example directory layout: both clones share the same parent.
git clone https://github.com/myon-bioinformatics/Aoi.git
git clone https://github.com/myon-bioinformatics/search_seq_including_spaces.git
git -C search_seq_including_spaces checkout rename/sciseqinfsuites
cd Aoi
python -S scripts/ssis_vacuum_relax.py \
  --ssis-root ../search_seq_including_spaces \
  --structure ../molecule.pdb --format pdb \
  --parameters ../forcefield.json \
  --model 1 --max-steps 100 --step-size 0.005 \
  --gradient-tolerance 1e-5 --frame-stride 10 \
  --output vacuum-relaxation.json --html vacuum-3d.html
~~~

The SSIS checkout is **explicit**, required only for this optional bridge.
No SSIS copy, package install, new Python dependency or chemistry code is
included in Aoi. Python 3.12+ is suitable; SSIS remains stdlib-only.

Aoi coordinates are optimized in nm; SSIS structure parser and DRAgoWing
display coordinates are Angstrom. SSIS force vectors are kJ/(mol nm),
and their *negatives* are Aoi's energy gradients. This conversion is
tested using a harmonic reference problem. The input PDB/mmCIF atomic
coordinates and complete `vacuum-forcefield/1` parameter JSON are
required. In particular, a FASTA protein sequence cannot be substituted
for atomic coordinates or force-field parameters.

## Validation and safeguards

- Every accepted step must satisfy Armijo sufficient decrease, so the
  reported energy trajectory cannot rise.
- If the trial raises a domain ValueError (e.g. a near-collision), it is
  rejected and the line search tries a smaller step.
- The maximum step is specified in *coordinate units* (nm for SSIS), not
  inferred from chemical properties; default 0.005 nm.
- `gradient-converged` is the only state reported as converged.
  `energy-plateau`, `line-search-stalled`, and `max-steps` are
  **not** scientific convergence claims.
- Explicit one-model selection, SSIS's input SHA/forcefield SHA and input
  bounds are retained. Other coordinate models are preserved unchanged.
- JSON output includes accepted-step energy values, sampled 3D coordinates,
  the final SSIS energy-force report and its original evidence hashes.
  `--html` delegates to existing DRAgoWing `graph_figure`,
  `figure_block`, `standalone` and external Plotly.js.
- All output files use exclusive creation, so existing evidence is not
  overwritten. No implicit internet data fetching is performed.

## Testing

~~~sh
PYTHONPATH=pythdragoras python -S -m unittest discover -s pythdragoras/tests -p test_optimization.py
uv run --locked pytest pythdragoras/tests/test_optimization.py tests/test_ssis_vacuum_relax.py tests/test_ssis_vacuum_pipeline.py -q
~~~

Tests verify an analytic quadratic, finite-difference-compatible
force/gradient sign, deterministic trace, line-search rejection,
fail-closed input, untouched other models and real DRAgoWing Plotly output.

### Scientific limitations and next checks

The SSIS baseline is *not* yet a complete transferable molecular force
field: angle, torsion, improper and force-field-specific 1–4 interactions
are not automatically parameterized or validated. Do not infer reliable
protein conformers merely because the optimizer reduces energy. A
scientific-quality implementation needs validated protonation, parameter
provenance, gradient-vs-numerical derivative tests and independent
reference-energy comparisons. Only then extend to ensembles / dynamics.
