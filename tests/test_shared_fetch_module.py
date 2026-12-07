"""Aoi の fetch_module 試験。ファイル名は test_fetch_module.py にしない。

Ironmate から移したときの写しは、ここの検査と変数の名前しか違わなかった
ので消した。違いは test_only_https の確かめ（エラーの文に https が入ること）だけで、それはここに入れた。

DRAgoWing の subtree が同じ basename を持ち、pytest の既定の import mode は衝突で収集を止める。
"""
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fetch_module as fm  # noqa: E402


def _wheel() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("cdnfake/__init__.py", "VALUE = 42\n")
        z.writestr("cdnfake-1.0.dist-info/METADATA", "Name: cdnfake\n")
    return buf.getvalue()


def _serve(monkeypatch, wheel, sha=None, requires=None, filename="cdnfake-1.0-py3-none-any.whl"):
    meta = {"info": {"version": "1.0", "requires_dist": requires},
            "urls": [{"packagetype": "bdist_wheel", "filename": filename, "url": "https://files.example/w.whl",
                      "digests": {"sha256": sha or hashlib.sha256(wheel).hexdigest()}}]}
    calls = []

    def get(url):
        calls.append(url)
        return json.dumps(meta).encode() if url.endswith("/json") else wheel
    monkeypatch.setattr(fm, "_get", get)
    return calls


def test_fetch_verifies_caches_and_imports(monkeypatch, tmp_path):
    wheel = _wheel()
    calls = _serve(monkeypatch, wheel, requires=['pytest; extra == "testing"'])
    mod = fm.ensure("cdnfake", tmp_path)
    assert mod.VALUE == 42 and ".whl" in mod.__file__
    spec = fm.resolve("cdnfake")
    fm.fetch(spec, tmp_path)
    assert sum(not c.endswith("/json") for c in calls) == 1  # 2回目はキャッシュ
    out = fm.extract(tmp_path / spec["filename"], tmp_path / "x")
    assert (out / "cdnfake" / "__init__.py").exists() and not list(out.glob("*.dist-info"))
    sys.modules.pop("cdnfake", None)


def test_rejects_bad_hash_compiled_and_runtime_deps(monkeypatch, tmp_path):
    _serve(monkeypatch, _wheel(), sha="0" * 64)
    with pytest.raises(SystemExit, match="sha256"):
        fm.fetch(fm.resolve("cdnfake"), tmp_path)
    _serve(monkeypatch, _wheel(), filename="cdnfake-1.0-cp312-cp312-manylinux_2_17_x86_64.whl")
    with pytest.raises(SystemExit, match="pure-Python"):
        fm.resolve("cdnfake")
    _serve(monkeypatch, _wheel(), requires=["pluggy>=1"])
    with pytest.raises(SystemExit, match="依存"):
        fm.resolve("cdnfake")


def test_only_https():
    for url in ("http://pypi.org/pypi/markdown/json", "http://pypi.org/pypi/pypdf/json"):
        with pytest.raises(ValueError, match="https"):
            fm._get(url)


def test_accepts_py2_py3_none_any_wheel(monkeypatch):
    _serve(monkeypatch, _wheel(), filename="cdnfake-1.0-py2.py3-none-any.whl")
    assert fm.resolve("cdnfake")["filename"].endswith("py2.py3-none-any.whl")


def test_typing_extensions_marker_is_inactive_on_python_3_11_and_newer(monkeypatch):
    assert sys.version_info >= (3, 11)
    _serve(monkeypatch, _wheel(), requires=['typing_extensions>=4.0; python_version < "3.11"'])
    assert fm.resolve("cdnfake")["version"] == "1.0"


def test_typing_extensions_marker_applies_below_python_3_11(monkeypatch):
    _serve(monkeypatch, _wheel(), requires=['typing_extensions>=4.0; python_version < "3.11"'])
    env = {"python_version": "3.10", "python_full_version": "3.10.0"}
    with pytest.raises(SystemExit, match="typing_extensions"):
        fm.resolve("cdnfake", env=env)


def test_python_3_9_is_below_3_11_as_a_version_not_as_text():
    env = fm.marker_environment({"python_version": "3.9"})
    assert fm.marker_applies('python_version < "3.11"', env)
    assert not fm.marker_applies('python_version < "3.11"', fm.marker_environment({"python_version": "3.11"}))
    assert not fm.marker_applies('python_version < "3.11"', fm.marker_environment({"python_version": "3.12"}))


