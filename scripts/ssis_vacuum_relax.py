"""Optional bridge: SSIS vacuum energies -> PythDRagoras optimizer -> DRAgoWing-ready frames.

SSIS checkout is an explicit input, never an Aoi runtime dependency.
Run: python -S scripts/ssis_vacuum_relax.py --ssis-root ../search_seq_including_spaces
     --structure molecule.pdb --format pdb --parameters forcefield.json
"""
import argparse
from dataclasses import replace
from functools import lru_cache
import json
import math
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@lru_cache(maxsize=1)
def _optimizer():
    """Load the standalone PythDRagoras from Aoi's verified subtree.

    The absolute source avoids confusing Aoi's namespace with an installed
    pythdragoras package and works for the offline python -S entry point.
    """
    source = ROOT / "pythdragoras" / "gradient_optimization.py"
    return runpy.run_path(str(source))["minimize_gradient"]


def relax_structure(structure, params, evaluate, *, model=None, max_steps=100,
                    step_size=0.005, gradient_tolerance=1e-5, frame_stride=10):
    """Keep chemical calculations in injected SSIS evaluator.

    Coordinates supplied to the optimizer are nm. SSIS reads atom XYZ in
    Angstrom and returns forces in kJ/(mol nm); gradient = -force.
    """
    if type(frame_stride) is not int or not 1 <= frame_stride <= 1000:
        raise ValueError("frame_stride must be an integer in [1,1000]")
    initial = evaluate(structure, params, model=model)
    selected_model = initial["model"]
    atoms = structure["atoms"]
    indices = [i for i, atom in enumerate(atoms) if atom.model == selected_model]
    initial_positions = [coordinate / 10
                         for i in indices
                         for coordinate in (atoms[i].x, atoms[i].y, atoms[i].z)]
    if not initial_positions or any(not math.isfinite(v) for v in initial_positions):
        raise ValueError("selected model has no finite coordinates")

    def structure_at(coords):
        updated = list(atoms)
        for offset, i in enumerate(indices):
            xyz = coords[3*offset:3*offset+3]
            updated[i] = replace(atoms[i], x=xyz[0]*10, y=xyz[1]*10, z=xyz[2]*10)
        return {**structure, "atoms": updated}

    def objective(coords):
        report = evaluate(structure_at(coords), params, model=selected_model)
        force = report["forces_kj_mol_nm"]
        if len(force) != len(indices) or any(len(v) != 3 for v in force):
            raise ValueError("SSIS force vectors do not match selected coordinates")
        return report["energy_kj_mol"]["total"], [-component for row in force for component in row]

    result = _optimizer()(objective, initial_positions, max_steps=max_steps,
                          step_size=step_size, gradient_tolerance=gradient_tolerance)
    final_report = evaluate(structure_at(result["coordinates"]), params, model=selected_model)
    frames = []
    for point in result["trace"]:
        if point["step"] % frame_stride and point["step"] != result["trace"][-1]["step"]:
            continue
        coords = point["coordinates"]
        frames.append({
            "step": point["step"], "energy_kj_mol": point["energy"],
            "max_abs_gradient_kj_mol_nm": point["max_abs_gradient"],
            "positions_angstrom": {
                f"a{k}": [coords[3*k+i]*10 for i in range(3)]
                for k in range(len(indices))
            },
        })
    return {
        "schema": "aoi-ssis-vacuum-relaxation/1",
        "status": result["status"], "converged": result["converged"],
        "accepted_steps": result["accepted_steps"],
        "initial_energy_kj_mol": result["initial_energy"],
        "final_energy_kj_mol": result["final_energy"],
        "model": selected_model, "source_sha256": initial.get("source_sha256"),
        "parameters_sha256": initial.get("parameters_sha256"),
        "algorithm": result["method"],
        "limits": result["limits"],
        "trajectory": frames,
        "final": final_report,
        "interpretation": ("bounded geometry relaxation from initial atomic coordinates; "
                           "not sequence-to-structure folding or force-field validation"),
    }


def render_html(report):
    """Delegate 3D plotting entirely to existing DRAgoWing."""
    from dragowing.dragowing import figure_block, graph_figure, standalone
    view = report["final"]["visualization"]
    spec = graph_figure(view["nodes"], view["edges"], view["values"], dims=3,
                        positions=view["positions"], title="Vacuum relaxed coordinates")
    return standalone("SSIS / Aoi vacuum relaxation",
                      figure_block(spec, "vacuum-coordinates"), plotly=True, embed=False)


def _bounded_text(path, limit):
    with open(path, encoding="utf-8") as handle:
        text = handle.read(limit+1)
    if len(text) > limit:
        raise ValueError(f"input exceeds {limit} UTF-8 characters")
    return text


def main(argv=None):
    parser = argparse.ArgumentParser(description="Relax existing SSIS vacuum coordinates using Aoi")
    parser.add_argument("--ssis-root", type=Path, required=True, help="checkout containing seqlib/vacuum_model.py")
    parser.add_argument("--structure", type=Path, required=True)
    parser.add_argument("--format", choices=("cif", "pdb"), default="cif")
    parser.add_argument("--parameters", type=Path, required=True)
    parser.add_argument("--model")
    parser.add_argument("--max-steps", type=int, default=100)
    parser.add_argument("--step-size", type=float, default=0.005, help="maximum nm displacement per accepted step")
    parser.add_argument("--gradient-tolerance", type=float, default=1e-5, help="kJ/(mol nm)")
    parser.add_argument("--frame-stride", type=int, default=10)
    parser.add_argument("--output", type=Path, help="exclusive output JSON path; default stdout")
    parser.add_argument("--html", type=Path, help="optional DRAgoWing Plotly 3D HTML output (exclusive)")
    args = parser.parse_args(argv)
    try:
        ssis_root = args.ssis_root.resolve(strict=True)
        required = (ssis_root / "seqlib" / "vacuum_model.py", ssis_root / "seqlib" / "structure_tools.py")
        if not all(path.is_file() for path in required):
            raise ValueError("--ssis-root must contain an SSIS checkout with vacuum_model.py")
        if str(ssis_root) not in sys.path:
            sys.path.insert(0, str(ssis_root))
        from seqlib.structured_readers import strict_json
        from seqlib.structure_tools import parse_structure
        from seqlib.vacuum_model import vacuum_evaluate
        # Prevent silently using unrelated imported modules with the same names.
        if not all(Path(module.__code__.co_filename).resolve().is_relative_to(ssis_root)
                   for module in (parse_structure, vacuum_evaluate)):
            raise ValueError("loaded SSIS modules do not originate in --ssis-root")
        params = strict_json(_bounded_text(args.parameters, 1024*1024))
        structure = parse_structure(_bounded_text(args.structure, 16*1024*1024),
                                    format=args.format, max_atoms=20000)
        result = relax_structure(structure, params, vacuum_evaluate, model=args.model,
                                 max_steps=args.max_steps, step_size=args.step_size,
                                 gradient_tolerance=args.gradient_tolerance,
                                 frame_stride=args.frame_stride)
        body = json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n"
        if args.html and args.output and args.html.resolve() == args.output.resolve():
            raise ValueError("--html and --output must use different files")
        html_body = render_html(result) if args.html else None
        if args.output:
            with open(args.output, "x", encoding="utf-8") as handle:
                handle.write(body)
        else:
            sys.stdout.write(body)
        if args.html:
            with open(args.html, "x", encoding="utf-8") as handle:
                handle.write(html_body)
    except (ValueError, OSError, ImportError) as error:
        parser.exit(2, f"{parser.prog}: error: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
