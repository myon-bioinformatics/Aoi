"""Project existing proposition evaluation records to ascii_artist card data.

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
