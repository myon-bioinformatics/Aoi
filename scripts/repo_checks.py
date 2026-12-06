"""Aoi のリポジトリの検査（標準ライブラリだけ。python -S で走る）。

    python -S scripts/repo_checks.py <処理> [その処理の引数]

処理: lab_nano_environment（オフラインのラボの依存の集合）。
共有ツールの写しの照合は vendor.lock.json（親の vendor_sync / fleet_check）が受け持つ。
uses の書き方は NagoyAction（python -S nagoyaction/nagoyaction.py uses --root . --nested）が見る。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tomllib
import urllib.error
import urllib.request
from importlib import metadata
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from aoi_paths import load_cli_args

cli = load_cli_args()


# ==== git と GitHub repository id（check_child_heads・sync_child_heads が使う）

def _git_env() -> dict:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    return env


def _repository_id(repository: str, *, require_public_active: bool = False) -> tuple[int, str]:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "aoi-repo-checks"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(f"https://api.github.com/repos/{repository}", headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    if require_public_active and (data.get("visibility") != "public" or data.get("private") is not False
                                  or data.get("archived") is not False or data.get("default_branch") != "main"):
        raise ValueError("repository is not a public active main repository")
    return int(data["id"]), str(data.get("full_name", ""))


# ==== lab_nano_environment（旧 check_lab_nano_environment.py）

LAB_NANO_ENVIRONMENT_DOC = """Fail closed when the offline lab lane's installed dependency set drifts.

This is not an installer or test runner. The unchanged uv lock remains the
source of versions; both unexpected additions and missing test plugins fail.
"""

EXPECTED = frozenset({
    'aoi', 'anyio', 'coverage', 'editables', 'idna', 'iniconfig', 'packaging', 'pluggy',
    'pygments', 'pytest', 'selectolax',
})
OMITTED = frozenset({
    'certifi', 'h11', 'httpcore', 'httpx', 'numpy', 'polars',
    'polars-runtime-32',
    'pysaiyanweboo',  # dev-group git dependency for dragowing/tests/test_heatmap_page.py; this lane never runs it
})


def canonical_name(name: str) -> str:
    return re.sub(r'[-_.]+', '-', name).lower()


def inspect_environment(lock: dict, installed: list[tuple[str, str]]) -> dict:
    versions: dict[str, set[str]] = {}
    for package in lock['package']:
        versions.setdefault(canonical_name(package['name']), set()).add(package['version'])
    actual: dict[str, list[str]] = {}
    for name, version in installed:
        actual.setdefault(canonical_name(name), []).append(version)
    errors = []
    for name in sorted(EXPECTED - actual.keys()):
        errors.append(f'missing installed package: {name}')
    for name in sorted(actual.keys() - EXPECTED):
        errors.append(f'unexpected installed package: {name}')
    for name, values in sorted(actual.items()):
        if len(values) != 1:
            errors.append(f'duplicate installed package: {name}')
        for version in values:
            if version not in versions.get(name, set()):
                errors.append(f'installed version absent from lock: {name}=={version}')
    # Removing a reviewed omission from the lock requires revisiting the lane,
    # rather than silently retaining an ineffective flag forever.
    for name in sorted((EXPECTED | OMITTED) - versions.keys()):
        errors.append(f'reviewed package absent from lock: {name}')
    return {'valid': not errors, 'errors': errors,
            'expected': sorted(EXPECTED), 'omitted': sorted(OMITTED),
            'installed': [{'name': name, 'versions': values}
                          for name, values in sorted(actual.items())]}


def lab_nano_environment(argv=None) -> int:
    parser = argparse.ArgumentParser(description=LAB_NANO_ENVIRONMENT_DOC)
    parser.add_argument('--lock', type=Path, default=Path('uv.lock'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    raw = args.lock.read_bytes()
    installed = [(d.metadata['Name'], d.version) for d in metadata.distributions()]
    report = inspect_environment(tomllib.loads(raw.decode('utf-8')), installed)
    if sys.platform != 'linux' or sys.version_info[:2] != (3, 15):
        report['errors'].append('this reviewed lane requires Linux and Python 3.15')
        report['valid'] = False
    report.update(python=sys.version, platform=sys.platform,
                  lock_sha256=hashlib.sha256(raw).hexdigest(),
                  environment_regular_file_bytes=sum(
                      p.stat().st_size for p in Path(sys.prefix).rglob('*')
                      if p.is_file() and not p.is_symlink()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
    return 0 if report['valid'] else 1


# ==== 入口
COMMANDS = {
    "lab_nano_environment": lab_nano_environment,
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="repo_checks.py", description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=COMMANDS, help="どの処理を走らせるか（旧ファイルの名前は各関数の説明に書いた）")
    ap.add_argument("args", nargs=argparse.REMAINDER, help="その処理に渡す引数（旧ファイルと同じ）")
    a = ap.parse_args(argv)
    sys.argv[0] = f"repo_checks.py {a.command}"   # 各処理の argparse の使い方の行に、ファイルと処理の名前を出す
    return COMMANDS[a.command](a.args)


if __name__ == "__main__":
    raise SystemExit(main())
