"""SHA 解決、uses: のピン、シャード、seed 付き入力の差し替え。ネットワークはモックする。

末尾は任意の self-test 環境（tools/localci-env, docs/nano-localci-tests.md）が Aoi の研究用依存から独立していることの確認。
"""

import hashlib, io, json, os, random, subprocess, sys, tarfile, tomllib, urllib.error, zipfile
from http.client import RemoteDisconnected
from pathlib import Path

import pytest

import nagoyaction as na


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
    na._active_rng = None
    na._substitutions.clear()
    yield
    na._active_rng = None
    na._substitutions.clear()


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


def test_shards_cover_each_check_once_and_stay_balanced():
    items = [f"c{i}" for i in range(10)]
    shards = na.split_shards(items, 3, seed=11)
    assert [len(s) for s in shards] == [4, 3, 3]
    flat = [item for shard in shards for item in shard]
    assert sorted(flat) == items
    assert len(flat) == len(set(flat))
    again = na.split_shards(items, 3, seed=11)
    assert shards == again
    assert na.split_shards(items, 3, seed=12) != shards


def test_empty_shards_when_repeat_exceeds_checks():
    shards = na.split_shards(["only"], 3, seed=1)
    assert sum(len(s) for s in shards) == 1
    assert len(shards) == 3
    assert na.shard_for_round(["only"], 3, 1, 1) == shards[0]


def test_round_seed_is_stable_and_distinct():
    assert na.mix_seed(7, "round", 1) == na.mix_seed(7, "round", 1)
    assert na.mix_seed(7, "round", 1) != na.mix_seed(7, "round", 2)
    assert na.mix_seed(7, "round", 1) != na.mix_seed(8, "round", 1)


def test_substitute_keeps_the_fixed_value_until_a_round_seed_is_active():
    def draw(rng):
        return rng.randrange(10**9)

    # プラグインがセッションの seed を入れていても、明示的に外した状態を検査する。
    previous = na._active_rng
    na._active_rng = None
    try:
        assert na.substitute("n", 1, draw) == 1
        with na.use_seed(5):
            first = na.substitute("n", 1, draw)
        with na.use_seed(5):
            second = na.substitute("n", 1, draw)
        with na.use_seed(6):
            third = na.substitute("n", 1, draw)
        assert first == second and first != 1 and first != third
        assert na.substitute("n", 1, draw) == 1
    finally:
        na._active_rng = previous


def test_sha_shape_survives_substitution():
    value = na.substitute("sha", "ab" * 20, lambda rng: f"{rng.getrandbits(160):040x}")
    assert na.SHA_RE.fullmatch(str(value))


def test_fail_fast_reports_round_shard_and_seed():
    checks = [na.Check(name, "resolve", name) for name in ("a", "b", "c")]
    shards = [[checks[0]], [checks[1]], [checks[2]]]
    lines = []

    def execute(check, seed):
        del seed
        if check.id == "b":
            return na.Outcome("fail", "boom", [])
        return na.Outcome("pass", "ok", [])

    report = na.run_plan(shards=shards, master_seed=5, execute=execute, keep_going=False, emit=lines.append)
    text = "\n".join(lines)
    assert report.stopped and report.passed_rounds == 1
    assert [r.number for r in report.rounds] == [1, 2]
    assert report.rounds[1].failed_check == "b"
    assert report.rounds[1].shard == ["b"]
    assert f"seed={report.rounds[1].seed}" in text
    assert "master=5" in text
    assert "confidence: 1/3 rounds passed, 2/3 completed; stopped" in text


def test_keep_going_finishes_every_round():
    checks = [na.Check(name, "resolve", name) for name in ("a", "b")]
    shards = [[checks[0]], [checks[1]]]

    def execute(check, seed):
        del seed
        return na.Outcome("fail" if check.id == "a" else "pass", check.id, [])

    report = na.run_plan(shards=shards, master_seed=1, execute=execute, keep_going=True, emit=lambda _line: None)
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
    found = na.parse_uses(text)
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
    assert na.classify_pin(SHA_B, latest) == "match"
    assert na.classify_pin(SHA_A, latest) == "outdated"
    assert na.classify_pin("v1", latest, "actions/checkout") == "major"
    assert na.classify_pin("v7", latest, "actions/upload-artifact") == "major"
    assert na.classify_pin("v8", latest, "actions/download-artifact") == "major"
    assert na.classify_pin("v6", latest, "actions/cache") == "major"
    assert na.classify_pin("v7.0.1", latest, "actions/checkout") == "unpinned"
    assert na.classify_pin("v7", latest, "actions/setup-python") == "unpinned"
    assert na.classify_pin("v7", latest, "actions/setup-node") == "unpinned"
    assert na.classify_pin("v10", latest, "astral-sh/setup-uv") == "unpinned"
    assert na.classify_pin("v1", latest, "example/widget") == "unpinned"
    assert na.classify_pin("v1", latest, "myon-bioinformatics/myon-bioinformatics") == "unpinned"
    assert na.classify_pin("main", latest, "myon-bioinformatics/myon-bioinformatics") == "main"   # 🔁 own: follows main
    assert na.classify_pin("main", latest, "example/widget") == "unpinned"
    assert not na.pin_fails("main", True)
    assert na.classify_pin(SHA_A, None) == "no-release"
    assert na.classify_pin("v1", None, "actions/checkout") == "major"
    assert na.classify_pin("v1", None, "actions/setup-python") == "unpinned"
    assert na.pin_fails("outdated", strict=False) is False
    assert na.pin_fails("outdated", strict=True) is True
    assert na.pin_fails("unpinned", strict=False) is False
    assert na.pin_fails("unpinned", strict=True) is True
    assert na.pin_fails("major", strict=True) is False
    assert na.pin_fails("no-release", strict=True) is False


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
    ghi = na._link_provider("gh_identity")
    routes = {}
    for repo in repos:
        prefix = f"repos/{repo}"
        routes[prefix + "/releases/latest"] = release
        routes[prefix + "/git/ref/tags/v7.0.1"] = {
            "ref": "refs/tags/v7.0.1", "object": {"type": "commit", "sha": SHA_B},
        }
    session = na.Session(ROOT, runner=lambda *a, **k: pytest.fail("no git subprocess"), actionlint=None)
    with ghi.request_stub(routes):
        old = na.Check("pin:old", "pin", "actions/checkout@" + SHA_A, ref=SHA_A, repo="actions/checkout")
        with na.use_seed(9):
            outcome = session._pin(old)
            inputs = na.take_substitutions()
        assert outcome.ok and "outdated" in outcome.detail
        assert inputs[0]["name"] == "sha_probe" and inputs[0]["value"] != "0" * 40
        session.strict = True
        assert session._pin(old).status == "fail"
        current = na.Check("pin:new", "pin", "actions/checkout@" + SHA_B, ref=SHA_B, repo="actions/checkout")
        assert session._pin(current).status == "pass"
        assert "matches v7.0.1" in session._pin(current).detail
        for repo, ref in (
            ("actions/checkout", "v7"),
            ("actions/upload-artifact", "v7"),
            ("actions/download-artifact", "v8"),
            ("actions/cache", "v6"),
        ):
            major = na.Check(f"pin:{repo}", "pin", f"{repo}@{ref}", ref=ref, repo=repo)
            outcome = session._pin(major)
            assert outcome.status == "pass", outcome.detail
            assert "moving major" in outcome.detail
        for repo in ("actions/setup-python", "actions/setup-node", "astral-sh/setup-uv"):
            tagged = na.Check(f"pin:{repo}", "pin", f"{repo}@v7", ref="v7", repo=repo)
            outcome = session._pin(tagged)
            assert outcome.status == "fail"
            assert "not a SHA pin" in outcome.detail
        for ref in ("v10.3.0", ""):
            movable = na.Check(f"pin:{ref or 'bare'}", "pin", "actions/checkout@" + ref, ref=ref, repo="actions/checkout")
            assert session._pin(movable).status == "fail"
            assert "not a SHA pin" in session._pin(movable).detail
        session.strict = False
        assert session._pin(movable).ok


def test_pin_without_a_release_is_not_a_strict_failure():
    repo = "myon-bioinformatics/myon-bioinformatics"
    ghi = na._link_provider("gh_identity")
    routes = {f"repos/{repo}": {"id": 638801160, "full_name": repo}}
    session = na.Session(ROOT, runner=lambda *a, **k: pytest.fail("no git subprocess"), strict=True)
    check = na.Check("pin:re", "pin", "org/repo@" + SHA_A, ref=SHA_A, repo=repo)
    with ghi.request_stub(routes):
        outcome = session._pin(check)
    assert outcome.ok and "no release" in outcome.detail


def test_known_sources_and_vendor_lock(tmp_path):
    ids = {s.repo: s.repository_id for s in na.SOURCES}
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
    repos = [s.repo for s in na.sources_for(tmp_path)]
    assert repos.count("myon-bioinformatics/markdown") == 1
    extra = next(s for s in na.sources_for(tmp_path) if s.repo == "example/new-vendor")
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
    with pytest.raises(na.LocalCIError):
        na.sources_for(tmp_path)


def _verified_routes(source, *, sha=SHA_C):
    repo = f"repos/{source.repo}"
    return {
        repo: {"id": source.repository_id, "full_name": source.repo, "visibility": "public",
               "private": False, "archived": False, "default_branch": "main"},
        f"{repo}/git/ref/heads/main": {"ref": "refs/heads/main", "object": {"type": "commit", "sha": sha}},
    }


@pytest.mark.parametrize("change", [
    {"id": 1}, {"full_name": "myon-bioinformatics/web-ui"}, {"private": True},
    {"visibility": "private"}, {"archived": True}, {"default_branch": "develop"},
])
def test_pswb_canonical_identity_retains_strict_checks(change):
    source = next(s for s in na.SOURCES if s.key == "pysaiyanweboo")
    ghi = na._link_provider("gh_identity")
    assert source.env == "PYSAIYANWEBOO_SHA"
    assert source.repo == "myon-bioinformatics/PySaiyanWeBoo"
    routes = _verified_routes(source)
    repo = f"repos/{source.repo}"
    calls = []
    with ghi.request_stub(routes, calls):
        resolved = na.resolve_source(source)
    assert resolved.sha == SHA_C
    assert na.env_pairs([resolved]) == [("PYSAIYANWEBOO_SHA", SHA_C), ("PYSAIYANWEBOO_REPOSITORY_ID", "1382466695")]
    assert calls == [repo, f"{repo}/git/ref/heads/main"]
    routes[repo] = {**routes[repo], **change}
    calls.clear()
    with ghi.request_stub(routes, calls), pytest.raises(na.LocalCIError):
        na.resolve_source(source)
    assert calls == [repo]


def test_resolve_checks_repository_id_and_ref_forms():
    source = na.SOURCES[0]
    ghi = na._link_provider("gh_identity")
    repo = f"repos/{source.repo}"
    routes = _verified_routes(source)
    routes[f"{repo}/commits/{SHA_A}"] = {"sha": SHA_A}
    for branch in ("topic", "feature"):
        routes[f"{repo}/git/ref/heads/{branch}"] = {
            "ref": f"refs/heads/{branch}", "object": {"type": "commit", "sha": SHA_C},
        }
    with ghi.request_stub(routes):
        direct = na.resolve_source(source, SHA_A.upper())
        assert direct.sha == SHA_A and direct.how == "commit"
        assert na.resolve_source(source, "topic").how == "refs/heads/topic"
        assert na.resolve_source(source, "refs/heads/feature").how == "refs/heads/feature"
        for bad in ("bad ref", "refs/tags/v1", "a/../b"):
            with pytest.raises(na.LocalCIError):
                na.resolve_source(source, bad)
    routes[f"{repo}/commits/{SHA_A}"] = {"sha": SHA_B}
    with ghi.request_stub(routes), pytest.raises(na.LocalCIError, match="resolved_commit_mismatch"):
        na.resolve_source(source, SHA_A)


def test_discovered_source_requires_canonical_verified_identity():
    source = na.Source("new", "NEW_SHA", "example/new-vendor", None)
    ghi = na._link_provider("gh_identity")
    repo = f"repos/{source.repo}"
    routes = _verified_routes(na.Source("new", "NEW_SHA", source.repo, 123))
    calls = []
    with ghi.request_stub(routes, calls):
        item = na.resolve_source(source)
    assert item.repository_id == 123 and item.sha == SHA_C
    assert calls == [repo, repo, f"{repo}/git/ref/heads/main"]


