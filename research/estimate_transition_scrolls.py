"""Verified projections for three existing simulation notes, no new model or renderer."""
from __future__ import annotations

from fluidlib.generalized_exam_suite import simulate_exam_system
from ssislib.activation_reference import arrhenius_rate_constant
from ssislib.bernoulli_potential_flow_reference import bernoulli_head, pressure_from_bernoulli
from ssislib.thin_lens_reference import thin_lens_image


def build_record():
    # The three existing checked-equation examples from Portfolio's thin-lens note.
    lenses = []
    for label, f, a in (("収束・実像", .1, .3), ("収束・虚像", .2, .1), ("発散・虚像", -.2, .2)):
        lenses.append({"label": label, "f": f, "a": a, **thin_lens_image(a, f)})
    flow = []
    for label, p, u, v in (("加速", 101500, 1, 2), ("別の加速", 110000, 2, 4), ("一定速さ", 100000, 2, 2)):
        rho = 1000
        head = bernoulli_head(p, u, density_kg_m3=rho)
        q = pressure_from_bernoulli(head, v, density_kg_m3=rho)
        flow.append({"label": label, "rho": rho, "u": u, "v": v, "p": p, "q": q,
                     "pressure_drop": p - q, "head": head,
                     "head_after": bernoulli_head(q, v, density_kg_m3=rho)})
    rates = []
    inputs = {"pre_exponential": 1e8, "activation_energy_j_per_mol": 65000, "t0_k": 290.0}
    for label, ramp in (("一定温度", 0.0), ("一定上昇率", 0.8)):
        run = simulate_exam_system("arrhenius_temperature_ramp", duration_s=100, steps=1000,
                                   sample_count=11, ramp_k_per_s=ramp, **inputs)
        rows = []
        for sample in run["samples"]:
            temperature = inputs["t0_k"] + ramp * sample["time_s"]
            rows.append({**sample, "temperature_k": temperature,
                         "rate_s_inv": arrhenius_rate_constant(inputs["pre_exponential"],
                                                              inputs["activation_energy_j_per_mol"], temperature)})
        rates.append({"label": label, "ramp": ramp, "rows": rows,
                      "max_invariant_error": run["max_invariant_error"]})
    return {"schema": "aoi-estimate-transition-scrolls/1", "thin_lens": lenses, "bernoulli": flow,
            "arrhenius": {**inputs, "duration_s": 100, "steps": 1000, "cases": rates}}


def projection(record):
    """The chart's numeric data and table are exact selections from the same record."""
    def bar(rows, field, title, axis, suffix):
        return ("bar", {"labels": [r["label"] for r in rows], "values": [r[field] for r in rows],
                        "title": title, "x_title": axis, "y_title": "条件", "orientation": "h",
                        "value_suffix": suffix, "value_format": ".6g"})

    def series(cases, fields, title, axis):
        colors = ("#2166ac", "#b35806")
        return ("multi-series", {"title": title, "x_title": "経過時間 [s]", "y_title": axis,
                                 "series": [{"name": case["label"] + suffix,
                                             "x": [r["time_s"] for r in case["rows"]],
                                             "y": [r[field] for r in case["rows"]],
                                             "color": colors[i],
                                             "dash": "solid" if j == 0 else "dash",
                                             "mode": "lines+markers"}
                                            for i, case in enumerate(cases)
                                            for j, (field, suffix) in enumerate(fields)]})

    lens, flow, arr = record["thin_lens"], record["bernoulli"], record["arrhenius"]
    cases = arr["cases"]
    return {
        "thin-lens-imaging": {
            "headers": ("条件", "焦点距離 f [m]", "物体距離 a [m]", "像距離 b [m]", "横倍率 M [1]"),
            "rows": [[r[k] for k in ("label", "f", "a", "image_dist_m", "magnification")] for r in lens],
            "charts": [bar(lens, "image_dist_m", "符号付き像距離", "像距離 b [m]", " m"),
                       bar(lens, "magnification", "符号付き横倍率", "横倍率 M [1]", "")]},
        "bernoulli-streamline": {
            "headers": ("条件", "密度 [kg/m³]", "上流速度 [m/s]", "下流速度 [m/s]", "上流静圧 [Pa]",
                        "下流静圧 [Pa]", "静圧低下 [Pa]", "上流頭圧 [Pa]", "下流頭圧 [Pa]"),
            "rows": [[r[k] for k in ("label", "rho", "u", "v", "p", "q", "pressure_drop", "head", "head_after")]
                     for r in flow],
            "charts": [bar(flow, "pressure_drop", "同じ高さでの静圧低下", "p − q [Pa]", " Pa")]},
        "arrhenius-ramp": {
            "headers": ("条件", "時刻 [s]", "外部温度 [K]", "速度定数 [s⁻¹]", "反応物 [1]", "生成物 [1]"),
            "rows": [[c["label"], *[r[k] for k in ("time_s", "temperature_k", "rate_s_inv", "reactant", "product")]]
                     for c in cases for r in c["rows"]],
            "charts": [series(cases, [("temperature_k", "")], "外部から与えた温度", "温度 [K]"),
                       series(cases, [("rate_s_inv", "")], "温度から求めた速度定数", "速度定数 [s⁻¹]"),
                       series(cases, [("reactant", "・反応物"), ("product", "・生成物")],
                              "一次反応の保存量", "規格化量 [1]")]},
    }


