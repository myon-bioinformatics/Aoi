"""子リポジトリの登録（child-heads.json）と scripts/check_child_heads.py。

ネットワークは使わない。子はローカルの bare リポジトリ（file://）。
"""
import concurrent.futures
import copy
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_child_heads.py"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "vendor"))


import check_child_heads as cch  # noqa: E402
from cli_args import build_env, Command, load_vendored, run_cli, run_command_bytes  # noqa: E402

NAME = "o/child"


@pytest.fixture(autouse=True)
def _git_uses_only_local_fixture_protocol(monkeypatch):
    """Mutating the offline flag must never turn unit tests into network requests."""
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")


def _load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


# --- このリポジトリの登録 -------------------------------------------------------------------

def test_child_heads_shape_and_prefixes_exist():
    heads = cch.validate_heads(_load("child-heads.json"))
    assert heads["ref"] == "main"
    for name, entry in heads["heads"].items():
        prefix = entry["optional"]["subtree_prefix"]
        assert (ROOT / prefix).is_dir(), (name, prefix)


def test_blueprobe_registered_with_exact_ids():
    entry = _load("child-heads.json")["heads"]["myon-bioinformatics/BlueProbe"]
    assert entry["repository_id"] == 1418210841
    assert entry["optional"]["repository_created_at"] == "2026-10-14T01:27:17Z"
    assert entry["optional"]["subtree_prefix"] == "blueprobe"
    assert "mirrored_from_parent" not in entry["optional"]
    assert "sha" not in entry  # 履歴から導く
    assert not set(cch.UNSUPPORTED) & entry["optional"].keys()
    for path in (".github/workflows/ci.yml", ".gitignore", "LICENSE", "pyproject.toml", "uv.lock", "conftest.py", "README.md", "blueprobe.py", "probelib/npb_calendar.py"):
        assert (ROOT / "blueprobe" / path).is_file(), path


def test_pythdragoras_registered_with_exact_ids_and_mirrors():
    entry = _load("child-heads.json")["heads"]["myon-bioinformatics/PythDRagoras"]
    assert entry["repository_id"] == 1423045231
    assert entry["optional"]["subtree_prefix"] == "pythdragoras"
    assert "mirrored_from_parent" not in entry["optional"]  # aoi_paths.py は Aoi 直下だけ。子は写しを持たない
    assert not set(cch.UNSUPPORTED) & entry["optional"].keys()
    for path in (".github/workflows/ci.yml", "pyproject.toml", "uv.lock", "conftest.py", ".gitignore"):
        assert (ROOT / "pythdragoras" / path).is_file(), path  # 純粋な subtree：子のルートのファイルも Aoi に置く


def test_queryu_registered_with_exact_ids():
    entry = _load("child-heads.json")["heads"]["myon-bioinformatics/QueRyu"]
    assert entry["repository_id"] == 1423051557
    assert entry["optional"]["subtree_prefix"] == "queryu"
    assert "mirrored_from_parent" not in entry["optional"]  # aoi_paths.py は Aoi 直下だけ。子は写しを持たない
    assert "sha" not in entry  # 履歴から導く
    for path in (".github/workflows/ci.yml", "pyproject.toml", "uv.lock", "conftest.py", ".gitignore", "queryu.py", "emoji_names.json"):
        assert (ROOT / "queryu" / path).is_file(), path


def test_nagoyaction_registered_with_exact_ids():
    entry = _load("child-heads.json")["heads"]["myon-bioinformatics/NagoyAction"]
    assert entry["repository_id"] == 1423491480
    assert entry["optional"]["subtree_prefix"] == "nagoyaction"
    assert "sha" not in entry  # 履歴から導く
    assert "mirrored_from_parent" not in entry["optional"]  # Aoi の原本を写したファイルはない
    assert not set(cch.UNSUPPORTED) & entry["optional"].keys()
    for path in (".github/workflows/ci.yml", ".gitignore", "LICENSE", "README.md", "nagoyaction.py"):
        assert (ROOT / "nagoyaction" / path).is_file(), path  # 純粋な subtree：子のルートのファイルも Aoi に置く


def test_sakanalytics_registered_with_exact_ids():
    entry = _load("child-heads.json")["heads"]["myon-bioinformatics/SakAnalytics"]
    assert entry["repository_id"] == 1423489570
    assert entry["optional"]["repository_created_at"] == "2026-10-17T15:50:27Z"
    assert entry["optional"]["subtree_prefix"] == "sakanalytics"
    assert "mirrored_from_parent" not in entry["optional"]  # aoi_paths.py は Aoi 直下だけ。子は写しを持たない
    assert not set(cch.UNSUPPORTED) & entry["optional"].keys()
    for path in (".github/workflows/ci.yml", ".gitignore", "pyproject.toml", "uv.lock", "conftest.py", "README.md", "sakanalytics.py"):
        assert (ROOT / "sakanalytics" / path).is_file(), path  # 純粋な subtree：子のルートのファイルも Aoi に置く


def test_dragowing_registered_with_exact_ids():
    entry = _load("child-heads.json")["heads"]["myon-bioinformatics/DRAgoWing"]
    assert entry["repository_id"] == 1423772286
    assert entry["optional"]["repository_created_at"] == "2026-10-17T21:45:31Z"
    assert entry["optional"]["subtree_prefix"] == "dragowing"
    assert "mirrored_from_parent" not in entry["optional"]  # aoi_paths.py は Aoi 直下だけ。子は写しを持たない
    assert "sha" not in entry  # 履歴から導く
    assert not set(cch.UNSUPPORTED) & entry["optional"].keys()
    for path in (".github/workflows/ci.yml", ".gitignore", "LICENSE", "pyproject.toml", "uv.lock", "conftest.py", "README.md", "tests/test_no_sibling_imports.py"):
        assert (ROOT / "dragowing" / path).is_file(), path  # 純粋な subtree：子のルートのファイルも Aoi に置く


