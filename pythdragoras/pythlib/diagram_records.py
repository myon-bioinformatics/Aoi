"""Project proposition evaluation and bit-ladder records to ascii_artist card data.

Pass the returned dictionary to ascii_artist.make_figure("diagram", **data).
No calculation, proposition evaluation, renderer or optional import here.
Only publish records whose statement is safe to disclose.
"""


def proposition_diagram_data(result):
    """Project one evaluate() result, including explicit omissions and judgement."""
    forms = result["forms"]
    if not isinstance(forms, list) or not forms:
        raise ValueError("evaluated forms required")
    names = ("original", "contrapositive", "converse", "inverse", "held_out")
    verdict_tones = {"Supported": "success", "Rejected": "danger",
                     "Refined": "warning", "Inconclusive": "neutral"}
    root = {"id": "proposition", "label": result["id"], "note": result["statement"]}
    definition = {"id": "definition", "label": "条件式（正規化済み）", "note": result["key"]}
    nodes, edges, row = [root, definition], [{"source": "proposition", "target": "definition",
                                             "label": "定義"}], []
    records = [(f["form"], f) for f in forms]
    if result.get("held_out") is not None:
        records.append(("held_out", result["held_out"]))
    seen = set()
    for name, record in records:
        if name not in names or name in seen:
            raise ValueError("unknown or duplicate evaluated form")
        seen.add(name)
        identity = "form-" + name
        verdict = record["verdict"]
        if verdict not in verdict_tones:
            raise ValueError("unknown verdict")
        # A supported statistical proposition may still have counterexamples.
        # Never replace the producer's verdict with a derived success/failure.
        note = (f"{verdict} | 成立 {record['hold']}/{record['n']} | "
                f"反例 {len(record['counterexamples'])}")
        if "undetermined" in record:
            note += f" | 判定不能 {record['undetermined']}"
        nodes.append({"id": identity, "label": name, "note": note,
                      "tone": verdict_tones[verdict]})
        edges.append({"source": "proposition", "target": identity, "label": "評価形"})
        row.append(identity)
    for name in result.get("skipped_forms", []):
        if name not in names or name in seen:
            raise ValueError("invalid skipped form")
        seen.add(name)
        identity = "form-" + name
        nodes.append({"id": identity, "label": name, "note": "評価省略（宣言）",
                      "tone": "neutral"})
        edges.append({"source": "proposition", "target": identity, "label": "省略"})
        row.append(identity)
    judgement = result["judgement"]
    if not isinstance(judgement, dict):
        raise ValueError("record has no judgement")
    selected = judgement["form"]
    if selected is not None and selected not in {name for name, _ in records}:
        raise ValueError("judgement refers to an unevaluated form")
    nodes.append({"id": "judgement", "label": "総合判定（記録）",
                  "note": f"exit {judgement['code']} | stage {judgement['stage']}",
                  "tone": "neutral"})
    edges.append({"source": "proposition", "target": "judgement", "label": "総合判定"})
    if selected is not None:
        edges.append({"source": "form-" + selected, "target": "judgement",
                      "label": "判定が参照した形"})
    return {"title": "命題の評価記録", "layout": "cards", "appearance": "tinted",
            "caption": "記録された評価形・判定のみ。因果関係や新たな判定を推論しない。",
            "nodes": nodes, "edges": edges,
            "rows": [["proposition"], ["definition"], *[row[i:i+4] for i in range(0, len(row), 4)],
                     ["judgement"]]}


def ladder_diagram_data(path, choose, names):
    """Project a verified one-bit path into the existing card-diagram contract.

    This describes model states and transitions, not real-world causality.
    Rendering, label validation and escaping belong to ascii_artist.
    """
    if not isinstance(path, (list, tuple)) or not path:
        raise ValueError("nonempty ladder path required")
    if any(type(board) is not int or board < 0 for board in path):
        raise ValueError("ladder states must be nonnegative integers")
    if len(set(path)) != len(path):
        raise ValueError("ladder path must not repeat states")
    nodes, edges = [], []
    for index, board in enumerate(path):
        identity = f"state-{index}"
        nodes.append({"id": identity, "label": str(choose(board)),
                      "note": f"{board:#x}", "step": index + 1})
        if index:
            delta = board ^ path[index - 1]
            if delta.bit_count() != 1:
                raise ValueError("ladder edges must flip exactly one bit")
            bit = delta.bit_length() - 1
            action = ("+" if board & delta else "-") + str(names.get(bit, f"bit_{bit}"))
            edges.append({"source": f"state-{index - 1}", "target": identity,
                          "label": action})
    return {"title": "Verified one-bit ladder", "layout": "cards",
            "caption": "Model counterfactual states; not a causal intervention.",
            "nodes": nodes, "edges": edges, "rows": [[node["id"]] for node in nodes]}
