"""Real wheel/sdist and installed behavior, using CCCC's pinned inventory."""
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path

import pytest

import dragowing as dw
from dragolib import load_vendored

ROOT = Path(__file__).resolve().parents[1]
AUDIT = os.environ.get("DRAGOWING_DISTRIBUTION_AUDIT")


@pytest.mark.skipif(not AUDIT, reason="CCCC distribution source not staged")
def test_built_distribution_outside_checkout(tmp_path):
    cli = load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py")

    def run(*args, cwd=tmp_path):
        return cli.run_command(cli.Command(list(map(str, args))), cwd=cwd,
                               check=True, timeout=180).stdout

    provider = Path(AUDIT).resolve()
    audit = cli.load_vendored("dragowing_cccc_distribution", provider).audit_distribution
    dist = tmp_path / "dist"
    run("uv", "build", "--python", sys.executable, "--out-dir", dist, cwd=ROOT)
    wheel, = dist.glob("*.whl")
    sdist, = dist.glob("*.tar.gz")
    backend_paths = {
        "vendor/markdown/markdown.py": "dragolib/_markdown_backend/markdown.py",
        "vendor/cli_args/cli_args.py": "dragolib/_cli_backend/cli_args.py",
        "vendor/cli_args/LICENSE": "dragolib/_cli_backend/LICENSE",
        "vendor/pythdragoras/pythlib/finite_partition.py": "dragolib/_partition_backend/pythlib/finite_partition.py",
        "vendor/pythdragoras/LICENSE": "dragolib/_partition_backend/LICENSE",
        "vendor/sakanalytics/metrics.py": "dragolib/_saka_backend/metrics.py",
        "vendor/sakanalytics/LICENSE": "dragolib/_saka_backend/LICENSE",
        "vendor/ironmate/ironlib/json_structure.py": "dragolib/_iron_backend/ironlib/json_structure.py",
        "vendor/ironmate/LICENSE": "dragolib/_iron_backend/LICENSE",
        **{f"vendor/ironmate/toon_format/{name}": f"dragolib/_iron_backend/toon_format/{name}"
           for name in ("__init__.py", "_api.py", "_decoder.py", "_encoder.py", "_errors.py", "_text.py", "LICENSE")},
        "vendor/ssislib/spatial_paths.py": "dragolib/_ssis_backend/spatial_paths.py",
    }
    required = ["dragowing.py", "dragolib/__init__.py", "dragolib/static_svg.py", "dragolib/png.py"]
    for artifact, paths in (
        (wheel, required + list(backend_paths.values())),
        (sdist, required + list(backend_paths) + ["LICENSE", "pyproject.toml", "vendor.lock.json"]),
    ):
        report = audit(artifact, required=paths,
                       forbidden=["docs/*", "tests/*", "reports/*", "examples/*", "*/README.md", "dragolib/overlap.py"])
        assert report["passed"], report
    with zipfile.ZipFile(wheel) as archive:
        for source, packaged in backend_paths.items():
            assert archive.read(packaged) == (ROOT / source).read_bytes()
        assert any(n.endswith(".dist-info/licenses/LICENSE") or n.endswith(".dist-info/LICENSE")
                   for n in archive.namelist())
    target = tmp_path / "installed"
    run("uv", "pip", "install", "--python", sys.executable, "--target", target, "--no-deps", wheel)
    code = """
import hashlib, json, subprocess, sys, tempfile
from pathlib import Path
target = Path(sys.argv[1])
sys.path.insert(0, str(target))
import dragowing as dw
for module in (dw, dw.static_svg(), dw.png(), dw._markdown_library()):
    assert Path(module.__file__).resolve().is_relative_to(target)
from dragolib import png as owner_png
assert dw.png() is owner_png
pixels = dw.png().encode_png(dw.png().Image.new("RGBA", (2,1), (1,2,3,4)))
assert owner_png.decode_png_rgba(pixels) == (2, 1, [bytes((1,2,3,4))*2])
figure = dw.bar_figure(["A"], [2])
svg = dw.figure_svg(figure)
entry = "import sys;sys.path.insert(0,sys.argv[1]);import dragowing;raise SystemExit(dragowing.main(sys.argv[2:]))"
def installed_cli(*args, data):
    return subprocess.run([sys.executable, "-I", "-S", "-c", entry, str(target), *args],
                          input=data, capture_output=True, check=True).stdout
assert installed_cli("--figure-svg", "-", data=json.dumps(figure).encode()) == svg
assert owner_png.decode_png_rgba(installed_cli("--png-reencode", "-", data=pixels)) == owner_png.decode_png_rgba(pixels)
html = dw.render_md("# Distribution")
assert b"<svg" in svg and "Distribution" in html
assert dw.matrix_colors([[0,1]], color_range=[0,1]) == [[dw.heat_color(v,0,1) for v in (0,1)]]
assert dw.matrix_figure(["x"],["y"],[[None]])["data"][0]["z"] == [[None]]
assert Path(sys.modules["dragowing_saka_metrics"].__file__).resolve().is_relative_to(target)
spatial = dw.spatial_figure({"A": [0, 0], "B": [2, 1]},
                            [{"type": "line", "points": ["A", "B"]}], show_anchors=False)
assert spatial["data"][0]["x"] == [0., 2.] and spatial["data"][0]["y"] == [0., 1.]
assert Path(sys.modules["dragowing_ssis_spatial_paths"].__file__).resolve().is_relative_to(target)
with tempfile.TemporaryDirectory() as directory:
    source = Path(directory) / "rows.jsonl"
    source.write_text(json.dumps(dict(team="A", team_name="A", season=2000,
                                    league="fixture", upper_half=False)) + "\\n")
    overlap_result = dw.load_overlap(source, [])
    assert overlap_result["regions"] == [dict(name="外", bits=[], count=1, unit_index=[0])]
    assert Path(sys.modules["dragowing_finite_partition"].__file__).resolve().is_relative_to(target)
    assert Path(sys.modules["dragowing_json_structure"].__file__).resolve().is_relative_to(target)
    scene = source.with_name("scene.toon")
    scene.write_text(dw._json_structure().dump_toon({"z": [[1, None]]}), encoding="utf-8")
    assert dw.read_json_or_toon(str(scene)) == {"z": [[1, None]]}
    assert Path(sys.modules["toon_format"].__file__).resolve().is_relative_to(target)
    source.write_text(json.dumps(dict(id="E34", run="none", step=1)))
    assert dw.read_ffss(source)[("E34", "none")][0]["step"] == 1
print(json.dumps([hashlib.sha256(svg).hexdigest(), html], ensure_ascii=False))
"""
    actual = json.loads(run(sys.executable, "-I", "-S", "-c", code, target))
    assert actual == [hashlib.sha256(dw.figure_svg(dw.bar_figure(["A"], [2]))).hexdigest(),
                      dw.render_md("# Distribution")]