def test_offline_cli_passes():
    out = run_cli(SCRIPT, "--offline", "--fail-on-diff", python_options=("-S",))
    assert out.returncode == 0, out.stderr
    report = json.loads(out.stdout)
    assert report["schema"] == "aoi-child-heads-check/1"
    assert [c["repository"] for c in report["children"]] == ["myon-bioinformatics/BlueProbe", "myon-bioinformatics/DRAgoWing", "myon-bioinformatics/NagoyAction", "myon-bioinformatics/PythDRagoras", "myon-bioinformatics/QueRyu", "myon-bioinformatics/SakAnalytics"]
    for row in report["children"]:
        assert set(row["mirrors"].values()) <= {"identical"}, row


# --- ローカルの Git -------------------------------------------------------------------------

def _git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "init.defaultBranch=main",
                           "-c", "commit.gpgsign=false", *args],
                          cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _commit(repo: Path, files: dict) -> str:
    """files: path -> bytes | str | (bytes, 'x')。'x' は実行可能。"""
    if not (repo / ".git").exists():
        repo.mkdir(parents=True, exist_ok=True)
        _git(repo, "init", "-q")
    for path, value in files.items():
        value, _ = value if isinstance(value, tuple) else (value, None)
        target = repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(value.encode() if isinstance(value, str) else value)
    if files:
        _git(repo, "add", "--", *files)
    if executable := [path for path, value in files.items() if isinstance(value, tuple) and value[1] == "x"]:
        _git(repo, "update-index", "--chmod=+x", "--", *executable)
    _git(repo, "commit", "-q", "--allow-empty", "-m", "c")
    return _git(repo, "rev-parse", "HEAD")


def _child(tmp_path, files, name=NAME):
    work = tmp_path / "work" / name
    sha = _commit(work, files)
    bare = tmp_path / "remotes" / f"{name}.git"
    bare.parent.mkdir(parents=True, exist_ok=True)
    _git(tmp_path, "clone", "-q", "--bare", str(work), str(bare))
    return sha


def _url(tmp_path):
    return (tmp_path / "remotes").as_uri() + "/{repository}.git"


def _heads(**optional):
    base = {"subtree_prefix": "sub"}
    base.update(optional)
    return {"schema": "child-heads/1", "ref": "main", "heads": {NAME: {"repository_id": 7, "optional": base}}}


def _parent(tmp_path, files):
    root = tmp_path / "parent"
    _commit(root, files)
    return root


def _run(tmp_path, root, heads, *, network=True):
    return cch.check(root, cch.validate_heads(heads), network=network, url_template=_url(tmp_path))


# --- 形 ----------------------------------------------------------------------------------

@pytest.mark.parametrize(("mutate", "message"), [
    (lambda d: [], 'expected child-heads/1'),
    (lambda d: d.update(schema="x"), 'expected child-heads/1'),
    (lambda d: d.update(extra=1), 'expected child-heads/1'),
    (lambda d: d.update(ref=""), 'child-heads ref must be a nonempty string'),
    (lambda d: d.update(ref="main\x00"), 'child-heads ref must not contain control characters'),
    (lambda d: d.update(ref="a\x1fb"), 'child-heads ref must not contain control characters'),
    (lambda d: d.update(ref="a\x7fb"), 'child-heads ref must not contain control characters'),
    (lambda d: d.update(ref=1), 'child-heads ref must be a nonempty string'),
    (lambda d: d.update(heads={}), 'child heads must be a nonempty object'),
    (lambda d: d.update(heads=[]), 'child heads must be a nonempty object'),
    (lambda d: d["heads"].update({"no-slash": d["heads"][NAME]}), 'expected owner/repository: no-slash'),
    (lambda d: d["heads"][NAME].update(sha="a" * 40), 'o/child: sha is derived from the child history; remove it'),
    (lambda d: d["heads"][NAME].update(sha=1), 'o/child: sha is derived from the child history; remove it'),
    (lambda d: d["heads"].update({NAME: "x"}), 'o/child: entry must be an object'),
    (lambda d: d["heads"][NAME].update(repository_id=0), 'o/child: repository_id must be a positive int'),
    (lambda d: d["heads"][NAME].update(repository_id=True), 'o/child: repository_id must be a positive int'),
    (lambda d: d["heads"][NAME].update(repository_id="7"), 'o/child: repository_id must be a positive int'),
    (lambda d: d["heads"][NAME].pop("optional"), 'o/child: optional must be an object'),
    (lambda d: d["heads"][NAME].update(optional=[]), 'o/child: optional must be an object'),
    (lambda d: d["heads"][NAME]["optional"].pop("subtree_prefix"), 'o/child: optional.subtree_prefix is required'),
    (lambda d: d["heads"][NAME]["optional"].update(subtree_prefix=""), 'o/child: optional.subtree_prefix is required'),
    (lambda d: d["heads"][NAME]["optional"].update(subtree_prefix="/abs"), 'o/child: optional.subtree_prefix is required'),
    (lambda d: d["heads"][NAME]["optional"].update(subtree_prefix="a/../b"), 'o/child: optional.subtree_prefix is required'),
    (lambda d: d["heads"][NAME]["optional"].update(not_in_parent=[]), 'o/child: optional.not_in_parent is not supported (the child is a pure subtree)'),
    (lambda d: d["heads"][NAME]["optional"].update(child_preamble=["README.md"]), 'o/child: optional.child_preamble is not supported (the child is a pure subtree)'),
    (lambda d: d["heads"][NAME]["optional"].update(mirrored_from_parent=[]), 'o/child: optional.mirrored_from_parent must map paths to paths'),
    (lambda d: d["heads"][NAME]["optional"].update(mirrored_from_parent={"a": ""}), 'o/child: optional.mirrored_from_parent must map paths to paths'),
    (lambda d: d["heads"][NAME]["optional"].update(mirrored_from_parent={"": "a"}), 'o/child: optional.mirrored_from_parent must map paths to paths'),
    (lambda d: d["heads"][NAME]["optional"].update(mirrored_from_parent={"a": 1}), 'o/child: optional.mirrored_from_parent must map paths to paths'),
])
def test_validate_heads_rejects(mutate, message):
    doc = _heads()
    out = mutate(doc)
    with pytest.raises(ValueError, match="^" + re.escape(message) + "$"):
        cch.validate_heads(out if isinstance(out, list) else doc)