def test_extra_or_marker_follows_the_environment(monkeypatch):
    _serve(monkeypatch, _wheel(), requires=['foo>=1; python_version >= "3.11" or extra == "dev"'])
    with pytest.raises(SystemExit, match="依存"):
        fm.resolve("cdnfake")
    _serve(monkeypatch, _wheel(), requires=['foo>=1; python_version < "3.11" or extra == "dev"'])
    assert fm.resolve("cdnfake")["version"] == "1.0"
    assert not fm.marker_applies('extra == "brotli"', fm.marker_environment())


def test_pypdf_requires_dist_sample_has_no_active_dependency_here():
    info = {"requires_dist": [
        'typing_extensions>=4.0; python_version < "3.11"',
        'brotli>=1.2.0; extra == "brotli"',
        'cryptography>3.0; extra == "crypto"',
        'Pillow>=8.0.0; extra == "image"',
    ]}
    assert fm.runtime_requirements(info) == []
    below = fm.runtime_requirements(info, {"python_version": "3.10", "python_full_version": "3.10.0"})
    assert below == ['typing_extensions>=4.0; python_version < "3.11"']


def test_unselected_extra_skips_an_unevaluable_and_clause(monkeypatch):
    """coverage 7.16.2: pre-release comparison AND an extra that was not selected."""
    requirement = 'tomli; python_full_version <= "3.11.0a6" and extra == "toml"'
    marker = requirement.split(";", 1)[1].strip()
    assert not fm.marker_applies(marker)
    assert not fm.marker_applies('extra == "toml" and python_full_version <= "3.11.0a6"')
    assert not fm.marker_applies('(extra == "toml")')
    assert not fm.marker_applies('(python_full_version <= "3.11.0a6" and extra == "toml")')
    info = {"requires_dist": [
        requirement,
        'tomli; (extra == "toml")',
        'typing_extensions>=4.0; python_version < "3.11"',
    ]}
    assert fm.runtime_requirements(info) == []
    selected = fm.runtime_requirements(info, {"extra": "toml"})
    assert requirement in selected
    _serve(monkeypatch, _wheel(), requires=[requirement])
    assert fm.resolve("cdnfake")["version"] == "1.0"
    _serve(monkeypatch, _wheel(), requires=['foo>=1; python_full_version <= "3.11.0a6" or extra == "toml"'])
    with pytest.raises(SystemExit, match="依存"):
        fm.resolve("cdnfake")
    _serve(monkeypatch, _wheel(), requires=["tomli"])
    with pytest.raises(SystemExit, match="依存"):
        fm.resolve("cdnfake")
    _serve(monkeypatch, _wheel(), requires=['foo>=1; python_full_version <= "3.11.0a6"'])
    with pytest.raises(SystemExit, match="依存"):
        fm.resolve("cdnfake")


def test_release_comparison_and_fail_closed_complex_versions(monkeypatch):
    env = fm.marker_environment({"python_version": "3.12"})
    assert fm.marker_applies('python_version == "3.12.0"', env)
    assert fm.marker_applies('python_version ~= "3.12"', fm.marker_environment({"python_version": "3.13"}))
    assert not fm.marker_applies('python_version ~= "3.12.1"', fm.marker_environment({"python_version": "3.13.0"}))
    assert fm.marker_applies('python_version != "abc"', env)
    assert not fm.marker_applies('python_version == "abc"', env)
    assert not fm.marker_applies('python_version < "abc"', env)
    assert fm.marker_applies('"3.11" > python_version', fm.marker_environment({"python_version": "3.10"}))
    assert fm.marker_applies('extra == "Brotli_X"', fm.marker_environment({"extra": "brotli.x"}))
    _serve(monkeypatch, _wheel(), requires=['foo>=1; python_version >= "3.11a1"'])
    with pytest.raises(SystemExit, match="依存"):
        fm.resolve("cdnfake")


@pytest.mark.parametrize("marker,expected", [
    ('python_version >= "3.11a1" and extra == "dev"', False),
    ('extra == "dev" and python_version >= "3.11a1"', False),
    ('python_version >= "3.11a1" or extra == ""', True),
    ('extra == "" or python_version >= "3.11a1"', True),
])
def test_canonical_marker_decisive_branch_is_order_independent(marker, expected):
    assert fm.marker_applies(marker, fm.marker_environment({"extra": ""})) is expected


@pytest.mark.parametrize("marker", [
    'python_version >= "3.11a1" and extra == ""',
    'extra == "" and python_version >= "3.11a1"',
    'python_version >= "3.11a1" or extra == "dev"',
    'extra == "dev" or python_version >= "3.11a1"',
])
def test_canonical_undecidable_marker_keeps_dependency_rejection(monkeypatch, marker):
    _serve(monkeypatch, _wheel(), requires=["foo>=1; " + marker])
    with pytest.raises(SystemExit, match="foo>=1"):
        fm.resolve("cdnfake")
