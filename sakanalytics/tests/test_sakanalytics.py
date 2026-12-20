"""📐 sakanalytics.py（公開入口・標準ライブラリのみ）のテスト。

- epsilon: ε を記号のまま扱う check_eps / lift（関数として呼ぶ）
- standalone: 入口と正規実装だけを一時ディレクトリに写し、python -I -S で CLI（describe / compare / boundary / scale）を動かす
- uv tool: ルートの pyproject.toml で、入口と sakalib が uv tool になる（`uv tool install .`、ビルダーの写しは要らない）
"""
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pytest

import sakanalytics as ep


from sakalib import load_cli_args


ROOT = Path(__file__).resolve().parents[1]
_cli_args = load_cli_args()



# ==== exact unordered subset cardinality

def test_combination_space_size_matches_independent_enumeration():
    from itertools import combinations

    for n in range(8):
        for lo in range(n + 2):
            for hi in range(lo, n + 2):
                expected = sum(1 for k in range(lo, hi + 1)
                               for _ in combinations(range(n), k))
                assert ep.combination_space_size(n, min_order=lo, max_order=hi) == expected


@pytest.mark.parametrize(("n", "lo", "hi", "expected"), [
    (0, 0, 0, 1), (0, 1, 2, 0), (4, 1, 2, 10),
    (4, 2, 2, 6), (12, 1, 12, 4095), (12, 1, 2, 78),
    (4, 5, 10, 0), (4, 0, 20, 16),
    (100, 1, 100, 2**100 - 1),
])
def test_combination_space_size_exact(n, lo, hi, expected):
    assert ep.combination_space_size(n, min_order=lo, max_order=hi) == expected


@pytest.mark.parametrize(("n", "lo", "hi"), [
    (-1, 1, 2), (4, -1, 2), (4, 0, -1), (4, 2, 1),
    (True, 0, 2), (4, False, 2), (4, 0, True),
    (4.0, 0, 2), (4, 0.0, 2), (4, 0, 2.0),
])
def test_combination_space_size_rejects_invalid_arguments(n, lo, hi):
    with pytest.raises(ValueError):
        ep.combination_space_size(n, min_order=lo, max_order=hi)


# ==== observed proportion (domain-independent counts)

@pytest.mark.parametrize(("counts", "rate", "inconclusive"), [
    ((7, 7, 7), 1.0, 0),
    ((1, 2, 7), 0.5, 5),
    ((0, 7, 7), 0.0, 0),
    ((1, 1, 7), 1.0, 6),
    ((0, 0, 7), None, 7),
    ((0, 0, 0), None, 0),
])
def test_observed_proportion(counts, rate, inconclusive):
    numerator, denominator, total = counts
    assert ep.observed_proportion(*counts) == {
        "numerator": numerator, "denominator": denominator, "total": total,
        "inconclusive": inconclusive, "rate": rate,
    }


@pytest.mark.parametrize("counts", [
    (-1, 1, 1), (2, 1, 2), (1, 2, 1), (0, -1, 1), (0, 0, -1),
    (True, 1, 1), (0, False, 1), (0, 0, True),
    (1.0, 1, 1), (0, 1.0, 1), (0, 0, 1.0), (0, None, 1),
    ("1", 1, 1),
])
def test_observed_proportion_rejects_invalid_counts(counts):
    with pytest.raises(ValueError):
        ep.observed_proportion(*counts)


# ==== aligned paired correlations

@pytest.mark.parametrize(("x", "y", "expected"), [
    ([1, 2, 3], [2, 4, 6], 1),
    ([1, 2, 3], [6, 4, 2], -1),
    ([-1, 0, 1], [1, 0, 1], 0),
    ([1, None, 3, None, 5, 7], [2, 4, 6, None, None, 14], 1),
])
def test_correlation_summary_pearson(x, y, expected):
    result = ep.correlation_summary(x, y)
    assert result["r"] == pytest.approx(expected)
    assert result["total_pairs"] == len(x)
    assert result["matched_pairs"] + sum(result["missing"].values()) == len(x)
    assert result["status"] == "ok"
    assert result["fisher_interval"] is None
    assert ep.correlation_summary(y, x)["r"] == pytest.approx(expected)


def test_correlation_summary_spearman_ties():
    result = ep.correlation_summary([1, 2, 2, 3], [1, 2, 3, 4], method="spearman")
    assert result["r"] == pytest.approx(math.sqrt(.9))
    assert ep.correlation_summary([1, 2, 3, 4], [1, 4, 9, 16], method="spearman")["r"] == 1


def test_correlation_summary_missing_and_undefined():
    result = ep.correlation_summary([1, None, 3, None], [2, 4, None, None])
    assert result["missing"] == {"x": 1, "y": 1, "both": 1}
    assert result["matched_pairs"] == 1
    assert result["status"] == "insufficient_pairs" and result["r"] is None
    assert ep.correlation_summary([], [])["status"] == "insufficient_pairs"
    result = ep.correlation_summary([1, 1, 1], [1, 2, 3])
    assert result["status"] == "constant_axis" and result["r"] is None