def test_validate_heads_accepts_repository_id_one():
    doc = _heads()
    doc["heads"][NAME]["repository_id"] = 1
    assert cch.validate_heads(doc) is doc


def test_validate_heads_accepts_full_optional():
    doc = _heads(mirrored_from_parent={"p.py": "p.py"}, other="free")
    assert cch.validate_heads(doc) is doc


def test_validate_heads_ref_allows_space_and_tilde():
    for ref in (" ", "~", "a b", "ref~1"):
        doc = _heads()
        doc["ref"] = ref
        assert cch.validate_heads(doc)["ref"] == ref


VENDOR_CONSUMERS_FILENAME = "vendor-consumers.json"
VENDOR_CONSUMERS_MESSAGE = (
    "vendor-consumers.json is not used between Aoi and subtree children; remove the file"
)


def test_reject_legacy_vendor_consumers_message(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / VENDOR_CONSUMERS_FILENAME).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match=f"^{re.escape(VENDOR_CONSUMERS_MESSAGE)}$"):
        cch._reject_legacy_vendor_consumers(root)


def test_tree_docstring_describes_nul_delimited_ls_tree():
    assert cch._tree.__doc__ == (
        "path -> (mode, object)。-z で NUL 区切り（改行やタブを含むパスもそのまま）。"
    )


def test_tree_uses_nul_records_and_keeps_mode(tmp_path):
    repo = tmp_path / "r"
    files = {"tab\tname": "t", "new\nline": "n", "run.sh": ("echo\n", "x"), "日本.txt": "j", "-run.sh": (b"run", "x"), "nested/b": b"b"}
    with patch.object(sys.modules[__name__], "_git", wraps=_git) as git:
        _commit(repo, files)
        assert git.call_count == 5  # init, add, update-index, commit, rev-parse
    tree = cch._tree(repo, "HEAD")
    assert set(tree) == set(files)
    assert {p for p, (mode, _) in tree.items() if mode == "100755"} == {"run.sh", "-run.sh"}
    assert all(mode == "100644" for p, (mode, _) in tree.items() if p not in {"run.sh", "-run.sh"})
    assert len(tree["run.sh"][1]) == 40


def test_tree_non_utf8_path_is_surrogate_escaped(tmp_path):
    repo = tmp_path / "r"
    _commit(repo, {"a": "a"})
    (repo / os.fsdecode(b"\xff.txt")).write_text("x", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "c")
    assert "\udcff.txt" in cch._tree(repo, "HEAD")


def test_git_error_is_truncated_and_tolerates_bad_bytes(monkeypatch):
    monkeypatch.setattr(cch.subprocess, "run",
                        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, b"", b" " + b"\xff" * 500 + b" "))
    with pytest.raises(RuntimeError) as info:
        cch._git_bytes("a", "b", "c")
    assert str(info.value) == "git a b failed: " + "\ufffd" * 400


def test_git_error_message(tmp_path):
    with pytest.raises(RuntimeError, match="git rev-parse nope failed"):
        cch._git("rev-parse", "nope", cwd=tmp_path)


# --- mirrors（Aoi 内のコピーと原本）------------------------------------------------------------

def test_mirrors_states():
    whole = {"p.py": ("100644", "1"), "sub/p.py": ("100644", "1"), "sub/q.py": ("100644", "2"),
             "q.py": ("100644", "3"), "x.py": ("100755", "4"), "sub/x.py": ("100644", "4"), "m.py": ("100644", "5")}
    got = cch._mirrors(whole, "sub", {"p.py": "p.py", "q.py": "q.py", "x.py": "x.py", "m.py": "m.py",
                                      "n.py": "gone.py"})
    assert got == {"m.py": "copy_missing", "n.py": "original_missing", "p.py": "identical",
                   "q.py": "different", "x.py": "different"}


def test_mirror_drift_fails_offline_and_identical_passes(tmp_path):
    root = _parent(tmp_path, {"p.py": "one", "sub/p.py": "one"})
    heads = _heads(mirrored_from_parent={"p.py": "p.py"})
    report = _run(tmp_path, root, heads, network=False)
    assert report["children"][0]["mirrors"] == {"p.py": "identical"}
    assert not cch.failed(report, fail_on_drift=True, fail_on_diff=True)
    _commit(root, {"p.py": "two"})
    report = _run(tmp_path, root, heads, network=False)
    assert report["children"][0]["mirrors"] == {"p.py": "different"}
    assert cch.failed(report, fail_on_drift=False, fail_on_diff=False)


# --- drift / diff ------------------------------------------------------------------------

