"""Optional bridge: SSIS vacuum energies -> PythDRagoras optimizer -> DRAgoWing-ready frames.

SSIS checkout is an explicit input, never an Aoi runtime dependency.
Run: python -S scripts/ssis_vacuum_relax.py --ssis-root ../SciSeqInfSuites
     --structure molecule.pdb --format pdb --parameters forcefield.json
"""
import argparse
import html
import json
from pathlib import Path
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def relax_structure(problem, *, max_steps=100, step_size=0.005,
                    gradient_tolerance=1e-5, frame_stride=10):
    """Orchestrate an SSIS problem with PythDRagoras; no chemistry lives here."""
    if type(frame_stride) is not int or not 1 <= frame_stride <= 1000:
        raise ValueError("frame_stride must be an integer in [1,1000]")
    import aoi  # activate the existing checkout-root registry
    from pythlib import gradient_optimization

    # C004 uses the verified local subtree, not a caller's unrelated optimizer.
    if not Path(gradient_optimization.__file__).resolve().is_relative_to(ROOT / "pythdragoras"):
        raise ImportError("gradient optimizer does not originate in Aoi's PythDRagoras subtree")
    initial = problem.initial_report
    selected_model = problem.model
    result = gradient_optimization.minimize_gradient(
        problem.objective, problem.initial_coordinates_nm,
        max_steps=max_steps, step_size=step_size,
        gradient_tolerance=gradient_tolerance,
    )
    final_report = problem.evaluate_at(result["coordinates"])
    frames = []
    for point in result["trace"]:
        if point["step"] % frame_stride and point["step"] != result["trace"][-1]["step"]:
            continue
        frames.append({
            "step": point["step"], "energy_kj_mol": point["energy"],
            "max_abs_gradient_kj_mol_nm": point["max_abs_gradient"],
            "positions_angstrom": problem.positions_angstrom(point["coordinates"]),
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


# ⚛️ The relaxation in 3Dmol (MAKIMONO's entry, vendor/browser_entry.py): the forcefield's bonds as given, every sampled
# frame on a slider. 3Dmol loads from ``module`` (MAKIMONO's build.py 3dmol puts the pinned 3dmol.mjs beside the HTML).
VACUUM_SCRIPT = """
const view = document.getElementById("vacuum-atoms"), slider = document.getElementById("vacuum-frame");
const out = document.getElementById("vacuum-step"), status = document.getElementById("vacuum-status");
const chart = document.getElementById("vacuum-energy");   // 📉 DRAgoWing's Plotly figure, plotted before this module runs
let viewer;
try {
  const {createViewer} = await load();
  viewer = createViewer(view, {backgroundColor: "white", backgroundAlpha: 0});
} catch (error) {
  status.textContent = "⚠️ 3dmol.mjs が読めない（MAKIMONO の build.py 3dmol で、この HTML の隣に置く）: " + error.message;
  throw error;
}
const show = (k, zoom) => {
  const frame = input.frames[k];
  viewer.removeAllModels();
  viewer.addModel().addAtoms(input.atoms.map(([elem, label], i) => ({
    elem, atom: label, serial: i + 1, x: frame.xyz[i][0], y: frame.xyz[i][1], z: frame.xyz[i][2],
    bonds: input.bonds[i], bondOrder: input.bonds[i].map(() => 1)})));
  viewer.setStyle({}, {stick: {radius: 0.15}, sphere: {scale: 0.25}});
  if (zoom) viewer.zoomTo();
  viewer.render();
  out.textContent = `🎞 step ${frame.step} · ${frame.energy.toFixed(6)} kJ/mol`;
  view.dataset.frame = chart.dataset.frame = String(k);
  if (window.Plotly && chart.data) window.Plotly.relayout(chart, {shapes: [{type: "line", xref: "x", yref: "paper",
    x0: frame.step, x1: frame.step, y0: 0, y1: 1, line: {color: "#f778ba", width: 2, dash: "dot"}}]});   // 📉 where 🎞 is
};
slider.addEventListener("input", () => show(Number(slider.value), false));
chart.on?.("plotly_click", event => {     // 📉 a point → 🎞 that frame (the series is one point per frame)
  const k = event.points[0].pointNumber;
  slider.value = String(k);
  show(k, false);
});
show(input.frames.length - 1, true);
view.dataset.atoms = String(input.atoms.length);
view.dataset.bonds = String(input.bonds.reduce((sum, row) => sum + row.length, 0) / 2);
"""


def render_html(report, *, module="./3dmol.mjs"):
    """⚛️ Atoms: 3Dmol through MAKIMONO's entry (bonds as the forcefield gave them, frames on a slider);
    📉 the accepted-step energy: DRAgoWing (Plotly), one point per frame: a click moves the 🎞 slider there and
    a dotted line marks the slider's frame. No coordinates, bonds or energies are recomputed here."""
    import aoi  # noqa: F401  configure the checked-out sibling roots
    from aoi_paths import load_cli_args
    from dragowing import figure_block, series_figure, standalone
    entry = load_cli_args().load_vendored("aoi_makimono_browser_entry", ROOT / "vendor" / "browser_entry.py").entry_module
    view = report["final"]["visualization"]
    nodes = view["nodes"]
    index = {node: i for i, node in enumerate(nodes)}
    bonds = [[] for _ in nodes]
    for a, b in view["edges"]:
        bonds[index[a]].append(index[b])
        bonds[index[b]].append(index[a])
    frames = [{"step": f["step"], "energy": f["energy_kj_mol"], "xyz": [f["positions_angstrom"][n] for n in nodes]}
              for f in report["trajectory"]]
    if not frames:
        raise ValueError("relaxation report has no sampled frames")
    data = {"atoms": [[view["elements"][n], view["labels"][n]] for n in nodes], "bonds": bonds, "frames": frames}
    energy = series_figure([f["step"] for f in frames], [f["energy"] for f in frames], name="E",
                           title="📉 エネルギー（受理したステップ）", x_title="ステップ", y_title="kJ/mol")
    last = len(frames) - 1
    body = (f"<p>{html.escape(report['interpretation'])}</p>"
            '<div id="vacuum-atoms" role="img" aria-label="真空緩和の原子（3Dmol）" '
            'style="position:relative;width:100%;height:480px"></div>'
            f'<p><label>🎞 <input type="range" id="vacuum-frame" min="0" max="{last}" value="{last}"></label> '
            '<output id="vacuum-step"></output></p><p id="vacuum-status" role="status"></p>'
            + figure_block(energy, "vacuum-energy")
            + '<script type="module">' + entry(module, VACUUM_SCRIPT, data=data) + "</script>")
    return standalone("SSIS / Aoi vacuum relaxation", body, plotly=True, embed=False)


def _bounded_text(path, limit):
    with open(path, encoding="utf-8") as handle:
        text = handle.read(limit+1)
    if len(text) > limit:
        raise ValueError(f"input exceeds {limit} UTF-8 characters")
    return text


def main(argv=None):
    parser = argparse.ArgumentParser(description="Relax existing SSIS vacuum coordinates using Aoi")
    parser.add_argument("--ssis-root", type=Path, required=True, help="checkout containing ssislib/vacuum_model.py")
    parser.add_argument("--structure", type=Path, required=True)
    parser.add_argument("--format", choices=("cif", "pdb"), default="cif")
    parser.add_argument("--parameters", type=Path, required=True)
    parser.add_argument("--model")
    parser.add_argument("--max-steps", type=int, default=100)
    parser.add_argument("--step-size", type=float, default=0.005, help="maximum nm displacement per accepted step")
    parser.add_argument("--gradient-tolerance", type=float, default=1e-5, help="kJ/(mol nm)")
    parser.add_argument("--frame-stride", type=int, default=10)
    parser.add_argument("--output", type=Path, help="exclusive output JSON path; default stdout")
    parser.add_argument("--html", type=Path, help="optional HTML (exclusive): atoms in 3Dmol, energy in DRAgoWing Plotly")
    parser.add_argument("--molecule-module", default="./3dmol.mjs",
                        help="where the HTML imports 3Dmol: MAKIMONO build.py 3dmol output, relative to the HTML or a URL")
    args = parser.parse_args(argv)
    try:
        ssis_root = args.ssis_root.resolve(strict=True)
        required = (ssis_root / "ssislib" / "vacuum_model.py", ssis_root / "ssislib" / "structure_tools.py")
        if not all(path.is_file() for path in required):
            raise ValueError("--ssis-root must contain an SSIS checkout with vacuum_model.py")
        if str(ssis_root) not in sys.path:
            sys.path.insert(0, str(ssis_root))
        from ssislib.structured_readers import strict_json
        from ssislib.structure_tools import parse_structure
        from ssislib.vacuum_problem import prepare_vacuum
        # Prevent silently using unrelated imported modules with the same names.
        if not all(Path(module.__code__.co_filename).resolve().is_relative_to(ssis_root)
                   for module in (parse_structure, prepare_vacuum)):
            raise ValueError("loaded SSIS modules do not originate in --ssis-root")
        params = strict_json(_bounded_text(args.parameters, 1024*1024))
        structure = parse_structure(_bounded_text(args.structure, 16*1024*1024),
                                    format=args.format, max_atoms=20000)
        problem = prepare_vacuum(structure, params, model=args.model)
        result = relax_structure(problem, max_steps=args.max_steps,
                                 step_size=args.step_size,
                                 gradient_tolerance=args.gradient_tolerance,
                                 frame_stride=args.frame_stride)
        result["execution_id"] = uuid4().hex  # Identical numerical results can come from different executions.
        body = json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n"
        if args.html and args.output and args.html.resolve() == args.output.resolve():
            raise ValueError("--html and --output must use different files")
        html_body = render_html(result, module=args.molecule_module) if args.html else None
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