def render_sections(data, *, dump_toon, table):
    """Generate existing Markdown + TOON parts; no numerical calculation in the host."""
    notes = {
        "thin-lens-imaging": "近軸・薄レンズ・実物体。既存の3条件のみ。負の像距離は虚像、負の倍率は倒立。焦点上は有限値を与えない。離散条件であり、条件間を線で結ばない。",
        "bernoulli-streamline": "定常・非圧縮・同一流線・同じ高さ・密度一定・損失と外部仕事なし。既存の3条件のみ。静圧の低下と動圧増加が一致する。実流体の損失は予測しない。",
        "arrhenius-ramp": "前指数因子 1e8 s⁻¹、活性化エネルギー 65000 J/mol、初期温度 290 K、反応物1・生成物0。温度上昇率 0 または 0.8 K/s。100秒・1000 RK4ステップ・10秒刻み観測11点。SSISによる各温度・速度定数、FFSSによる反応量。同じ抽象反応モデルの有限数値計算であり、実薬品の実験条件ではない。",
    }
    result = {}
    for key, item in projection(data).items():
        lines = ["## 検算済みの観測図と対応する値", "", notes[key], "",
                 *("".join(("\n```toon\n", dump_toon({kind: figure}), "\n```\n")) for kind, figure in item["charts"]),
                 "", "下の表は同じ観測点を有効数字6桁で表示する。図の座標値は原記録の精度を保持する。",
                 "", table(item["headers"], [[format(v, ".6g") if type(v) is float else v for v in row]
                                                for row in item["rows"]])]
        result[key] = "\n".join(lines).strip() + "\n"
    return result


def manuscript(record, *, dump_toon, table):
    head = (
        "# 推定・推移工房：検算済みの三つの巻物\n\n"
        "SSIS・FFSSの同じ観測レコードから表とDRAWの図を生成する。実測値・測定精度や実験結果ではない。\n"
        "提供元固定SHAは既存Aoi結合CIの rotor-replay 両チェックアウト（SSIS d17e439d75df280df96b2b862ac1008d04a7fe3a、"
        "FFSS 8a341578c8dc4f340af5c1341b80d161248e30e6）。2026-12-27の最新mainで対象の関数・共通数値計算の同一blobも照合した。\n\n"
        "```toon\n" + dump_toon(record).strip() + "\n```\n"
    )
    return head + "".join("\n---\n\n# " + key + "\n\n" + fragment for key, fragment in
                          render_sections(record, dump_toon=dump_toon, table=table).items())