def test_identical_pure_subtree_with_mirror(tmp_path):
    sha = _child(tmp_path, {"a.py": "a", "README.md": "r", "p.py": "p", "pyproject.toml": "c",
                            ".github/x.yml": "w", "run.sh": ("x", "x")})
    root = _parent(tmp_path, {"p.py": "p", "sub/a.py": "a", "sub/README.md": "r", "sub/p.py": "p",
                              "sub/pyproject.toml": "c", "sub/.github/x.yml": "w", "sub/run.sh": ("x", "x")})
    heads = _heads(mirrored_from_parent={"p.py": "p.py"})
    row = _run(tmp_path, root, heads)["children"][0]
    assert row["live_sha"] == sha and row["drift"] is False and row["identical"] is True
    assert "error" not in row
    assert row["diff"] == {"only_in_parent": [], "only_in_child": [], "different": []}


def test_diff_categories_and_mode(tmp_path):
    sha = _child(tmp_path, {"same": "s", "blob": "child", "mode": ("m", "x"), "child_only": "c"})
    _commit(tmp_path / "work" / NAME, {"later": "l"})
    _git(tmp_path / "work" / NAME, "push", "-q", str(tmp_path / "remotes" / f"{NAME}.git"), "HEAD:main")
    root = _parent(tmp_path, {"sub/same": "s", "sub/blob": "parent", "sub/mode": "m", "sub/parent_only": "p"})
    report = _run(tmp_path, root, _heads())
    row = report["children"][0]
    assert row["drift"] is False and row["live_sha"] != sha and row["synced_sha"] is None  # 追いつく状態がなければ drift ではなく diff
    assert row["diff"] == {"only_in_parent": ["parent_only"], "only_in_child": ["child_only", "later"],
                           "different": ["blob", "mode"]}
    assert row["identical"] is False
    assert {k: row[k] for k in ("repository", "prefix")} == {"repository": NAME, "prefix": "sub"}
    assert not cch.failed(report, fail_on_drift=False, fail_on_diff=False)
    assert not cch.failed(report, fail_on_drift=True, fail_on_diff=False)
    assert cch.failed(report, fail_on_drift=False, fail_on_diff=True)


def test_synced_sha_is_newest_matching_state_while_child_is_ahead(tmp_path):
    first = _child(tmp_path, {"a": "1"})
    work = tmp_path / "work" / NAME
    _commit(work, {"a": "2"})
    _git(work, "push", "-q", str(tmp_path / "remotes" / f"{NAME}.git"), "HEAD:main")
    root = _parent(tmp_path, {"sub/a": "1"})  # Aoi は一つ前の状態に追いついている
    report = _run(tmp_path, root, _heads())
    row = report["children"][0]
    assert row["synced_sha"] == first and row["live_sha"] != first
    assert row["drift"] is True and row["identical"] is True
    assert row["diff"] == {"only_in_parent": [], "only_in_child": [], "different": []}
    assert cch.failed(report, fail_on_drift=True, fail_on_diff=False)  # drift だけが失敗の理由
    assert not cch.failed(report, fail_on_drift=False, fail_on_diff=True)
    assert not cch.failed(report, fail_on_drift=False, fail_on_diff=False)


def test_synced_sha_ignores_states_that_are_not_on_the_first_parent_line(tmp_path):
    base = _child(tmp_path, {"a": "1"})
    work = tmp_path / "work" / NAME
    _git(work, "checkout", "-q", "-b", "topic")
    topic = _commit(work, {"a": "side"})
    _git(work, "checkout", "-q", "main")
    _commit(work, {"b": "2"})
    _git(work, "merge", "-q", "--no-ff", "-m", "m", "topic")
    _git(work, "push", "-q", str(tmp_path / "remotes" / f"{NAME}.git"), "HEAD:main")
    # 側枝の途中状態（a=side だけ）と同じ tree は、main の状態ではないので同期済みとは見ない
    root = _parent(tmp_path, {"sub/a": "side"})
    row = _run(tmp_path, root, _heads())["children"][0]
    assert topic != base and row["synced_sha"] is None and row["identical"] is False


def test_print_synced_prints_only_the_sha(tmp_path, capsys):
    sha = _child(tmp_path, {"a": "a"})
    root = _write_root(tmp_path, _heads(), files={"sub/a": "a"})
    rc, out, err = _main(capsys, "--root", root, "--url-template", _url(tmp_path), "--print-synced", NAME)
    assert (rc, out.strip(), err) == (0, sha, "")


def test_print_synced_failure_messages(tmp_path, capsys):
    _child(tmp_path, {"a": "a"})
    root = _write_root(tmp_path, _heads(), files={"sub/a": "a"})
    rc, out, err = _main(capsys, "--root", root, "--url-template", _url(tmp_path), "--print-synced", "o/other")
    assert (rc, out, err) == (1, "", "check-child-heads: no synced sha for o/other: no matching tree\n")
    changed = _write_root(tmp_path / "x", _heads(), files={"sub/a": "changed"})
    rc, out, err = _main(capsys, "--root", changed, "--url-template", _url(tmp_path), "--print-synced", NAME)
    assert (rc, out, err) == (1, "", f"check-child-heads: no synced sha for {NAME}: no matching tree\n")
    heads = _heads()
    heads["heads"]["o/gone"] = {"repository_id": 8, "optional": {"subtree_prefix": "sub"}}
    gone = _write_root(tmp_path / "y", heads, files={"sub/a": "a"})
    rc, out, err = _main(capsys, "--root", gone, "--url-template", _url(tmp_path), "--print-synced", "o/gone")
    assert rc == 1 and out == "" and err.startswith("check-child-heads: no synced sha for o/gone: fetch_failed: ")


