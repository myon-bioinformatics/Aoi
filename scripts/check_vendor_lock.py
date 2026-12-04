#!/usr/bin/env python3
"""vendor.lock.json の sha256 を、vendor/ の写しと照合する。

schema は vendor-lock/1。各行は repository、ref、commit、source、destination、blob_sha、sha256。
source は Aoi の中の相対パスで、写しは vendor/aoi/<source> に置く。
--aoi を渡したときは、その checkout の同じ path のバイトとも比べる。
親（myon-bioinformatics/myon-bioinformatics）の行は vendor/<source> に置き、バイトだけを照合する（Aoi とは比べない）。
ほかの myon-bioinformatics の自作（markdown など）の行は vendor/<リポジトリ名の小文字>/<source> に置き、同じくバイトだけ。
"""
from __future__ import annotations

import argparse, hashlib, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK_NAME = "vendor.lock.json"
SOURCE = "myon-bioinformatics/Aoi"
VENDOR_DIR = Path("vendor") / "aoi"
HEX64 = re.compile(r"[0-9a-f]{64}")
HEX40 = re.compile(r"[0-9a-f]{40}")
DRIVER_KEYS = {"repository", "ref", "commit", "source", "destination", "blob_sha", "sha256"}


def load_lock(root: Path) -> dict:
    return json.loads((root / LOCK_NAME).read_text(encoding="utf-8"))


def _rel_path(value: object) -> Path | None:
    if not isinstance(value, str) or not value or value.startswith(("/", "\\")):
        return None
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        return None
    return path


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def problems(root: Path, aoi_root: Path | None = None, lock: dict | None = None) -> list[str]:
    """lock と写し（と、渡した Aoi）の不一致。空なら一致。"""
    found: list[str] = []
    if lock is None:
        try:
            lock = load_lock(root)
        except (OSError, json.JSONDecodeError) as exc:
            return [f"{LOCK_NAME} を読めない: {exc}"]
    if not isinstance(lock, dict) or lock.get("schema") != "vendor-lock/1" or set(lock) != {"schema", "files"}:
        return [f"{LOCK_NAME} は vendor-lock/1 の schema と files だけ"]
    files = lock["files"]
    if not isinstance(files, list) or not files:
        return [f"{LOCK_NAME} の files が空"]
    paths: list[tuple[str, str]] = []
    for index, entry in enumerate(files):
        where = f"files[{index}]"
        if not isinstance(entry, dict) or set(entry) != DRIVER_KEYS:
            found.append(f"{where}: vendor-lock/1 の正規キーが必要")
            continue
        rel = _rel_path(entry["source"])
        if rel is None:
            found.append(f"{where} の source が相対パスでない")
            continue
        path = rel.as_posix()
        repository = entry["repository"]
        from_aoi = repository == SOURCE
        if repository == "myon-bioinformatics/myon-bioinformatics":  # 親の行は vendor/ の直下
            place = VENDOR_DIR.parent
        elif from_aoi:
            place = VENDOR_DIR
        elif isinstance(repository, str) and re.fullmatch(r"myon-bioinformatics/[A-Za-z0-9_.-]+", repository):
            place = VENDOR_DIR.parent / repository.split("/", 1)[1].lower()  # 自作の子は vendor/<名前>/
        else:
            found.append(f"{path}: repository は {SOURCE}・親・myon-bioinformatics の自作のどれか")
            place = VENDOR_DIR
        destination = entry["destination"]
        expected = (place / rel).as_posix()
        paths.append((path, expected))
        if destination != expected:
            found.append(f"{path}: destination は {expected}")
        ref = entry["ref"]
        commit = entry["commit"]
        following = ref == "main" and isinstance(repository, str) and repository.startswith("myon-bioinformatics/")
        if not following and (not isinstance(ref, str) or not HEX40.fullmatch(ref)):  # 🔁 自作は main を追ってよい
            found.append(f"{path}: ref は 40 桁の hex か（自作なら）main")
        if not isinstance(commit, str) or not HEX40.fullmatch(commit):
            found.append(f"{path}: commit は 40 桁の hex")
        elif isinstance(ref, str) and ref != commit and not following:
            found.append(f"{path}: ref と commit が違う")
        blob = entry["blob_sha"]
        if not isinstance(blob, str) or not HEX40.fullmatch(blob):
            found.append(f"{path}: blob_sha は 40 桁の hex")
            blob = None
        sha = entry["sha256"]
        if not isinstance(sha, str) or not HEX64.fullmatch(sha):
            found.append(f"{path}: sha256 は 64 桁の hex")
            continue
        vendored = root / place / rel
        if not vendored.is_file():
            found.append(f"{path}: {place.as_posix()} にファイルがない")
            continue
        data = vendored.read_bytes()
        got = hashlib.sha256(data).hexdigest()
        if got != sha:
            found.append(f"{path}: sha256 が違う {got} != {sha}")
        if blob is not None and git_blob_sha(data) != blob:
            found.append(f"{path}: blob_sha が違う {git_blob_sha(data)} != {blob}")
        if aoi_root is None or not from_aoi:
            continue
        upstream = aoi_root / rel
        if not upstream.is_file():
            found.append(f"{path}: Aoi にファイルがない")
            continue
        upstream_sha = hashlib.sha256(upstream.read_bytes()).hexdigest()
        if upstream_sha != sha:
            found.append(f"{path}: Aoi の sha256 が違う {upstream_sha} != {sha}")
    if paths != sorted(paths):
        found.append("files は path の昇順")
    destinations = [destination for _, destination in paths]
    if len(destinations) != len(set(destinations)):
        found.append("destination が重複している")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--aoi", type=Path, default=None, help="照合する Aoi の checkout")
    parser.add_argument("--warn", action="store_true", help="不一致を警告にして終了コード 0")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    aoi_root = args.aoi.resolve() if args.aoi is not None else None
    found = problems(root, aoi_root)
    if not found:
        print(f"{LOCK_NAME} ok")
        return 0
    for item in found:
        if args.warn:
            print(f"::warning::{item}", file=sys.stderr)
        else:
            print(item, file=sys.stderr)
    if args.warn:
        print(f"{LOCK_NAME} の不一致は pull request では警告", file=sys.stderr)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
