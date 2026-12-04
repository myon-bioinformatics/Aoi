"""SHA 解決、uses: のピン、シャード、seed 付き入力の差し替え。ネットワークはモックする。

末尾は任意の self-test 環境（tools/localci-env, docs/nano-localci-tests.md）が Aoi の研究用依存から独立していることの確認。
"""

import hashlib, io, json, os, random, subprocess, sys, tarfile, tomllib, urllib.error
from pathlib import Path

import pytest

import nagoyaction as localci  # 旧 localci.py（nagoyaction.py の localci の節）


ROOT = Path(__file__).resolve().parents[1]
SHA_A = "a" * 40
SHA_B = "b" * 40
SHA_C = "c" * 40


@pytest.fixture(autouse=True)
def _reset_localci_rng():
    # localci 自身が pytest を子プロセスで走らせるときは、プラグインの seed を消さない。
    if os.environ.get("LOCALCI_INPUT_LOG"):
        yield
        return
    localci._active_rng = None
    localci._substitutions.clear()
    yield
    localci._active_rng = None
    localci._substitutions.clear()


class Proc:
    def __init__(self, rc=0, stdout="", stderr=""):
        self.returncode = rc
        self.stdout = stdout
        self.stderr = stderr


class Body:
    def __init__(self, payload):
        self.data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()

    def read(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class Opener:
    def __init__(self, routes):
        self.routes = routes
        self.urls = []

    def __call__(self, req, timeout=60):
        self.urls.append(req.full_url)
        if req.full_url not in self.routes:
            raise AssertionError(req.full_url)
        item = self.routes[req.full_url]
        if isinstance(item, Exception):
            raise item
        return Body(item)


def http_error(url, code):
    return urllib.error.HTTPError(url, code, "missing", hdrs=None, fp=io.BytesIO(b""))


def listing(ref, sha):
    return f"{sha}\t{ref}\n"


def test_shards_cover_each_check_once_and_stay_balanced():
    items = [f"c{i}" for i in range(10)]
    shards = localci.split_shards(items, 3, seed=11)
    assert [len(s) for s in shards] == [4, 3, 3]
    flat = [item for shard in shards for item in shard]
    assert sorted(flat) == items
    assert len(flat) == len(set(flat))
    again = localci.split_shards(items, 3, seed=11)
    assert shards == again
    assert localci.split_shards(items, 3, seed=12) != shards


def test_empty_shards_when_repeat_exceeds_checks():
    shards = localci.split_shards(["only"], 3, seed=1)
    assert sum(len(s) for s in shards) == 1
    assert len(shards) == 3
    assert localci.shard_for_round(["only"], 3, 1, 1) == shards[0]


def test_round_seed_is_stable_and_distinct():
    assert localci.mix_seed(7, "round", 1) == localci.mix_seed(7, "round", 1)
    assert localci.mix_seed(7, "round", 1) != localci.mix_seed(7, "round", 2)
    assert localci.mix_seed(7, "round", 1) != localci.mix_seed(8, "round", 1)


def test_substitute_keeps_the_fixed_value_until_a_round_seed_is_active():
    def draw(rng):
        return rng.randrange(10**9)

    # プラグインがセッションの seed を入れていても、明示的に外した状態を検査する。
    previous = localci._active_rng
    localci._active_rng = None
    try:
        assert localci.substitute("n", 1, draw) == 1
        with localci.use_seed(5):
            first = localci.substitute("n", 1, draw)
        with localci.use_seed(5):
            second = localci.substitute("n", 1, draw)
        with localci.use_seed(6):
            third = localci.substitute("n", 1, draw)
        assert first == second and first != 1 and first != third
        assert localci.substitute("n", 1, draw) == 1
    finally:
        localci._active_rng = previous


def test_sha_shape_survives_substitution():
    value = localci.substitute("sha", "ab" * 20, lambda rng: f"{rng.getrandbits(160):040x}")
    assert localci.SHA_RE.fullmatch(str(value))


def test_fail_fast_reports_round_shard_and_seed():
    checks = [localci.Check(name, "resolve", name) for name in ("a", "b", "c")]
    shards = [[checks[0]], [checks[1]], [checks[2]]]
    lines = []

    def execute(check, seed):
        del seed
        if check.id == "b":
            return localci.Outcome("fail", "boom", [])
        return localci.Outcome("pass", "ok", [])

    report = localci.run_plan(shards=shards, master_seed=5, execute=execute, keep_going=False, emit=lines.append)
    text = "\n".join(lines)
    assert report.stopped and report.passed_rounds == 1
    assert [r.number for r in report.rounds] == [1, 2]
    assert report.rounds[1].failed_check == "b"
    assert report.rounds[1].shard == ["b"]
    assert f"seed={report.rounds[1].seed}" in text
    assert "master=5" in text
    assert "confidence: 1/3 rounds passed, 2/3 completed; stopped" in text


def test_keep_going_finishes_every_round():
    checks = [localci.Check(name, "resolve", name) for name in ("a", "b")]
    shards = [[checks[0]], [checks[1]]]

    def execute(check, seed):
        del seed
        return localci.Outcome("fail" if check.id == "a" else "pass", check.id, [])

    report = localci.run_plan(shards=shards, master_seed=1, execute=execute, keep_going=True, emit=lambda _line: None)
    assert not report.stopped
    assert [r.passed for r in report.rounds] == [False, True]
    assert report.passed_rounds == 1


def test_parse_uses_skips_local_docker_and_comments():
    text = """
jobs:
  a:
    uses: myon-bioinformatics/myon-bioinformatics/.github/workflows/reusable-actionlint.yml@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
    steps:
      - uses: actions/checkout@v7
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - uses: ./local
      - uses: docker://alpine:3
      # uses: actions/not-really@v1
      - uses: "actions/setup-python@5fda3b95a4ea91299a34e894583c3862153e4b97"
"""
    found = localci.parse_uses(text)
    assert [item["raw"] for item in found] == [
        "myon-bioinformatics/myon-bioinformatics/.github/workflows/reusable-actionlint.yml@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "actions/checkout@v7",
        "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
        "actions/setup-python@5fda3b95a4ea91299a34e894583c3862153e4b97",
    ]
    assert found[2]["repo"] == "actions/checkout"
    assert found[2]["ref"] == "3d3c42e5aac5ba805825da76410c181273ba90b1"
    assert found[0]["repo"] == "myon-bioinformatics/myon-bioinformatics"


def test_classify_pin():
    latest = ("v1.2.3", SHA_B)
    assert localci.classify_pin(SHA_B, latest) == "match"
    assert localci.classify_pin(SHA_A, latest) == "outdated"
    assert localci.classify_pin("v1", latest, "actions/checkout") == "major"
    assert localci.classify_pin("v7", latest, "actions/upload-artifact") == "major"
    assert localci.classify_pin("v8", latest, "actions/download-artifact") == "major"
    assert localci.classify_pin("v6", latest, "actions/cache") == "major"
    assert localci.classify_pin("v7.0.1", latest, "actions/checkout") == "unpinned"
    assert localci.classify_pin("v7", latest, "actions/setup-python") == "unpinned"
    assert localci.classify_pin("v7", latest, "actions/setup-node") == "unpinned"
    assert localci.classify_pin("v10", latest, "astral-sh/setup-uv") == "unpinned"
    assert localci.classify_pin("v1", latest, "example/widget") == "unpinned"
    assert localci.classify_pin("v1", latest, "myon-bioinformatics/myon-bioinformatics") == "unpinned"
    assert localci.classify_pin("main", latest, "myon-bioinformatics/myon-bioinformatics") == "main"   # 🔁 own: follows main
    assert localci.classify_pin("main", latest, "example/widget") == "unpinned"
    assert not localci.pin_fails("main", True)
    assert localci.classify_pin(SHA_A, None) == "no-release"
    assert localci.classify_pin("v1", None, "actions/checkout") == "major"
    assert localci.classify_pin("v1", None, "actions/setup-python") == "unpinned"
    assert localci.pin_fails("outdated", strict=False) is False
    assert localci.pin_fails("outdated", strict=True) is True
    assert localci.pin_fails("unpinned", strict=False) is False
    assert localci.pin_fails("unpinned", strict=True) is True
    assert localci.pin_fails("major", strict=True) is False
    assert localci.pin_fails("no-release", strict=True) is False


def test_pin_check_reports_outdated_unless_strict_and_rejects_a_random_probe():
    release = {"tag_name": "v7.0.1"}
    repos = (
        "actions/checkout",
        "actions/upload-artifact",
        "actions/download-artifact",
        "actions/cache",
        "actions/setup-python",
        "actions/setup-node",
        "astral-sh/setup-uv",
    )
    opener = Opener({f"https://api.github.com/repos/{repo}/releases/latest": release for repo in repos})

    def runner(argv, **kwargs):
        assert argv[:2] == ["git", "ls-remote"]
        assert kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"
        return Proc(stdout=listing("refs/tags/v7.0.1", SHA_B))

    session = localci.Session(ROOT, opener=opener, runner=runner, actionlint=None)
    old = localci.Check("pin:old", "pin", "actions/checkout@" + SHA_A, ref=SHA_A, repo="actions/checkout")
    with localci.use_seed(9):
        outcome = session._pin(old)
        inputs = localci.take_substitutions()
    assert outcome.ok and "outdated" in outcome.detail
    assert inputs[0]["name"] == "sha_probe" and inputs[0]["value"] != "0" * 40
    session.strict = True
    assert session._pin(old).status == "fail"
    current = localci.Check("pin:new", "pin", "actions/checkout@" + SHA_B, ref=SHA_B, repo="actions/checkout")
    assert session._pin(current).status == "pass"
    assert "matches v7.0.1" in session._pin(current).detail
    for repo, ref in (
        ("actions/checkout", "v7"),
        ("actions/upload-artifact", "v7"),
        ("actions/download-artifact", "v8"),
        ("actions/cache", "v6"),
    ):
        major = localci.Check(f"pin:{repo}", "pin", f"{repo}@{ref}", ref=ref, repo=repo)
        outcome = session._pin(major)
        assert outcome.status == "pass", outcome.detail
        assert "moving major" in outcome.detail
    for repo in ("actions/setup-python", "actions/setup-node", "astral-sh/setup-uv"):
        tagged = localci.Check(f"pin:{repo}", "pin", f"{repo}@v7", ref="v7", repo=repo)
        outcome = session._pin(tagged)
        assert outcome.status == "fail"
        assert "not a SHA pin" in outcome.detail
    for ref in ("v10.3.0", ""):
        movable = localci.Check(f"pin:{ref or 'bare'}", "pin", "actions/checkout@" + ref, ref=ref, repo="actions/checkout")
        assert session._pin(movable).status == "fail"
        assert "not a SHA pin" in session._pin(movable).detail
    session.strict = False
    assert session._pin(movable).ok


def test_pin_without_a_release_is_not_a_strict_failure():
    url = "https://api.github.com/repos/myon-bioinformatics/myon-bioinformatics/releases/latest"
    opener = Opener({url: http_error(url, 404)})
    session = localci.Session(ROOT, opener=opener, runner=lambda *a, **k: (_ for _ in ()).throw(AssertionError("git")), strict=True)
    check = localci.Check("pin:re", "pin", "org/repo@" + SHA_A, ref=SHA_A, repo="myon-bioinformatics/myon-bioinformatics")
    outcome = session._pin(check)
    assert outcome.ok and "no release" in outcome.detail


def test_known_sources_and_vendor_lock(tmp_path):
    ids = {s.repo: s.repository_id for s in localci.SOURCES}
    assert ids == {
        "myon-bioinformatics/Aoi": 1402862784,
        "myon-bioinformatics/myon-bioinformatics": 638801160,
        "myon-bioinformatics/markdown": 1374546518,
        "myon-bioinformatics/PySaiyanWeBoo": 1382466695,
    }
    (tmp_path / "vendor.lock.json").write_text(json.dumps({"schema": "vendor-lock/1", "files": [
        {"repository": "myon-bioinformatics/markdown"},
        {"repository": "example/new-vendor"},
    ]}), encoding="utf-8")
    repos = [s.repo for s in localci.sources_for(tmp_path)]
    assert repos.count("myon-bioinformatics/markdown") == 1
    extra = next(s for s in localci.sources_for(tmp_path) if s.repo == "example/new-vendor")
    assert extra.repository_id is None


@pytest.mark.parametrize("document", [
    {"schema": "vendor-lock/1", "files": {"old": {"source_repo": "owner/repo"}}},
    {"files": [{"repository": "owner/repo"}]},
    {"schema": "vendor-lock/1", "files": [{"source_repo": "owner/repo"}]},
    {"schema": "vendor-lock/1", "files": [{"repository": "../repo"}]},
    {"schema": "vendor-lock/1", "files": [None]},
])
def test_sources_for_rejects_retired_or_invalid_lock_shapes(tmp_path, document):
    (tmp_path / "vendor.lock.json").write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(localci.LocalCIError):
        localci.sources_for(tmp_path)


@pytest.mark.parametrize("bad_field,bad_value", [("id", 1), ("full_name", "myon-bioinformatics/web-ui"), ("private", True)])
def test_web_ui_canonical_identity_retains_strict_checks(bad_field, bad_value):
    source = next(s for s in localci.SOURCES if s.key == "web_ui")
    assert source.env == "WEB_UI_SHA"
    assert source.repo == "myon-bioinformatics/PySaiyanWeBoo"
    api = f"https://api.github.com/repos/{source.repo}"
    data = {"id": 1382466695, "full_name": source.repo, "visibility": "public", "private": False}
    calls = []

    def runner(argv, **kwargs):
        calls.append(argv)
        return Proc(stdout=listing(argv[-1], SHA_C))

    resolved = localci.resolve_source(source, opener=Opener({api: data}), runner=runner)
    assert resolved.sha == SHA_C
    assert calls == [["git", "ls-remote", f"https://github.com/{source.repo}", "refs/heads/main"]]
    assert localci.env_pairs([resolved]) == [("WEB_UI_SHA", SHA_C), ("WEB_UI_REPOSITORY_ID", "1382466695")]
    bad = dict(data, **{bad_field: bad_value})
    calls.clear()
    with pytest.raises(localci.LocalCIError):
        localci.resolve_source(source, opener=Opener({api: bad}), runner=runner)
    assert calls == []


def test_resolve_checks_repository_id_and_ref_forms():
    repo = "myon-bioinformatics/Aoi"
    api = f"https://api.github.com/repos/{repo}"
    opener = Opener({api: {"id": 1402862784, "full_name": "Myon-Bioinformatics/Aoi", "visibility": "public", "private": False}})
    calls = []

    def runner(argv, **kwargs):
        calls.append(argv)
        assert kwargs["env"]["GIT_SSH_COMMAND"].startswith("ssh ")
        return Proc(stdout=listing(argv[-1], SHA_C))

    source = localci.SOURCES[0]
    direct = localci.resolve_source(source, SHA_A.upper(), opener=opener, runner=runner)
    assert direct.sha == SHA_A and direct.how == "commit" and calls == []
    branched = localci.resolve_source(source, "topic", opener=opener, runner=runner)
    assert branched.sha == SHA_C and branched.how == "refs/heads/topic"
    explicit = localci.resolve_source(source, "refs/heads/feature", opener=opener, runner=runner)
    assert explicit.how == "refs/heads/feature"
    with pytest.raises(localci.LocalCIError, match="invalid aoi_ref"):
        localci.resolve_ref(repo, "bad ref", runner=runner)


def test_ls_remote_prefers_peeled_tag_and_rejects_a_mismatch():
    def runner(argv, **kwargs):
        del kwargs
        ref = argv[-1]
        return Proc(stdout=f"{SHA_A}\t{ref}\n{SHA_B}\t{ref}^{{}}\n")

    assert localci.ls_remote("actions/checkout", "refs/tags/v1", runner=runner) == SHA_B
    bad = Opener({"https://api.github.com/repos/myon-bioinformatics/Aoi": {
        "id": 1, "full_name": "myon-bioinformatics/Aoi", "visibility": "public", "private": False,
    }})
    with pytest.raises(localci.LocalCIError, match="repository id mismatch"):
        localci.resolve_source(localci.SOURCES[0], "", opener=bad, runner=lambda *a, **k: Proc())
    private = Opener({"https://api.github.com/repos/myon-bioinformatics/Aoi": {
        "id": 1402862784, "full_name": "myon-bioinformatics/Aoi", "visibility": "private", "private": True,
    }})
    with pytest.raises(localci.LocalCIError, match="not public"):
        localci.resolve_source(localci.SOURCES[0], SHA_A, opener=private, runner=lambda *a, **k: Proc())


def test_env_file_github_output_and_provenance(tmp_path, monkeypatch):
    resolved = [localci.Resolved(localci.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)]
    text = localci.format_env(resolved)
    assert f"AOI_SHA={SHA_A}" in text
    assert "AOI_REPOSITORY_ID=1402862784" in text
    output = localci.format_github_output(resolved)
    assert f"sha={SHA_A}" in output and f"aoi_sha={SHA_A}" in output
    assert localci.provenance_mode("schedule", "refs/heads/main") == "strict"
    assert localci.provenance_mode("push", "refs/heads/main") == "strict"
    assert localci.provenance_mode("push", "refs/heads/other") == "report-only"
    assert localci.provenance_mode("pull_request", "refs/pull/1/merge") == "report-only"
    summary = localci.format_step_summary(resolved, "report-only")
    assert f"Resolved `{SHA_A}` from `refs/heads/main`." in summary
    assert "Source-hash provenance: report-only." in summary

    monkeypatch.setattr(localci, "resolve_sources", lambda *a, **k: resolved)
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "gh.out"))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "sum.md"))
    monkeypatch.setenv("EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    assert localci.localci_main(["resolve", "--root", str(tmp_path), "--github-output", "--env-file", str(tmp_path / "refs.env")]) == 0
    assert "strict" in (tmp_path / "sum.md").read_text(encoding="utf-8")
    assert f"AOI_SHA={SHA_A}" in (tmp_path / "refs.env").read_text(encoding="utf-8")


_LATEST = "https://api.github.com/repos/rhysd/actionlint/releases/latest"
_ASSET = "actionlint_9.9.9_linux_amd64.tar.gz"


def _actionlint_blob():
    payload = b"#!/bin/sh\necho actionlint\n"
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w:gz") as tar:
        info = tarfile.TarInfo("actionlint")
        info.size = len(payload)
        info.mode = 0o755
        tar.addfile(info, io.BytesIO(payload))
    blob = archive.getvalue()
    digest = hashlib.sha256(blob).hexdigest()
    checksums = f"{digest}  {_ASSET}\n".encode()
    checksum_digest = hashlib.sha256(checksums).hexdigest()
    release = {"tag_name": "v9.9.9", "assets": [
        {"name": _ASSET, "browser_download_url": "https://example.test/a.tar.gz", "digest": "sha256:" + digest},
        {"name": "actionlint_9.9.9_checksums.txt", "browser_download_url": "https://example.test/checksums.txt", "digest": "sha256:" + checksum_digest},
    ]}
    routes = {
        _LATEST: release,
        "https://example.test/a.tar.gz": blob,
        "https://example.test/checksums.txt": checksums,
    }
    return payload, digest, routes


def test_checksum_and_actionlint_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    payload, digest, routes = _actionlint_blob()
    opener = Opener(routes)
    record = localci.ensure_actionlint(tmp_path, opener=opener, system="Linux", machine="x86_64")
    assert record.binary.read_bytes() == payload
    assert record.tag == "v9.9.9"
    assert record.asset == _ASSET
    assert record.sha256 == digest
    assert record.via == "release"
    before = len(opener.urls)
    again = localci.ensure_actionlint(tmp_path, opener=opener, system="Linux", machine="x86_64")
    assert again.binary == record.binary
    assert again.sha256 == digest
    assert opener.urls[before:] == [_LATEST]
    routes["https://example.test/a.tar.gz"] = b"tampered"
    with pytest.raises(localci.LocalCIError, match="checksum mismatch"):
        localci.ensure_actionlint(tmp_path / "other", opener=Opener(routes), system="Linux", machine="x86_64")
    assert localci.checksum_for(digest + " *" + _ASSET + "\n", _ASSET) == digest
    with pytest.raises(localci.LocalCIError, match="tag was not resolved"):
        localci.actionlint_argv(None, ["ci.yml"], None)
    argv = localci.actionlint_argv(None, ["ci.yml"], None, go_ref="v9.9.9")
    assert argv[:3] == ["go", "run", "github.com/rhysd/actionlint/cmd/actionlint@v9.9.9"]
    assert "@latest" not in " ".join(argv)
    assert "-shellcheck=" in argv
    assert argv[3:5] == ["-ignore", r'label "ubuntu-26\.04(-arm)?" is unknown']   # 🏷️ the 26.04 runners, as the parent
    assert localci.actionlint_argv(record.binary, ["ci.yml"], "/usr/bin/shellcheck")[-3:] == ["-shellcheck", "/usr/bin/shellcheck", "ci.yml"]


def test_github_actions_fails_closed_without_go(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(localci.shutil, "which", lambda name: "/usr/bin/go" if name == "go" else None)
    _payload, _digest, routes = _actionlint_blob()
    routes["https://example.test/a.tar.gz"] = b"tampered"
    calls = []

    def runner(argv, **kwargs):
        calls.append(argv)
        return Proc()

    session = localci.Session(tmp_path, opener=Opener(routes), runner=runner)
    with pytest.raises(localci.LocalCIError, match="checksum mismatch"):
        session.prepare_actionlint()
    assert session.actionlint_record is None
    assert calls == []
    download = dict(routes)
    download["https://example.test/a.tar.gz"] = http_error("https://example.test/a.tar.gz", 500)
    with pytest.raises(localci.LocalCIError, match="download 500"):
        localci.ensure_actionlint(tmp_path / "download", opener=Opener(download), system="Linux", machine="x86_64")
    missing = {_LATEST: http_error(_LATEST, 404)}
    with pytest.raises(localci.LocalCIError, match="GitHub API 404"):
        localci.ensure_actionlint(tmp_path / "lookup", opener=Opener(missing), system="Linux", machine="x86_64")


def test_local_go_fallback_uses_the_resolved_tag(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(localci.shutil, "which", lambda name: "/usr/bin/go" if name == "go" else None)
    _payload, _digest, routes = _actionlint_blob()
    routes["https://example.test/a.tar.gz"] = b"tampered"
    calls = []

    def runner(argv, **kwargs):
        calls.append(list(argv))
        return Proc()

    session = localci.Session(tmp_path, opener=Opener(routes), runner=runner)
    record = session.prepare_actionlint()
    assert record.via == "go"
    assert record.tag == "v9.9.9"
    assert record.asset == _ASSET
    assert record.sha256 == ""
    assert record.binary is None
    outcome = session._actionlint(localci.Check("actionlint:ci.yml", "actionlint", "ci.yml"))
    assert outcome.ok
    assert calls and calls[0][2] == "github.com/rhysd/actionlint/cmd/actionlint@v9.9.9"
    assert all("@latest" not in part for part in calls[0])
    broken = {_LATEST: http_error(_LATEST, 404)}
    with pytest.raises(localci.LocalCIError, match="GitHub API 404"):
        localci.ensure_actionlint(tmp_path / "lookup", opener=Opener(broken), system="Linux", machine="x86_64")


def test_run_records_actionlint_next_to_resolved_shas(tmp_path, monkeypatch):
    record = localci.ActionlintRecord("v9.9.9", _ASSET, "ab" * 32, None, "release")
    checks = [
        localci.Check("resolve:myon-bioinformatics/Aoi", "resolve", "myon-bioinformatics/Aoi", repo="myon-bioinformatics/Aoi"),
        localci.Check("actionlint:.github/workflows/ci.yml", "actionlint", ".github/workflows/ci.yml"),
    ]
    monkeypatch.setattr(
        localci, "prepare_pytest",
        lambda *args, **kwargs: (checks, [], tmp_path, [sys.executable, "-m", "pytest"], None),
    )

    class FakeSession:
        def __init__(self, *args, **kwargs):
            self.resolved = {}

        def prepare_actionlint(self):
            return record

        def execute(self, check):
            if check.kind == "resolve":
                item = localci.Resolved(localci.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)
                self.resolved[item.source.repo] = item
            return localci.Outcome("pass", "ok", [])

    monkeypatch.setattr(localci, "Session", FakeSession)
    summary = tmp_path / "summary.md"
    env_file = tmp_path / "refs.env"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    lines = []
    rc = localci.run_local(
        tmp_path, repeat=1, seed=3, keep_going=False, strict=False,
        pytest_paths=None, skip_pytest=True, env_file=env_file, emit=lines.append,
    )
    text = "\n".join(lines)
    assert rc == 0
    assert f"actionlint tag=v9.9.9 asset={_ASSET} sha256={'ab' * 32} via=release" in text
    assert f"AOI_SHA={SHA_A}" in text
    body = summary.read_text(encoding="utf-8")
    assert f"`{SHA_A}`" in body
    assert f"Tag: `v9.9.9`" in body
    assert f"Asset: `{_ASSET}`" in body
    assert f"sha256: `{'ab' * 32}`" in body
    saved = env_file.read_text(encoding="utf-8")
    assert f"AOI_SHA={SHA_A}" in saved
    assert "ACTIONLINT_TAG=v9.9.9" in saved
    assert f"ACTIONLINT_ASSET={_ASSET}" in saved
    assert f"ACTIONLINT_SHA256={'ab' * 32}" in saved


def _write_duplicate_refs(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join([
            "# localci resolved refs. source: git ls-remote + repository id check",
            "AOI_SHA=" + ("1" * 40),
            "ACTIONLINT_TAG=v0.0.1",
            "AOI_SHA=" + ("2" * 40),
            "",
            "ACTIONLINT_TAG=v0.0.2",
            "MYON_BIOINFORMATICS_SHA=" + ("3" * 40),
            f"MYON_BIOINFORMATICS_SHA={SHA_B}",
            "# localci resolved refs. source: git ls-remote + repository id check",
            "NOT_AN_ASSIGNMENT",
            "ACTIONLINT_SHA256=cc",
            "ACTIONLINT_SHA256=dd",
        ]) + "\n",
        encoding="utf-8",
    )


def _collapsed_refs() -> str:
    return "\n".join([
        "# localci resolved refs. source: git ls-remote + repository id check",
        f"AOI_SHA={SHA_A}",
        "ACTIONLINT_TAG=v9.9.9",
        f"MYON_BIOINFORMATICS_SHA={SHA_B}",
        f"ACTIONLINT_SHA256={'ab' * 32}",
        "AOI_REPOSITORY_ID=1402862784",
        f"ACTIONLINT_ASSET={_ASSET}",
    ]) + "\n"


def test_refs_env_collapses_an_existing_file_of_duplicates(tmp_path):
    path = tmp_path / ".localci" / "refs.env"
    _write_duplicate_refs(path)
    resolved = [localci.Resolved(localci.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)]
    record = localci.ActionlintRecord("v9.9.9", _ASSET, "ab" * 32, None, "release")
    localci.write_env_file(path, resolved)
    localci.write_actionlint_env(path, record)
    once = path.read_text(encoding="utf-8")
    localci.write_env_file(path, resolved)
    localci.write_actionlint_env(path, record)
    twice = path.read_text(encoding="utf-8")
    assert once == twice == _collapsed_refs()
    keys = [line.split("=", 1)[0] for line in twice.splitlines() if "=" in line]
    assert keys == list(dict.fromkeys(keys))
    assert twice.count("# localci resolved refs") == 1
    assert "NOT_AN_ASSIGNMENT" not in twice
    assert "AOI_SHA=" + ("1" * 40) not in twice
    assert "ACTIONLINT_TAG=v0.0.2" not in twice
    fresh = tmp_path / "fresh.env"
    localci.rewrite_env_file(
        fresh,
        [*localci.env_pairs(resolved), *localci.actionlint_pairs(record)],
        header=localci._ENV_HEADER,
    )
    assert fresh.read_text(encoding="utf-8") == localci.format_env(resolved) + localci.format_actionlint_env(record)
    localci.write_actionlint_env(path, localci.ActionlintRecord("v9.9.9", _ASSET, "", None, "go"))
    dropped = path.read_text(encoding="utf-8")
    assert "ACTIONLINT_SHA256" not in dropped
    assert [line.split("=", 1)[0] for line in dropped.splitlines() if "=" in line] == [
        "AOI_SHA",
        "ACTIONLINT_TAG",
        "MYON_BIOINFORMATICS_SHA",
        "AOI_REPOSITORY_ID",
        "ACTIONLINT_ASSET",
    ]


def test_refs_env_rewrite_is_atomic(tmp_path, monkeypatch):
    path = tmp_path / ".localci" / "refs.env"
    _write_duplicate_refs(path)
    original = path.read_text(encoding="utf-8")
    seen = []

    def fail_replace(src, dst):
        seen.append((Path(src), Path(dst)))
        raise OSError("disk")

    monkeypatch.setattr(localci.os, "replace", fail_replace)
    resolved = [localci.Resolved(localci.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)]
    with pytest.raises(OSError, match="disk"):
        localci.write_env_file(path, resolved)
    assert path.read_text(encoding="utf-8") == original
    assert seen and seen[0][0].parent == path.parent and seen[0][1] == path
    assert list(path.parent.iterdir()) == [path]


def test_run_local_refs_env_stays_one_line_per_key(tmp_path, monkeypatch):
    record = localci.ActionlintRecord("v9.9.9", _ASSET, "ab" * 32, None, "release")
    checks = [
        localci.Check("resolve:myon-bioinformatics/Aoi", "resolve", "myon-bioinformatics/Aoi", repo="myon-bioinformatics/Aoi"),
        localci.Check("actionlint:.github/workflows/ci.yml", "actionlint", ".github/workflows/ci.yml"),
    ]
    monkeypatch.setattr(
        localci, "prepare_pytest",
        lambda *args, **kwargs: (checks, [], tmp_path, [sys.executable, "-m", "pytest"], None),
    )

    class FakeSession:
        def __init__(self, *args, **kwargs):
            self.resolved = {}

        def prepare_actionlint(self):
            return record

        def execute(self, check):
            if check.kind == "resolve":
                item = localci.Resolved(localci.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)
                self.resolved[item.source.repo] = item
            return localci.Outcome("pass", "ok", [])

    monkeypatch.setattr(localci, "Session", FakeSession)
    env_file = tmp_path / ".localci" / "refs.env"
    _write_duplicate_refs(env_file)

    def run():
        return localci.run_local(
            tmp_path, repeat=2, seed=3, keep_going=False, strict=False,
            pytest_paths=None, skip_pytest=True, env_file=None, emit=lambda _line: None,
        )

    assert run() == 0
    first = env_file.read_text(encoding="utf-8")
    assert run() == 0
    second = env_file.read_text(encoding="utf-8")
    assert first == second == _collapsed_refs()
    assert list(env_file.parent.iterdir()) == [env_file]


def test_parse_collect_only_and_collection(tmp_path):
    stdout = "tests/test_a.py::test_one\n\nERROR tests/test_b.py\n2 tests collected\n"
    assert localci.parse_collect_only(stdout) == ["tests/test_a.py::test_one"]
    spaced = 'tests/test_a.py::test_link[[t](a.md "title")-expected0]\n1 test collected in 0.01s\n'
    assert localci.parse_collect_only(spaced) == ['tests/test_a.py::test_link[[t](a.md "title")-expected0]']
    (tmp_path / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    (tmp_path / "test_bad.py").write_text("import does_not_exist_localci\n", encoding="utf-8")
    nodeids, limits = localci.collect_pytest(["test_ok.py", "test_bad.py"], tmp_path)
    assert nodeids == ["test_ok.py::test_ok"]
    assert limits


def _workflow_job(text: str, name: str) -> str:
    lines = text.splitlines(keepends=True)
    start = next(index for index, line in enumerate(lines) if line.startswith(f"  {name}:"))
    end = len(lines)
    for index in range(start + 1, len(lines)):
        line = lines[index]
        body = line[2:].strip()
        if line.startswith("  ") and not line.startswith("   ") and body.endswith(":") and " " not in body[:-1]:
            end = index
            break
    return "".join(lines[start:end])


def test_workflow_delegates_resolution_and_follows_parent_uses_style():
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    helper = (ROOT / "scripts" / "ci_checks.py").read_text(encoding="utf-8")
    resolve = _workflow_job(text, "resolve-vendor")
    assert "python nagoyaction.py localci resolve --github-output" in resolve
    assert "sha: ${{ steps.resolve.outputs.sha }}" in resolve
    assert "AOI_REPOSITORY_ID" not in resolve
    assert "AOI_REPOSITORY_ID" in _workflow_job(text, "vendor-aoi")
    polars = _workflow_job(text, "polars-min")
    assert "scripts/ci_checks.py check-aoi-checkout --aoi .test-deps/aoi --expected-sha" in polars
    assert "needs.resolve-vendor.outputs.sha" in polars
    assert "scripts/ci_checks.py polars-real --aoi .test-deps/aoi --out reference.json" in polars
    assert "nagoyaction/vendor/aoi/shrink/polars_min.py" in helper
    assert "nagoyaction/vendor/aoi/scripts/shrink_module.py" in helper
    assert "nagoyaction/vendor/aoi/scripts/shrink_polars.py" in helper
    assert "nagoyaction/scripts/collect_with_polars_min.py" in helper
    assert "nagoyaction/tests/test_vendor_aoi.py" in helper
    assert "nagoyaction/scripts/shrink_polars.py" not in polars
    assert "nagoyaction/scripts/shrink_module.py" not in polars
    assert "nagoyaction/shrink/" not in polars
    assert "test_polars_min.py" not in polars
    assert 'python nagoyaction.py localci run --repeat 10 --seed "${{ github.run_id }}" --strict' in text
    local_job = _workflow_job(text, "local-ci")
    assert "if: github.event_name == 'schedule' || needs.changes.outputs.product_changed != 'true'" in local_job
    assert 'python nagoyaction.py localci run --skip-pytest --seed "${{ github.run_id }}" --strict' in local_job
    assert "AOI_REF_INPUT:" not in text
    assert 'python-version: "3.11"' not in text
    assert not (ROOT / ".github/workflows/python-result-parity.yml").exists()
    parity = _workflow_job(text, "python-result-parity")
    assert "github.event_name == 'pull_request' || github.event_name == 'push'" in parity
    assert '"script":"nagoyaction.py","args":["linkcheck","--json"]' in parity
    assert "compare-python-results@main" in parity
    assert "workflow_dispatch:" not in text
    assert "github.run_id" in text
    assert "timeout-minutes: 40" in text
    assert "--self-tests" not in text
    assert "--pytest tests/test_localci.py" not in text
    pinned = "".join(_workflow_job(text, name) for name in ("resolve-vendor", "vendor-aoi", "test", "polars-min", "local-ci"))
    uses = localci.parse_uses(text)
    assert uses
    for item in uses:
        repo, ref = item["repo"], item["ref"]
        assert localci.SHA_RE.fullmatch(ref.lower()) or (ref == "main" and repo.startswith("myon-bioinformatics/")), item
    assert "actions/setup-python" not in text
    assert "astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2" in text
    assert "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1" in text
    assert "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2" in text
    assert "actions/checkout@v7" not in text
    assert "actions/upload-artifact@v7" not in text
    uses = localci.parse_uses(pinned)
    checkout = [item["ref"] for item in uses if item["repo"] == "actions/checkout"]
    assert checkout and set(checkout) == {"3d3c42e5aac5ba805825da76410c181273ba90b1"}
    assert not [item for item in uses if item["repo"] == "actions/setup-python"]
    uv = [item["ref"] for item in uses if item["repo"] == "astral-sh/setup-uv"]
    assert set(uv) == {"36300bab3f61b84e19f32b6bd26b7897f3c7e951"}
    upload = [item["ref"] for item in uses if item["repo"] == "actions/upload-artifact"]
    assert upload == ["cf430e030ddbb5b0abf93d22962f4752f3646cd9"] * 2



def test_polars_comparison_keeps_real_oracle_without_unused_dependencies():
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    helper = (ROOT / "scripts" / "ci_checks.py").read_text(encoding="utf-8")
    job = _workflow_job(text, "polars-min")
    real_phase = job.split("      - name: Remove project and dependency groups", 1)[0]
    assert "scripts/ci_checks.py polars-real --aoi .test-deps/aoi --out reference.json" in real_phase
    for package in ("numpy", "httpx", "coverage", "selectolax", "markdown"):
        assert f'"--no-install-package", "{package}"' in helper
    assert '"--no-install-package", "polars"' not in helper
    assert '"uv", "sync", "--locked", "--python", "3.15"' in helper
    assert '"uv", "run", "--locked", "--no-sync", "--python", "3.15"' in helper
    assert "uv sync --locked --no-default-groups --no-install-project --python 3.15" in job
    assert "scripts/ci_checks.py assert-unimportable --python .test-deps/aoi/.venv/bin/python --module polars --cwd .test-deps/aoi" in job
    assert '.venv/bin/python nagoyaction/scripts/collect_with_polars_min.py --deps min "$GITHUB_WORKSPACE/minimal.json"' in job
    assert 'cmp "$GITHUB_WORKSPACE/reference.json" "$GITHUB_WORKSPACE/minimal.json"' in job
    # Only the existing comparison lane is narrowed; the full matrix stays full.
    full = _workflow_job(text, "test")
    assert '--no-install-package' not in full
    assert 'pytest -q -c pyproject.toml nagoyaction/tests --junitxml=' in full


def test_dependabot_matches_the_parent_github_actions_schedule():
    text = (ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    assert text == (
        'version: 2\n'
        'updates:\n'
        '  - package-ecosystem: "github-actions"\n'
        '    directory: "/"\n'
        '    schedule:\n'
        '      interval: "monthly"\n'
        '      timezone: "Asia/Tokyo"\n'
        '    open-pull-requests-limit: 5\n'
    )


def test_pytest_plugin_shards_are_disjoint_and_cover_every_test(tmp_path):
    (tmp_path / "test_nums.py").write_text(
        "def test_a():\n    open('seen', 'a', encoding='utf-8').write('a\\n')\n"
        "def test_b():\n    open('seen', 'a', encoding='utf-8').write('b\\n')\n"
        "def test_c():\n    open('seen', 'a', encoding='utf-8').write('c\\n')\n"
        "def test_d():\n    open('seen', 'a', encoding='utf-8').write('d\\n')\n",
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env.pop("LOCALCI_INPUT_LOG", None)
    seen = []
    for round_no in (1, 2):
        marker = tmp_path / "seen"
        marker.unlink(missing_ok=True)
        proc = __import__("subprocess").run(
            [__import__("sys").executable, "-m", "pytest", "-p", "nagoyaction", "-q",
             "--localci-repeat", "2", "--localci-round", str(round_no), "--localci-seed", "11"],
            cwd=tmp_path, env=env, capture_output=True, text=True, check=False,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        seen.append(marker.read_text(encoding="utf-8").split())
    assert sorted(seen[0] + seen[1]) == ["a", "b", "c", "d"]
    assert set(seen[0]).isdisjoint(seen[1])
    assert all(len(part) == 2 for part in seen)


def test_pytest_plugin_monkeypatches_substitute(tmp_path):
    (tmp_path / "test_sub.py").write_text(
        "import nagoyaction as localci\n"
        "def test_sub():\n"
        "    values = [localci.substitute('n', 1, lambda rng: rng.randrange(10**9)) for _ in range(4)]\n"
        "    open('value.txt', 'w', encoding='utf-8').write(','.join(map(str, values)))\n",
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env.pop("LOCALCI_INPUT_LOG", None)

    def once(seed):
        proc = __import__("subprocess").run(
            [__import__("sys").executable, "-m", "pytest", "-p", "nagoyaction", "-q",
             "--localci-seed", str(seed), "--localci-activate"],
            cwd=tmp_path, env=env, capture_output=True, text=True, check=False,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        return (tmp_path / "value.txt").read_text(encoding="utf-8")

    first = once(4)
    assert once(4) == first
    assert first != "1,1,1,1"
    assert once(5) != first


def test_run_local_is_fail_fast_and_prints_the_master_seed(tmp_path, monkeypatch):
    checks = [localci.Check(name, "resolve", name, repo=name) for name in ("a", "b")]
    monkeypatch.setattr(localci, "build_checks", lambda *a, **k: (checks, ["pytest が見つからない"]))

    class FakeSession:
        def __init__(self, *args, **kwargs):
            self.resolved = {}

        def execute(self, check):
            if check.id == "b":
                return localci.Outcome("fail", "boom", [])
            return localci.Outcome("pass", "ok", [])

    monkeypatch.setattr(localci, "Session", FakeSession)
    lines = []
    rc = localci.run_local(
        tmp_path, repeat=2, seed=3, keep_going=False, strict=False,
        pytest_paths=None, skip_pytest=True, env_file=None, emit=lines.append,
    )
    text = "\n".join(lines)
    assert rc == 1
    assert "localci seed=3" in text
    assert "pytest が見つからない" in text
    assert "; stopped" in text
    assert "b" in text


def _git(argv, cwd):
    env = os.environ.copy()
    env["GIT_AUTHOR_NAME"] = "localci"
    env["GIT_AUTHOR_EMAIL"] = "localci@example.com"
    env["GIT_COMMITTER_NAME"] = "localci"
    env["GIT_COMMITTER_EMAIL"] = "localci@example.com"
    return subprocess.run(argv, cwd=cwd, check=True, capture_output=True, text=True, env=env)


def test_checkout_aoi_fails_when_head_differs(tmp_path):
    resolved = localci.Resolved(localci.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)
    calls = []

    def runner(argv, **kwargs):
        calls.append(argv)
        assert kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"
        if argv[1:] == ["rev-parse", "HEAD"]:
            return Proc(stdout=SHA_B + "\n")
        return Proc(stdout="")

    with pytest.raises(localci.LocalCIError, match="does not match"):
        localci.checkout_aoi(tmp_path, resolved, runner=runner)
    assert calls[0][:2] == ["git", "clone"]
    assert ["git", "fetch", "--no-tags", "origin", "refs/heads/main"] in calls
    assert ["git", "checkout", "-f", "--detach", SHA_A] in calls


def test_checkout_aoi_matches_a_local_origin(tmp_path):
    origin = tmp_path / "origin"
    origin.mkdir()
    _git(["git", "init", "-b", "main"], origin)
    (origin / "f.txt").write_text("1\n", encoding="utf-8")
    _git(["git", "add", "f.txt"], origin)
    _git(["git", "commit", "-m", "init"], origin)
    sha = _git(["git", "rev-parse", "HEAD"], origin).stdout.strip()
    resolved = localci.Resolved(localci.SOURCES[0], sha, "refs/heads/main", 1402862784)
    dest = localci.checkout_aoi(tmp_path / "work", resolved, remote=str(origin))
    assert _git(["git", "rev-parse", "HEAD"], dest).stdout.strip() == sha


def test_overlay_matches_the_committed_tree_only(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(["git", "init", "-b", "main"], repo)
    (repo / "hello.txt").write_text("hi\n", encoding="utf-8")
    _git(["git", "add", "hello.txt"], repo)
    _git(["git", "commit", "-m", "init"], repo)
    (repo / "secret.txt").write_text("no\n", encoding="utf-8")
    aoi = tmp_path / "aoi"
    aoi.mkdir()
    _git(["git", "init", "-b", "main"], aoi)
    result = localci._link_provider("gh_identity").overlay_checkout(repo, aoi, "nagoyaction", write=True)
    assert result["committed_tree_verified"] is True
    assert result["source_tree_sha"] == result["staged_tree_sha"]
    assert (aoi / "nagoyaction" / "hello.txt").read_text(encoding="utf-8") == "hi\n"
    assert not (aoi / "nagoyaction" / "secret.txt").exists()


def test_self_tests_do_not_fetch_aoi(tmp_path):
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_localci.py").write_text("def test_one():\n    assert True\n", encoding="utf-8")
    calls = []
    real = subprocess.run

    def runner(argv, **kwargs):
        calls.append(list(argv))
        if argv[:2] in (["git", "clone"], ["git", "ls-remote"], ["git", "fetch"]):
            raise AssertionError(argv)
        return real(argv, **kwargs)

    checks, _limits, cwd, prefix, resolved = localci.prepare_pytest(
        tmp_path, pytest_paths=None, skip_pytest=False, self_tests=True,
        aoi_ref="", token="", runner=runner, opener=None, emit=lambda _line: None,
    )
    assert resolved is None
    assert cwd == tmp_path
    assert prefix[:3] == [sys.executable, "-m", "pytest"]
    assert any(check.target.endswith("test_localci.py::test_one") for check in checks)
    assert not any(cmd[:2] == ["git", "clone"] for cmd in calls)


def test_full_suite_checks_out_the_resolved_sha(tmp_path, monkeypatch):
    sha = "c" * 40
    resolved = localci.Resolved(localci.SOURCES[0], sha, "refs/heads/main", 1402862784)

    def resolve_source(source, ref, **kwargs):
        assert source.repo == "myon-bioinformatics/Aoi"
        assert ref == "topic"
        return resolved

    def checkout(root, item, runner, remote=None):
        del runner, remote
        assert item is resolved
        dest = root / ".localci" / "aoi"
        dest.mkdir(parents=True)
        return dest

    def overlay(root, aoi, prefix, *, write):
        assert root == tmp_path
        assert aoi == tmp_path / ".localci" / "aoi"
        assert prefix == "nagoyaction" and write is True

    def collect(aoi, runner):
        del runner
        assert aoi == tmp_path / ".localci" / "aoi"
        return ["nagoyaction/tests/test_x.py::test_y"]

    monkeypatch.setattr(localci, "resolve_source", resolve_source)
    monkeypatch.setattr(localci, "checkout_aoi", checkout)
    from types import SimpleNamespace
    provider = SimpleNamespace(overlay_checkout=overlay, GitInspectionError=RuntimeError)
    monkeypatch.setattr(localci, "_link_provider", lambda name: provider if name == "gh_identity" else None)
    monkeypatch.setattr(localci, "collect_aoi_tests", collect)
    checks, limits, cwd, prefix, got = localci.prepare_pytest(
        tmp_path, pytest_paths=None, skip_pytest=False, self_tests=False,
        aoi_ref="topic", token="", runner=lambda *args, **kwargs: Proc(), opener=None, emit=lambda _line: None,
    )
    assert got.sha == sha
    assert cwd == tmp_path / ".localci" / "aoi"
    assert prefix[:4] == ["uv", "run", "--locked", "--python"]
    assert prefix[4:7] == ["3.12", "pytest", "-c"]
    assert "nagoyaction/tests" not in prefix
    assert any(check.id == "pytest:nagoyaction/tests/test_x.py::test_y" for check in checks)
    assert any("workflow" in item for item in limits)


def test_aoi_collection_failure_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(localci.shutil, "which", lambda name: "/usr/bin/uv" if name == "uv" else None)

    def runner(argv, **kwargs):
        del kwargs
        assert argv[:2] == ["uv", "run"]
        assert "--continue-on-collection-errors" not in argv
        assert argv[-1] == "nagoyaction/tests"
        return Proc(rc=2, stderr="ERROR collecting nagoyaction/tests/test_x.py")

    with pytest.raises(localci.LocalCIError, match="テスト収集に失敗"):
        localci.collect_aoi_tests(tmp_path, runner=runner)


def test_session_reuses_the_checked_out_sha():
    resolved = localci.Resolved(localci.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)
    session = localci.Session(ROOT, aoi_resolved=resolved, runner=lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("git")))
    check = localci.Check("resolve:myon-bioinformatics/Aoi", "resolve", "myon-bioinformatics/Aoi", repo="myon-bioinformatics/Aoi")
    outcome = session._resolve(check)
    assert outcome.ok and SHA_A in outcome.detail
    assert session.resolved["myon-bioinformatics/Aoi"].sha == SHA_A


def test_pytest_shard_runs_as_one_batch_and_stops():
    checks = [
        localci.Check("pin:a", "pin", "a"),
        localci.Check("pytest:t1", "pytest", "t1"),
        localci.Check("pytest:t2", "pytest", "t2"),
        localci.Check("resolve:z", "resolve", "z"),
    ]
    seen = []

    def execute(check, seed):
        del seed
        seen.append(("one", check.id))
        return localci.Outcome("pass", "ok", [])

    def execute_pytest(group, rseed, keep_going):
        seen.append(("batch", [check.id for check in group], rseed, keep_going))
        return {
            "pytest:t1": localci.Outcome("pass", "", []),
            "pytest:t2": localci.Outcome("fail", "boom\ntrace", []),
        }

    report = localci.run_plan(
        shards=[checks], master_seed=4, execute=execute, keep_going=False,
        emit=lambda _line: None, execute_pytest=execute_pytest,
    )
    assert seen[0] == ("one", "pin:a")
    assert seen[1][0] == "batch"
    assert seen[1][1] == ["pytest:t1", "pytest:t2"]
    assert seen[1][2] == localci.mix_seed(4, "round", 1)
    assert seen[1][3] is False
    assert ("one", "resolve:z") not in seen
    assert report.rounds[0].failed_check == "pytest:t2"


def test_pytest_batch_names_the_failed_node(tmp_path):
    checks = [
        localci.Check("pytest:tests/test_a.py::test_one", "pytest", "tests/test_a.py::test_one"),
        localci.Check("pytest:tests/test_a.py::test_two", "pytest", "tests/test_a.py::test_two"),
    ]

    def runner(argv, **kwargs):
        assert kwargs["cwd"] == tmp_path
        assert "--localci-round-seed" in argv
        assert argv[argv.index("--localci-round-seed") + 1] == "9"
        assert "-x" in argv
        assert argv[-2:] == ["tests/test_a.py::test_one", "tests/test_a.py::test_two"]
        Path(argv[argv.index("--localci-receipt") + 1]).write_text(json.dumps(["tests/test_a.py::test_one", "call", "failed", ""]) + "\n")
        return Proc(rc=1, stdout="F\nFAILED tests/test_a.py::test_one - assert 0\n")

    outcomes = localci.run_pytest_batch(
        checks, 9, cwd=tmp_path, prefix=[sys.executable, "-m", "pytest"], keep_going=False, runner=runner,
    )
    assert outcomes["pytest:tests/test_a.py::test_one"].status == "fail"
    assert outcomes["pytest:tests/test_a.py::test_one"].detail.startswith("failed tests/test_a.py::test_one")
    assert outcomes["pytest:tests/test_a.py::test_two"].detail == "not run"


def test_round_seed_is_applied_per_node(tmp_path):
    (tmp_path / "test_nodes.py").write_text(
        "import nagoyaction as localci\n"
        "def test_a():\n"
        "    value = localci.substitute('n', 0, lambda rng: rng.randrange(10**9))\n"
        "    open('a.txt', 'w', encoding='utf-8').write(str(value))\n"
        "def test_b():\n"
        "    value = localci.substitute('n', 0, lambda rng: rng.randrange(10**9))\n"
        "    open('b.txt', 'w', encoding='utf-8').write(str(value))\n",
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env.pop("LOCALCI_INPUT_LOG", None)
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "nagoyaction", "-q", "--localci-round-seed", "11"],
        cwd=tmp_path, env=env, capture_output=True, text=True, check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr

    def expected(node):
        rng = random.Random(localci.mix_seed(11, "pytest:" + node))
        return str(rng.randrange(10**9))

    assert (tmp_path / "a.txt").read_text(encoding="utf-8") == expected("test_nodes.py::test_a")
    assert (tmp_path / "b.txt").read_text(encoding="utf-8") == expected("test_nodes.py::test_b")
    assert (tmp_path / "a.txt").read_text(encoding="utf-8") != (tmp_path / "b.txt").read_text(encoding="utf-8")



def test_web_ui_source_uses_canonical_name_and_preserves_identity():
    source = next(s for s in localci.SOURCES if s.key == "web_ui")
    assert source.env == "WEB_UI_SHA"
    assert source.repo == "myon-bioinformatics/PySaiyanWeBoo"
    assert source.repository_id == 1382466695
    api = f"https://api.github.com/repos/{source.repo}"
    data = {"id": 1382466695, "full_name": source.repo, "visibility": "public", "private": False}
    calls = []
    def runner(argv, **kwargs):
        calls.append(argv)
        return Proc(stdout=listing(argv[-1], SHA_C))
    result = localci.resolve_source(source, opener=Opener({api: data}), runner=runner)
    assert result.sha == SHA_C and result.repository_id == 1382466695
    assert any(source.repo in arg for arg in calls[0])
    for change in ({"id": 1}, {"full_name": "myon-bioinformatics/web-ui"},
                   {"private": True}, {"visibility": "private"}):
        with pytest.raises(localci.LocalCIError):
            localci.resolve_source(source, opener=Opener({api: {**data, **change}}),
                                   runner=lambda *a, **k: pytest.fail("must reject before git"))


def test_lint_runs_only_actionlint_and_pin_checks(tmp_path, monkeypatch):
    # 🔍 `lint` (= nagoyaction actionlint): workflow checks only; no SHA resolution, pytest or Aoi checkout.
    checks = [localci.Check("r", "resolve", "r", repo="r"), localci.Check("a", "actionlint", "ci.yml", file="ci.yml"),
              localci.Check("p", "pin", "x/y@v1", file="ci.yml", ref="v1", repo="x/y"), localci.Check("t", "pytest", "t")]
    monkeypatch.setattr(localci, "build_checks", lambda *a, **k: (list(checks), []))
    monkeypatch.setattr(localci, "checkout_aoi", lambda *a, **k: pytest.fail("lint must not check out Aoi"))
    ran, made = [], {}

    class FakeSession:
        def __init__(self, *args, **kwargs):
            made.update(kwargs)
            self.resolved = {}

        def prepare_actionlint(self):
            return None

        def execute(self, check):
            ran.append(check.kind)
            return localci.Outcome("fail" if check.kind == "actionlint" else "pass", "x", [])

    monkeypatch.setattr(localci, "Session", FakeSession)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(repo)  # the default root is where you are
    rc = localci.localci_main(["lint", "--strict", "--seed", "5"])
    assert rc == 1
    assert sorted(ran) == ["actionlint", "pin"]  # a failing actionlint does not hide the pin result
    assert made["strict"] is True
    assert made["cache"] == tmp_path / "cache" / "nagoyaction" / "localci"
    assert not (repo / ".localci").exists()  # linting another repository writes nothing into it


def test_nagoyaction_actionlint_routes_to_lint_and_all_to_run(monkeypatch, capsys):
    import nagoyaction
    seen = []
    monkeypatch.setattr(localci, "run_local", lambda root, **kw: seen.append(kw) or 0)
    assert nagoyaction.main(["actionlint", "--strict"]) == 0
    assert seen[-1]["kinds"] == localci.LINT_KINDS and seen[-1]["strict"] and seen[-1]["skip_pytest"]
    assert seen[-1]["best_effort"] is False  # --strict: 検査できないものは失敗
    assert nagoyaction.main(["actionlint"]) == 0
    assert seen[-1]["best_effort"] is True
    assert nagoyaction.actionlint("--all", "--repeat", "3", "--skip-pytest") == 0
    assert seen[-1].get("kinds") is None and seen[-1]["repeat"] == 3
    assert nagoyaction.main(["--json", "actionlint"]) == 0  # the global flag before the subcommand still routes
    with pytest.raises(SystemExit) as exc:
        nagoyaction.main(["actionlint", "--help"])
    assert exc.value.code == 0
    assert "usage: nagoyaction actionlint" in capsys.readouterr().out


# ── best effort（nagoyaction actionlint）: 取得できない・届かない環境では fail でなく skip ──
ACTIONLINT_API = "https://api.github.com/repos/rhysd/actionlint/releases/latest"


def _cached_actionlint(cache, version):
    home = cache / "actionlint" / version
    home.mkdir(parents=True)
    binary = home / "actionlint"
    binary.write_text("#!/bin/sh\n")
    binary.chmod(0o755)
    (home / "actionlint.record.json").write_text(json.dumps({"tag": "v" + version, "asset": "a.tar.gz", "sha256": "ab" * 32}))
    return binary


def _unreachable(url):
    return urllib.error.URLError(f"no route to {url}")


def test_local_actionlint_prefers_newest_verified_cache_then_path_then_none(tmp_path):
    which = {"actionlint": "/opt/bin/actionlint"}.get
    assert localci.local_actionlint(tmp_path, "why", which=which).via == "path"
    assert localci.local_actionlint(tmp_path, "why", which=lambda name: None) == localci.ActionlintRecord("", "", "", None, "none", "why")
    _cached_actionlint(tmp_path, "1.7.9")
    newest = _cached_actionlint(tmp_path, "1.7.10")  # 10 > 9: 文字列順ではない
    (tmp_path / "actionlint" / "1.8.0").mkdir()  # 記録の無い版は使わない
    record = localci.local_actionlint(tmp_path, "why", which=which)
    assert (record.via, record.tag, record.binary, record.note) == ("cache", "v1.7.10", newest, "why")


def test_best_effort_unreachable_skips_and_asks_github_only_once(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(localci.shutil, "which", lambda name: None)
    opener = Opener({ACTIONLINT_API: _unreachable(ACTIONLINT_API)})
    session = localci.Session(tmp_path, opener=opener, runner=lambda *a, **k: pytest.fail("nothing to run"), best_effort=True)
    lint = session.execute(localci.Check("a", "actionlint", "ci.yml", file="ci.yml"))
    assert lint.status == "skip" and "no route" in lint.detail
    sha_pin = session.execute(localci.Check("p", "pin", "x/y", file="ci.yml", ref="a" * 40, repo="x/y"))
    tag_pin = session.execute(localci.Check("q", "pin", "x/z", file="ci.yml", ref="v1", repo="x/z"))
    assert sha_pin.status == tag_pin.status == "skip"
    assert "SHA ピン。" in sha_pin.detail and "SHA ピンではない" in tag_pin.detail
    assert opener.urls == [ACTIONLINT_API]  # 届かないと分かったら、残りは問い合わせない（タイムアウト待ちを重ねない）


def test_best_effort_http_error_skips_that_repo_only(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    blocked = "https://api.github.com/repos/x/y/releases/latest"
    missing = "https://api.github.com/repos/x/z/releases/latest"
    opener = Opener({blocked: http_error(blocked, 403), missing: http_error(missing, 404)})
    session = localci.Session(tmp_path, opener=opener, runner=lambda *a, **k: pytest.fail("no git"), best_effort=True, actionlint=None)
    first = session.execute(localci.Check("p", "pin", "x/y", file="ci.yml", ref="a" * 40, repo="x/y"))
    again = session.execute(localci.Check("p2", "pin", "x/y", file="ci.yml", ref="a" * 40, repo="x/y"))
    other = session.execute(localci.Check("q", "pin", "x/z", file="ci.yml", ref="a" * 40, repo="x/z"))
    assert first.status == again.status == "skip" and "403" in first.detail
    assert other.status == "pass" and not session.offline  # 応答はあるので、ほかの repo は聞く
    assert opener.urls.count(blocked) == 1


def test_best_effort_uses_cached_actionlint_when_latest_is_unknown(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    binary = _cached_actionlint(tmp_path / ".localci", "1.7.7")
    calls = []

    def runner(argv, **kwargs):
        calls.append(argv)
        return Proc()

    session = localci.Session(tmp_path, opener=Opener({ACTIONLINT_API: http_error(ACTIONLINT_API, 403)}), runner=runner, best_effort=True)
    assert session.execute(localci.Check("a", "actionlint", "ci.yml", file="ci.yml")).status == "pass"
    assert calls[0][0] == str(binary)
    assert "取得済みの v1.7.7 を使う" in localci.format_best_effort_line(session.actionlint_record)


@pytest.mark.parametrize("best_effort, in_actions", [(False, False), (True, True)])
def test_strict_and_github_actions_still_fail_closed(tmp_path, monkeypatch, best_effort, in_actions):
    monkeypatch.setenv("GITHUB_ACTIONS", "true" if in_actions else "")
    _cached_actionlint(tmp_path / ".localci", "1.7.7")
    session = localci.Session(tmp_path, opener=Opener({ACTIONLINT_API: _unreachable(ACTIONLINT_API)}), best_effort=best_effort)
    with pytest.raises(localci.LocalCIError):
        session.prepare_actionlint()


def test_lint_exit_code_is_zero_with_skips_and_strict_stops(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(localci.shutil, "which", lambda name: None)
    workflows = tmp_path / "repo" / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text("on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n")

    def lint(best_effort, out):
        return localci.run_local(
            tmp_path / "repo", repeat=1, seed=1, keep_going=True, strict=not best_effort, pytest_paths=None, skip_pytest=True,
            env_file=tmp_path / "refs.env", kinds=localci.LINT_KINDS, cache=tmp_path / "cache", best_effort=best_effort, token="",
            opener=lambda req, timeout=60: (_ for _ in ()).throw(_unreachable(req.full_url)),
            runner=lambda *a, **k: pytest.fail("nothing to run"), emit=out.append)

    out = []
    assert lint(True, out) == 0
    assert "[skip] round 1/1（2/2 件は skip）" in out
    assert "⚠️ best effort: 2 件は検査できず [skip]。何も確かめていない。失敗にするなら --strict" in out
    assert not (tmp_path / "refs.env").exists()  # 使った actionlint が無いので記録もしない
    with pytest.raises(localci.Unreachable):  # main() はこれを exit 1 にする
        lint(False, [])


# ──── nano profile: the optional self-test environment stays independent of Aoi research deps ────

PROFILE = ROOT / "tools" / "localci-env"


def test_localci_profile_has_only_the_pinned_test_runner():
    config = tomllib.loads((PROFILE / "pyproject.toml").read_text(encoding="utf-8"))
    assert config["project"]["dependencies"] == ["pytest==9.1.1"]
    assert config["project"]["requires-python"] == ">=3.11"
    assert config["tool"]["uv"]["package"] is False


def test_localci_lock_contains_only_pytest_closure():
    lock = tomllib.loads((PROFILE / "uv.lock").read_text(encoding="utf-8"))
    packages = {p["name"]: p for p in lock["package"]}
    assert set(packages) == {
        "nagoyaction-localci-tests", "pytest", "pluggy", "packaging",
        "iniconfig", "pygments", "colorama",
    }
    assert packages["pytest"]["version"] == "9.1.1"
    for name, package in packages.items():
        if name == "nagoyaction-localci-tests":
            continue
        assert package["source"] == {"registry": "https://pypi.org/simple"}
        assert package["wheels"]
        assert all(wheel["hash"].startswith("sha256:") for wheel in package["wheels"])


def test_localci_profile_does_not_become_repository_default():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["dependencies"] == []
    assert project["project"]["scripts"] == {"nagoyaction": "nagoyaction:main"}
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    helper = (ROOT / "scripts/ci_checks.py").read_text(encoding="utf-8")
    for job in ("resolve-vendor", "vendor-aoi", "test", "polars-min"):
        assert "tools/localci-env" not in _workflow_job(workflow, job)
    local_job = _workflow_job(workflow, "local-ci")
    assert "scripts/ci_checks.py verify-localci-budgets" in local_job
    assert '"uv", "sync", "--project", "tools/localci-env", "--locked"' in helper
    assert "timeout-minutes: 4" in local_job
    assert "localci-budget-faults.xml" in local_job
    assert "python nagoyaction.py localci run --repeat 10 --seed" in workflow

@pytest.mark.parametrize(("nodes", "going", "expected"), [
    (("good", "skip"), True, ("pass", "skip")),
    (("skip",), True, ("skip",)),
    (("bad", "skip", "good"), True, ("fail", "skip", "pass")),
    (("bad", "skip", "good"), False, ("fail", "not_run", "not_run")),
    (("teardown", "xfail", "xpass", "strict_xpass"), True, ("skip", "skip", "pass", "fail")),
])
def test_batch_observes_actual_pytest_phases(tmp_path, monkeypatch, nodes, going, expected):
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (tmp_path / "test_receipt.py").write_text(
        "import pytest\n"
        "def test_good(): pass\n"
        "def test_bad(): assert False\n"
        "def test_skip(): pytest.skip('fixture unavailable')\n"
        "@pytest.fixture\n"
        "def once():\n"
        "    yield\n"
        "    pytest.skip('teardown skipped')\n"
        "def test_teardown(once): pass\n"
        "@pytest.mark.xfail(reason='known case')\n"
        "def test_xfail(): assert False\n"
        "@pytest.mark.xfail(strict=False)\n"
        "def test_xpass(): pass\n"
        "@pytest.mark.xfail(strict=True)\n"
        "def test_strict_xpass(): pass\n"
    )
    checks = [localci.Check(name, "pytest", f"test_receipt.py::test_{name}") for name in nodes]
    results = localci.run_pytest_batch(checks, 7, cwd=tmp_path, prefix=[sys.executable, "-m", "pytest"], keep_going=going)
    assert tuple(results[name].status for name in nodes) == expected
    if "xfail" in results:
        assert "xfail: known case" in results["xfail"].detail
        assert "teardown skipped" in results["teardown"].detail
    report = localci.run_plan(shards=[checks], master_seed=7, execute=None, execute_pytest=lambda *a: results,
                              keep_going=going, emit=lambda _: None)
    assert report.passed_rounds == 0
    assert report.rounds[0].not_run == expected.count("not_run")
    assert report.stopped is (not going and "fail" in expected)


def test_incomplete_pytest_skip_receipt_fails_closed(tmp_path):
    name = "test_receipt.py::test_skip"
    check = localci.Check("skip", "pytest", name)

    def runner(argv, **kwargs):
        records = ([name, phase, status, ""] for phase, status in (("call", "skipped"), ("teardown", "passed")))
        Path(argv[argv.index("--localci-receipt") + 1]).write_text("".join(json.dumps(record) + "\n" for record in records))
        return Proc(rc=0)

    result = localci.run_pytest_batch([check], 7, cwd=tmp_path, prefix=[], keep_going=True, runner=runner)
    assert result["skip"].status == "not_run"
    assert "missing per-test evidence" in result.batch_error


@pytest.mark.parametrize("keep_going", [False, True])
def test_same_seed_budget_timeout_keeps_later_checks_unexecuted(tmp_path, keep_going):
    checks = [localci.Check(name, "pytest", name) for name in ("first", "second", "third", "fourth")]
    shards = localci.split_shards(checks, 2, 7)
    called = []
    def execute(group, round_seed, going):
        def runner(argv, **kwargs):
            assert kwargs["timeout"] == 900
            called.append(([check.id for check in group], round_seed))
            if len(called) == 1:
                raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
            with Path(argv[argv.index("--localci-receipt") + 1]).open("w") as stream:
                for check in group:
                    for phase in ("setup", "call", "teardown"):
                        stream.write(json.dumps([check.target, phase, "passed", ""]) + "\n")
            return Proc(rc=0)
        return localci.run_pytest_batch(group, round_seed, cwd=tmp_path, prefix=[], keep_going=going, runner=runner)

    report = localci.run_plan(shards=shards, master_seed=7, execute=None, execute_pytest=execute,
                              keep_going=keep_going, emit=lambda _: None)
    for index, (ids, seed) in enumerate(called):
        assert ids == [check.id for check in shards[index]]
        assert seed == localci.mix_seed(7, "round", index + 1)
    assert "timed out" in "\n".join(report.rounds[0].lines)
    assert report.rounds[0].not_run == 2
    assert report.stopped is not keep_going
    assert report.passed_rounds == int(keep_going)


def test_fail_fast_accounts_for_pytest_reordered_results(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (tmp_path / "conftest.py").write_text("def pytest_collection_modifyitems(items): items.reverse()\n")
    (tmp_path / "test_order.py").write_text(
        "def test_bad(): assert False\n"
        "def test_good(): pass\n"
    )
    checks = [localci.Check(name, "pytest", f"test_order.py::test_{name}") for name in ("bad", "good")]
    next_check = localci.Check("later", "pin", "later")

    def execute(group, seed, going):
        return localci.run_pytest_batch(group, seed, cwd=tmp_path,
                                         prefix=[sys.executable, "-m", "pytest"], keep_going=going)

    report = localci.run_plan(shards=[[*checks, next_check]], master_seed=7, keep_going=False,
                              execute=lambda *_: pytest.fail("must not run next group"),
                              execute_pytest=execute, emit=lambda _: None)
    assert report.stopped
    assert report.rounds[0].failed_check == "bad"
    assert any(line.strip() == "[pass] pytest" for line in report.rounds[0].lines)
    assert report.rounds[0].not_run == 1


def test_timeout_preserves_already_completed_test_evidence(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (tmp_path / "test_budget.py").write_text(
        "import time\n"
        "def test_good(): pass\n"
        "def test_hangs(): time.sleep(60)\n"
        "def test_later(): pass\n"
    )
    checks = [localci.Check(name, "pytest", f"test_budget.py::test_{name}") for name in ("good", "hangs", "later")]

    def runner(argv, **kwargs):
        assert kwargs["timeout"] == 900
        return subprocess.run(argv, **dict(kwargs, timeout=1.5))

    results = localci.run_pytest_batch(checks, 7, cwd=tmp_path, prefix=[sys.executable, "-m", "pytest"],
                                      keep_going=True, runner=runner)
    assert [results[check.id].status for check in checks] == ["pass", "fail", "not_run"]
    assert "timed out" in results["hangs"].detail


@pytest.mark.parametrize("session_finish", ["session.exitstatus = 3", "time.sleep(60)"])
def test_pytest_session_failure_preserves_complete_node_evidence(tmp_path, monkeypatch, session_finish):
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (tmp_path / "conftest.py").write_text(
        f"import time\ndef pytest_sessionfinish(session): {session_finish}\n"
    )
    (tmp_path / "test_session.py").write_text(
        "import pytest\n"
        "def test_good(): pass\n"
        "def test_skip(): pytest.skip('reason')\n"
    )
    checks = [localci.Check(name, "pytest", f"test_session.py::test_{name}") for name in ("good", "skip")]
    def runner(argv, **kwargs):
        return subprocess.run(argv, **dict(kwargs, timeout=1.5))

    results = localci.run_pytest_batch(checks, 7, cwd=tmp_path, prefix=[sys.executable, "-m", "pytest"],
                                      keep_going=False, runner=runner)
    assert [results[check.id].status for check in checks] == ["pass", "skip"]
    assert results.batch_error.startswith("pytest")
    plan = localci.run_plan(shards=[checks, []], master_seed=7, execute=None, keep_going=False,
                            emit=lambda _: None, execute_pytest=lambda *_: results)
    assert plan.stopped
    assert plan.rounds[0].failed_check is None
    assert plan.rounds[0].not_run == 0
    assert plan.rounds[0].batch_error == results.batch_error
    assert not plan.rounds[0].passed


def test_pytest_collection_failure_does_not_blame_an_unrun_test(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (tmp_path / "test_collection.py").write_text(
        "raise RuntimeError('fixture collection failed')\n"
        "def test_first(): pass\n"
        "def test_second(): pass\n"
    )
    checks = [localci.Check(name, "pytest", f"test_collection.py::test_{name}") for name in ("first", "second")]
    result = localci.run_pytest_batch(checks, 7, cwd=tmp_path, prefix=[sys.executable, "-m", "pytest"],
                                     keep_going=False)
    assert all(outcome.status == "not_run" for outcome in result.values())
    assert "fixture collection failed" in result.batch_error
    plan = localci.run_plan(shards=[checks], master_seed=7, execute=None, keep_going=False, emit=lambda _: None,
                            execute_pytest=lambda *_: result)
    assert plan.stopped and plan.rounds[0].not_run == 2
    assert plan.rounds[0].failed_check is None


def test_pytest_launch_failure_keeps_all_nodes_unobserved(tmp_path):
    checks = [localci.Check(name, "pytest", name) for name in ("first", "second")]

    def launch(*args, **kwargs):
        raise OSError("pytest executable unavailable")

    result = localci.run_pytest_batch(checks, 7, cwd=tmp_path, prefix=[], keep_going=True, runner=launch)
    assert all(outcome.status == "not_run" for outcome in result.values())
    assert "pytest executable unavailable" in result.batch_error
    plan = localci.run_plan(shards=[checks], master_seed=7, execute=None, keep_going=False, emit=lambda _: None,
                            execute_pytest=launch)
    assert plan.stopped and plan.rounds[0].not_run == 2
    assert plan.rounds[0].failed_check is None


def test_pytest_unittest_subtests_preserve_parent_outcomes(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (tmp_path / "test_subtests_contract.py").write_text(
        "import unittest\n"
        "class Cases(unittest.TestCase):\n"
        "    def test_good(self):\n"
        "        for n in (1, 2):\n"
        "            with self.subTest(n=n): self.assertGreater(n, 0)\n"
        "    def test_bad(self):\n"
        "        for n in (1, 2):\n"
        "            with self.subTest(n=n): self.assertEqual(n, 0)\n"
        "    def test_partial(self):\n"
        "        with self.subTest(n=1): self.skipTest('subcase unavailable')\n"
        "        with self.subTest(n=2): self.assertGreater(2, 0)\n"
    )
    checks = [localci.Check(name, "pytest", f"test_subtests_contract.py::Cases::test_{name}") for name in ("good", "bad", "partial")]
    prefix = [sys.executable, "-m", "pytest"]
    alone = localci.run_pytest_batch(checks[:1], 7, cwd=tmp_path, prefix=prefix, keep_going=True)
    assert alone["good"].status == "pass"
    assert alone.batch_error == ""
    mixed = localci.run_pytest_batch(checks, 7, cwd=tmp_path, prefix=prefix, keep_going=True)
    assert [mixed[check.id].status for check in checks] == ["pass", "fail", "skip"]
    assert "subcase unavailable" in mixed["partial"].detail
    assert mixed.batch_error == ""


@pytest.mark.parametrize("child_prefix", ["", "nagoyaction/"])
def test_batch_receipt_is_not_inherited_by_nested_pytest(tmp_path, monkeypatch, child_prefix):
    # pytest node IDs are relative to the config root, which need not be the
    # directory containing the NagoyAction source (for example, in Aoi).
    config = tmp_path / "pyproject.toml"
    config.write_text("[tool.pytest.ini_options]\n", encoding="utf-8")
    testdir = tmp_path / child_prefix / "tests"
    testdir.mkdir(parents=True)
    (testdir / "test_inner.py").write_text("def test_inner(): pass\n", encoding="utf-8")
    inner_target = f"{child_prefix}tests/test_inner.py::test_inner"
    (testdir / "test_outer.py").write_text(
        "import subprocess, sys\n"
        "def test_outer():\n"
        "    for _ in range(2):\n"
        f"        subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'nagoyaction', "
        f"'-c', {str(config)!r}, {inner_target!r}], check=True)\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    target = f"{child_prefix}tests/test_outer.py::test_outer"
    check = localci.Check("nested", "pytest", target)
    prefix = [sys.executable, "-m", "pytest", "-c", str(config)]
    result = localci.run_pytest_batch([check], 7, cwd=tmp_path, prefix=prefix, keep_going=True)
    assert result["nested"].status == "pass", result.batch_error
    assert not result.batch_error


def test_batch_receipt_diagnostics_distinguish_missing_and_duplicate_phase(tmp_path):
    check = localci.Check("one", "pytest", "test_target.py::test_one")

    def missing(*args, **kwargs):
        return Proc(rc=0)

    def duplicate(argv, **kwargs):
        record = json.dumps([check.target, "setup", "passed", ""]) + "\n"
        Path(argv[argv.index("--localci-receipt") + 1]).write_text(record * 2)
        return Proc(rc=0)

    for runner, diagnostic in [(missing, "receipt not created"), (duplicate, "duplicate pytest phase")]:
        result = localci.run_pytest_batch([check], 7, cwd=tmp_path, prefix=[], keep_going=True, runner=runner)
        assert result["one"].status == "not_run"
        assert diagnostic in result.batch_error


def test_budget_probe_rejects_malformed_cache_metadata_and_missing_binary(tmp_path):
    malformed = _cached_actionlint(tmp_path, "1.7.9")
    (malformed.parent / "actionlint.record.json").write_text("{", encoding="utf-8")
    missing = _cached_actionlint(tmp_path, "1.7.10")
    missing.unlink()
    assert localci.cached_actionlint(tmp_path) is None


def test_budget_probe_missing_executable_is_not_a_pass(tmp_path):
    check = localci.Check("unobserved", "pytest", "test_none.py::test_none")
    result = localci.run_pytest_batch([check], 7, cwd=tmp_path,
                                     prefix=[str(tmp_path / "missing-python")], keep_going=False)
    assert result[check.id].status == "not_run"
    assert "launch failed" in result.batch_error


def test_ci_absence_probe_checks_target_environment(tmp_path, monkeypatch):
    import runpy
    import venv

    main = runpy.run_path(str(ROOT / "scripts" / "ci_checks.py"))["main"]
    module = "nagoyaction_ci_absence_probe_fixture"
    env = tmp_path / "venv"
    builder = venv.EnvBuilder(with_pip=False, symlinks=os.name != "nt")
    builder.create(env)
    context = builder.ensure_directories(env)
    python = context.env_exe
    args = ["assert-unimportable", "--python", python, "--module", module,
            "--cwd", str(tmp_path)]
    monkeypatch.delenv("PYTHONPATH", raising=False)
    assert main(args) == 0
    assert main(["assert-unimportable", "--python", python, "--module", "json",
                 "--cwd", str(tmp_path)]) == 1
    # A broken installation must not be mistaken for a missing package.
    site = Path(context.lib_path) if hasattr(context, "lib_path") else (
        env / "Lib" / "site-packages" if os.name == "nt" else
        env / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
    )
    (site / f"{module}.py").write_text("raise RuntimeError('broken')\n", encoding="utf-8")
    assert main(args) == 1
    with pytest.raises(OSError):
        main(["assert-unimportable", "--python", str(tmp_path / "missing-python"),
              "--module", module])