def test_missing_ref_is_a_per_child_error(tmp_path):
    _child(tmp_path, {"a": "a"})
    root = _parent(tmp_path, {"sub/a": "a"})
    heads = _heads()
    heads["ref"] = "gone"
    report = _run(tmp_path, root, heads)
    row = report["children"][0]
    assert row["live_sha"] is None and row["error"] == "fetch_failed: ref gone not found"
    assert cch.failed(report, fail_on_drift=False, fail_on_diff=False)


def test_prefix_not_found_and_missing_repository_continue_per_child(tmp_path):
    _child(tmp_path, {"a": "a"}, name="o/good")
    root = _parent(tmp_path, {"sub/a": "a", "other/a": "a"})
    heads = _heads()
    heads["heads"]["o/good"] = heads["heads"].pop(NAME)
    heads["heads"]["o/missing"] = {"repository_id": 8, "optional": {"subtree_prefix": "other"}}
    heads["heads"]["o/noprefix"] = {"repository_id": 9, "optional": {"subtree_prefix": "nope"}}
    report = _run(tmp_path, root, heads)
    rows = {r["repository"]: r for r in report["children"]}
    assert list(rows) == ["o/good", "o/missing", "o/noprefix"]
    assert rows["o/good"]["identical"] is True and "error" not in rows["o/good"]
    assert rows["o/missing"]["error"].startswith("fetch_failed: git ls-remote")
    assert rows["o/noprefix"]["error"].startswith("fetch_failed")
    assert cch.failed(report, fail_on_drift=False, fail_on_diff=False)
    with patch.object(cch, "_git_bytes", wraps=cch._git_bytes) as git:
        offline = _run(tmp_path, root, heads, network=False)
    assert [call.args for call in git.call_args_list] == [("rev-parse", "HEAD"), ("ls-tree", "-r", "-z", "HEAD")]
    assert {r["repository"]: r.get("error") for r in offline["children"]} == {
        "o/good": None, "o/missing": None, "o/noprefix": "prefix_not_found"}


def test_timeout_is_per_child_error(tmp_path, monkeypatch):
    root = _parent(tmp_path, {"sub/a": "a"})
    real = cch._git_bytes

    def fake(*args, **kwargs):
        if args[0] == "ls-remote":
            raise subprocess.TimeoutExpired(["git"], kwargs["timeout"])
        return real(*args, **kwargs)

    monkeypatch.setattr(cch, "_git_bytes", fake)
    row = _run(tmp_path, root, _heads())["children"][0]
    assert row["error"].startswith("fetch_failed: Command '['git']' timed out after 120")


def test_fetch_timeout_value_is_passed(monkeypatch):
    seen = {}

    def fake_run(cmd, **kwargs):
        seen.update(kwargs)
        return subprocess.CompletedProcess(cmd, 0, b"ok", b"")

    monkeypatch.setattr(cch.subprocess, "run", fake_run)
    assert cch._git("status") == "ok"
    assert seen["timeout"] == 300 and seen["capture_output"] is True and seen["cwd"] is None
    seen.clear()
    assert cch._git_bytes("status") == b"ok"
    assert seen["timeout"] == 300


def test_default_url_is_github():
    assert cch.URL_TEMPLATE.format(repository="o/c") == "https://github.com/o/c.git"


# --- CLI ---------------------------------------------------------------------------------

def _write_root(tmp_path, heads, files=None, *, legacy_vendor=False):
    root = tmp_path / "cli"
    payload = {"child-heads.json": json.dumps(heads)}
    if legacy_vendor:
        payload[VENDOR_CONSUMERS_FILENAME] = '{"schema":"vendor-consumers/1","consumers":[]}'
    payload.update(files or {"sub/a": "a"})
    _commit(root, payload)
    return root


def _main(capsys, *argv):
    rc = cch.main([str(a) for a in argv])
    out = capsys.readouterr()
    return rc, out.out, out.err


def test_main_ok_and_flags(tmp_path, capsys):
    _child(tmp_path, {"a": "a"})
    root = _write_root(tmp_path, _heads())
    rc, out, err = _main(capsys, "--root", root, "--url-template", _url(tmp_path), "--fail-on-drift", "--fail-on-diff")
    assert rc == 0 and err == ""
    report = json.loads(out)
    assert report["parent"] == _git(root, "rev-parse", "HEAD")
    assert report["children"][0]["identical"] is True


def test_main_output_is_indented_utf8(tmp_path, capsys):
    _child(tmp_path, {"a": "a", "日本.md": "x"})
    root = _write_root(tmp_path, _heads())
    rc, out, _ = _main(capsys, "--root", root, "--url-template", _url(tmp_path))
    assert rc == 0 and out.startswith('{\n  "schema": ') and '"日本.md"' in out


def test_main_returns_1_on_diff_only_with_flag(tmp_path, capsys):
    _child(tmp_path, {"a": "b"})
    root = _write_root(tmp_path, _heads())
    assert _main(capsys, "--root", root, "--url-template", _url(tmp_path))[0] == 0
    assert _main(capsys, "--root", root, "--url-template", _url(tmp_path), "--fail-on-diff")[0] == 1
    assert _main(capsys, "--root", root, "--url-template", _url(tmp_path), "--fail-on-drift")[0] == 0


def test_main_rejects_legacy_vendor_consumers(tmp_path, capsys):
    _child(tmp_path, {"a": "a"})
    root = _write_root(tmp_path, _heads(), files={"sub/a": "a"})
    (root / VENDOR_CONSUMERS_FILENAME).write_text('{"schema":"vendor-consumers/1"}', encoding="utf-8")
    rc, out, err = _main(capsys, "--root", root, "--url-template", _url(tmp_path))
    assert rc == 2 and out == ""
    assert VENDOR_CONSUMERS_MESSAGE in err


