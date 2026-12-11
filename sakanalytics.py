"""SakAnalytics public API and CLI; implementations live in sakalib."""
from __future__ import annotations

import sys
from pathlib import Path

# Isolated script execution (-I/-P) omits the script directory from sys.path.
if __name__ == "__main__" and sys.flags.safe_path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from sakalib.metrics import (
    EpsilonError, adjust_narrow, affine_moments, check_eps,
    combination_space_size, conditional_observed_proportion, correlation_matrix, correlation_summary,
    describe, lift, matrix_summary, normalize_matrix,
    linear_scale, log_scale, main, observed_density,
    observed_proportion, paired_band_summary, paired_sample_summary, parse_numbers,
    population_variance_upper_bound, pythagorean_balance, read_csv_column, round_score,
    validate_numeric_matrix, weighted_observed_proportion,
)

__all__ = (
    "EpsilonError",
    "adjust_narrow",
    "affine_moments",
    "check_eps",
    "combination_space_size",
    "conditional_observed_proportion",
    "correlation_matrix",
    "correlation_summary",
    "describe",
    "lift",
    "linear_scale",
    "log_scale",
    "main",
    "matrix_summary",
    "normalize_matrix",
    "observed_density",
    "observed_proportion",
    "paired_band_summary",
    "paired_sample_summary",
    "parse_numbers",
    "population_variance_upper_bound",
    "pythagorean_balance",
    "read_csv_column",
    "round_score",
    "validate_numeric_matrix",
    "weighted_observed_proportion",
)

if __name__ == "__main__":
    raise SystemExit(main())
