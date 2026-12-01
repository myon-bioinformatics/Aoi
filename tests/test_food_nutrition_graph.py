"""食品の原表記を保ち、同じ重量・同じエネルギーの比較を区別する。"""

import importlib.util
import math
import sys
from copy import deepcopy
from pathlib import Path

import pytest


MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "research"
    / "food-nutrition-graph"
    / "nutrition_graph.py"
)
SPEC = importlib.util.spec_from_file_location("food_nutrition_graph", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
graph = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = graph
SPEC.loader.exec_module(graph)

KEYS = ("ENERC_KCAL", "PROT-", "FAT-", "CHOCDF-")


def food(code, values, *, group="01"):
    """計算結果が手計算できる、原典と同じ構造の独立した合成食品。"""
    return {
        "id": f"mext:{code}",
        "code": code,
        "name": f"検証用食品 {code}",
        "group_code": group,
        "group_name": "検証用食品群",
        "basis_g": 100,
        "source_row": 1,
        "note": "合成データ。実際の食品成分値ではない。",
        "nutrients": {
            key: {"value": value, "raw": str(value), "status": "numeric"}
            for key, value in zip(KEYS, values, strict=True)
        },
    }


def dataset(*foods):
    return {
        "schema_version": 1,
        "source": {"id": "synthetic-test", "sha256": "0" * 64},
        "nutrients": [
            {"id": key, "label": key, "unit": "kcal" if i == 0 else "g"}
            for i, key in enumerate(KEYS)
        ],
        "foods": list(foods),
    }


def test_official_energy_is_preserved_instead_of_recomputed_from_macros():
    item = food("00001", (100, 10, 5, 15))
    # 4P + 9F + 4C = 145。原典の kcal と異なっても置き換えない。
    assert graph.comparison_vector(item) == (100, 10, 5, 15)


@pytest.mark.parametrize("raw,status", [("Tr", "trace"), ("(Tr)", "estimated_trace")])
def test_trace_is_only_a_comparison_estimate_and_missing_is_not_zero(raw, status):
    item = food("00001", (100, 10, 5, 15))
    item["nutrients"]["FAT-"] = {"value": None, "raw": raw, "status": status}
    original = deepcopy(item)

    assert graph.comparison_vector(item) == pytest.approx((100, 10, 0.03, 15))
    assert item == original
    with pytest.raises(ValueError):
        graph.comparison_vector(item, trace="exclude")

    item["nutrients"]["FAT-"] = {"value": None, "raw": "-", "status": "missing"}
    with pytest.raises(ValueError):
        graph.comparison_vector(item)


def test_weight_controls_the_comparison_and_energy_is_inactive_per_100kcal():
    a, b = (100, 10, 2, 10), (200, 10, 2, 10)
    # エネルギーだけ100kcal違う: 尺度100、4項目均等なら距離0.5。
    assert graph.distance(a, b) == pytest.approx(0.5)
    assert graph.distance(a, b, weights=(1, 0, 0, 0)) == pytest.approx(1)
    assert graph.distance(a, b, weights=(0, 1, 1, 1)) == 0
    assert graph.distance(a, b, mode="100kcal") == 0
    with pytest.raises(ValueError):
        graph.distance(a, b, mode="100kcal", weights=(1, 0, 0, 0))


@pytest.mark.parametrize("weights", [
    (0, 0, 0, 0), (-1, 1, 1, 1), (1, math.nan, 1, 1), (1, 1, math.inf, 1),
])
def test_invalid_weights_cannot_produce_a_ranking(weights):
    with pytest.raises(ValueError):
        graph.distance((100, 10, 5, 20), (200, 20, 10, 40), weights=weights)


def test_distance_has_identity_and_symmetry_with_unequal_scales():
    a, b = (156, 2.5, 0.3, 37.1), (95, 2.6, 0.4, 21.6)
    assert graph.distance(a, a) == 0
    assert graph.distance(a, b) > 0
    assert graph.distance(a, b) == pytest.approx(graph.distance(b, a))


def test_equal_calories_adjust_candidate_amount_and_preserve_source_values():
    target = food("00001", (200, 20, 4, 20))
    candidate = food("00002", (100, 10, 2, 10))
    data = dataset(target, candidate)
    original = deepcopy(data)

    assert graph.comparison_vector(target, mode="100kcal") == (100, 10, 2, 10)
    matched = graph.closest(data, "00001", mode="100kcal", grams=150)
    got = matched["results"][0]
    assert matched["target"]["amount_g"] == 150
    assert got["amount_g"] == pytest.approx(300)
    assert got["distance"] == 0
    assert {key: got["nutrients"][key] for key in KEYS} == pytest.approx(
        dict(zip(KEYS, (300, 30, 6, 30)))
    )
    assert {key: got["delta"][key] for key in KEYS} == pytest.approx(dict.fromkeys(KEYS, 0))

    same_mass = graph.closest(data, "00001", grams=150)["results"][0]
    assert same_mass["amount_g"] == 150
    assert same_mass["distance"] > 0
    assert {key: same_mass["nutrients"][key] for key in KEYS} == pytest.approx(
        dict(zip(KEYS, (150, 15, 3, 15)))
    )
    assert {key: same_mass["delta"][key] for key in KEYS} == pytest.approx(
        dict(zip(KEYS, (-150, -15, -3, -15)))
    )
    assert data == original


def test_missing_candidates_are_excluded_and_trace_policy_changes_eligibility():
    target = food("00001", (100, 10, 0, 15))
    measured = food("00002", (100, 10, 1, 15))
    missing = food("00003", (100, 10, 0, 15))
    missing["nutrients"]["PROT-"] = {"value": None, "raw": "-", "status": "missing"}
    trace = food("00004", (100, 10, 0, 15))
    trace["nutrients"]["FAT-"] = {"value": None, "raw": "Tr", "status": "trace"}
    data = dataset(target, measured, missing, trace)
    original = deepcopy(data)

    estimated = graph.closest(data, "00001")
    assert [row["code"] for row in estimated["results"]] == ["00004", "00002"]
    assert estimated["excluded_count"] == 1
    assert estimated["results"][0]["flags"]
    strict = graph.closest(data, "00001", trace="exclude")
    assert [row["code"] for row in strict["results"]] == ["00002"]
    assert strict["excluded_count"] == 2
    with pytest.raises(ValueError):
        graph.closest(data, "00003")
    assert data == original


def test_zero_energy_only_excludes_equal_calorie_comparisons():
    target = food("00001", (100, 10, 1, 10))
    zero = food("00002", (0, 0, 0, 0))
    positive = food("00003", (120, 12, 1.2, 12))
    data = dataset(target, zero, positive)

    same_mass = graph.closest(data, "00001")
    assert {row["code"] for row in same_mass["results"]} == {"00002", "00003"}
    equal_energy = graph.closest(data, "00001", mode="100kcal")
    assert [row["code"] for row in equal_energy["results"]] == ["00003"]
    assert equal_energy["excluded_count"] == 1
    with pytest.raises(ValueError):
        graph.comparison_vector(zero, mode="100kcal")
    with pytest.raises(ValueError):
        graph.closest(data, "00002", mode="100kcal")


def test_ties_keep_distinct_food_codes_and_have_stable_order():
    values = (100, 10, 2, 15)
    target, a, b = (food(code, values) for code in ("00001", "00002", "00003"))
    target["name"] = a["name"] = b["name"] = "同じ表示名"
    # 入力順に依存せず、名前の重複で食品を落とさず、自分自身を除外する。
    first = graph.closest(dataset(b, target, a), "00001")
    reverse = graph.closest(dataset(a, target, b), "00001")
    assert [row["code"] for row in first["results"]] == ["00002", "00003"]
    assert first["results"] == reverse["results"]
    assert [row["rank"] for row in first["results"]] == [1, 2]
    assert graph.closest(dataset(b, target, a), "00001", k=1)["results"] == first["results"][:1]