def test_main_custom_heads_file(tmp_path, capsys):
    root = tmp_path / "cli"
    _commit(root, {"h.json": json.dumps(_heads()), "sub/a": "a"})
    rc, out, _ = _main(capsys, "--root", root, "--heads", "h.json", "--offline")
    assert rc == 0 and json.loads(out)["children"][0]["mirrors"] == {}


@pytest.mark.parametrize("case", ["missing", "badjson", "shape", "legacy", "norepo"])
def test_main_errors_return_2(tmp_path, capsys, case):
    if case == "norepo":
        root = tmp_path / "plain"
        root.mkdir()
        (root / "child-heads.json").write_text(json.dumps(_heads()), encoding="utf-8")
    else:
        root = _write_root(tmp_path, _heads())
    if case == "missing":
        (root / "child-heads.json").unlink()
    if case == "badjson":
        (root / "child-heads.json").write_text("{", encoding="utf-8")
    if case == "shape":
        (root / "child-heads.json").write_text("{}", encoding="utf-8")
    if case == "legacy":
        (root / VENDOR_CONSUMERS_FILENAME).write_text("{}", encoding="utf-8")
    rc, out, err = _main(capsys, "--root", root, "--offline")
    assert rc == 2 and out == "" and re.fullmatch(r"check-child-heads: [^_].*\n", err, re.S)


def test_script_entry_point(tmp_path, monkeypatch, capsys):
    root = _write_root(tmp_path, _heads())
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "--root", str(root), "--offline"])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert exit_info.value.code == 0
    assert json.loads(capsys.readouterr().out)["schema"] == "aoi-child-heads-check/1"


def test_default_root_is_repository():
    out = run_cli(SCRIPT, "--help", python_options=("-S",))
    assert out.returncode == 0, out.stderr
    assert out.stdout.startswith("usage:") and cch.__doc__.splitlines()[0] in out.stdout
    assert "形と Aoi 側だけ確かめる（GitHub に取りに行かない）" in out.stdout
    assert "子の URL。{repository} を owner/repository にする" in out.stdout
    flat = " ".join(out.stdout.split())  # argparse は空白で折り返すので、空白をそろえて比べる
    assert "--print-synced OWNER/REPO" in flat
    assert "その子の synced_sha（Aoi の prefix と同じ tree の最新コミット）だけを出す" in flat


def test_check_does_not_mutate_inputs(tmp_path):
    root = _parent(tmp_path, {"sub/a": "a"})
    heads = _heads()
    before = copy.deepcopy(heads)
    _run(tmp_path, root, heads, network=False)
    assert heads == before


# --- coverage / mutation (targets scripts/check_child_heads.py) ---------------------------

_COVERAGE_TEST_FILTER = (
    "not test_mutations_all_killed and not test_check_child_heads_line_and_branch_coverage "
    "and not test_mutation_kind_labels_match_sites"
)

_COPY_IGNORE = shutil.ignore_patterns(".venv", "__pycache__", "actionlint")

def _materialize_mutant_repo(tmp_path: Path, mutant_source: str) -> Path:
    repo = tmp_path / "aoi"
    shutil.copytree(ROOT, repo, ignore=_COPY_IGNORE)
    script = repo / "scripts" / "check_child_heads.py"
    script.write_text(mutant_source, encoding="utf-8")
    return repo


def _run_registry_tests_in_repo(repo_root: Path, *, stop_on_kill: bool = False,
                                coverage_file: Path | None = None) -> int:
    if coverage_file is not None and stop_on_kill:
        raise ValueError("coverage requires the exhaustive control")
    test_file = repo_root / "tests" / "test_child_registry.py"
    env = build_env({"PYTHONPATH": str(repo_root / "scripts"), "PYTHONDONTWRITEBYTECODE": "1",
                     "GIT_ALLOW_PROTOCOL": "file"})
    # A killed mutant needs one failing assertion, not the rest of the suite.
    # The original control and coverage run remain exhaustive.
    prefix = (sys.executable,)
    if coverage_file is not None:
        env["COVERAGE_FILE"] = str(coverage_file)
        prefix += ("-m", "coverage", "run", "--branch", "--source=check_child_heads")
    command = Command((*prefix, "-m", "pytest", "-q", str(test_file), "-k", _COVERAGE_TEST_FILTER))
    # Only a complete pytest exit is evidence; timeouts and output overflow are
    # execution errors, never killed mutants. The canonical runner owns the cap.
    proc = run_command_bytes(
        command.flag("--maxfail=1", stop_on_kill), cwd=repo_root, env=env,
        stdin=b"", timeout=120, max_output_bytes=1024 * 1024,
        allowed_codes=(0, 1, 2, 3, 4, 5),
    )
    if coverage_file is not None and proc.returncode != 0:
        raise AssertionError(proc.stdout.decode(errors="replace") + proc.stderr.decode(errors="replace"))
    return proc.returncode


