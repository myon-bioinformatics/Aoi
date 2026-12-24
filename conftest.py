"""Aoi root test setup: AOI_ROOT and the NPB team table for integrated consumers."""
import os
import sys
from pathlib import Path

import pytest

import aoi_paths

# 子（queryu/ など）の conftest.py は Aoi の場所を AOI_ROOT で受け取る。Aoi の中ではここで入れる
os.environ.setdefault("AOI_ROOT", str(aoi_paths.resolve_aoi_root(anchor=Path(__file__))))


def _install_npb_teams():
    """QueRyu's ask holds no team table; Aoi passes the NPB one (aoi_npb.TEAMS)."""
    from queryulib import ask
    import aoi_npb
    ask.set_teams(aoi_npb.TEAMS)


_install_npb_teams()


@pytest.fixture(scope="session")
def aoi_root() -> Path:
    return aoi_paths.resolve_aoi_root(anchor=Path(__file__))


@pytest.fixture(autouse=True)
def _own_toon_codec(request):
    """📜 Each child vendors its own pinned TOON codec, and Ironmate's reader accepts only its own copy as
    ``sys.modules["toon_format"]``. Aoi runs every child in one pytest process, so a test starts without another
    child's copy (it is loaded again from the test's own tree on first use)."""
    loaded = sys.modules.get("toon_format")
    if loaded is not None:
        root = Path(__file__).resolve().parent
        try:
            same = (Path(loaded.__file__).resolve().relative_to(root).parts[0]
                    == Path(request.node.path).resolve().relative_to(root).parts[0])
        except ValueError:
            same = False
        if not same:
            for name in [name for name in sys.modules if name == "toon_format" or name.startswith("toon_format.")]:
                del sys.modules[name]
    yield
