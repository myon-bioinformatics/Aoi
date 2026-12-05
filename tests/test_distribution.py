"""Real wheel/sdist and installed behavior, using CCCC's pinned inventory."""
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path

import pytest

import dragowing as dw
from draglib import load_vendored

ROOT = Path(__file__).resolve().parents[1]
AUDIT = os.environ.get("DRAGOWING_DISTRIBUTION_AUDIT")
PIN = "db6044fbabd2d83337bfdf2e71ab700a2edc62f9"
BLOB = "d6288f9fe880a3ab9a43fd3d8fec563f91fd86a1"


@pytest.mark.skipif(not AUDIT, reason="explicit pinned CCCC source not staged")
def test_built_distribution_outside_checkout(tmp_path):
    cli = load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py")

    def run(*args, cwd=tmp_path):
        return cli.run_command(cli.Command(list(map(str, args))), cwd=cwd,
                               check=True, timeout=180).stdout

    provider = Path(AUDIT).resolve()
    assert run("git", "-C", provider.parents[1], "rev-parse", "HEAD").strip() == PIN
    raw = provider.read_bytes()
    assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == BLOB
    audit = cli.load_vendored("dragowing_cccc_distribution", provider).audit_distribution
    dist = tmp_path / "dist"
    run("uv", "build", "--python", sys.executable, "--out-dir", dist, cwd=ROOT)
    wheel, = dist.glob("*.whl")
    sdist, = dist.glob("*.tar.gz")
    backend_paths = {
        "vendor/tools/stdlib_min/plotly_min.py": "draglib/_plotly_backend/plotly_min.py",
        "vendor/markdown/markdown.py": "draglib/_markdown_backend/markdown.py",
        "vendor/cli_args/cli_args.py": "draglib/_cli_backend/cli_args.py",
        "vendor/cli_args/LICENSE": "draglib/_cli_backend/LICENSE",
    }
    required = ["dragowing.py", "draglib/__init__.py", "draglib/overlap.py"]
    for artifact, paths in (
        (wheel, required + list(backend_paths.values())),
        (sdist, required + list(backend_paths) + ["LICENSE", "pyproject.toml", "vendor.lock.json"]),
    ):
        report = audit(artifact, required=paths,
                       forbidden=["docs/*", "tests/*", "reports/*", "examples/*", "*/README.md"])
        assert report["passed"], report
    with zipfile.ZipFile(wheel) as archive:
        for source, packaged in backend_paths.items():
            assert archive.read(packaged) == (ROOT / source).read_bytes()
        assert any(n.endswith(".dist-info/licenses/LICENSE") or n.endswith(".dist-info/LICENSE")
                   for n in archive.namelist())
    target = tmp_path / "installed"
    run("uv", "pip", "install", "--python", sys.executable, "--target", target, "--no-deps", wheel)
    code = """
import hashlib, json, sys
from pathlib import Path
target = Path(sys.argv[1])
sys.path.insert(0, str(target))
import dragowing as dw
from draglib import overlap
for module in (dw, overlap, dw.plotly_min(), dw._markdown_library()):
    assert Path(module.__file__).resolve().is_relative_to(target)
svg = dw.figure_svg(dw.bar_figure(["A"], [2]))
html = dw.render_md("# Distribution")
assert b"<svg" in svg and "Distribution" in html
print(json.dumps([hashlib.sha256(svg).hexdigest(), html], ensure_ascii=False))
"""
    actual = json.loads(run(sys.executable, "-I", "-S", "-c", code, target))
    assert actual == [hashlib.sha256(dw.figure_svg(dw.bar_figure(["A"], [2]))).hexdigest(),
                      dw.render_md("# Distribution")]