def test_registry_runner_stops_only_mutants_and_preserves_exit_codes(tmp_path, monkeypatch):
    for rc in range(6):
        calls = []
        def run(command, **kwargs):
            calls.append((command.argv, kwargs))
            return subprocess.CompletedProcess(command.argv, rc, b"", b"")
        monkeypatch.setattr(sys.modules[__name__], "run_command_bytes", run)
        assert _run_registry_tests_in_repo(tmp_path) == rc
        assert _run_registry_tests_in_repo(tmp_path, stop_on_kill=True) == rc
        control, mutant = calls
        assert mutant[0] == control[0] + ("--maxfail=1",)
        assert mutant[1] == control[1]
        assert "-k" in control[0] and _COVERAGE_TEST_FILTER in control[0]
        assert control[1]["env"]["PYTHONDONTWRITEBYTECODE"] == "1"
        assert control[1]["env"]["GIT_ALLOW_PROTOCOL"] == "file"
        assert control[1]["timeout"] == 120
        assert control[1]["max_output_bytes"] == 1024 * 1024
        assert control[1]["stdin"] == b""
        assert control[1]["allowed_codes"] == (0, 1, 2, 3, 4, 5)

    coverage_file = tmp_path / "coverage.dat"
    calls = []

    def control(command, **kwargs):
        calls.append((command.argv, kwargs))
        return subprocess.CompletedProcess(command.argv, 0, b"", b"")

    monkeypatch.setattr(sys.modules[__name__], "run_command_bytes", control)
    assert _run_registry_tests_in_repo(tmp_path, coverage_file=coverage_file) == 0
    argv, options = calls[0]
    assert argv == (sys.executable, "-m", "coverage", "run", "--branch",
                    "--source=check_child_heads", "-m", "pytest", "-q",
                    str(tmp_path / "tests/test_child_registry.py"), "-k", _COVERAGE_TEST_FILTER)
    assert options["env"]["COVERAGE_FILE"] == str(coverage_file)
    assert options["env"]["GIT_ALLOW_PROTOCOL"] == "file"
    with pytest.raises(ValueError, match="exhaustive control"):
        _run_registry_tests_in_repo(tmp_path, stop_on_kill=True, coverage_file=coverage_file)
    assert len(calls) == 1

    def failed_control(command, **kwargs):
        return subprocess.CompletedProcess(command.argv, 1, b"control failed", b"")
    monkeypatch.setattr(sys.modules[__name__], "run_command_bytes", failed_control)
    with pytest.raises(AssertionError, match="control failed"):
        _run_registry_tests_in_repo(tmp_path, coverage_file=coverage_file)

    # Preserve the canonical execution error instead of converting it to exit 1.
    for error in (subprocess.TimeoutExpired(("pytest",), 120),
                  subprocess.SubprocessError("command exceeded the output byte limit")):
        def fail(command, **kwargs):
            raise error
        monkeypatch.setattr(sys.modules[__name__], "run_command_bytes", fail)
        for stop_on_kill in (False, True):
            with pytest.raises(type(error)) as caught:
                _run_registry_tests_in_repo(tmp_path, stop_on_kill=stop_on_kill)
            assert caught.value is error


@contextmanager
def _registry_case_repo(tmp_path: Path, source: str):
    # Keep the full repository fixture only for the control or worker's lifetime.
    with tempfile.TemporaryDirectory(prefix="registry-case-", dir=tmp_path) as staging:
        yield _materialize_mutant_repo(Path(staging), source)


def test_registry_runner_removes_each_case_copy(tmp_path, monkeypatch):
    source_repo = tmp_path / "source"
    (source_repo / "scripts").mkdir(parents=True)
    (source_repo / "scripts" / "check_child_heads.py").write_text("original", encoding="utf-8")
    (source_repo / "research").mkdir()
    (source_repo / "research" / "sentinel.txt").write_text("preserved", encoding="utf-8")
    (source_repo / ".venv").mkdir()
    (source_repo / ".venv" / "junk").write_text("j", encoding="utf-8")
    staging = tmp_path / "staging"
    staging.mkdir()
    monkeypatch.setattr(sys.modules[__name__], "ROOT", source_repo)
    copies = []

    def run(repo):
        assert all(not previous.exists() for previous in copies)
        copies.append(repo)
        assert (repo / "scripts" / "check_child_heads.py").read_text(encoding="utf-8") == "mutant"
        assert (repo / "research" / "sentinel.txt").read_text(encoding="utf-8") == "preserved"
        assert not (repo / ".venv").exists()
        if outcome == "raise":
            raise RuntimeError("subprocess failed")
        return outcome

    monkeypatch.setattr(sys.modules[__name__], "_run_registry_tests_in_repo", run)
    for outcome in (0, 1, 2, "raise"):
        try:
            with _registry_case_repo(staging, "mutant") as repo:
                rc = _run_registry_tests_in_repo(repo)
        except RuntimeError as exc:
            assert outcome == "raise" and str(exc) == "subprocess failed"
        else:
            assert outcome != "raise", "subprocess error must propagate"
            assert rc == outcome
        assert not any(staging.iterdir())
    assert len(copies) == 4
    assert (source_repo / "scripts" / "check_child_heads.py").read_text(encoding="utf-8") == "original"
    assert (source_repo / "research" / "sentinel.txt").read_text(encoding="utf-8") == "preserved"


def test_registry_runner_removes_partial_copy(tmp_path, monkeypatch):
    def fail_copy(source, destination, **kwargs):
        destination.mkdir()
        (destination / "partial").write_text("partial", encoding="utf-8")
        raise OSError("copy failed")

    monkeypatch.setattr(shutil, "copytree", fail_copy)
    try:
        with _registry_case_repo(tmp_path, "mutant"):
            pytest.fail("partial copy must not enter the context")
    except OSError as exc:
        assert str(exc) == "copy failed"
    else:
        raise AssertionError("copy error must propagate")
    assert not any(tmp_path.iterdir())


