"""📜 Proposition files: new ones are TOON, the unread research TOML originals are archived byte for byte.

docs/propositions.md#writing-propositions-in-toon is the handbook; its sample must load through the same reader.
research/archives/README.md lists each archived member with its SHA-256; the archive must restore exactly those.
"""
import hashlib
import re
import tarfile
import tomllib
from pathlib import Path

from pythlib import propositions as pr

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "research/archives/propositions-toml-2026-12-24.tar.gz"


def test_handbook_toon_sample_loads_through_the_proposition_reader():
    doc = (ROOT / "docs/propositions.md").read_text(encoding="utf-8")
    sample = re.search(r"```toon\n(.*?)```", doc, re.S).group(1).encode("utf-8")
    props, sha = pr.load_bytes(sample, toon=True)
    assert [p["id"] for p in props] == ["X1", "X2"] and sha == hashlib.sha256(sample).hexdigest()
    assert props[1]["parent"] == "X1" and type(props[1]["then"][0]["value"]) is float
    assert "registration" not in props[0]  # registration notes are fields of the file, not of a proposition


def test_archived_research_propositions_restore_byte_for_byte():
    listed = {m: s for m, s in re.findall(r"^\| [\w-]+ \| (research/[\w-]+/propositions\.toml) \| ([0-9a-f]{64}) \|",
                                          (ARCHIVE.parent / "README.md").read_text(encoding="utf-8"), re.M)}
    assert len(listed) == 64
    count = 0
    with tarfile.open(ARCHIVE) as tar:
        members = tar.getmembers()
        assert [m.name for m in members] == sorted(listed) and all(m.isfile() for m in members)
        for m in members:
            body = tar.extractfile(m).read()
            assert hashlib.sha256(body).hexdigest() == listed[m.name], m.name
            count += len(tomllib.loads(body.decode("utf-8"))["proposition"])  # still TOML (not all pass load(): never judged by it)
            assert not (ROOT / m.name).exists(), f"{m.name} is archived; new propositions go to propositions.toon"
    assert count == 422
