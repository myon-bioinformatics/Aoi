"""Mock only the SSIS evaluator, not the generic optimizer."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.ssis_vacuum_relax import relax_structure, render_html

ROOT = Path(__file__).resolve().parents[1]


def test_offline_adapter_uses_the_canonical_pythdragoras_subtree():
    result = subprocess.run(
        [sys.executable, "-S", "-c",
         "from types import SimpleNamespace; "
         "from scripts.ssis_vacuum_relax import relax_structure; "
         "p = SimpleNamespace(initial_report={}, model='1', "
         "objective=lambda x: (x[0] ** 2, [2 * x[0]]), initial_coordinates_nm=(0,), "
         "evaluate_at=lambda x: {}, positions_angstrom=lambda x: {}); "
         "assert relax_structure(p)['converged']; "
         "from pythlib.gradient_optimization import minimize_gradient; "
         "print(minimize_gradient.__code__.co_filename)"],
        capture_output=True, text=True, cwd=ROOT, check=True,
    )
    assert Path(result.stdout.strip()).resolve() == ROOT / "pythdragoras" / "pythlib" / "gradient_optimization.py"


class QuadraticProblem:
    """Small optimizer contract stub; real chemistry is tested by SSIS and C004."""

    def __init__(self, initial_x=0.5):
        self.model = "1"
        self.initial_coordinates_nm = (initial_x, 0.0, 0.0)
        self.initial_report = self.evaluate_at(self.initial_coordinates_nm)

    def objective(self, xyz):
        if len(xyz) != 3:
            raise ValueError("expected three optimization coordinates")
        extension = xyz[0] - 0.3
        return 0.5 * 100 * extension**2, [100 * extension, 0.0, 0.0]

    def positions_angstrom(self, xyz):
        return {"a0": [10 * v for v in xyz]}

    def evaluate_at(self, xyz):
        energy, gradient = self.objective(xyz)
        return {"schema": "vacuum-evaluation/1", "model": self.model,
                "source_sha256": "fixture", "parameters_sha256": "test-params",
                "energy_kj_mol": {"bond": energy, "total": energy},
                "forces_kj_mol_nm": [[-v for v in gradient]],
                "visualization": {"positions": self.positions_angstrom(xyz),
                                  "nodes": ["a0"], "edges": [], "values": [0],
                                  "labels": {"a0": "A/X1/C1"}, "elements": {"a0": "C"}}}


def test_relaxation_converges_and_keeps_scientific_results_in_problem():
    problem = QuadraticProblem()
    report = relax_structure(problem, step_size=0.01,
                             gradient_tolerance=1e-7, max_steps=80, frame_stride=4)
    assert report["converged"], report["status"]
    assert report["final_energy_kj_mol"] < report["initial_energy_kj_mol"]
    assert abs(report["final"]["visualization"]["positions"]["a0"][0] - 3.0) < 1e-5
    assert problem.initial_coordinates_nm == (0.5, 0.0, 0.0)
    assert report["model"] == problem.model
    assert report["source_sha256"] == "fixture"
    assert report["trajectory"][0]["step"] == 0
    assert report["trajectory"][-1]["step"] == report["accepted_steps"]
    assert json.dumps(report, allow_nan=False)


def test_adapter_uses_the_loaded_canonical_module_and_rejects_foreign_origin(monkeypatch, tmp_path):
    from unittest.mock import patch
    import aoi
    from pythlib import gradient_optimization

    with patch.object(gradient_optimization, "minimize_gradient",
                      wraps=gradient_optimization.minimize_gradient) as delegate:
        assert relax_structure(QuadraticProblem(initial_x=0.3))["converged"]
        delegate.assert_called_once()
    monkeypatch.setattr(gradient_optimization, "__file__", str(tmp_path / "gradient_optimization.py"))
    with pytest.raises(ImportError, match="does not originate"):
        relax_structure(QuadraticProblem(initial_x=0.3))


def test_zero_gradient_is_not_a_false_trajectory():
    report = relax_structure(QuadraticProblem(initial_x=0.3), max_steps=3)
    assert report["converged"]
    assert report["accepted_steps"] == 0
    assert len(report["trajectory"]) == 1


@pytest.mark.parametrize("stride", [0, -1, 1.1, True])
def test_invalid_stride(stride):
    with pytest.raises(ValueError):
        relax_structure(QuadraticProblem(initial_x=0.3), frame_stride=stride)


def test_cli_missing_checkout_fails_without_creating_output(tmp_path):
    output = tmp_path / "output.json"
    proc = subprocess.run([sys.executable, "-S", str(ROOT/"scripts"/"ssis_vacuum_relax.py"),
                           "--ssis-root", str(tmp_path), "--structure", "not-found.pdb",
                           "--parameters", "missing.json", "--output", str(output)],
                          capture_output=True, text=True, cwd=ROOT)
    assert proc.returncode == 2
    assert "checkout" in proc.stderr
    assert not output.exists()


def entry_data(html):
    """⚛️ The data MAKIMONO's entry gave 3Dmol (JSON inside a JSON string, ``<`` escaped)."""
    import re
    match = re.search(r'const input = JSON\.parse\((".*?")\);\n', html)
    assert match, "missing MAKIMONO entry data"
    return json.loads(json.loads(match[1]))


def test_atoms_go_to_3dmol_through_makimono_and_energy_to_dragowing():
    result = relax_structure(QuadraticProblem(), step_size=0.01, gradient_tolerance=1e-7, max_steps=80, frame_stride=4)
    html = render_html(result)
    data = entry_data(html)
    assert data["atoms"] == [["C", "A/X1/C1"]] and data["bonds"] == [[]]
    assert [f["step"] for f in data["frames"]] == [f["step"] for f in result["trajectory"]]
    assert data["frames"][-1]["xyz"] == [result["trajectory"][-1]["positions_angstrom"]["a0"]]
    assert 'import("./3dmol.mjs")' in html and "vacuum-energy" in html and "plotly.js" in html   # 📉 energy: DRAgoWing
    assert "scatter3d" not in html and "<html" in html
    assert 'chart.on?.("plotly_click"' in html and "Plotly.relayout(chart" in html   # 📉 ⇄ 🎞 linked both ways
    assert 'import("https://example.org/3dmol.mjs")' in render_html(result, module="https://example.org/3dmol.mjs")
    with pytest.raises(ValueError, match="no sampled frames"):
        render_html({**result, "trajectory": []})