def _coverage_accounting(tmp_path: Path, source: str) -> dict:
    import coverage

    cov_path = tmp_path / "coverage.dat"
    json_path = tmp_path / "coverage.json"
    # The exhaustive clean-copy run is both the mutation control and coverage
    # measurement. The same suite, environment and source are used for both.
    with _registry_case_repo(tmp_path, source) as repo:
        assert _run_registry_tests_in_repo(repo, coverage_file=cov_path) == 0
        cov = coverage.Coverage(data_file=str(cov_path))
        cov.load()
        target = (repo / "scripts/check_child_heads.py").resolve()
        measured, = (p for p in cov.get_data().measured_files() if Path(p).resolve() == target)
        _fn, statements, missing, excluded, _missing_translate = cov.analysis2(measured)
        statements_set = set(statements)
        missing_set = set(missing)
        excluded_set = set(excluded)
        covered_set = statements_set - missing_set
        universe = statements_set | excluded_set
        unreachable_set = excluded_set
        uncovered_set = missing_set
        assert universe == covered_set | unreachable_set | uncovered_set
        assert not (covered_set & unreachable_set)
        assert not (covered_set & uncovered_set)
        assert not (unreachable_set & uncovered_set)
        cov.json_report(outfile=str(json_path), include=[str(target)])
        files = json.loads(json_path.read_text(encoding="utf-8"))["files"]
        assert len(files) == 1
        summary = next(iter(files.values()))["summary"]
        assert summary["missing_lines"] == 0
        assert summary["missing_branches"] == 0
        assert summary["num_partial_branches"] == 0
        return {
            "total": len(universe),
            "covered": len(covered_set),
            "unreachable": len(unreachable_set),
            "uncovered": len(uncovered_set),
            "statements": summary["num_statements"],
            "branches": summary["num_branches"],
            "covered_branches": summary["covered_branches"],
            "missing_branches": summary["missing_branches"],
            "partial_branches": summary["num_partial_branches"],
        }


@pytest.fixture(scope="module")
def registry_baseline(tmp_path_factory, mutation_catalog):
    return _coverage_accounting(tmp_path_factory.mktemp("registry-baseline"), mutation_catalog[0])


def test_check_child_heads_line_and_branch_coverage(registry_baseline):
    report = registry_baseline
    assert report["uncovered"] == 0
    assert report["covered"] + report["unreachable"] + report["uncovered"] == report["total"]
    assert report["missing_branches"] == 0
    assert report["partial_branches"] == 0


@pytest.fixture(scope="module")
def mutation_catalog():
    # The provider owns generation; Aoi owns the full registry execution contract.
    source = SCRIPT.read_text(encoding="utf-8")
    xp = load_vendored("aoi_registry_xprobe", ROOT / "vendor/xprobe.py")
    result = xp.python_ast_mutation_catalog(source)
    mutants = [(row["name"], row["source"], row["index"]) for row in result["mutants"]]
    # The registry must have actual candidates even in the cheap follow-main gate.
    assert mutants, "no mutants generated"
    assert len(mutants) + result["equivalent"] == len(result["kinds"])
    return source, result["kinds"], mutants, result["equivalent"]


def test_mutation_kind_labels_match_sites(mutation_catalog):
    _source, kinds, mutants, _equivalent = mutation_catalog
    for name, _mutant, index in mutants:
        kind, suffix = name.rsplit("-", 1)
        assert int(suffix) == index
        assert kind == kinds[index], (name, kinds[index], index)


def test_mutations_all_killed(tmp_path, mutation_catalog, registry_baseline):
    source, _kinds, mutants, _equivalent = mutation_catalog
    assert registry_baseline["uncovered"] == 0, "unmutated copy must pass the mutation test suite"
    generated = len(mutants)
    killed = 0
    survived = []
    workers = min(4, os.cpu_count() or 1, generated)

    def run_batch(batch):
        results = []
        with _registry_case_repo(tmp_path, source) as repo:
            script = repo / "scripts" / "check_child_heads.py"
            for name, mutant_source, _site in batch:
                script.write_text(mutant_source, encoding="utf-8")
                results.append((name, _run_registry_tests_in_repo(repo, stop_on_kill=True)))
        return results

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        batches = pool.map(run_batch, (mutants[i::workers] for i in range(workers)))
        results = [result for batch in batches for result in batch]
    for name, rc in results:
        if rc == 0:
            survived.append(name)
        elif rc == 1:
            killed += 1
        else:
            pytest.fail(f"mutant {name}: pytest exit code {rc}\n")
    assert killed == generated
    assert not survived, f"survived ({len(survived)}): {survived}"


def test_git_runs_non_interactively(monkeypatch):
    """fetch-guard: ls-remote/fetch of child repositories never wait for a prompt."""
    seen = {}

    def fake_run(argv, **kwargs):
        seen.update(kwargs)
        return subprocess.CompletedProcess(argv, 0, b"", b"")
    monkeypatch.setattr(cch.subprocess, "run", fake_run)
    for name in ("GIT_TERMINAL_PROMPT", "GCM_INTERACTIVE", "GIT_SSH_COMMAND"):
        monkeypatch.delenv(name, raising=False)  # the guard, not the caller's environment, must set them
    cch._git_bytes("ls-remote", "https://example.invalid/x.git")
    env = seen["env"]
    assert (env["GIT_TERMINAL_PROMPT"], env["GCM_INTERACTIVE"], env["GIT_SSH_COMMAND"]) == (
        "0", "never", "ssh -o BatchMode=yes")
    assert seen["timeout"] == 300 and seen["stdin"] is subprocess.DEVNULL
    monkeypatch.setenv("GIT_SSH_COMMAND", "ssh -i key")
    cch._git_bytes("ls-remote", "x")
    assert seen["env"]["GIT_SSH_COMMAND"] == "ssh -i key"  # a user's own SSH command is kept
