"""Real evaluate() results, projected without repeating judgement."""
import copy

import polars as pl
import pytest

from pythlib.propositions import evaluate
from pythlib.diagram_records import proposition_diagram_data


def test_actual_proposition_and_counterexamples():
    p = {"id": "P", "statement": "x が正なら y が正", "strength": "always",
         "min_n": 1, "if": [{"col": "x", "op": ">", "value": 0}],
         "then": [{"col": "y", "op": ">", "value": 0}]}
    frame = pl.DataFrame({"team": ["a", "b", "c"], "team_name": ["A", "B", "C"],
                          "season": [2020, 2020, 2020], "x": [1, 2, -1], "y": [1, -1, None]})
    result = evaluate(p, frame)
    before = copy.deepcopy(result)
    data = proposition_diagram_data(result)
    assert result == before
    cards = {n["id"]: n for n in data["nodes"]}
    assert cards["definition"]["note"] == result["key"]
    assert "反例 1" in cards["form-original"]["note"]
    assert "判定不能 1" in cards["form-original"]["note"]
    for form in result["forms"]:
        assert form["verdict"] in cards["form-" + form["form"]]["note"]
    assert f"exit {result['judgement']['code']}" in cards["judgement"]["note"]
    assert data["edges"][-1]["source"] == "form-" + result["judgement"]["form"]
    assert not any("a-2020" in str(n) for n in data["nodes"])
    bad = copy.deepcopy(result)
    bad["judgement"]["form"] = "absent"
    with pytest.raises(ValueError):
        proposition_diagram_data(bad)
