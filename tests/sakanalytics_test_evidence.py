"""Resolve frozen replay inputs through Aoi's canonical layout."""
from pathlib import Path

import aoi_paths

CYCLE = aoi_paths.resolve_cycle_path(aoi_paths.resolve_aoi_root(anchor=Path(__file__)))