def test_latest_release_uses_verified_annotated_commit():
    ghi = na._link_provider("gh_identity")
    prefix = "repos/actions/checkout"
    routes = {
        prefix + "/releases/latest": {"tag_name": "v1"},
        prefix + "/git/ref/tags/v1": {"ref": "refs/tags/v1",
            "object": {"type": "tag", "sha": SHA_A}},
        prefix + "/git/tags/" + SHA_A: {"sha": SHA_A,
            "object": {"type": "commit", "sha": SHA_B}},
    }
    with ghi.request_stub(routes):
        assert na.latest_release("actions/checkout") == ("v1", SHA_B)


def test_env_file_github_output_and_provenance(tmp_path, monkeypatch):
    resolved = [na.Resolved(na.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)]
    text = na.format_env(resolved)
    assert f"AOI_SHA={SHA_A}" in text
    assert "AOI_REPOSITORY_ID=1402862784" in text
    output = na.format_github_output(resolved)
    assert f"sha={SHA_A}" in output and f"aoi_sha={SHA_A}" in output
    assert na.provenance_mode("schedule", "refs/heads/main") == "strict"
    assert na.provenance_mode("push", "refs/heads/main") == "strict"
    assert na.provenance_mode("push", "refs/heads/other") == "report-only"
    assert na.provenance_mode("pull_request", "refs/pull/1/merge") == "report-only"
    summary = na.format_step_summary(resolved, "report-only")
    assert f"Resolved `{SHA_A}` from `refs/heads/main`." in summary
    assert "Source-hash provenance: report-only." in summary

    monkeypatch.setattr(na, "resolve_sources", lambda *a, **k: resolved)
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "gh.out"))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "sum.md"))
    monkeypatch.setenv("EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    assert na.localci_main(["resolve", "--root", str(tmp_path), "--github-output", "--env-file", str(tmp_path / "refs.env")]) == 0
    assert "strict" in (tmp_path / "sum.md").read_text(encoding="utf-8")
    assert f"AOI_SHA={SHA_A}" in (tmp_path / "refs.env").read_text(encoding="utf-8")


_ACTIONLINT_RELEASE = "https://api.github.com/repos/jdx/arbitre/releases/tags/v2.7.1"
_ASSET = "jactionlint_2.7.1_linux_amd64.tar.gz"


def _actionlint_blob():
    payload = b"#!/bin/sh\necho jactionlint\n"
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w:gz") as tar:
        info = tarfile.TarInfo("jactionlint")
        info.size = len(payload)
        info.mode = 0o755
        tar.addfile(info, io.BytesIO(payload))
    blob = archive.getvalue()
    digest = hashlib.sha256(blob).hexdigest()
    checksums = f"{digest}  {_ASSET}\n".encode()
    checksum_digest = hashlib.sha256(checksums).hexdigest()
    release = {"tag_name": "v2.7.1", "assets": [
        {"name": _ASSET, "browser_download_url": "https://example.test/a.tar.gz", "digest": "sha256:" + digest},
        {"name": "jactionlint_2.7.1_checksums.txt", "browser_download_url": "https://example.test/checksums.txt", "digest": "sha256:" + checksum_digest},
    ]}
    routes = {
        _ACTIONLINT_RELEASE: release,
        "https://example.test/a.tar.gz": blob,
        "https://example.test/checksums.txt": checksums,
    }
    return payload, digest, routes


def test_actionlint_rejects_an_incompatible_release(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    opener = Opener({_ACTIONLINT_RELEASE: {"tag_name": "v3.0.0", "assets": []}})
    with pytest.raises(na.LocalCIError, match="expected jactionlint v2.7.1"):
        na.ensure_actionlint(tmp_path, opener=opener, system="Linux", machine="x86_64")
    assert opener.urls == [_ACTIONLINT_RELEASE]


def test_checksum_and_actionlint_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    payload, digest, routes = _actionlint_blob()
    opener = Opener(routes)
    record = na.ensure_actionlint(tmp_path, opener=opener, system="Linux", machine="x86_64")
    assert record.binary.read_bytes() == payload
    assert record.tag == "v2.7.1"
    assert record.asset == _ASSET
    assert record.sha256 == digest
    assert record.via == "release"
    before = len(opener.urls)
    again = na.ensure_actionlint(tmp_path, opener=opener, system="Linux", machine="x86_64")
    assert again.binary == record.binary
    assert again.sha256 == digest
    assert opener.urls[before:] == [_ACTIONLINT_RELEASE]
    routes["https://example.test/a.tar.gz"] = b"tampered"
    with pytest.raises(na.LocalCIError, match="checksum mismatch"):
        na.ensure_actionlint(tmp_path / "other", opener=Opener(routes), system="Linux", machine="x86_64")
    assert na.checksum_for(digest + " *" + _ASSET + "\n", _ASSET) == digest
    with pytest.raises(na.LocalCIError, match="tag was not resolved"):
        na.actionlint_argv(None, ["ci.yml"], None)
    argv = na.actionlint_argv(None, ["ci.yml"], None, go_ref="v2.7.1")
    assert argv[:3] == ["go", "run", "github.com/jdx/jactionlint/v2/cmd/jactionlint@v2.7.1"]
    assert "@latest" not in " ".join(argv)
    assert "--shellcheck=" in argv
    assert argv[3:6] == ["--profile", "correctness", "--color"]
    assert not any("ignore" in arg for arg in argv)
    assert na.actionlint_argv(record.binary, ["ci.yml"], "/usr/bin/shellcheck")[-3:] == ["--shellcheck", "/usr/bin/shellcheck", "ci.yml"]


@pytest.mark.parametrize("asset", ["https://example.test/a.tar.gz", "https://example.test/checksums.txt"])
@pytest.mark.parametrize("persistent", [False, True])
def test_actionlint_download_retries_only_disconnection(tmp_path, monkeypatch, capsys, asset, persistent):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    payload, digest, routes = _actionlint_blob()
    opener = Opener(routes)
    attempts = []

    def disconnect(req, timeout=60):
        attempts.append(req.full_url)
        if req.full_url == asset and (persistent or attempts.count(asset) == 1):
            raise RemoteDisconnected("Remote end closed connection without response")
        return opener(req, timeout=timeout)

    if persistent:
        with pytest.raises(na.LocalCIError, match="Remote end closed connection"):
            na.ensure_actionlint(tmp_path, opener=disconnect, system="Linux", machine="x86_64")
        assert not list(tmp_path.rglob("jactionlint.record.json"))
    else:
        record = na.ensure_actionlint(tmp_path, opener=disconnect, system="Linux", machine="x86_64")
        assert record.binary.read_bytes() == payload
        assert record.sha256 == digest
    assert attempts.count(asset) == 2
    assert attempts.count(_ACTIONLINT_RELEASE) == 1
    assert capsys.readouterr().err.count("retrying once") == 1


def test_actionlint_http_error_is_not_retried(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    _, _, routes = _actionlint_blob()
    asset = "https://example.test/a.tar.gz"
    routes[asset] = http_error(asset, 403)
    opener = Opener(routes)
    with pytest.raises(na.LocalCIError, match="download 403"):
        na.ensure_actionlint(tmp_path, opener=opener, system="Linux", machine="x86_64")
    assert opener.urls == [_ACTIONLINT_RELEASE, asset]
    assert not list(tmp_path.rglob("jactionlint.record.json"))


def test_actionlint_retry_preserves_checksum_gate(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    _, _, routes = _actionlint_blob()
    asset = "https://example.test/a.tar.gz"
    routes[asset] = b"tampered"
    opener = Opener(routes)
    attempts = []

    def disconnect(req, timeout=60):
        attempts.append(req.full_url)
        if req.full_url == asset and attempts.count(asset) == 1:
            raise RemoteDisconnected("Remote end closed connection without response")
        return opener(req, timeout=timeout)

    with pytest.raises(na.LocalCIError, match="checksum mismatch"):
        na.ensure_actionlint(tmp_path, opener=disconnect, system="Linux", machine="x86_64")
    assert attempts.count(asset) == 2
    assert not list(tmp_path.rglob("jactionlint.record.json"))


def test_jactionlint_windows_archive_and_retired_binary_name():
    filename = na.actionlint_archive("2.7.1", "Windows", "amd64")
    assert filename == "jactionlint_2.7.1_windows_amd64.zip"
    for member in ("jactionlint.exe", "actionlint.exe"):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr(member, b"binary fixture")
        if member == "jactionlint.exe":
            assert na.extract_actionlint(archive.getvalue(), filename) == b"binary fixture"
        else:
            with pytest.raises(na.LocalCIError, match="jactionlint binary missing"):
                na.extract_actionlint(archive.getvalue(), filename)


def test_github_actions_fails_closed_without_go(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(na.shutil, "which", lambda name: "/usr/bin/go" if name == "go" else None)
    _payload, _digest, routes = _actionlint_blob()
    routes["https://example.test/a.tar.gz"] = b"tampered"
    calls = []

    def runner(argv, **kwargs):
        calls.append(argv)
        return Proc()

    session = na.Session(tmp_path, opener=Opener(routes), runner=runner)
    with pytest.raises(na.LocalCIError, match="checksum mismatch"):
        session.prepare_actionlint()
    assert session.actionlint_record is None
    assert calls == []
    download = dict(routes)
    download["https://example.test/a.tar.gz"] = http_error("https://example.test/a.tar.gz", 500)
    with pytest.raises(na.LocalCIError, match="download 500"):
        na.ensure_actionlint(tmp_path / "download", opener=Opener(download), system="Linux", machine="x86_64")
    missing = {_ACTIONLINT_RELEASE: http_error(_ACTIONLINT_RELEASE, 404)}
    with pytest.raises(na.LocalCIError, match="GitHub API 404"):
        na.ensure_actionlint(tmp_path / "lookup", opener=Opener(missing), system="Linux", machine="x86_64")


def test_local_go_fallback_uses_the_resolved_tag(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(na.shutil, "which", lambda name: "/usr/bin/go" if name == "go" else None)
    _payload, _digest, routes = _actionlint_blob()
    routes["https://example.test/a.tar.gz"] = b"tampered"
    calls = []

    def runner(argv, **kwargs):
        calls.append(list(argv))
        return Proc()

    session = na.Session(tmp_path, opener=Opener(routes), runner=runner)
    record = session.prepare_actionlint()
    assert record.via == "go"
    assert record.tag == "v2.7.1"
    assert record.asset == _ASSET
    assert record.sha256 == ""
    assert record.binary is None
    outcome = session._actionlint(na.Check("actionlint:ci.yml", "actionlint", "ci.yml"))
    assert outcome.ok
    assert calls and calls[0][2] == "github.com/jdx/jactionlint/v2/cmd/jactionlint@v2.7.1"
    assert all("@latest" not in part for part in calls[0])
    broken = {_ACTIONLINT_RELEASE: http_error(_ACTIONLINT_RELEASE, 404)}
    with pytest.raises(na.LocalCIError, match="GitHub API 404"):
        na.ensure_actionlint(tmp_path / "lookup", opener=Opener(broken), system="Linux", machine="x86_64")


def test_run_records_actionlint_next_to_resolved_shas(tmp_path, monkeypatch):
    record = na.ActionlintRecord("v2.7.1", _ASSET, "ab" * 32, None, "release")
    checks = [
        na.Check("resolve:myon-bioinformatics/Aoi", "resolve", "myon-bioinformatics/Aoi", repo="myon-bioinformatics/Aoi"),
        na.Check("actionlint:.github/workflows/ci.yml", "actionlint", ".github/workflows/ci.yml"),
    ]
    monkeypatch.setattr(
        na, "prepare_pytest",
        lambda *args, **kwargs: (checks, [], tmp_path, [sys.executable, "-m", "pytest"], None),
    )

    class FakeSession:
        def __init__(self, *args, **kwargs):
            self.resolved = {}

        def prepare_actionlint(self):
            return record

        def execute(self, check):
            if check.kind == "resolve":
                item = na.Resolved(na.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)
                self.resolved[item.source.repo] = item
            return na.Outcome("pass", "ok", [])

    monkeypatch.setattr(na, "Session", FakeSession)
    summary = tmp_path / "summary.md"
    env_file = tmp_path / "refs.env"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    lines = []
    rc = na.run_local(
        tmp_path, repeat=1, seed=3, keep_going=False, strict=False,
        pytest_paths=None, skip_pytest=True, env_file=env_file, emit=lines.append,
    )
    text = "\n".join(lines)
    assert rc == 0
    assert f"actionlint tag=v2.7.1 asset={_ASSET} sha256={'ab' * 32} via=release" in text
    assert f"AOI_SHA={SHA_A}" in text
    body = summary.read_text(encoding="utf-8")
    assert f"`{SHA_A}`" in body
    assert f"Tag: `v2.7.1`" in body
    assert f"Asset: `{_ASSET}`" in body
    assert f"sha256: `{'ab' * 32}`" in body
    saved = env_file.read_text(encoding="utf-8")
    assert f"AOI_SHA={SHA_A}" in saved
    assert "ACTIONLINT_TAG=v2.7.1" in saved
    assert f"ACTIONLINT_ASSET={_ASSET}" in saved
    assert f"ACTIONLINT_SHA256={'ab' * 32}" in saved


def _write_duplicate_refs(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join([
            "# localci resolved refs. source: gh_identity verified_repo_ref",
            "AOI_SHA=" + ("1" * 40),
            "ACTIONLINT_TAG=v0.0.1",
            "AOI_SHA=" + ("2" * 40),
            "",
            "ACTIONLINT_TAG=v0.0.2",
            "MYON_BIOINFORMATICS_SHA=" + ("3" * 40),
            f"MYON_BIOINFORMATICS_SHA={SHA_B}",
            "# localci resolved refs. source: gh_identity verified_repo_ref",
            "NOT_AN_ASSIGNMENT",
            "ACTIONLINT_SHA256=cc",
            "ACTIONLINT_SHA256=dd",
        ]) + "\n",
        encoding="utf-8",
    )


def _collapsed_refs() -> str:
    return "\n".join([
        "# localci resolved refs. source: gh_identity verified_repo_ref",
        f"AOI_SHA={SHA_A}",
        "ACTIONLINT_TAG=v2.7.1",
        f"MYON_BIOINFORMATICS_SHA={SHA_B}",
        f"ACTIONLINT_SHA256={'ab' * 32}",
        "AOI_REPOSITORY_ID=1402862784",
        f"ACTIONLINT_ASSET={_ASSET}",
    ]) + "\n"


def test_refs_env_collapses_an_existing_file_of_duplicates(tmp_path):
    path = tmp_path / ".localci" / "refs.env"
    _write_duplicate_refs(path)
    resolved = [na.Resolved(na.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)]
    record = na.ActionlintRecord("v2.7.1", _ASSET, "ab" * 32, None, "release")
    na.write_env_file(path, resolved)
    na.write_actionlint_env(path, record)
    once = path.read_text(encoding="utf-8")
    na.write_env_file(path, resolved)
    na.write_actionlint_env(path, record)
    twice = path.read_text(encoding="utf-8")
    assert once == twice == _collapsed_refs()
    keys = [line.split("=", 1)[0] for line in twice.splitlines() if "=" in line]
    assert keys == list(dict.fromkeys(keys))
    assert twice.count("# localci resolved refs") == 1
    assert "NOT_AN_ASSIGNMENT" not in twice
    assert "AOI_SHA=" + ("1" * 40) not in twice
    assert "ACTIONLINT_TAG=v0.0.2" not in twice
    fresh = tmp_path / "fresh.env"
    na.rewrite_env_file(
        fresh,
        [*na.env_pairs(resolved), *na.actionlint_pairs(record)],
        header=na._ENV_HEADER,
    )
    assert fresh.read_text(encoding="utf-8") == na.format_env(resolved) + na.format_actionlint_env(record)
    na.write_actionlint_env(path, na.ActionlintRecord("v2.7.1", _ASSET, "", None, "go"))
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

    monkeypatch.setattr(na.os, "replace", fail_replace)
    resolved = [na.Resolved(na.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)]
    with pytest.raises(OSError, match="disk"):
        na.write_env_file(path, resolved)
    assert path.read_text(encoding="utf-8") == original
    assert seen and seen[0][0].parent == path.parent and seen[0][1] == path
    assert list(path.parent.iterdir()) == [path]


def test_run_local_refs_env_stays_one_line_per_key(tmp_path, monkeypatch):
    record = na.ActionlintRecord("v2.7.1", _ASSET, "ab" * 32, None, "release")
    checks = [
        na.Check("resolve:myon-bioinformatics/Aoi", "resolve", "myon-bioinformatics/Aoi", repo="myon-bioinformatics/Aoi"),
        na.Check("actionlint:.github/workflows/ci.yml", "actionlint", ".github/workflows/ci.yml"),
    ]
    monkeypatch.setattr(
        na, "prepare_pytest",
        lambda *args, **kwargs: (checks, [], tmp_path, [sys.executable, "-m", "pytest"], None),
    )

    class FakeSession:
        def __init__(self, *args, **kwargs):
            self.resolved = {}

        def prepare_actionlint(self):
            return record

        def execute(self, check):
            if check.kind == "resolve":
                item = na.Resolved(na.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)
                self.resolved[item.source.repo] = item
            return na.Outcome("pass", "ok", [])

    monkeypatch.setattr(na, "Session", FakeSession)
    env_file = tmp_path / ".localci" / "refs.env"
    _write_duplicate_refs(env_file)

    def run():
        return na.run_local(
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
    assert na.parse_collect_only(stdout) == ["tests/test_a.py::test_one"]
    spaced = 'tests/test_a.py::test_link[[t](a.md "title")-expected0]\n1 test collected in 0.01s\n'
    assert na.parse_collect_only(spaced) == ['tests/test_a.py::test_link[[t](a.md "title")-expected0]']
    (tmp_path / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    (tmp_path / "test_bad.py").write_text("import does_not_exist_localci\n", encoding="utf-8")
    nodeids, limits = na.collect_pytest(["test_ok.py", "test_bad.py"], tmp_path)
    assert nodeids == ["test_ok.py::test_ok"]
    assert limits


def test_strict_local_selection_rejects_missing_pytest_path(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(na, "SOURCES", ())
    assert na.localci_main([
        "run", "--root", str(tmp_path), "--strict", "--pytest", "missing_tests",
    ]) == 1
    assert "missing_tests" in capsys.readouterr().err


def test_strict_local_selection_rejects_partial_collection_before_execution(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(na, "SOURCES", ())
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (tmp_path / "test_ok.py").write_text(
        "from pathlib import Path\ndef test_ok(): Path('ran').touch()\n", encoding="utf-8",
    )
    (tmp_path / "test_bad.py").write_text("import does_not_exist_localci\n", encoding="utf-8")
    assert na.localci_main([
        "run", "--root", str(tmp_path), "--strict",
        "--pytest", "test_ok.py", "--pytest", "test_bad.py",
    ]) == 1
    assert "ERROR collecting test_bad.py" in capsys.readouterr().err
    assert not (tmp_path / "ran").exists()


@pytest.mark.parametrize("returncode,nodeids", [(2, "test_ok.py::test_ok\n"), (5, ""), (0, "")])
def test_strict_local_selection_rejects_unsummarized_collection_exit(tmp_path, returncode, nodeids):
    (tmp_path / "test_ok.py").touch()
    with pytest.raises(na.LocalCIError, match="pytest collection"):
        na.build_checks(tmp_path, pytest_paths=["test_ok.py"], skip_pytest=False,
                        strict=True, runner=lambda *args, **kwargs: Proc(returncode, nodeids))


def test_strict_missing_pytest_cli_fails_before_runtime_and_network(tmp_path):
    result = subprocess.run([
        sys.executable, "-S", str(ROOT / "nagoyaction.py"), "localci", "run", "--strict",
        "--root", str(tmp_path), "--pytest", "missing_tests",
    ], capture_output=True, text=True, timeout=10)
    assert result.returncode == 1
    assert "pytest selection incomplete: pytest path がない: missing_tests" in result.stderr
    assert not (tmp_path / ".localci").exists()


def test_strict_local_selection_rejects_missing_pytest_runtime(tmp_path, monkeypatch):
    (tmp_path / "test_ok.py").touch()
    monkeypatch.setattr(na, "importlib_pytest", lambda: None)
    with pytest.raises(na.LocalCIError, match="pytest が見つからない"):
        na.build_checks(tmp_path, pytest_paths=["test_ok.py"], skip_pytest=False, strict=True)


def test_local_selection_keeps_report_only_limits_and_explicit_skip(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(na, "SOURCES", ())
    checks, limits = na.build_checks(tmp_path, pytest_paths=["missing_tests"], skip_pytest=False)
    assert not checks and any("missing_tests" in limit for limit in limits)
    assert na.localci_main([
        "run", "--root", str(tmp_path), "--strict", "--skip-pytest", "--pytest", "missing_tests",
    ]) == 0
    assert "pytest path" not in capsys.readouterr().out


def test_strict_local_selection_allows_valid_tests_without_workflows_and_empty_shards(tmp_path, monkeypatch):
    monkeypatch.setattr(na, "SOURCES", ())
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (tmp_path / "test_ok.py").write_text("def test_ok(): pass\n", encoding="utf-8")
    assert na.localci_main([
        "run", "--root", str(tmp_path), "--strict", "--pytest", "test_ok.py", "--repeat", "3",
    ]) == 0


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
    assert "needs: [follow-main]" in resolve
    assert all("needs: [changes, resolve-vendor, follow-main]" in _workflow_job(text, job) for job in ("test", "polars-min"))
    assert "python nagoyaction.py localci resolve --github-output" in resolve
    assert "sha: ${{ steps.resolve.outputs.sha }}" in resolve
    assert "AOI_REPOSITORY_ID" not in resolve
    polars = _workflow_job(text, "polars-min")
    assert "scripts/ci_checks.py overlay-aoi --aoi .test-deps/aoi --expected-sha" in polars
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
    # 🐺🎭 The sentinel wraps the seeded full local CI and returns its exit code; the parent's shared action fetches the
    # providers, gates the declared propositions and keeps the observation. The skip-pytest lane stays unwrapped.
    assert local_job.count("uses: myon-bioinformatics/myon-bioinformatics/.github/actions/sentinel@main") == 2
    full_if = "        if: github.event_name == 'schedule' || needs.changes.outputs.product_changed != 'true'\n"
    fetch, full, gate = (local_job.split(f"      - name: {name}\n", 1)[1].split("      - name: ", 1)[0] for name in (
        "Fetch the sentinel and its gate providers", "Run full local CI", "Gate and preserve the full local CI observation"))
    assert fetch.startswith(full_if) and "          stage: fetch\n          path: .test-deps/sentinel\n" in fetch
    assert full.startswith("        id: full_localci\n") and full_if in full and "GITHUB_TOKEN: ${{ github.token }}" in full
    assert " ".join(full.split("        run: >-\n", 1)[1].split()) == (
        'python -S .test-deps/sentinel/erroroadrunner/erroroadrunner.py run --timeout 900 --summary'
        ' --report-json "$RUNNER_TEMP/localci-sentinel/sentinel.json" --facts-json "$RUNNER_TEMP/localci-sentinel/sentinel-facts.json"'
        ' --require "finishes=timed_out == false" --require "not_hung=hung == false"'
        ' --expect "keeps_talking=longest_silence_seconds < 120" --'
        ' python nagoyaction.py localci run --repeat 10 --seed "${{ github.run_id }}" --strict')
    assert gate.startswith("        if: ${{ !cancelled() && steps.full_localci.conclusion != 'skipped' }}\n")
    assert ("          stage: gate\n          path: .test-deps/sentinel\n          observation: ${{ runner.temp }}/localci-sentinel\n"
            "          scope: ${{ github.run_id }}/attempt-${{ github.run_attempt }}/full-localci\n          artifact: localci-sentinel\n") in gate
    assert "erroroadrunner" not in local_job.split("      - name: Run local CI (skip pytest)\n", 1)[1]
    assert "AOI_REF_INPUT:" not in text
    parity = _workflow_job(text, "python-result-parity")
    assert "github.event_name != 'schedule'" in parity
    assert '"script":"nagoyaction.py","args":["linkcheck","--json"]' in parity
    assert "compare-python-results@main" in parity
    assert "workflow_dispatch:" not in text
    assert "github.run_id" in text
    assert "timeout-minutes: 40" in text
    assert "--self-tests" not in text
    assert "--pytest tests/test_localci.py" not in text
    pinned = "".join(_workflow_job(text, name) for name in ("resolve-vendor", "test", "polars-min", "local-ci"))
    uses = na.parse_uses(text)
    assert uses
    for item in uses:
        repo, ref = item["repo"], item["ref"]
        assert na.SHA_RE.fullmatch(ref.lower()) or (ref == "main" and repo.startswith("myon-bioinformatics/")), item
    assert "actions/setup-python" not in text
    assert "astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2" in text
    assert "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1" in text
    assert "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2" in text
    assert "actions/checkout@v7" not in text
    assert "actions/upload-artifact@v7" not in text
    uses = na.parse_uses(pinned)
    checkout = [item["ref"] for item in uses if item["repo"] == "actions/checkout"]
    assert checkout and set(checkout) == {"3d3c42e5aac5ba805825da76410c181273ba90b1"}
    assert not [item for item in uses if item["repo"] == "actions/setup-python"]
    uv = [item["ref"] for item in uses if item["repo"] == "astral-sh/setup-uv"]
    assert set(uv) == {"36300bab3f61b84e19f32b6bd26b7897f3c7e951"}
    upload = [item["ref"] for item in uses if item["repo"] == "actions/upload-artifact"]
    # JUnit and sentinel observation in test, budget evidence in local-ci.
    assert upload == ["cf430e030ddbb5b0abf93d22962f4752f3646cd9"] * 3



def test_daily_checks_bind_to_the_verified_follow_main_candidate():
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for name in ("python-result-parity", "rfp-contract", "real-local-forge",
                 "resolve-vendor", "test", "polars-min", "local-ci"):
        job = _workflow_job(text, name)
        assert "follow-main]" in job
        assert "needs.follow-main.result == 'success'" in job
        assert "github.event_name != 'schedule'" in job
        assert "ref: ${{ github.event_name != 'schedule' && github.sha || needs.follow-main.outputs.result-commit-sha }}" in job
        assert "Verify scheduled checkout tree" in job
        assert "scheduled-checkout@main" in job
        assert "tree-sha: ${{ needs.follow-main.outputs.result-tree-sha }}" in job
    collector = _workflow_job(text, "failure-identity")
    assert "follow-main]" in collector
    assert "github.event_name == 'schedule' && needs.follow-main.outputs.result-commit-sha" in collector
    assert "needs.follow-main.result == 'success'" in collector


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
    assert ('pytest -q -c pyproject.toml nagoyaction/tests '
            'tests/test_canonical_package_integration.py::CanonicalPackages::test_pipeline '
            'tests/test_aoi_cli_args.py::LiveLauncherTests::test_real_child_inherits_stdin_stdout_stderr_exit_and_flags --junitxml=') in full


def test_long_test_files_run_once_beside_the_rest_and_both_reports_reach_the_collector():
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    job = _workflow_job(text, "test")
    runs = [line.split("run: ", 1)[1].split() for line in job.splitlines() if "pytest -q -c pyproject.toml" in line]
    assert len(runs) == 2
    long, suite = runs
    # 🐺 Err-o-RoadRunner's sentinel wraps the rest of the suite and returns pytest's exit code; the propositions are declared on the command.
    watch, rest = suite[:suite.index("--")], suite[suite.index("--") + 1:]
    assert watch == [
        "python", "-S", '"$GITHUB_WORKSPACE/.test-deps/erroroadrunner/erroroadrunner.py"', "run", "--timeout", "300", "--summary",
        "--junit", '"$GITHUB_WORKSPACE/reports/junit.xml"',
        "--report-json", '"$GITHUB_WORKSPACE/build/sentinel/sentinel.json"',
        "--facts-json", '"$GITHUB_WORKSPACE/build/sentinel/sentinel-facts.json"',
        "--require", '"finishes=timed_out', "==", 'false"', "--require", '"not_hung=hung', "==", 'false"',
        "--expect", '"keeps_talking=longest_silence_seconds', "<", '120"']
    assert "erroroadrunner.py" not in long
    head = ["uv", "run", "--locked", "--python", '"${{', "matrix.python", '}}"', "pytest", "-q", "-c", "pyproject.toml"]
    assert long[:len(head)] == rest[:len(head)] == head
    files = long[len(head):-1]
    assert len(set(files)) == len(files) >= 1
    assert all((ROOT / "tests" / Path(name).name).is_file() and name == f"nagoyaction/tests/{Path(name).name}" for name in files)
    assert long[-1] == '--junitxml="$GITHUB_WORKSPACE/reports/junit-long.xml"'
    # Every file started beside the full directory is excluded from it, and nothing else is.
    assert rest[len(head)] == "nagoyaction/tests"
    assert [arg for arg in rest if arg.startswith("--ignore")] == [f"--ignore={name}" for name in files]
    assert '--junitxml="$GITHUB_WORKSPACE/reports/junit.xml"' in rest
    steps = [line.strip() for line in job.splitlines() if line.startswith("      - ")]
    start = steps.index("- name: Run the long test files with JUnit")
    assert steps[start + 1:start + 6] == [
        "- name: Test with JUnit", "- wait: pytest_long", "- name: Preserve JUnit report",
        "- name: Gate the suite observation on its declared propositions", "- name: Preserve sentinel observation"]
    # 🎭 This checkout's own role-report gates the observation once the long files have joined (PythDRagoras judges each condition).
    observed = "        if: ${{ !cancelled() && hashFiles('build/sentinel/sentinel-facts.json') != '' }}\n"
    gate = job.split("      - name: Gate the suite observation on its declared propositions\n", 1)[1].split("      - ", 1)[0]
    assert gate.startswith(observed) and gate.count("\n") == 3 and gate.splitlines()[1].split() == [
        "run:", "python", "-S", "nagoyaction.py", "role-report", "build/sentinel/sentinel-facts.json",
        "--observation", "run=build/sentinel/sentinel-facts.json",
        "--scope", '"${{', "github.run_id", "}}/attempt-${{", "github.run_attempt", "}}/py${{", "matrix.python", '}}"',
        "--onto-source", ".test-deps/onto/onto.py", "--pyth-source", ".test-deps/pyth/pythlib/conditions.py",
        "--saka-source", ".test-deps/saka/sakalib/metrics.py", "--report", "build/sentinel/role-report.json"]
    # Not junit-*: the collector's expected reports and the reports/ artifact stay as they are.
    kept = job.split("      - name: Preserve sentinel observation\n", 1)[1].split("      - ", 1)[0]
    assert kept.startswith(observed + "        uses: actions/upload-artifact@")
    assert ("          name: sentinel-py${{ matrix.python }}\n          path: build/sentinel/\n"
            "          if-no-files-found: error\n          retention-days: 14\n") in kept
    fetched = job.split("      - name: Run the long test files with JUnit\n", 1)[0]
    for name, repository, path, sparse in (
            ("Fetch the sentinel (Err-o-RoadRunner)", "Err-o-RoadRunner", "erroroadrunner", "|\n            /erroroadrunner.py\n"),
            ("Fetch the graph provider (ONTO)", "ONTO", "onto", "/onto.py\n"),
            ("Fetch the condition judge (PythDRagoras)", "PythDRagoras", "pyth", "/pythlib/conditions.py\n"),
            ("Fetch the proportion provider (SakAnalytics)", "SakAnalytics", "saka", "/sakalib/metrics.py\n")):
        step = fetched.split(f"      - name: {name}\n", 1)[1].split("      - ", 1)[0]
        assert step.startswith("        uses: actions/checkout@")
        assert (f"          repository: myon-bioinformatics/{repository}\n          ref: main\n          path: .test-deps/{path}\n"
                f"          persist-credentials: false\n          sparse-checkout: {sparse}") in step
        assert "          sparse-checkout-cone-mode: false\n" in step
    background = job.split("      - name: Run the long test files with JUnit\n", 1)[1].split("      - ", 1)[0]
    assert "        id: pytest_long\n        background: true\n" in background and "if:" not in background
    assert job.count("background: true") == 1 and "continue-on-error" not in job
    upload = job.split("      - name: Preserve JUnit report\n", 1)[1].split("      - ", 1)[0]
    assert "if: always()" in upload and "path: reports/\n" in upload and "if-no-files-found: error" in upload
    collector = _workflow_job(text, "failure-identity")
    for version in ("3.12", "3.15"):
        assert f'"junit-py{version}/junit.xml","junit-py{version}/junit-long.xml"' in collector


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


def test_pytest_plugin_preserves_collection_order_without_changing_shards(tmp_path):
    classes = ("Alpha", "Beta", "Gamma")
    declared = [f"{name}::test_{letter}" for name in classes for letter in "abcd"]
    source = "import unittest\ndef record(value):\n    open('seen', 'a', encoding='utf-8').write(value + '\\n')\n"
    for name in classes:
        source += (f"class {name}(unittest.TestCase):\n"
                   f"    @classmethod\n    def setUpClass(cls): record('setup:{name}')\n")
        for letter in "abcd":
            source += f"    def test_{letter}(self): record('{name}::test_{letter}')\n"
    from concurrent.futures import ThreadPoolExecutor
    from nagoyalib import load_cli_args

    cli = load_cli_args()
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    # Nested localci runs already have a resource budget and an outer input log.
    nested = bool(env.pop("LOCALCI_INPUT_LOG", None))
    workers = 1
    if os.environ.get("GITHUB_ACTIONS") == "true" and not nested:
        yourself = cli.load_vendored("nagoyaction_ci_yourself", ROOT / "vendor/yourself.py")
        facts = yourself.resource_facts()
        cpus = facts["usable_cpus"] or facts["cpus"] or 1
        quota = facts["cpu_limit"]
        workers = max(1, min(2, cpus, int(quota) if quota is not None else cpus))

    def observe(case):
        preserve, round_no = case
        work = tmp_path / f"{int(preserve)}-{round_no}"
        work.mkdir()
        (work / "test_classes.py").write_text(source, encoding="utf-8")
        proc = cli.run_command(
            cli.Command((sys.executable, "-m", "pytest", "-p", "nagoyaction", "-q", "test_classes.py",
                         "--localci-repeat", "4", "--localci-round", str(round_no), "--localci-seed", "7",
                         *(["--localci-preserve-order"] if preserve else []))),
            cwd=work, env=env, timeout=60, max_output_bytes=1_000_000,
        )
        assert proc.executed and not proc.timed_out and not proc.output_limited and proc.returncode == 0, proc.stdout + proc.stderr
        return (work / "seen").read_text(encoding="utf-8").splitlines()

    cases = [(preserve, round_no) for preserve in (False, True) for round_no in range(1, 5)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        observations = dict(zip(cases, pool.map(observe, cases), strict=True))
    observed = {}
    for preserve in (False, True):
        observed[preserve] = []
        for round_no in range(1, 5):
            events = observations[preserve, round_no]
            seen = [event for event in events if not event.startswith("setup:")]
            observed[preserve].append(seen)
            if preserve:
                assert seen == [node for node in declared if node in seen]
                assert [event for event in events if event.startswith("setup:")] == [
                    f"setup:{name}" for name in classes if any(node.startswith(name + "::") for node in seen)]
        flat = [node for part in observed[preserve] for node in part]
        assert sorted(flat) == declared
        assert len(flat) == len(set(flat))
        assert [len(part) for part in observed[preserve]] == [3, 3, 3, 3]
    assert all(set(before) == set(after) for before, after in zip(observed[False], observed[True]))
    assert observed[False] != observed[True]  # the default still uses shuffled order


@pytest.mark.parametrize("repeat,round_no,seed", [
    (None, None, None), (None, "1", "7"), ("4", None, "7"), ("4", "1", None),
    ("0", "1", "7"), ("-1", "1", "7"), ("4", "0", "7"), ("4", "5", "7"),
    ("4", "1", "bad"), ("4", "1", ""),
])
def test_pytest_plugin_preserve_order_rejects_incomplete_or_invalid_shards(tmp_path, repeat, round_no, seed):
    (tmp_path / "test_unrun.py").write_text("raise RuntimeError('collection must not start')\n", encoding="utf-8")
    argv = [sys.executable, "-m", "pytest", "-p", "nagoyaction", "--localci-preserve-order"]
    for option, value in (("repeat", repeat), ("round", round_no), ("seed", seed)):
        if value is not None:
            argv.extend(["--localci-" + option, value])
    proc = subprocess.run(argv, cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(ROOT)},
                          capture_output=True, text=True, check=False)
    assert proc.returncode == 4, proc.stdout + proc.stderr
    assert "--localci-preserve-order requires" in proc.stderr
    assert "collection must not start" not in proc.stdout + proc.stderr


@pytest.mark.parametrize("round_no,code", [(1, 1), (2, 5)])
def test_pytest_plugin_preserve_order_keeps_failure_and_empty_shard_evidence(tmp_path, round_no, code):
    import xml.etree.ElementTree as ET

    (tmp_path / "test_failure.py").write_text(
        "import unittest\nclass Cases(unittest.TestCase):\n"
        "    def test_bad(self): self.fail('failure survives sharding')\n", encoding="utf-8")
    report, receipt = tmp_path / "result.xml", tmp_path / "outcomes.jsonl"
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "nagoyaction", "-q", "test_failure.py",
         "--localci-repeat", "2", "--localci-round", str(round_no), "--localci-seed", "7",
         "--localci-preserve-order", "--junitxml", str(report), "--localci-receipt", str(receipt)],
        cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(ROOT)}, capture_output=True, text=True, check=False,
    )
    assert proc.returncode == code, proc.stdout + proc.stderr
    cases = list(ET.parse(report).iter("testcase"))
    if round_no == 1:
        assert len(cases) == 1 and cases[0].attrib["name"] == "test_bad"
        assert "failure survives sharding" in cases[0].find("failure").attrib["message"]
        phases = [json.loads(line) for line in receipt.read_text(encoding="utf-8").splitlines()]
        assert any(phase[1:3] == ["call", "failed"] for phase in phases)
    else:
        assert cases == []
        assert not receipt.exists()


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
    checks = [na.Check(name, "resolve", name, repo=name) for name in ("a", "b")]
    monkeypatch.setattr(na, "build_checks", lambda *a, **k: (checks, ["pytest が見つからない"]))

    class FakeSession:
        def __init__(self, *args, **kwargs):
            self.resolved = {}

        def execute(self, check):
            if check.id == "b":
                return na.Outcome("fail", "boom", [])
            return na.Outcome("pass", "ok", [])

    monkeypatch.setattr(na, "Session", FakeSession)
    lines = []
    rc = na.run_local(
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
    resolved = na.Resolved(na.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)
    calls = []

    def runner(argv, **kwargs):
        calls.append(argv)
        assert kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"
        if argv[1:] == ["rev-parse", "HEAD"]:
            return Proc(stdout=SHA_B + "\n")
        return Proc(stdout="")

    with pytest.raises(na.LocalCIError, match="does not match"):
        na.checkout_aoi(tmp_path, resolved, runner=runner)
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
    resolved = na.Resolved(na.SOURCES[0], sha, "refs/heads/main", 1402862784)
    dest = na.checkout_aoi(tmp_path / "work", resolved, remote=str(origin))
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
    result = na._link_provider("gh_identity").overlay_checkout(repo, aoi, "nagoyaction", write=True)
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

    checks, _limits, cwd, prefix, resolved = na.prepare_pytest(
        tmp_path, pytest_paths=None, skip_pytest=False, self_tests=True,
        aoi_ref="", runner=runner, emit=lambda _line: None,
    )
    assert resolved is None
    assert cwd == tmp_path
    assert prefix[:3] == [sys.executable, "-m", "pytest"]
    assert any(check.target.endswith("test_localci.py::test_one") for check in checks)
    assert not any(cmd[:2] == ["git", "clone"] for cmd in calls)


def test_full_suite_checks_out_the_resolved_sha(tmp_path, monkeypatch):
    sha = "c" * 40
    resolved = na.Resolved(na.SOURCES[0], sha, "refs/heads/main", 1402862784)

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

    monkeypatch.setattr(na, "resolve_source", resolve_source)
    monkeypatch.setattr(na, "checkout_aoi", checkout)
    from types import SimpleNamespace
    provider = SimpleNamespace(overlay_checkout=overlay, GitInspectionError=RuntimeError)
    monkeypatch.setattr(na, "_link_provider", lambda name: provider if name == "gh_identity" else None)
    monkeypatch.setattr(na, "collect_aoi_tests", collect)
    checks, limits, cwd, prefix, got = na.prepare_pytest(
        tmp_path, pytest_paths=None, skip_pytest=False, self_tests=False,
        aoi_ref="topic", runner=lambda *args, **kwargs: Proc(), emit=lambda _line: None,
    )
    assert got.sha == sha
    assert cwd == tmp_path / ".localci" / "aoi"
    assert prefix[:4] == ["uv", "run", "--locked", "--python"]
    assert prefix[4:7] == ["3.12", "pytest", "-c"]
    assert "nagoyaction/tests" not in prefix
    assert any(check.id == "pytest:nagoyaction/tests/test_x.py::test_y" for check in checks)
    assert any("workflow" in item for item in limits)


def test_workflow_plan_reuses_one_listing_and_source_registry(tmp_path, monkeypatch):
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text("steps:\n  - uses: actions/checkout@" + SHA_A + "\n", encoding="utf-8")
    (workflows / "pages.yaml").write_text("steps:\n  - uses: actions/upload-artifact@" + SHA_B + "\n", encoding="utf-8")
    lock = tmp_path / "vendor.lock.json"
    lock.write_text(json.dumps({"schema": "vendor-lock/1", "files": [{"repository": "example/new-vendor"}]}),
                    encoding="utf-8")
    counts = {"files": 0, "sources": 0}
    files, sources = na.workflow_files, na.sources_for

    def listing(root):
        counts["files"] += 1
        return files(root)

    def registry(root):
        counts["sources"] += 1
        return sources(root)

    monkeypatch.setattr(na, "workflow_files", listing)
    monkeypatch.setattr(na, "sources_for", registry)
    resolved = []

    def resolve(source, ref):
        resolved.append(source)
        return na.Resolved(source, SHA_A, "main", source.repository_id or 123)

    monkeypatch.setattr(na, "resolve_source", resolve)
    checks, limits = na.workflow_checks(tmp_path)
    n = len(na.SOURCES) + 1
    assert not limits
    assert [c.kind for c in checks] == ["resolve"] * n + ["actionlint"] * 2 + ["pin"] * 2
    assert [c.repo for c in checks[-2:]] == ["actions/checkout", "actions/upload-artifact"]
    session = na.Session(tmp_path)
    for check in checks[:n]:
        assert session.execute(check).ok
    assert resolved == [c.source for c in checks[:n]]
    assert resolved[-1].repo == "example/new-vendor"
    assert counts == {"files": 1, "sources": 1}
    with pytest.raises(na.LocalCIError, match="planned source"):
        session.execute(na.Check("bad", "resolve", "example/new-vendor", repo="example/new-vendor"))


def test_aoi_collection_failure_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(na.shutil, "which", lambda name: "/usr/bin/uv" if name == "uv" else None)

    def runner(argv, **kwargs):
        del kwargs
        assert argv[:2] == ["uv", "run"]
        assert "--continue-on-collection-errors" not in argv
        assert argv[-1] == "nagoyaction/tests"
        return Proc(rc=2, stderr="ERROR collecting nagoyaction/tests/test_x.py")

    with pytest.raises(na.LocalCIError, match="テスト収集に失敗"):
        na.collect_aoi_tests(tmp_path, runner=runner)


def test_session_reuses_the_checked_out_sha():
    resolved = na.Resolved(na.SOURCES[0], SHA_A, "refs/heads/main", 1402862784)
    session = na.Session(ROOT, aoi_resolved=resolved, runner=lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("git")))
    check = next(c for c in na.workflow_checks(ROOT)[0] if c.id == "resolve:myon-bioinformatics/Aoi")
    outcome = session._resolve(check)
    assert outcome.ok and SHA_A in outcome.detail
    assert session.resolved["myon-bioinformatics/Aoi"].sha == SHA_A


def test_pytest_shard_runs_as_one_batch_and_stops():
    checks = [
        na.Check("pin:a", "pin", "a"),
        na.Check("pytest:t1", "pytest", "t1"),
        na.Check("pytest:t2", "pytest", "t2"),
        na.Check("resolve:z", "resolve", "z"),
    ]
    seen = []

    def execute(check, seed):
        del seed
        seen.append(("one", check.id))
        return na.Outcome("pass", "ok", [])

    def execute_pytest(group, rseed, keep_going):
        seen.append(("batch", [check.id for check in group], rseed, keep_going))
        return {
            "pytest:t1": na.Outcome("pass", "", []),
            "pytest:t2": na.Outcome("fail", "boom\ntrace", []),
        }

    report = na.run_plan(
        shards=[checks], master_seed=4, execute=execute, keep_going=False,
        emit=lambda _line: None, execute_pytest=execute_pytest,
    )
    assert seen[0] == ("one", "pin:a")
    assert seen[1][0] == "batch"
    assert seen[1][1] == ["pytest:t1", "pytest:t2"]
    assert seen[1][2] == na.mix_seed(4, "round", 1)
    assert seen[1][3] is False
    assert ("one", "resolve:z") not in seen
    assert report.rounds[0].failed_check == "pytest:t2"


def test_pytest_batch_names_the_failed_node(tmp_path):
    checks = [
        na.Check("pytest:tests/test_a.py::test_one", "pytest", "tests/test_a.py::test_one"),
        na.Check("pytest:tests/test_a.py::test_two", "pytest", "tests/test_a.py::test_two"),
    ]

    def runner(argv, **kwargs):
        assert kwargs["cwd"] == tmp_path
        assert "--localci-round-seed" in argv
        assert argv[argv.index("--localci-round-seed") + 1] == "9"
        assert "-x" in argv
        assert argv[-2:] == ["tests/test_a.py::test_one", "tests/test_a.py::test_two"]
        Path(argv[argv.index("--localci-receipt") + 1]).write_text(json.dumps(["tests/test_a.py::test_one", "call", "failed", ""]) + "\n")
        return Proc(rc=1, stdout="F\nFAILED tests/test_a.py::test_one - assert 0\n")

    outcomes = na.run_pytest_batch(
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
        rng = random.Random(na.mix_seed(11, "pytest:" + node))
        return str(rng.randrange(10**9))

    assert (tmp_path / "a.txt").read_text(encoding="utf-8") == expected("test_nodes.py::test_a")
    assert (tmp_path / "b.txt").read_text(encoding="utf-8") == expected("test_nodes.py::test_b")
    assert (tmp_path / "a.txt").read_text(encoding="utf-8") != (tmp_path / "b.txt").read_text(encoding="utf-8")



def test_lint_runs_only_actionlint_and_pin_checks(tmp_path, monkeypatch):
    # 🔍 `lint` (= nagoyaction actionlint): workflow checks only; no SHA resolution, pytest or Aoi checkout.
    checks = [na.Check("r", "resolve", "r", repo="r"), na.Check("a", "actionlint", "ci.yml", file="ci.yml"),
              na.Check("p", "pin", "x/y@v1", file="ci.yml", ref="v1", repo="x/y"), na.Check("t", "pytest", "t")]
    monkeypatch.setattr(na, "build_checks", lambda *a, **k: (list(checks), []))
    monkeypatch.setattr(na, "checkout_aoi", lambda *a, **k: pytest.fail("lint must not check out Aoi"))
    ran, made = [], {}

    class FakeSession:
        def __init__(self, *args, **kwargs):
            made.update(kwargs)
            self.resolved = {}

        def prepare_actionlint(self):
            return None

        def execute(self, check):
            ran.append(check.kind)
            return na.Outcome("fail" if check.kind == "actionlint" else "pass", "x", [])

    monkeypatch.setattr(na, "Session", FakeSession)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(repo)  # the default root is where you are
    rc = na.localci_main(["lint", "--strict", "--seed", "5"])
    assert rc == 1
    assert sorted(ran) == ["actionlint", "pin"]  # a failing actionlint does not hide the pin result
    assert made["strict"] is True
    assert made["cache"] == tmp_path / "cache" / "nagoyaction" / "localci"
    assert not (repo / ".localci").exists()  # linting another repository writes nothing into it


def test_nagoyaction_actionlint_and_localci_require_explicit_execution(monkeypatch, capsys):
    import nagoyaction
    seen = []
    monkeypatch.setattr(na, "run_local", lambda root, **kw: seen.append(kw) or 0)
    assert nagoyaction.main(["actionlint", "--strict"]) == 0
    assert seen[-1]["kinds"] == na.LINT_KINDS and seen[-1]["strict"] and seen[-1]["skip_pytest"]
    assert seen[-1]["best_effort"] is False  # --strict: 検査できないものは失敗
    assert nagoyaction.main(["actionlint"]) == 0
    assert seen[-1]["best_effort"] is True
    assert nagoyaction.main(["localci", "run", "--repeat", "3", "--skip-pytest"]) == 0
    assert seen[-1].get("kinds") is None and seen[-1]["repeat"] == 3
    count = len(seen)
    for retired in (["actionlint", "--all"], ["localci"], ["localci", "--skip-pytest"]):
        with pytest.raises(SystemExit) as exc:
            nagoyaction.main(retired)
        assert exc.value.code == 2
    assert len(seen) == count
    assert nagoyaction.main(["--json", "actionlint"]) == 0  # the global flag before the subcommand still routes
    with pytest.raises(SystemExit) as exc:
        nagoyaction.main(["actionlint", "--help"])
    assert exc.value.code == 0
    assert "usage: nagoyaction actionlint" in capsys.readouterr().out


# ── best effort（nagoyaction actionlint）: 取得できない・届かない環境では fail でなく skip ──
ACTIONLINT_API = "https://api.github.com/repos/jdx/arbitre/releases/tags/v2.7.1"


def _cached_actionlint(cache, version):
    home = cache / "jactionlint" / version
    home.mkdir(parents=True)
    binary = home / "jactionlint"
    binary.write_text("#!/bin/sh\n")
    binary.chmod(0o755)
    (home / "jactionlint.record.json").write_text(json.dumps({"tag": "v" + version, "asset": "a.tar.gz", "sha256": "ab" * 32}))
    return binary


def _unreachable(url):
    return urllib.error.URLError(f"no route to {url}")


def test_local_actionlint_prefers_newest_verified_cache_then_path_then_none(tmp_path):
    which = {"jactionlint": "/opt/bin/jactionlint"}.get
    assert na.local_actionlint(tmp_path, "why", which=which).via == "path"
    assert na.local_actionlint(tmp_path, "why", which=lambda name: None) == na.ActionlintRecord("", "", "", None, "none", "why")
    _cached_actionlint(tmp_path, "1.7.9")
    newest = _cached_actionlint(tmp_path, "1.7.10")  # 10 > 9: 文字列順ではない
    (tmp_path / "jactionlint" / "1.8.0").mkdir()  # 記録の無い版は使わない
    record = na.local_actionlint(tmp_path, "why", which=which)
    assert (record.via, record.tag, record.binary, record.note) == ("cache", "v1.7.10", newest, "why")


def test_retired_backend_cache_and_path_are_not_reused(tmp_path):
    old = tmp_path / "actionlint" / "99.0.0"
    old.mkdir(parents=True)
    binary = old / "actionlint"
    binary.write_text("#!/bin/sh\n")
    binary.chmod(0o755)
    (old / "actionlint.record.json").write_text(json.dumps({
        "tag": "v99.0.0", "asset": "actionlint_99.0.0_linux_amd64.tar.gz",
        "sha256": "ab" * 32,
    }))
    record = na.local_actionlint(tmp_path, "offline", which={"actionlint": str(binary)}.get)
    assert record.via == "none" and record.binary is None


def test_best_effort_unreachable_skips_and_asks_github_only_once(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(na.shutil, "which", lambda name: None)
    opener = Opener({ACTIONLINT_API: _unreachable(ACTIONLINT_API)})
    session = na.Session(tmp_path, opener=opener, runner=lambda *a, **k: pytest.fail("nothing to run"), best_effort=True)
    lint = session.execute(na.Check("a", "actionlint", "ci.yml", file="ci.yml"))
    assert lint.status == "skip" and "no route" in lint.detail
    sha_pin = session.execute(na.Check("p", "pin", "x/y", file="ci.yml", ref="a" * 40, repo="x/y"))
    tag_pin = session.execute(na.Check("q", "pin", "x/z", file="ci.yml", ref="v1", repo="x/z"))
    assert sha_pin.status == tag_pin.status == "skip"
    assert "SHA ピン。" in sha_pin.detail and "SHA ピンではない" in tag_pin.detail
    assert opener.urls == [ACTIONLINT_API]  # 届かないと分かったら、残りは問い合わせない（タイムアウト待ちを重ねない）


def test_best_effort_http_error_skips_that_repo_only(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    ghi = na._link_provider("gh_identity")
    blocked = "repos/x/y/releases/latest"
    routes = {blocked: ghi.Error("permission_or_rate_limit"),
              "repos/x/z": {"id": 123, "full_name": "x/z"}}
    calls = []
    session = na.Session(tmp_path, runner=lambda *a, **k: pytest.fail("no git"), best_effort=True, actionlint=None)
    with ghi.request_stub(routes, calls):
        first = session.execute(na.Check("p", "pin", "x/y", file="ci.yml", ref="a" * 40, repo="x/y"))
        again = session.execute(na.Check("p2", "pin", "x/y", file="ci.yml", ref="a" * 40, repo="x/y"))
        other = session.execute(na.Check("q", "pin", "x/z", file="ci.yml", ref="a" * 40, repo="x/z"))
    assert first.status == again.status == "skip" and "permission_or_rate_limit" in first.detail
    assert other.status == "pass" and not session.offline
    assert calls.count(blocked) == 1


def test_best_effort_uses_cached_actionlint_when_latest_is_unknown(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    binary = _cached_actionlint(tmp_path / ".localci", "1.7.7")
    calls = []

    def runner(argv, **kwargs):
        calls.append(argv)
        return Proc()

    session = na.Session(tmp_path, opener=Opener({ACTIONLINT_API: http_error(ACTIONLINT_API, 403)}), runner=runner, best_effort=True)
    assert session.execute(na.Check("a", "actionlint", "ci.yml", file="ci.yml")).status == "pass"
    assert calls[0][0] == str(binary)
    assert "取得済みの v1.7.7 を使う" in na.format_best_effort_line(session.actionlint_record)


@pytest.mark.parametrize("best_effort, in_actions", [(False, False), (True, True)])
def test_strict_and_github_actions_still_fail_closed(tmp_path, monkeypatch, best_effort, in_actions):
    monkeypatch.setenv("GITHUB_ACTIONS", "true" if in_actions else "")
    _cached_actionlint(tmp_path / ".localci", "1.7.7")
    session = na.Session(tmp_path, opener=Opener({ACTIONLINT_API: _unreachable(ACTIONLINT_API)}), best_effort=best_effort)
    with pytest.raises(na.LocalCIError):
        session.prepare_actionlint()


def test_lint_exit_code_is_zero_with_skips_and_strict_stops(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(na.shutil, "which", lambda name: None)
    workflows = tmp_path / "repo" / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text("on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n")

    def lint(best_effort, out):
        return na.run_local(
            tmp_path / "repo", repeat=1, seed=1, keep_going=True, strict=not best_effort, pytest_paths=None, skip_pytest=True,
            env_file=tmp_path / "refs.env", kinds=na.LINT_KINDS, cache=tmp_path / "cache", best_effort=best_effort, token="",
            opener=lambda req, timeout=60: (_ for _ in ()).throw(_unreachable(req.full_url)),
            runner=lambda *a, **k: pytest.fail("nothing to run"), emit=out.append)

    out = []
    assert lint(True, out) == 0
    assert "[skip] round 1/1（2/2 件は skip）" in out
    assert "⚠️ best effort: 2 件は検査できず [skip]。何も確かめていない。失敗にするなら --strict" in out
    assert not (tmp_path / "refs.env").exists()  # 使った actionlint が無いので記録もしない
    with pytest.raises(na.Unreachable):  # main() はこれを exit 1 にする
        lint(False, [])


# ──── nano profile: the optional self-test environment stays independent of Aoi research deps ────

PROFILE = ROOT / "tools" / "localci-env"


def test_localci_profile_has_only_the_pinned_test_runner():
    config = tomllib.loads((PROFILE / "pyproject.toml").read_text(encoding="utf-8"))
    assert config["project"]["dependencies"] == ["pytest==9.1.1"]
    assert config["project"]["requires-python"] == ">=3.12"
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
    for job in ("resolve-vendor", "test", "polars-min"):
        assert "tools/localci-env" not in _workflow_job(workflow, job)
    local_job = _workflow_job(workflow, "local-ci")
    assert "scripts/ci_checks.py verify-localci-budgets" in local_job
    assert '"uv", "sync", "--project", "tools/localci-env", "--locked"' in helper
    assert "timeout-minutes: 4" in local_job
    assert "localci-budget-faults.xml" in local_job
    # The probe prices CPU time with the vCPU table entry of this job's own runs-on label.
    assert "runs-on: ubuntu-latest" in local_job
    assert "--runner-label ubuntu-latest" in local_job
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
    checks = [na.Check(name, "pytest", f"test_receipt.py::test_{name}") for name in nodes]
    results = na.run_pytest_batch(checks, 7, cwd=tmp_path, prefix=[sys.executable, "-m", "pytest"], keep_going=going)
    assert tuple(results[name].status for name in nodes) == expected
    if "xfail" in results:
        assert "xfail: known case" in results["xfail"].detail
        assert "teardown skipped" in results["teardown"].detail
    report = na.run_plan(shards=[checks], master_seed=7, execute=None, execute_pytest=lambda *a: results,
                              keep_going=going, emit=lambda _: None)
    assert report.passed_rounds == 0
    assert report.rounds[0].not_run == expected.count("not_run")
    assert report.stopped is (not going and "fail" in expected)


def test_incomplete_pytest_skip_receipt_fails_closed(tmp_path):
    name = "test_receipt.py::test_skip"
    check = na.Check("skip", "pytest", name)

    def runner(argv, **kwargs):
        records = ([name, phase, status, ""] for phase, status in (("call", "skipped"), ("teardown", "passed")))
        Path(argv[argv.index("--localci-receipt") + 1]).write_text("".join(json.dumps(record) + "\n" for record in records))
        return Proc(rc=0)

    result = na.run_pytest_batch([check], 7, cwd=tmp_path, prefix=[], keep_going=True, runner=runner)
    assert result["skip"].status == "not_run"
    assert "missing per-test evidence" in result.batch_error


@pytest.mark.parametrize("keep_going", [False, True])
def test_same_seed_budget_timeout_keeps_later_checks_unexecuted(tmp_path, keep_going):
    checks = [na.Check(name, "pytest", name) for name in ("first", "second", "third", "fourth")]
    shards = na.split_shards(checks, 2, 7)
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
        return na.run_pytest_batch(group, round_seed, cwd=tmp_path, prefix=[], keep_going=going, runner=runner)

    report = na.run_plan(shards=shards, master_seed=7, execute=None, execute_pytest=execute,
                              keep_going=keep_going, emit=lambda _: None)
    for index, (ids, seed) in enumerate(called):
        assert ids == [check.id for check in shards[index]]
        assert seed == na.mix_seed(7, "round", index + 1)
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
    checks = [na.Check(name, "pytest", f"test_order.py::test_{name}") for name in ("bad", "good")]
    next_check = na.Check("later", "pin", "later")

    def execute(group, seed, going):
        return na.run_pytest_batch(group, seed, cwd=tmp_path,
                                         prefix=[sys.executable, "-m", "pytest"], keep_going=going)

    report = na.run_plan(shards=[[*checks, next_check]], master_seed=7, keep_going=False,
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
    checks = [na.Check(name, "pytest", f"test_budget.py::test_{name}") for name in ("good", "hangs", "later")]

    def runner(argv, **kwargs):
        assert kwargs["timeout"] == 900
        return subprocess.run(argv, **dict(kwargs, timeout=1.5))

    results = na.run_pytest_batch(checks, 7, cwd=tmp_path, prefix=[sys.executable, "-m", "pytest"],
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
    checks = [na.Check(name, "pytest", f"test_session.py::test_{name}") for name in ("good", "skip")]
    def runner(argv, **kwargs):
        return subprocess.run(argv, **dict(kwargs, timeout=1.5))

    results = na.run_pytest_batch(checks, 7, cwd=tmp_path, prefix=[sys.executable, "-m", "pytest"],
                                      keep_going=False, runner=runner)
    assert [results[check.id].status for check in checks] == ["pass", "skip"]
    assert results.batch_error.startswith("pytest")
    plan = na.run_plan(shards=[checks, []], master_seed=7, execute=None, keep_going=False,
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
    checks = [na.Check(name, "pytest", f"test_collection.py::test_{name}") for name in ("first", "second")]
    result = na.run_pytest_batch(checks, 7, cwd=tmp_path, prefix=[sys.executable, "-m", "pytest"],
                                     keep_going=False)
    assert all(outcome.status == "not_run" for outcome in result.values())
    assert "fixture collection failed" in result.batch_error
    plan = na.run_plan(shards=[checks], master_seed=7, execute=None, keep_going=False, emit=lambda _: None,
                            execute_pytest=lambda *_: result)
    assert plan.stopped and plan.rounds[0].not_run == 2
    assert plan.rounds[0].failed_check is None


def test_pytest_launch_failure_keeps_all_nodes_unobserved(tmp_path):
    checks = [na.Check(name, "pytest", name) for name in ("first", "second")]

    def launch(*args, **kwargs):
        raise OSError("pytest executable unavailable")

    result = na.run_pytest_batch(checks, 7, cwd=tmp_path, prefix=[], keep_going=True, runner=launch)
    assert all(outcome.status == "not_run" for outcome in result.values())
    assert "pytest executable unavailable" in result.batch_error
    plan = na.run_plan(shards=[checks], master_seed=7, execute=None, keep_going=False, emit=lambda _: None,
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
    checks = [na.Check(name, "pytest", f"test_subtests_contract.py::Cases::test_{name}") for name in ("good", "bad", "partial")]
    prefix = [sys.executable, "-m", "pytest"]
    alone = na.run_pytest_batch(checks[:1], 7, cwd=tmp_path, prefix=prefix, keep_going=True)
    assert alone["good"].status == "pass"
    assert alone.batch_error == ""
    mixed = na.run_pytest_batch(checks, 7, cwd=tmp_path, prefix=prefix, keep_going=True)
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
    check = na.Check("nested", "pytest", target)
    prefix = [sys.executable, "-m", "pytest", "-c", str(config)]
    result = na.run_pytest_batch([check], 7, cwd=tmp_path, prefix=prefix, keep_going=True)
    assert result["nested"].status == "pass", result.batch_error
    assert not result.batch_error


def test_batch_receipt_diagnostics_distinguish_missing_and_duplicate_phase(tmp_path):
    check = na.Check("one", "pytest", "test_target.py::test_one")

    def missing(*args, **kwargs):
        return Proc(rc=0)

    def duplicate(argv, **kwargs):
        record = json.dumps([check.target, "setup", "passed", ""]) + "\n"
        Path(argv[argv.index("--localci-receipt") + 1]).write_text(record * 2)
        return Proc(rc=0)

    for runner, diagnostic in [(missing, "receipt not created"), (duplicate, "duplicate pytest phase")]:
        result = na.run_pytest_batch([check], 7, cwd=tmp_path, prefix=[], keep_going=True, runner=runner)
        assert result["one"].status == "not_run"
        assert diagnostic in result.batch_error


def test_budget_probe_rejects_malformed_cache_metadata_and_missing_binary(tmp_path):
    malformed = _cached_actionlint(tmp_path, "1.7.9")
    (malformed.parent / "jactionlint.record.json").write_text("{", encoding="utf-8")
    missing = _cached_actionlint(tmp_path, "1.7.10")
    missing.unlink()
    assert na.cached_actionlint(tmp_path) is None


def test_budget_probe_missing_executable_is_not_a_pass(tmp_path):
    check = na.Check("unobserved", "pytest", "test_none.py::test_none")
    result = na.run_pytest_batch([check], 7, cwd=tmp_path,
                                     prefix=[str(tmp_path / "missing-python")], keep_going=False)
    assert result[check.id].status == "not_run"
    assert "launch failed" in result.batch_error


@pytest.mark.skipif(sys.platform != "linux", reason="the budget probe observes Linux processes")
@pytest.mark.parametrize("rss_pages", [0, 2])
@pytest.mark.parametrize("cpu_values,error", [
    ((2.0, 3.25), None), ((2.0, 2.0), None),
    ((None, 3.25), "child CPU start unobserved: PermissionError"),
    ((2.0, None), "child CPU end unobserved: PermissionError"),
    ((2.0, 1.0), "child CPU counter decreased"),
])
def test_budget_probe_uses_real_yourself_snapshot_and_selects_worker_descendants(
        tmp_path, monkeypatch, rss_pages, cpu_values, error):
    import runpy

    probe = runpy.run_path(str(ROOT / "scripts" / "localci_budget_probe.py"))
    run = probe["sample_run"]
    namespace = run.__globals__
    observe = probe["yourself"].process_rss_snapshot
    for pid, ppid, pages in [(101, 0, rss_pages), (102, 101, rss_pages),
                              (103, 102, rss_pages), (901, 99, 100)]:
        process = tmp_path / str(pid)
        process.mkdir()
        fields = ["S", str(ppid), *(["0"] * 19), str(pages)]
        (process / "stat").write_text(f"{pid} (fixture) {' '.join(fields)}\n")
    monkeypatch.setattr(probe["yourself"], "process_rss_snapshot", lambda: observe(proc_root=tmp_path))
    monkeypatch.setitem(namespace, "ROUNDS", 1)
    monkeypatch.setattr(probe["subprocess"], "Popen", lambda *args, **kwargs: type(
        "Child", (), {"pid": 101, "poll": lambda self: 0})())
    monkeypatch.setitem(namespace, "junit_cases", lambda path: [["fixture", "test", "pass"]])

    calls = []
    values = iter(cpu_values)

    def usage(*, scope):
        calls.append(scope)
        value = next(values)
        return {"cpu": {"measured": value is not None, "cpu_seconds": value,
                        "reason": None if value is not None else "PermissionError"}}

    monkeypatch.setattr(probe["yourself"], "process_usage", usage)
    if error:
        with pytest.raises(RuntimeError, match=error):
            run([], {}, tmp_path, 1)
        assert calls == ["waited_children"] * (1 if cpu_values[0] is None else 2)
        return

    result = run([], {}, tmp_path, 1)

    assert calls == ["waited_children"] * 2
    assert result["child_cpu_seconds"] == cpu_values[1] - cpu_values[0]
    assert "rss_rows" not in probe
    assert result["sampled_aggregate_rss_bytes"] == 3 * rss_pages * os.sysconf("SC_PAGE_SIZE")
    assert result["sampled_worker_tree_rss_bytes"] == {1: result["sampled_aggregate_rss_bytes"]}
    assert result["rss_observations"] == {
        "samples": 1, "complete_samples": 1, "incomplete_reasons": {}, "errors": {}}
    assert result["outcomes"] == {"pass": 1}


@pytest.mark.skipif(sys.platform != "linux", reason="the budget probe imports Linux resource support")
def test_budget_probe_records_estimated_joules_per_run(tmp_path, monkeypatch):
    import runpy

    probe = runpy.run_path(str(ROOT / "scripts" / "localci_budget_probe.py"))
    namespace = probe["main"].__globals__
    monkeypatch.setitem(namespace, "WORKERS", (1, 2))
    monkeypatch.setitem(namespace, "unsharded_oracle", lambda prefix, env, work: [["fixture", "test", "pass"]])
    monkeypatch.setitem(namespace, "sample_run", lambda prefix, env, work, workers: {
        "workers": workers, "child_cpu_seconds": 0.75 * workers, "sampled_aggregate_rss_bytes": 1,
        "shards": {}, "outcomes": {}})
    monkeypatch.setitem(namespace, "memory_probe", lambda env: {"memory_error_observed": True})
    output = tmp_path / "localci-budget.json"
    monkeypatch.setattr(sys, "argv", ["probe", str(output), "--runner-label", "ubuntu-latest"])

    # (usable_cpus, cpus) as pinned yourself.resource_facts reports them -> (vcpus, source)
    for usable, cpus, expected in [(2, 8, (2, "measured")), (None, 3, (3, "measured")),
                                   (None, None, (4, "table")), (0, 0, (4, "table"))]:
        facts = {"cpus": cpus, "usable_cpus": usable, "cpu_limit": None}
        monkeypatch.setattr(probe["yourself"], "resource_facts", lambda facts=facts: dict(facts))

        assert probe["main"]() == 1  # the stub shards do not satisfy acceptance

        result = json.loads(output.read_text(encoding="utf-8"))
        assert result["runner_cpu_facts"] == facts
        assert [(run["estimated_joules"], run["energy_time_basis"], run["runner_label"],
                 run["vcpus"], run["vcpus_source"]) for run in result["runs"]] == [
            (0.75 * 4.26, "cpu", "ubuntu-latest", *expected),
            (1.5 * 4.26, "cpu", "ubuntu-latest", *expected)]


@pytest.mark.skipif(sys.platform != "linux", reason="the budget probe imports Linux resource support")
@pytest.mark.parametrize("reason,errors", [
    ("partial", {"PermissionError": 1}), ("max_entries", {}), ("unsupported_platform", {})])
def test_budget_probe_incomplete_rss_does_not_become_available_or_zero(tmp_path, monkeypatch, reason, errors):
    import runpy

    probe = runpy.run_path(str(ROOT / "scripts" / "localci_budget_probe.py"))
    run = probe["sample_run"]
    namespace = run.__globals__
    monkeypatch.setattr(probe["yourself"], "process_rss_snapshot", lambda: {
        "complete": False, "reason": reason, "errors": errors,
        "rows": [{"pid": 101, "ppid": 0, "resident_rss_bytes": 4096}]})
    monkeypatch.setitem(namespace, "ROUNDS", 1)
    monkeypatch.setattr(probe["subprocess"], "Popen", lambda *args, **kwargs: type(
        "Child", (), {"pid": 101, "poll": lambda self: 0})())
    monkeypatch.setitem(namespace, "junit_cases", lambda path: [["fixture", "test", "pass"]])

    result = run([], {}, tmp_path, 1)

    assert result["sampled_aggregate_rss_bytes"] is None
    assert result["sampled_worker_tree_rss_bytes"] == {}
    assert result["rss_observations"] == {
        "samples": 1, "complete_samples": 0, "incomplete_reasons": {reason: 1}, "errors": errors}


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


# ═══ 🧷 uses の書き方（nagoyaction uses、旧 親 check_action_uses.py）══════════════════════════════════════

USES_SHA = "5fda3b95a4ea91299a34e894583c3862153e4b97"
USES_OTHER = "1c37ad07a6a961277cf70c0d37d6f313000f5884"


def _uses_write(root: Path, text: str) -> None:
    path = root / ".github" / "workflows" / "ci.yml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_uses_tag_refs_are_rejected_for_all_actions(tmp_path):
    _uses_write(
        tmp_path,
        "\n".join(
            [
                "jobs:",
                "  a:",
                "    steps:",
                f"      - uses: actions/checkout@{USES_SHA}",
                "      - uses: actions/setup-python@v7",
                "      - uses: astral-sh/setup-uv@v10.3.0",
                "      - uses: actions/upload-artifact@v7.0.2",
                "      - uses: actions/checkout@v7 # movable",
                "",
            ]
        ),
    )
    found = na.uses_problems(tmp_path)
    assert len(found) == 5
    assert all("action は 40 桁 SHA と # vX.Y.Z" in item for item in found)


def test_parent_style_refs_pass(tmp_path):
    _uses_write(
        tmp_path,
        "\n".join(
            [
                "jobs:",
                "  call:",
                "    uses: myon-bioinformatics/myon-bioinformatics/.github/workflows/reusable-actionlint.yml@"
                + USES_SHA
                + " # actionlint v1.7.12",
                "  local:",
                "    steps:",
                f"      - uses: actions/checkout@{USES_OTHER} # v7.0.1",
                f"      - uses: actions/cache/restore@{USES_SHA} # v6.1.0",
                f"      - uses: actions/setup-python@{USES_SHA} # v7.0.0",
                f"      - uses: astral-sh/setup-uv@{USES_OTHER} # v10.3.0",
                "      - uses: ./.github/actions/local",
                "      - uses: docker://alpine:3",
                "  follow:",
                "    uses: myon-bioinformatics/myon-bioinformatics/.github/workflows/reusable-actionlint.yml@main",
                "  own:",
                "    steps:",
                "      - uses: myon-bioinformatics/some-action@main",
                "      - uses: myon-bioinformatics/myon-bioinformatics/.github/actions/classify-changes@main",
                "",
            ]
        ),
    )
    assert na.uses_problems(tmp_path) == []


def test_only_own_repositories_may_follow_main(tmp_path):
    # 🔁 @main is for the owner's own repositories; everyone else stays pinned
    _uses_write(tmp_path, "steps:\n  - uses: actions/checkout@main\n  - uses: myon-bioinformatics/x@dev\n")
    found = na.uses_problems(tmp_path)
    assert len(found) == 2 and all("40 桁 SHA" in item for item in found)


def test_hash_mismatch_warns_on_pull_request_and_fails_when_strict(tmp_path, capsys):
    _uses_write(tmp_path, f"steps:\n  - uses: actions/setup-python@{USES_SHA} # v7.0.0\n")

    def resolve(repository, tag):
        assert repository == "actions/setup-python"
        assert tag == "v7.0.0"
        return USES_OTHER

    assert na.uses_hash_problems(tmp_path, resolve=resolve)[0].endswith(f"commit {USES_OTHER} と違う")
    assert na.uses("--root", str(tmp_path), "--check-hashes", "--warn", resolve=resolve) == 0
    assert "::warning::" in capsys.readouterr().err
    assert na.uses("--root", str(tmp_path), "--check-hashes", resolve=resolve) == 1


def test_matching_release_hash_passes(tmp_path, capsys, monkeypatch):
    _uses_write(
        tmp_path,
        "\n".join(
            [
                f"      - uses: actions/setup-python@{USES_SHA} # v7.0.0",
                f"      - uses: actions/setup-python@{USES_SHA} # v7.0.0",
                f"      - uses: astral-sh/setup-uv@{USES_OTHER} # v10.3.0",
                "",
            ]
        ),
    )
    calls = []
    scans = []
    original = na.uses_lines

    def scan(root, *, nested=False):
        scans.append((root, nested))
        yield from original(root, nested=nested)

    monkeypatch.setattr(na, "uses_lines", scan)

    def resolve(repository, tag):
        calls.append((repository, tag))
        return {"actions/setup-python": USES_SHA, "astral-sh/setup-uv": USES_OTHER}[repository]

    assert na.uses("--root", str(tmp_path), "--check-hashes", resolve=resolve) == 0
    assert calls == [
        ("actions/setup-python", "v7.0.0"),
        ("astral-sh/setup-uv", "v10.3.0"),
    ]
    assert scans == [(tmp_path.resolve(), False)]
    assert "action uses ok" in capsys.readouterr().out


def test_api_failure_exits_two_even_when_warn(tmp_path, capsys):
    _uses_write(tmp_path, f"steps:\n  - uses: actions/setup-python@{USES_SHA} # v7.0.0\n")

    def resolve(repository, tag):
        raise na.UsesHashError("GitHub API HTTP 403 for tags")

    assert na.uses("--root", str(tmp_path), "--check-hashes", resolve=resolve) == 2
    assert na.uses("--root", str(tmp_path), "--check-hashes", "--warn", resolve=resolve) == 2
    err = capsys.readouterr().err
    assert "::error::" in err
    assert err.count("::error::") == 2


def test_short_sha_is_rejected(tmp_path):
    _uses_write(tmp_path, f"steps:\n  - uses: actions/checkout@{USES_SHA[:7]} # v7.0.1\n")
    found = na.uses_problems(tmp_path)
    assert len(found) == 1
    assert "40 桁 SHA" in found[0]


def test_third_party_tag_is_rejected(tmp_path):
    _uses_write(tmp_path, "steps:\n  - uses: anthropics/claude-code-action@v1\n")
    assert len(na.uses_problems(tmp_path)) == 1


def test_third_party_sha_needs_version_comment(tmp_path):
    _uses_write(tmp_path, f"steps:\n  - uses: example/action@{USES_SHA}\n")
    assert len(na.uses_problems(tmp_path)) == 1


@pytest.mark.parametrize("key", ["uses", "'uses'", '"uses"', "uses "])
def test_quoted_block_keys_cannot_hide_tag_refs(tmp_path, key):
    _uses_write(tmp_path, f"steps:\n  - {key}: actions/checkout@v7\n")
    assert len(na.uses_problems(tmp_path)) == 1
    _uses_write(tmp_path, f"steps:\n  - {key}: actions/checkout@{USES_SHA} # v7.0.1\n")
    assert na.uses_problems(tmp_path) == []


@pytest.mark.parametrize("key", ["uses", "'uses'", '"uses"'])
def test_flow_mapping_is_explicitly_rejected(tmp_path, key):
    _uses_write(tmp_path, f"steps:\n  - {{{key}: actions/checkout@v7}}\n")
    found = na.uses_problems(tmp_path)
    assert len(found) == 1 and "flow mapping" in found[0]
    assert na.uses("--root", str(tmp_path)) == 1


@pytest.mark.parametrize("value", ["", ">-", "|"])
def test_empty_or_multiline_uses_is_not_silently_approved(tmp_path, value):
    _uses_write(tmp_path, f"steps:\n  - uses: {value}\n      actions/checkout@v7\n")
    assert len(na.uses_problems(tmp_path)) == 1


def test_run_block_scalar_text_is_not_an_action(tmp_path):
    _uses_write(tmp_path, "steps:\n  - run: |\n      echo '{uses: example/action@v1}'\n"
                    "      uses: example/documentation@v1\n"
                    "  - uses: actions/checkout@v7\n")
    found = na.uses_problems(tmp_path)
    assert len(found) == 1 and "checkout@v7" in found[0]


@pytest.mark.parametrize("header", ["name: |", "name: >-", "run: |"])
def test_sequence_scalar_does_not_hide_sibling_uses(tmp_path, header):
    _uses_write(tmp_path, f"steps:\n  - {header}\n      example\n"
                    "    uses: actions/checkout@v7\n")
    found = na.uses_problems(tmp_path)
    assert len(found) == 1 and "checkout@v7" in found[0]


@pytest.mark.parametrize("text", [
    '  - name: "example {uses: example/action@v1}"\n',
    "  - name: 'example {uses: example/action@v1}'\n",
    "  - name: example {uses: example/action@v1}\n",
    "  - name: example # {uses: example/action@v1}\n",
    '  - {name: "example {uses: example/action@v1}", run: echo ok}\n',
    "  - {name: example, run: echo ok} # {uses: example/action@v1}\n",
])
def test_flow_looking_scalar_or_comment_is_not_an_action(tmp_path, text):
    _uses_write(tmp_path, "steps:\n" + text)
    assert na.uses_problems(tmp_path) == []


def test_subactions_resolve_one_repository_tag(tmp_path):
    _uses_write(tmp_path, f"steps:\n  - uses: actions/cache/restore@{USES_SHA} # v6.1.0\n"
                    f"  - uses: actions/cache/save@{USES_SHA} # v6.1.0\n")
    calls = []
    def resolve(repository, tag):
        calls.append((repository, tag))
        return USES_SHA
    assert na.uses_hash_problems(tmp_path, resolve=resolve) == []
    assert calls == [("actions/cache", "v6.1.0")]


def test_uses_nested_checks_subtree_children(tmp_path):
    child = tmp_path / "child" / ".github" / "workflows"
    child.mkdir(parents=True)
    (child / "ci.yml").write_text("steps:\n  - uses: actions/checkout@v7\n", encoding="utf-8")
    assert na.uses_problems(tmp_path) == []
    found = na.uses_problems(tmp_path, nested=True)
    assert len(found) == 1 and found[0].startswith("child/.github/workflows/ci.yml:2:")
    assert na.uses("--root", str(tmp_path), "--nested") == 1


def test_uses_tag_resolution_goes_through_gh_identity(monkeypatch):
    calls = []
    fake = type("G", (), {"Error": RuntimeError, "tag_commit": staticmethod(lambda repo, tag, timeout: calls.append((repo, tag)) or "a" * 40)})
    monkeypatch.setattr(na, "_link_provider", lambda name: fake if name == "gh_identity" else None)
    assert na._uses_tag_commit("actions/cache", "v6.1.0") == "a" * 40 and calls == [("actions/cache", "v6.1.0")]
    monkeypatch.setattr(na, "_link_provider", lambda name: None)
    with pytest.raises(na.UsesHashError):
        na._uses_tag_commit("actions/cache", "v6.1.0")


def test_pytest_lane_selection_and_fallback(tmp_path):
    a, b = "tests/test_a.py", "tests/test_b.py"
    (tmp_path / "tests").mkdir()
    for path in (a, b):
        (tmp_path / path).touch()
    config = {"heavy": [b], "suites": {"ci": [a], "svg": [a, b]}}
    for full, selected, lane, expected in (
        ("true", "[]", "main", ["--ignore=" + b]), ("", "", "heavy", [b]),
        ("false", '["ci"]', "main", [a]), ("false", '["svg", "ci"]', "main", [a, b]),
        ("false", '["ci","unknown"]', "main", []), ("false", "oops", "main", []),
        ("false", "[{}]", "main", []), ("false", "[]", "main", []),
    ):
        assert na.lane_targets(tmp_path, config, full, selected, lane) == expected
    with pytest.raises(na.LocalCIError):
        na.lane_targets(tmp_path, config, "false", "[]", "heavy")
    (tmp_path / b).unlink()
    with pytest.raises(na.LocalCIError):
        na.lane_targets(tmp_path, config, "true", "[]", "main")


def test_pytest_lane_interpreter_and_native_failure(tmp_path, monkeypatch):
    (tmp_path / "pyproject.toml").write_text("[tool.nagoyaction.pytest.suites]\nci=[]\n")
    args = ["localci", "pytest", "--root", str(tmp_path), "--lane", "main", "--junitxml", "out/result.xml"]
    monkeypatch.setenv("UV_PYTHON", "0.0")
    assert na.main(args) == 1
    assert not (tmp_path / "out").exists()
    monkeypatch.setenv("UV_PYTHON", f"{sys.version_info.major}.{sys.version_info.minor}")
    monkeypatch.setenv("RUN_ALL", "true")
    import nagoyalib
    cli = nagoyalib.load_cli_args()
    def run(command, **kwargs):
        assert list(command.argv) == [sys.executable, "-m", "pytest", "-q", f"--junitxml={tmp_path / 'out/result.xml'}"]
        assert kwargs == {"cwd": tmp_path, "capture": False}
        return na.SimpleNamespace(returncode=5)
    monkeypatch.setattr(cli, "run_command", run)
    assert na.main(args) == 5


def test_pattern_lane_uses_checked_suite_paths_and_pytest_options(tmp_path, monkeypatch):
    import nagoyalib

    cli = nagoyalib.load_cli_args()
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_a.py").touch()
    config = {"pattern": "tests/test_{}.py"}
    for selected, expected in (('["a","a"]', ["tests/test_a.py"]), ('["a","missing"]', []),
                               ('["../a"]', []), ("bad", []), (None, [])):
        assert na.lane_targets(tmp_path, config, "false", selected, "main") == expected
    for invalid in ({"pattern": "../{}.py"}, {"pattern": "tests/{}.py", "suites": {}}, {"pattern": "tests/{}.py.py"}):
        with pytest.raises(na.LocalCIError):
            na.lane_targets(tmp_path, invalid, "true", None, "main")

    (tmp_path / "pyproject.toml").write_text(
        '[tool.nagoyaction.pytest]\npattern="tests/{}.py"\nmarker="not network"\nsummary=true\ntb="short"\n'
    )
    monkeypatch.setenv("UV_PYTHON", f"{sys.version_info.major}.{sys.version_info.minor}")
    monkeypatch.setenv("RUN_ALL", "false")
    monkeypatch.setenv("SELECTED_SUITES", '["test_a"]')
    def run(command, **kwargs):
        assert list(command.argv)[3:] == ["-q", "--tb", "short", "-ra", "-m", "not network",
                                         "tests/test_a.py", f"--junitxml={tmp_path / 'result.xml'}"]
        return na.SimpleNamespace(returncode=5)
    monkeypatch.setattr(cli, "run_command", run)
    assert na.run_pytest_lane(tmp_path, "main", "result.xml") == 5
    monkeypatch.setattr(cli, "run_command", lambda *a, **kw: na.SimpleNamespace(returncode=None))
    with pytest.raises(na.LocalCIError, match="no observed exit status"):
        na.run_pytest_lane(tmp_path, "main", "result.xml")