def test_correlation_summary_fisher_interval():
    result = ep.correlation_summary([1, 2, 3, 4], [1, 3, 2, 4], confidence_level=.95)
    assert result["r"] == pytest.approx(.8)
    z = math.atanh(.8)
    assert result["fisher_interval"] == pytest.approx(
        [math.tanh(z-1.959963984540054), math.tanh(z+1.959963984540054)])
    assert ep.correlation_summary([1, 2], [2, 1], confidence_level=.95)["fisher_interval"] is None
    assert ep.correlation_summary([1, 2, 3, 4], [2, 4, 6, 8], confidence_level=.95)["fisher_interval"] is None


@pytest.mark.parametrize(("x", "y", "options"), [
    ([1, 2], [1], {}),
    ([1, True], [2, 3], {}),
    ([1, math.nan], [2, None], {}),
    ([1, 2], [1, math.inf], {}),
    ([1, "2"], [2, 3], {}),
    ([1, 2], [2, 3], {"method": "unknown"}),
    ([1, 2], [2, 3], {"confidence_level": 1}),
    ([1, 2], [2, 3], {"confidence_level": True}),
    ([1, 2], [2, 3], {"method": "spearman", "confidence_level": .95}),
])
def test_correlation_summary_rejects_invalid(x, y, options):
    with pytest.raises(ValueError):
        ep.correlation_summary(x, y, **options)


# ==== correlation and covariance matrices

def test_correlation_matrix_complete_case_and_units():
    from statistics import variance, covariance
    columns = {"x": [1, 2, 3, 100, 5], "y": [3, 2, 1, None, -1],
               "constant": [7, 7, 7, 8, 7]}
    result = ep.correlation_matrix(columns)
    assert result["columns"] == list(columns)
    assert result["total_rows"] == 5 and result["matched_rows"] == 4
    assert result["missing_rows"] == 1 and result["missing_policy"] == "complete_case"
    x, y = [1, 2, 3, 5], [3, 2, 1, -1]
    r, cov = result["correlation"], result["sample_covariance"]
    assert r[0][:2] == pytest.approx([1, -1])
    assert r[1][:2] == pytest.approx([-1, 1])
    assert r[2] == [None, None, None] and r[0][2] is None
    assert cov[0] == pytest.approx([variance(x), covariance(x, y), 0])
    assert cov[1] == pytest.approx([covariance(x, y), variance(y), 0])
    assert cov[2] == [0, 0, 0]
    assert columns["x"][3] == 100


def test_correlation_matrix_ranked_and_undefined():
    columns = {"x": [1, 2, 2, 3], "y": [1, 2, 3, 4]}
    ranked = ep.correlation_matrix(columns, method="spearman")
    linear = ep.correlation_matrix(columns)
    assert ranked["correlation"][0][1] == pytest.approx(math.sqrt(.9))
    assert ranked["sample_covariance"] == linear["sample_covariance"]
    for rows in ({"x": [], "y": []}, {"x": [1, 2], "y": [3, None]}):
        result = ep.correlation_matrix(rows)
        assert result["matched_rows"] < 2
        assert result["correlation"] == result["sample_covariance"] == [[None, None], [None, None]]


@pytest.mark.parametrize("columns", [
    {}, {"": [1]}, {"x": [1, 2], "y": [3]},
    {"x": [None], "y": [math.nan]}, {"x": [True]},
    {"x": [1], "y": ["2"]},
])
def test_correlation_matrix_rejects_invalid(columns):
    with pytest.raises(ValueError):
        ep.correlation_matrix(columns)


# ==== general numeric matrices

def test_validate_numeric_matrix_preserves_values_and_detaches():
    rows = [[1, -0.0], [None, 2.5]]
    copied = ep.validate_numeric_matrix(rows, allow_missing=True, max_rows=2, max_columns=2)
    assert copied == rows and type(copied[0][0]) is int
    assert math.copysign(1, copied[0][1]) == -1
    copied[0][0] = 9
    assert rows[0][0] == 1


@pytest.mark.parametrize(("rows", "options"), [
    ([], {}), ([[]], {}), ([[1], [1, 2]], {}), ([(1,)], {}),
    ([[True]], {}), ([[None]], {}), ([[math.nan]], {}),
    ([[math.inf]], {}), ([[10**1000]], {}), ([["1"]], {}),
    ([[1, 2]], {"max_columns": 1}), ([[1], [2]], {"max_rows": 1}),
    ([[1]], {"max_rows": True}), ([[1]], {"allow_missing": 1}),
])
def test_validate_numeric_matrix_rejects_invalid(rows, options):
    with pytest.raises(ValueError):
        ep.validate_numeric_matrix(rows, **options)


