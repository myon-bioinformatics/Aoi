# SSIS × Aoi vacuum-coordinate relaxation (experimental)

This adapter joins the **already separate** responsibilities:

| Component | Responsibility |
|---|---|
| SSIS / SciSeqInfSuites | PDB/mmCIF, explicit charges and force field, vacuum energy/forces, coordinate units and optimizer-facing objective |
| PythDRagoras `minimize_gradient()` | General numerical gradient descent, backtracking, trace and convergence criteria (from the synced subtree) |
| Aoi | Optional composition of the SSIS problem and PythDRagoras optimizer; trajectory/evidence assembly |
| OnTautoLogy | Separate interpretation/provenance review; not a force-field solver |
| DRAgoWing `graph_figure` | Actual 3D Plotly.js output (no new Python visualization dependency) |

This is a **geometry-relaxation proof of concept**, not de novo sequence folding,
molecular dynamics, quantum chemistry or a validated protein force field.

## Run with SciSeqInfSuites

~~~sh
# Example directory layout: both clones share the same parent.
git clone https://github.com/myon-bioinformatics/Aoi.git
git clone --branch main https://github.com/myon-bioinformatics/SciSeqInfSuites.git
cd Aoi
python -S scripts/ssis_vacuum_relax.py \
  --ssis-root ../SciSeqInfSuites \
  --structure ../molecule.pdb --format pdb \
  --parameters ../forcefield.json \
  --model 1 --max-steps 100 --step-size 0.005 \
  --gradient-tolerance 1e-5 --frame-stride 10 \
  --output vacuum-relaxation.json --html vacuum-3d.html
# ⚛️ 3Dmol beside the HTML: MAKIMONO's builder delivers the pinned module (docs/browser-modules.md there)
python -S ../MAKIMONO/tools/build/browser-modules/build.py 3dmol . --adopt-root ADOPTED --adopt-tool JS_ADOPT
~~~

The SSIS checkout is **explicit**, required only for this optional bridge.
No SSIS copy, package install, new Python dependency or chemistry code is
included in Aoi. The new prepared-problem API must be available in the explicit
SSIS checkout (the C004 CI lane pins its SHA). Python 3.12+ is suitable;
SSIS remains stdlib-only.

SSIS `prepare_vacuum()` supplies the PythDRagoras objective with flat
coordinates in nm and gradients in kJ/(mol nm). SSIS structure input and
DRAgoWing display remain in Angstrom; force-sign conversions are no
longer implemented by Aoi. SSIS tests verify the finite-difference
gradient, while Aoi tests only orchestrate a quadratic optimizer stub. The input PDB/mmCIF atomic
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
  `--html` shows ⚛️ the atoms in 3Dmol through MAKIMONO's entry (vendored
  `vendor/browser_entry.py`): SSIS's elements and the forcefield's bonds as
  given, every sampled frame on a 🎞 slider. 📉 The accepted-step energy stays a
  DRAgoWing `series_figure` (`figure_block`, `standalone`, external Plotly.js).
  The page imports `--molecule-module` (default `./3dmol.mjs`): put MAKIMONO's
  `build.py 3dmol` output beside the HTML, or pass a URL of that delivered file.
- All output files use exclusive creation, so existing evidence is not
  overwritten. No implicit internet data fetching is performed.

## Testing

~~~sh
PYTHONPATH=pythdragoras python -S -m unittest discover -s pythdragoras/tests -p test_optimization.py
uv run --locked pytest pythdragoras/tests/test_optimization.py tests/test_ssis_vacuum_relax.py tests/test_ssis_vacuum_pipeline.py -q
~~~

Aoi tests verify the PythDRagoras orchestration, DRAgoWing rendering,
NagoyAction step execution and OnTautoLogy evidence; **no physical
force-oracle or numerical-gradient implementation remains in Aoi**.
SSIS owns the two-atom scalar reference and the N-atom radial reference,
including Coulomb/LJ, harmonic bonds, explicit exclusions and pair scaling.
SSIS also checks 2–256-atom Cartesian gradients (including angle/torsion/
improper terms) against central finite differences. All scientific
tolerances and those negative tests belong to SSIS.

The pinned C004 test proves real offline integration and evidence, not
a second molecular simulation or independent chemistry reimplementation.
PythDRagoras continues to own general-purpose numerical minimization.

### Scientific limitations and next checks

SSIS now computes explicitly parameterized harmonic angles, periodic proper
torsions and harmonic impropers with analytic Cartesian forces. The chemical
parameters themselves are **not** inferred, calibrated or independently
validated, and 1–4 nonbonded scaling remains explicit. Do not infer reliable
protein conformers merely because the optimizer reduces energy. A
scientific-quality implementation needs validated protonation, parameter
provenance and independent reference-energy comparisons. The SSIS validation API supplies the gradient and multiatom reference
checks; this Aoi pipeline checks orchestration and evidence, not chemical
plausibility.
