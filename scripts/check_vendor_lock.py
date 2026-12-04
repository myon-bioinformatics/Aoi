#!/usr/bin/env python3
"""vendor.lock.json の sha256 を、vendor/ の写しと照合する。

schema・安全な相対パス・重複 destination の検査と Git blob SHA は gh_identity の正規 API を使う。
source は Aoi の中の相対パスで、写しは vendor/aoi/<source> に置く。
--aoi を渡したときは、その checkout の同じ path のバイトとも比べる。
親（myon-bioinformatics/myon-bioinformatics）の行は vendor/<source> に置き、バイトだけを照合する（Aoi とは比べない）。
ほかの myon-bioinformatics の自作（markdown など）の行は vendor/<リポジトリ名の小文字>/<source> に置き、同じくバイトだけ。
"""
from __future__ import annotations

import argparse, hashlib, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from draglib import load_vendored

identity = load_vendored("dragowing_gh_identity", "vendor/gh_identity/gh_identity.py")
LOCK_NAME = "vendor.lock.json"
SOURCE = "myon-bioinformatics/Aoi"
VENDOR_DIR = Path("vendor") / "aoi"

def load_lock(root: Path) -> dict:
    return json.loads((root / LOCK_NAME).read_text(encoding="utf-8"))


def problems(root: Path, aoi_root: Path | None = None, lock: dict | None = None) -> list[str]:
    """lock と写し（と、渡した Aoi）の不一致。空なら一致。"""
    found: list[str] = []
    if lock is None:
        try:
            lock = load_lock(root)
        except (OSError, json.JSONDecodeError) as exc:
            return [f"{LOCK_NAME} を読めない: {exc}"]
    try:
        identity.validate_vendor_lock(lock)
    except ValueError as exc:
        return [f"{LOCK_NAME}: {exc}"]
    paths: list[tuple[str, str]] = []
    for entry in lock["files"]:
        rel = Path(entry["source"])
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
        if ref != commit and not following:
            found.append(f"{path}: ref と commit が違う")
        blob = entry["blob_sha"]
        sha = entry["sha256"]
        vendored = root / place / rel
        if not vendored.is_file():
            found.append(f"{path}: {place.as_posix()} にファイルがない")
            continue
        data = vendored.read_bytes()
        got = hashlib.sha256(data).hexdigest()
        if got != sha:
            found.append(f"{path}: sha256 が違う {got} != {sha}")
        actual_blob = identity.git_blob_sha(data)
        if actual_blob != blob:
            found.append(f"{path}: blob_sha が違う {actual_blob} != {blob}")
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