def test_matrix_summary_counts_axes_and_missing():
    result = ep.matrix_summary([[0, 1, None], [1, 1, None]], allow_missing=True)
    assert result["shape"] == [2, 3]
    assert result["cells"] == {"total": 6, "observed": 4, "missing": 2,
                               "summary": ep.describe([0, 1, 1, 1])}
    assert result["frequencies"] == [{"value": 0, "count": 1, "proportion": .25},
                                      {"value": 1, "count": 3, "proportion": .75}]
    assert result["columns"][2] == {"total": 2, "observed": 0, "missing": 2, "summary": None}
    assert result["rows"][1]["summary"]["mean"] == 1
    assert ep.matrix_summary([[None]], allow_missing=True)["frequencies"] == []


def test_normalize_matrix_explicit_axes_and_undefined():
    rows = [[1, 3, None], [4, 4, None]]
    a = ep.normalize_matrix(rows, method="minmax", axis="row", allow_missing=True)
    assert a["matrix"] == [[0., 1., None], [None, None, None]]
    assert [g["status"] for g in a["groups"]] == ["ok", "constant"]
    b = ep.normalize_matrix(rows, method="zscore", axis="column", allow_missing=True)
    assert b["matrix"] == [[-1., -1., None], [1., 1., None]]
    assert b["groups"][2]["status"] == "unobserved"
    assert ep.normalize_matrix([[1, 2], [3, 5]], method="minmax")["matrix"] == [[0., .25], [.5, 1.]]
    assert rows == [[1, 3, None], [4, 4, None]]
    for method, axis in (("invalid", "row"), ("minmax", "invalid")):
        with pytest.raises(ValueError):
            ep.normalize_matrix(rows, method=method, axis=axis, allow_missing=True)


# ==== epsilon

@pytest.mark.parametrize("bad", [0, 0.0, -1e-9, float("nan"), float("inf"), True, False, "1e-6", [1e-6]])
def test_eps_must_be_none_or_a_positive_finite_number(bad):
    with pytest.raises(ep.EpsilonError, match="greater than 0"):
        ep.check_eps(bad)


def test_eps_is_never_defaulted_and_none_means_off():
    assert ep.check_eps(None) is None
    assert ep.check_eps(1e-6) == 1e-6 and ep.check_eps(2) == 2.0 and isinstance(ep.check_eps(2), float)
    import inspect
    assert inspect.signature(ep.lift).parameters["eps"].default is inspect.Parameter.empty  # the caller always says it


def test_a_value_exactly_on_the_lower_bound_is_lifted_inside_by_eps():
    assert ep.lift(0.0, 1e-6, lo=0.0) == (1e-6, True)
    assert ep.lift(0, 0.25, lo=0) == (0.25, True)
    assert ep.lift(5, 0.5, lo=5) == (5.5, True)


def test_a_value_exactly_on_the_upper_bound_is_lifted_inside_by_eps():
    assert ep.lift(1.0, 1e-6, hi=1.0) == (1.0 - 1e-6, True)
    assert ep.lift(1.0, 0.25, lo=0.0, hi=1.0) == (0.75, True)


def test_without_eps_the_boundary_is_detected_and_the_value_is_untouched():
    assert ep.lift(0.0, None, lo=0.0) == (0.0, True)
    assert ep.lift(1.0, None, hi=1.0) == (1.0, True)


@pytest.mark.parametrize("x", [1e-300, 0.5, 1 - 1e-16, -0.0000001, 2.0])
def test_anything_not_exactly_on_a_bound_passes_through_and_is_not_a_hit(x):
    # exact equality only: a near-zero is the business of the named tolerances, not of ε
    assert ep.lift(x, 1e-6, lo=0.0, hi=1.0) == (x, False)
    assert ep.lift(x, None, lo=0.0, hi=1.0) == (x, False)


def test_negative_zero_is_zero():
    assert ep.lift(-0.0, 1e-3, lo=0.0) == (1e-3, True)


def test_a_bound_is_required_and_eps_must_fit_inside_two_bounds():
    with pytest.raises(ep.EpsilonError, match="needs a bound"):
        ep.lift(0.0, 1e-6)
    with pytest.raises(ep.EpsilonError, match="does not fit"):
        ep.lift(0.0, 0.5, lo=0.0, hi=1.0)
    with pytest.raises(ep.EpsilonError, match="greater than 0"):
        ep.lift(0.0, 0, lo=0.0)
    assert ep.lift(0.0, 0.49, lo=0.0, hi=1.0) == (0.49, True)


def test_the_lifted_value_is_strictly_inside_and_moves_with_eps():
    for eps in (1e-3, 1e-6, 1e-9):
        v, hit = ep.lift(0.0, eps, lo=0.0, hi=1.0)
        assert hit and 0 < v < 1 and math.isclose(v, eps)


