"""Read-only projections of acquisition results and queue history.

Pass returned data to ascii_artist.make_figure("diagram", **data).
No fetch, retry, claim, queue mutation or renderer dependency. Values, sources,
payloads, result bodies, workers and lease tokens are intentionally omitted;
callers must also ensure task IDs / fact keys are safe for display.
"""

from hashlib import sha256


def acquisition_diagram_data(report):
    """Project actual acquire_required() output, without replaying selection."""
    observations, attempted = report["observations"], report["attempted"]
    unattempted, unresolved = report["unattempted"], report["unresolved"]
    stop = report["stop"]
    if stop not in ("selection_empty", "no_new_keys", "budget"):
        raise ValueError("unknown acquisition stop")
    if (len(set(attempted)) != len(attempted) or
            not set(attempted) <= observations.keys() or
            set(unattempted) & observations.keys()):
        raise ValueError("inconsistent acquisition keys")
    keys = list(dict.fromkeys([*attempted, *observations, *unattempted]))
    if len(keys) > 62:
        raise ValueError("diagram supports up to 62 fact keys; partition explicitly")
    nodes = [{"id": "scope", "label": "取得範囲"}]
    edges, rows = [], [["scope"]]
    previous = "scope"
    for key in keys:
        if not isinstance(key, str) or not key.strip():
            raise ValueError("invalid fact key")
        # The same fact keeps its identity when observation order changes.
        identity = "fact-" + sha256(key.encode("utf-8")).hexdigest()
        record = observations.get(key)
        state = "unattempted" if record is None else record["state"]
        tones = {"observed": "success", "unavailable": "warning", "unattempted": "neutral"}
        if state not in tones or (record is not None and state == "unattempted"):
            raise ValueError("unknown observation state")
        note = state
        if key in unresolved:
            note += " | unresolved"
        if key in attempted:
            note += " | 今回取得"
            edges.append({"source": previous, "target": identity, "label": "取得順"})
            previous = identity
        else:
            note += " | 未試行" if record is None else " | 引継ぎ観測"
            edges.append({"source": "scope", "target": identity, "label": "範囲内"})
        nodes.append({"id": identity, "label": key, "note": note, "tone": tones[state]})
        rows.append([identity])
    nodes.append({"id": "stop", "label": "取得停止（記録）", "note": stop})
    edges.append({"source": "scope", "target": "stop", "label": "停止理由"})
    rows.append(["stop"])
    return {"title": "条件付き取得の観測記録", "layout": "cards",
            "appearance": "tinted", "nodes": nodes, "edges": edges, "rows": rows,
            "caption": "取得順は依存・真偽を意味しない。停止は検証成功の証明ではない。"}


def queue_history_diagram_data(status, history):
    """Project a TaskQueue.status()/history() pair provided by the caller.

    History is newest first and may be limited. Never infer missing attempts
    or atomic consistency from separately observed records.
    """
    if not isinstance(status, dict):
        raise ValueError("task status required")
    if len(history) > 62:
        raise ValueError("diagram supports up to 62 observed attempts")
    tones = {"pending": "neutral", "leased": "info", "succeeded": "success",
             "failed": "danger", "interrupted": "warning", "cancelled": "neutral"}
    state = status["state"]
    if state not in tones:
        raise ValueError("unknown task state")
    nodes = [{"id": "task", "label": status["id"],
              "note": f"status: {state} | attempt {status['attempt']}", "tone": tones[state]}]
    edges, rows = [], [["task"]]
    last = None
    for item in history:
        number, state = item["number"], item["state"]
        if (type(number) is not int or number < 1 or state not in tones or
                (last is not None and number >= last)):
            raise ValueError("history must be distinct newest-first attempts")
        last = number
    for item in reversed(history):
        number, state = item["number"], item["state"]
        identity = f"attempt-{number}"
        nodes.append({"id": identity, "label": f"attempt {number}", "note": state,
                      "tone": tones[state]})
        edges.append({"source": "task", "target": identity, "label": "観測履歴"})
        rows.append([identity])
    return {"title": "タスクの観測状態と履歴", "layout": "cards",
            "appearance": "tinted", "nodes": nodes, "edges": edges, "rows": rows,
            "caption": "個別観測の履歴。欠落・同時点の整合・再試行の許可は推論しない。"}
