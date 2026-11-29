"""C002 の事前宣言を、記録済みのファイル名と SHA-256 の組で照合する。"""
import hashlib
from pathlib import Path

import pytest


CYCLE = Path(__file__).resolve().parents[1] / "cycles" / "c002-gohantrust"


def _assert_stamped(path, stamp):
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    entries = [line.split(maxsplit=1) for line in stamp.read_text(encoding="utf-8").splitlines()]
    assert [digest, path.name] in entries


@pytest.mark.parametrize("name", ["lag_prelock_2026-10-24.md", "lag_reverify_prelock_2026-11-13.md"])
def test_lag_prelock(name):
    lag = CYCLE / "lag1"
    _assert_stamped(lag / name, lag / "lag_prelock_timestamp.txt")


@pytest.mark.parametrize("suffix", ["", "_r2", "_r3", "_r4", "_r5", "_r6"])
def test_monthly_prelock(suffix):
    monthly = CYCLE / "monthly"
    stamp = monthly / "monthly_prelock_timestamp.txt"
    _assert_stamped(monthly / f"monthly_prelock{suffix}_2026-11-13.md", stamp)
    _assert_stamped(monthly / f"monthly_propositions{suffix}.toml", stamp)
