"""Mock only the SSIS evaluator, not the generic optimizer."""
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

from scripts.ssis_vacuum_relax import _optimizer, relax_structure, render_html

ROOT = Path(__file__).resolve().parents[1]


def test_offline_adapter_uses_the_canonical_pythdragoras_subtree():
    result = subprocess.run(
        [sys.executable, "-S", "-c",
         "from scripts.ssis_vacuum_relax import _optimizer; "
         "f = _optimizer(); "
         "r = f(lambda x: (x[0] ** 2, [2 * x[0]]), [0]); "
         "assert r['converged']; print(f.__code__.co_filename)"],
        capture_output=True, text=True, cwd=ROOT, check=True,
    )
    assert Path(result.stdout.strip()).resolve() == ROOT / "pythdragoras" / "gradient_optimization.py"
    assert _optimizer() is _optimizer()


@dataclass(frozen=True)
class Atom:
    id: str
    model: str
    x: float
    y: float
    z: float


def harmonic_ssis(structure, parameters, *, model=None):
    model = model if model is not None else structure["atoms"][0].model
    atoms = [a for a in structure["atoms"] if a.model == model]
    x = atoms[0].x / 10  # coordinates are in Angstrom; equilibrium is 0.3 nm
    extension = x - 0.3
    energy = 0.5 * 100 * extension * extension
    return {"schema": "vacuum-evaluation/1", "model": model,
            "source_sha256": structure["source_sha256"],
            "parameters_sha256": "test-params",
            "energy_kj_mol": {"bond": energy, "total": energy},
            "forces_kj_mol_nm": [[-100 * extension, 0, 0]],
            "visualization": {"positions": {"a0": [atoms[0].x, atoms[0].y, atoms[0].z]},
                              "nodes": ["a0"], "edges": [], "values": [0]}}


def test_relaxation_converges_and_preserves_other_models():
    structure = {"source_sha256": "fixture",
                 "atoms": [Atom("1", "1", 5, 0, 0), Atom("2", "2", 100, 0, 0)]}
    seen = []
    def wrapped(data, params, *, model):
        seen.append(data["atoms"][1].x)
        return harmonic_ssis(data, params, model=model)
    report = relax_structure(structure, {}, wrapped, model="1", step_size=0.01,
                             gradient_tolerance=1e-7, max_steps=80, frame_stride=4)
    assert report["converged"], report["status"]
    assert report["final_energy_kj_mol"] < report["initial_energy_kj_mol"]
    assert abs(report["final"]["visualization"]["positions"]["a0"][0] - 3.0) < 1e-5
    assert all(x == 100 for x in seen)
    assert structure["atoms"][0].x == 5
    assert report["trajectory"][0]["step"] == 0
    assert report["trajectory"][-1]["step"] == report["accepted_steps"]
    assert json.dumps(report, allow_nan=False)


def test_zero_gradient_is_not_a_false_trajectory():
    structure = {"source_sha256": "fixture", "atoms": [Atom("1", "1", 3, 0, 0)]}
    report = relax_structure(structure, {}, harmonic_ssis, max_steps=3)
    assert report["converged"]
    assert report["accepted_steps"] == 0
    assert len(report["trajectory"]) == 1


@pytest.mark.parametrize("stride", [0, -1, 1.1, True])
def test_invalid_stride(stride):
    structure = {"source_sha256": "fixture", "atoms": [Atom("1", "1", 3, 0, 0)]}
    with pytest.raises(ValueError):
        relax_structure(structure, {}, harmonic_ssis, frame_stride=stride)


def test_cli_missing_checkout_fails_without_creating_output(tmp_path):
    output = tmp_path / "output.json"
    proc = subprocess.run([sys.executable, "-S", str(ROOT/"scripts"/"ssis_vacuum_relax.py"),
                           "--ssis-root", str(tmp_path), "--structure", "not-found.pdb",
                           "--parameters", "missing.json", "--output", str(output)],
                          capture_output=True, text=True, cwd=ROOT)
    assert proc.returncode == 2
    assert "checkout" in proc.stderr
    assert not output.exists()


def test_3d_uses_existing_dragowing_renderer():
    structure = {"source_sha256": "fixture", "atoms": [Atom("1", "1", 3, 0, 0)]}
    result = relax_structure(structure, {}, harmonic_ssis)
    html = render_html(result)
    assert "scatter3d" in html
    assert "vacuum-coordinates" in html
    assert "plotly.js" in html
    assert "<html" in html
