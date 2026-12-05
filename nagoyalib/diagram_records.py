"""Read-only projection of NagoyAction plans and optional single-run receipts.

Pass the returned dictionary to ascii_artist.make_figure("diagram", **data).
No commands, paths, variables or raw output are included. No execution or
renderer dependency. Receipts must be from the same caller-verified run/plan.
"""

from hashlib import sha256


def pipeline_step_ids(plan):
    """Stable step IDs within one caller-verified pipeline."""

    if plan.get("schema") != "nagoyaction-pipeline/1":
        raise ValueError("expected nagoyaction-pipeline/1")
    if plan.get("failure_policy") == "collect":
        raise ValueError("serial diagram/checkpoint projection cannot verify collect dependencies")
    steps = plan["steps"]
    if not isinstance(steps, list) or not 1 <= len(steps) <= 64:
        raise ValueError("diagram supports 1..64 declared steps; partition explicitly")
    names = [s["name"] for s in steps]
    if any(not isinstance(n, str) or not n.strip() for n in names) or len(set(names)) != len(names):
        raise ValueError("step names must be unique")
    return {name: "step-" + sha256(name.encode("utf-8")).hexdigest() for name in names}


def pipeline_diagram_data(plan, *, records=None):
    """Use the exact show(..., json_output=True) declaration and step receipts."""
    identities = pipeline_step_ids(plan)
    steps = plan["steps"]
    names = list(identities)
    by_name = {}
    positions = {name: i for i, name in enumerate(names)}
    last, failed = -1, False
    if records is not None:
        for record in records:
            name = record["step"]
            recorded_name = record["pipeline"]
            # show() uses an empty name for an unnamed plan; run() records None.
            same_plan = (recorded_name == plan["name"] or
                         recorded_name is None and plan["name"] == "")
            if (not same_plan or name not in positions or
                    positions[name] <= last or failed):
                raise ValueError("receipt does not match an ordered single-run plan")
            if record.get("argv") != steps[positions[name]]["expanded_run"]:
                raise ValueError("receipt command differs from declared command")
            if record.get("skipped") is True and "returncode" not in record:
                reason = record["reason"]
                if reason not in ("offline: network step", "dry-run"):
                    raise ValueError("unknown skip reason")
                status, tone = "skipped: " + reason, "neutral"
            elif "skipped" not in record and type(record.get("returncode")) is int:
                rc = record["returncode"]
                failed = rc != 0
                status, tone = f"exit {rc}", "danger" if failed else "success"
            else:
                raise ValueError("invalid step receipt")
            last = positions[name]
            by_name[name] = status, tone
    nodes, edges = [], []
    for i, step in enumerate(steps, 1):
        name = step["name"]
        status, tone = by_name.get(name, ("宣言のみ" if records is None else "実行証跡なし", "neutral"))
        network = "network" if step["network"] else "local"
        note = f"{network} | 成果物宣言 {len(step['outputs'])} | {status}"
        nodes.append({"id": identities[name], "label": name, "note": note, "tone": tone,
                      "step": i})
        if i > 1:
            edges.append({"source": identities[names[i - 2]], "target": identities[name],
                          "label": "宣言順"})
    return {"title": "パイプラインの宣言と証跡", "layout": "cards",
            "appearance": "tinted", "nodes": nodes, "edges": edges,
            "rows": [[n["id"]] for n in nodes],
            "caption": "矢印は宣言順。証跡なしは未実行の証明ではない。実行の同一性は呼出側で検証する。"}