# ==== standalone

class StandaloneExamples(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        target = Path(self.temp.name) / "tool"
        target.mkdir()
        shutil.copy2(ROOT / "sakanalytics.py", target / "sakanalytics.py")
        (target / "sakalib").mkdir()
        for name in ("__init__.py", "metrics.py"):
            shutil.copy2(ROOT / "sakalib" / name, target / "sakalib" / name)
        self.script = target / "sakanalytics.py"

    def run_cli(self, *args):
        return _cli_args.run_cli(self.script, *args, python_options=("-I", "-S"), cwd=self.temp.name)

    def call(self, *args):
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.json()

    def test_examples(self):

        data = self.call("describe", "45", "52", "48", "61", "50")
        self.assertEqual((data["count"], data["mean"], data["median"]), (5, 51.2, 50))
        self.assertIsNone(self.call("compare", "--before", "0", "--after", "1")["mean_relative_change"])
        self.assertEqual(self.run_cli("describe", "nan").returncode, 2)

    def test_comma_and_whitespace_input(self):
        self.assertEqual(self.call("describe", "10,20,30")["mean"], 20)
        self.assertEqual(self.call("describe", "10,", "20,", "30")["mean"], 20)
        self.assertEqual(self.call("compare", "--before", "1,2", "--after", "3,4")["mean_difference"], 2)

    def test_stdin_and_files(self):
        result = _cli_args.run_cli(self.script, "describe", "-", python_options=("-I", "-S"), stdin="1,2,3\n4,5,6\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["mean"], 3.5)
        path = Path(self.temp.name) / "data.csv"
        path.write_text("label,value\na,10\nb,20\n", encoding="utf-8")
        self.assertEqual(self.call("describe", "--file", str(path), "--column", "value")["mean"], 15)
        self.assertIn("column not found", self.run_cli("describe", "--file", str(path), "--column", "missing").stderr)
        path.write_text("label,value\na,10\nb,\n", encoding="utf-8")
        self.assertIn("missing value", self.run_cli("describe", "--file", str(path), "--column", "value").stderr)

    def test_csv_pipe_matches_file_bytes(self):
        args = [sys.executable, "-I", "-S", str(self.script), "describe", "--file", "-", "--column", "値"]
        path = Path(self.temp.name) / "input.csv"
        data = '\ufeff"値",label\r\n10,"one\r\ntwo"\r\n20,three\r\n'.encode()
        path.write_bytes(data)
        result = subprocess.run(args, input=data, capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout), self.call("describe", "--file", str(path), "--column", "値"))
        bad = subprocess.run(args, input="値,値\n1,2".encode(), capture_output=True)
        self.assertEqual(bad.returncode, 2)
        self.assertIn(b"duplicate", bad.stderr)
        plain = subprocess.run(args[:-2], input=b"1,2,3", capture_output=True, check=True)
        self.assertEqual(json.loads(plain.stdout)["mean"], 2)

    def test_invalid_numbers_are_not_silently_skipped(self):
        for value in ("1,,2", "1,bad,3", "1,nan", "1,inf"):
            self.assertEqual(self.run_cli("describe", value).returncode, 2)
        self.assertEqual(self.run_cli("describe", "--column", "value").returncode, 2)

    def test_negative_comma_values_and_exponents(self):
        self.assertEqual(self.call("describe", "-1,-2")["mean"], -1.5)
        self.assertEqual(self.call("describe", "-1,", "-2")["mean"], -1.5)
        self.assertEqual(self.call("describe", "-1e3", "2e3")["mean"], 500)
        self.assertEqual(self.call("compare", "--before", "-1,-2", "--after", "3,4")["mean_difference"], 5)
        self.assertEqual(self.call("boundary", "-1e3", "--lo", "-1e3")["value"], -1000)
        self.assertEqual(self.run_cli("describe", "--unknown").returncode, 2)
        self.assertEqual(self.run_cli("describe", "-x").returncode, 2)

    def test_csv_column_selection_and_invalid_structure(self):
        path = Path(self.temp.name) / "data.csv"
        path.write_text("label,value,unused\na,1,ignored\nb,2,also ignored\n", encoding="utf-8")
        self.assertEqual(self.call("describe", "--file", str(path), "--column", "value")["mean"], 1.5)
        for content, error in (
            ("value,value\n1,2\n", "duplicate"),
            ("label,value\na\n", "missing"),
            ("label,value\na,nan\n", "non-finite"),
        ):
            path.write_text(content, encoding="utf-8")
            result = self.run_cli("describe", "--file", str(path), "--column", "value")
            self.assertEqual(result.returncode, 2)
            self.assertIn(error, result.stderr)
        self.assertEqual(self.run_cli("describe", "1e308", "1e308").returncode, 2)

    def test_detect_and_optionally_lift(self):
        same = self.run_cli("0", "--lo", "0")
        self.assertEqual(same.returncode, 0, same.stderr)
        self.assertEqual(json.loads(same.stdout), {"original": 0, "value": 0, "boundary": True})
        lifted = self.run_cli("0", "--lo", "0", "--eps", "0.1")
        self.assertEqual(json.loads(lifted.stdout)["value"], 0.1)
        self.assertEqual(self.run_cli("nan", "--lo", "0").returncode, 2)
        self.assertEqual(self.run_cli("1", "--lo", "2", "--hi", "1").returncode, 2)

    def test_scale_log_and_linear_on_the_copied_file(self):
        data = self.call("scale", "26235991", "500501", "--anchor", "26235991")
        self.assertEqual(data, {"mode": "log", "scores": [90, 70]})
        data = self.call("scale", "--linear", "--factor", ".97", "3", "4")
        self.assertEqual(data, {"mode": "linear", "scores": [.97 * 3, .97 * 4]})
        bad = self.run_cli("scale", "-1", "2")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("nonnegative", bad.stderr)


# ==== uv tool

class SharedUvToolBuildTest(unittest.TestCase):
    def test_the_generic_file_is_the_uv_tool(self):
        import tomllib
        config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        project = config["project"]
        self.assertEqual((project["dependencies"], project["scripts"]), ([], {"sakanalytics": "sakanalytics:main"}))
        self.assertEqual(project["requires-python"], ">=3.12")
        self.assertEqual(config["tool"]["setuptools"]["py-modules"], ["sakanalytics"])
        self.assertEqual(config["tool"]["setuptools"]["packages"], ["sakalib"])
        self.assertEqual(config["tool"]["setuptools"]["package-data"], {"sakalib": ["*.sql"]})


def test_sakanalytics_delegates_to_the_canonical_stdlib_implementation():
    import ast
    from sakalib import metrics

    tree = ast.parse((ROOT / "sakanalytics.py").read_text(encoding="utf-8"))
    assert not any(isinstance(node, (ast.FunctionDef, ast.ClassDef)) for node in tree.body)
    assert ep.__all__ == tuple(sorted(ep.__all__))
    assert set(ep.__all__) == {node.name for node in ast.parse(
        (ROOT / "sakalib/metrics.py").read_text(encoding="utf-8")).body
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not node.name.startswith("_")}
    for name in ep.__all__:
        assert getattr(ep, name) is getattr(metrics, name)
    for path in (ROOT / "sakalib/metrics.py", ROOT / "sakalib/__init__.py"):
        names = set()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names.add(node.module.split(".")[0])
        assert names <= set(sys.stdlib_module_names)


# ==== matched measurements: tails, changes, and missing observations

def test_paired_band_summary_all_nine_regions_and_center_lines():
    pairs = [(f"{x}:{y}", x, y) for y in (0, 3, 6) for x in (0, 3, 6)]
    result = ep.paired_band_summary(iter(pairs), x_cuts=(1, 5), y_cuts=(1, 5))
    assert result["matrix"] == [[1, 1, 1], [1, 1, 1], [1, 1, 1]]
    assert result["matrix_order"] == "y_ascending_x_ascending"
    assert result["x_axis"] == {"lower": 1, "center": 3.0, "upper": 5, "basis": "fixed"}
    assert result["classified_pairs"] == result["matched_pairs"] == result["total_pairs"] == 9
    assert result["coverage"]["rate"] == 1.0
    assert [(r["x_band"], r["y_band"]) for r in result["rows"]] == [
        (x, y) for y in result["bands"] for x in result["bands"]
    ]
    assert ep.paired_band_summary(pairs, x_cuts=(1, 5), y_cuts=(1, 5)) == result


def test_paired_band_summary_terciles_never_split_ties_or_impute_missing():
    pairs = [("a", 0, 1), ("b", 0, 2), ("c", 0, 3),
             ("missing_x", None, 10000), ("missing_y", -10000, None)]
    report = ep.paired_band_summary(pairs)
    assert report["x_axis"] == {"lower": 0.0, "center": 0.0, "upper": 0.0,
                                "basis": "inclusive_terciles"}
    assert report["y_axis"]["lower"] == pytest.approx(5 / 3)
    assert report["y_axis"]["upper"] == pytest.approx(7 / 3)
    assert report["matrix"] == [[0, 1, 0], [0, 1, 0], [0, 1, 0]]
    assert report["matched_pairs"] == report["classified_pairs"] == 3
    assert report["total_pairs"] == 5
    assert report["coverage"]["rate"] == 0.6
    assert [r["state"] for r in report["rows"]] == ["classified"] * 3 + ["unobserved"] * 2
    assert report["rows"][3]["x_band"] is None
    assert report["rows"][4]["y_band"] is None
    reversed_report = ep.paired_band_summary(reversed(pairs))
    assert reversed_report["matrix"] == report["matrix"]
    assert reversed_report["x_axis"] == report["x_axis"]
    assert reversed_report["y_axis"] == report["y_axis"]


def test_paired_band_summary_equal_boundaries_and_small_reference():
    pairs = [("below", 0, 0), ("lower", 1, 1), ("upper", 2, 2), ("above", 3, 3)]
    result = ep.paired_band_summary(pairs, x_cuts=(1, 2), y_cuts=(1, 2))
    assert result["matrix"] == [[1, 0, 0], [0, 2, 0], [0, 0, 1]]
    collapsed = ep.paired_band_summary([("a", 0, 0), ("b", 0, 0), ("c", 0, 0)])
    assert collapsed["matrix"] == [[0, 0, 0], [0, 3, 0], [0, 0, 0]]
    small = ep.paired_band_summary([("a", 1, 1), ("b", 2, None)])
    assert small["x_axis"] is None and small["y_axis"] is None
    assert small["classified_pairs"] == 0
    assert [r["state"] for r in small["rows"]] == ["insufficient_reference", "unobserved"]
    fixed = ep.paired_band_summary([("a", 1, 1)], x_cuts=(1, 1), y_cuts=(1, 1))
    assert fixed["matrix"][1][1] == 1
    empty = ep.paired_band_summary([])
    assert empty["coverage"]["rate"] is None
    assert empty["classified_pairs"] == empty["total_pairs"] == 0


@pytest.mark.parametrize("pairs,options", [
    ([("a", 1, 2), ("a", 3, 4)], {}),
    ([("", 1, 2)], {}),
    ([("a", True, 2)], {}),
    ([("a", 1, float("nan"))], {}),
    ([("a", 1, float("inf"))], {}),
    ([("a", 1)], {}),
    ([], {"x_cuts": (2, 1)}),
    ([], {"y_cuts": (1, float("inf"))}),
    ([], {"y_cuts": (True, 1)}),
    ([], {"x_cuts": (1,)}),
    ([], {"min_pairs": 2}),
    ([], {"min_pairs": True}),
])
def test_paired_band_summary_rejects_bad_observations(pairs, options):
    with pytest.raises(ValueError):
        ep.paired_band_summary(pairs, **options)


def test_paired_sample_summary_equal_means_hide_tail_regression():
    pairs = [(str(i), 10, value) for i, value in enumerate([5]*18+[20,90])]
    report = ep.paired_sample_summary(iter(pairs))
    assert report["total_pairs"] == report["matched_pairs"] == 20
    assert report["baseline"]["mean"] == report["candidate"]["mean"] == 10
    assert report["difference"]["mean"] == 0
    assert report["candidate"]["median"] == 5
    assert report["candidate"]["nearest_rank_percentiles"]["95"] == 20
    assert report["candidate"]["nearest_rank_percentiles"]["99"] == 90
    assert report["candidate"]["max"] == 90
    assert report["difference"]["nearest_rank_percentiles"]["95"] == 10
    assert report["directions"]["less"]["numerator"] == 18
    assert report["directions"]["greater"]["numerator"] == 2
    assert report["directions"]["equal"]["numerator"] == 0


def test_observation_conditions_handoff_keeps_incomparable_and_unknown_pairs():
    # The caller declares matching observation conditions. PythDRagoras
    # evaluates them; this module aggregates only eligible measured pairs.
    provider = _cli_args.load_vendored("saka_test_conditions", ROOT / "vendor/conditions.py")
    baseline = {"unit": "ns", "python": "3.12", "workload": "diagnose", "runner": "linux"}
    declared = {key: {"col": key, "op": "==", "value": value}
                for key, value in baseline.items()}
    observations = [
        ("same", baseline, 10, 8),
        ("different_unit", {**baseline, "unit": "ms"}, 10, 1),
        ("unknown_runtime", {**baseline, "python": None}, 10, 1),
        ("different_workload", {**baseline, "workload": "fingerprint"}, 10, 1),
    ]
    pairs, statuses = [], []
    for identifier, facts, before, after in observations:
        verdicts = provider.compare_conditions(facts, declared).values()
        comparable = False if False in verdicts else None if None in verdicts else True
        pairs.append((identifier, before, after) if comparable is True
                     else (identifier, None, None))
        statuses.append((identifier, comparable, after < before if comparable is True else None))
    summary = ep.paired_sample_summary(pairs)
    assert summary["total_pairs"] == 4
    assert summary["matched_pairs"] == 1
    assert summary["difference"]["median"] == -2
    assert summary["missing"]["both"] == ["different_unit", "unknown_runtime", "different_workload"]
    stratified = ep.conditional_observed_proportion(statuses)
    assert stratified["cells"]["true"]["true"] == 1
    assert stratified["cells"]["false"]["unknown"] == 2
    assert stratified["cells"]["unknown"]["unknown"] == 1


def test_paired_sample_summary_missing_pairs_are_not_zero_or_failure():
    report = ep.paired_sample_summary([
        ("a", 1, 1), ("b", None, 2), ("c", 3, None), ("d", None, None),
        ("e", 0, 2),
    ])
    assert report["total_pairs"] == 5
    assert report["matched_pairs"] == 2
    assert report["missing"] == {"baseline": ["b"], "candidate": ["c"], "both": ["d"]}
    assert report["coverage"]["rate"] == 2/5
    assert report["baseline"]["mean"] == .5
    assert report["candidate"]["mean"] == 1.5
    assert report["difference"]["mean"] == 1
    assert report["directions"]["equal"] == {
        "numerator": 1, "denominator": 2, "total": 5,
        "inconclusive": 3, "rate": .5,
    }
    for pairs in ([], [("a", None, None)], [("a", 1, None)]):
        absent = ep.paired_sample_summary(pairs)
        assert absent["matched_pairs"] == 0
        assert absent["baseline"] is None
        assert absent["candidate"] is None
        assert absent["difference"] is None
        assert all(x["rate"] is None for x in absent["directions"].values())


def test_paired_sample_summary_nearest_rank_small_samples_and_signed_values():
    one = ep.paired_sample_summary([("a", 2, -1)])
    assert set(one["difference"]["nearest_rank_percentiles"].values()) == {-3}
    assert one["difference"]["iqr"] == 0
    report = ep.paired_sample_summary([
        (str(i), 0, v) for i, v in enumerate([-4, -2, 2, 4])
    ])
    assert report["difference"]["median"] == 0
    assert report["difference"]["nearest_rank_percentiles"] == {
        "25": -4, "50": -2, "75": 2, "95": 4, "99": 4,
    }
    assert report["difference"]["iqr"] == 6


@pytest.mark.parametrize("pairs", [
    [("a", 1, 2), ("a", None, 2)], [("", 1, 2)], [(" ", 1, 2)],
    [(1, 1, 2)], [("a", 1)], [("a", True, None)], [("a", None, False)],
    [("a", float("nan"), None)], [("a", None, float("inf"))],
    [("a", 1, "2")], [("a", -1e308, 1e308)],
])
def test_paired_sample_summary_rejects_invalid_observations(pairs):
    with pytest.raises(ValueError):
        ep.paired_sample_summary(pairs)

# ==== condition-specific frequencies and magnitude balance

def test_conditional_observed_proportion_preserves_unknown_membership_and_outcomes():
    rows = [(str(i), True, v) for i, v in enumerate([True]*54+[False]*4+[None]*2)]
    rows += [("outside", False, True), ("unknown", None, False)]
    result = ep.conditional_observed_proportion(rows)
    assert result["total"] == 62
    assert result["unknown_condition"] == 1
    assert result["cells"]["unknown"] == {"true": 0, "false": 1, "unknown": 0}
    assert result["given_true"] == {
        "numerator": 54, "denominator": 58, "total": 60, "inconclusive": 2,
        "rate": 54/58, "bounds": {"lower": 54/60, "upper": 56/60}}
    assert result["given_false"]["rate"] == 1
    empty = ep.conditional_observed_proportion([("x", None, True)])
    assert empty["given_true"]["rate"] is None
    assert empty["given_true"]["bounds"] == {"lower": None, "upper": None}
    missing = ep.conditional_observed_proportion([("x", True, None)])
    assert missing["given_true"]["rate"] is None
    assert missing["given_true"]["bounds"] == {"lower": 0, "upper": 1}


@pytest.mark.parametrize("rows", [
    [("a", True, True), ("a", False, None)], [("", True, False)],
    [(" ", True, True)], [("a", 1, False)], [("a", True, 0)],
    [("a", True, "unknown")], [("a", True)], [(0, True, True)],
])
def test_conditional_observed_proportion_rejects_invalid_rows(rows):
    with pytest.raises(ValueError):
        ep.conditional_observed_proportion(rows)


def test_frequency_and_magnitude_can_disagree():
    pairs = [(str(i), 10, value) for i, value in enumerate([5]*18+[20,90])]
    summary = ep.paired_sample_summary(pairs)
    assert summary["difference_mass"] == {"positive": 90, "negative": 90}
    assert summary["directions"]["less"]["rate"] == .9
    assert ep.pythagorean_balance(90, 90, exponent=2) == .5
    assert ep.paired_sample_summary([("x", None, 10)])["difference_mass"] is None
    assert ep.paired_sample_summary([("x", 10, 10)])["difference_mass"] == {"positive": 0, "negative": 0}
    assert ep.pythagorean_balance(0, 0, exponent=2) is None


def test_pythagorean_balance_boundaries_scale_and_symmetry():
    assert ep.pythagorean_balance(3, 4, exponent=2) == pytest.approx(9/25)
    assert ep.pythagorean_balance(4, 3, exponent=2) == pytest.approx(16/25)
    assert ep.pythagorean_balance(3e300, 4e300, exponent=2) == pytest.approx(9/25)
    assert ep.pythagorean_balance(3e-300, 4e-300, exponent=2) == pytest.approx(9/25)
    # The unpowered ratio underflows, but with a fractional exponent
    # the score must remain away from either endpoint.
    assert ep.pythagorean_balance(1e-300, 1e300, exponent=.001) == pytest.approx(1/(1+10**.6))
    assert ep.pythagorean_balance(1e300, 1e-300, exponent=.001) == pytest.approx(1/(1+10**-.6))
    assert ep.pythagorean_balance(10, 0, exponent=2) == 1
    assert ep.pythagorean_balance(0, 10, exponent=2) == 0
    assert ep.pythagorean_balance(5, 5, exponent=1.83) == .5
    for a, b, exponent in [(-1, 2, 2), (2, -1, 2), (True, 1, 2),
                           (1, 2, 0), (1, 2, -1), (1, 2, True),
                           (float("nan"), 2, 2), (1, float("inf"), 2),
                           (1, 2, float("inf"))]:
        with pytest.raises(ValueError):
            ep.pythagorean_balance(a, b, exponent=exponent)


def test_nagoyaction_observed_budget_conditions_handoff():
    # Observed values, not a new benchmark:
    # NagoyAction run 50548792357, attempt 1, artifact 17333898231,
    # localci-budget.json in ZIP sha256
    # 5c325ac87cbf3b1a17297dafe73209e69a9c1922d4d53268aae1138b5317ca0c.
    # The six runs share one producer context. They have no pair IDs;
    # compare group summaries, not invented paired differences.
    provider = _cli_args.load_vendored("saka_test_nagoya_conditions", ROOT / "vendor/conditions.py")
    observed = {
        "repository": "myon-bioinformatics/NagoyAction",
        "run_id": "50548792357", "run_attempt": "1", "job": "local-ci",
        "github_event_sha": "3cd2ae1aa2ecf75cf384f27114cde5160e8cc5ae",
        "scope": "localci-budget/linkcheck-child-cpu/1",
        "probe_sha256": "b72677945bc4a2a257c0ebaa9a83a71071f588f46695cbc387ec90d9a03a9859",
        "test_source_sha256": "118e3e4029ea99d912cc14383ff6e29ba42c4afee325b07369e838ede247e8ef",
        "dependency_lock_sha256": "a48805e38e200d97d6c315013483aed6a327b5b07489919cff61f5f2c3be3cd1",
        "runner_provider_sha256": "bd1f71947927a8712b0c3bc5611e3825631cf185d9a37e9f7e9d934d55b447c9",
        "runner_os": "Linux", "runner_arch": "X64",
        "image_version": "20261214.36.1",
        "python_version": "3.12.16 (main, Dec 15 2026, 20:41:48) [Clang 23.1.3 ]",
        "unit": "s", "seed": 7, "rounds": 4, "baseline_check_count": 36,
    }
    declared = {key: {"col": key, "op": "==", "value": value}
                for key, value in observed.items()}
    runs = [
        (1, 3.527307373999996), (2, 2.368214479999999),
        (2, 2.2986129579999997), (1, 3.5651028879999984),
        (1, 3.5806530129999956), (2, 2.3392219110000028),
    ]
    assert all(value is True for value in provider.compare_conditions(observed, declared).values())
    serial = ep.describe([wall for workers, wall in runs if workers == 1])
    parallel = ep.describe([wall for workers, wall in runs if workers == 2])
    assert serial["count"] == parallel["count"] == 3
    assert serial["median"] == pytest.approx(3.5651028879999984)
    assert parallel["median"] == pytest.approx(2.3392219110000028)
    # Explicit synthetic negative cases; neither represents a measured rerun.
    contexts = [
        ("observed", observed),
        ("different_attempt", {**observed, "run_attempt": "2"}),
        ("missing_provider", {k: v for k, v in observed.items() if k != "runner_provider_sha256"}),
    ]
    statuses = []
    for identifier, facts in contexts:
        verdicts = provider.compare_conditions(facts, declared).values()
        comparable = False if False in verdicts else None if None in verdicts else True
        outcome = parallel["median"] < serial["median"] if comparable is True else None
        statuses.append((identifier, comparable, outcome))
    summary = ep.conditional_observed_proportion(statuses)
    assert summary["cells"]["true"]["true"] == 1
    assert summary["cells"]["false"]["unknown"] == 1
    assert summary["cells"]["unknown"]["unknown"] == 1
