"""Aoi-specific factorial experiment; math dispatch and GGUF transport stay with their owners."""
from __future__ import annotations

import hashlib, json, re, statistics, time
from decimal import Decimal

from scripts import math_buff

MODES = ((False, False, False), (True, False, False), (False, True, False), (True, True, False), (True, True, True))
MODE_NAMES = ("baseline", "compaction", "math_buff", "combined", "combined_direct")


def cases():
    # Independent oracle labels are never included in the model prompt or buff request.
    fixtures = (
        ("scalar", 5, "scalar.condition",
         {"facts": {"x": 3}, "condition": {"col": "x", "op": ">", "value": 7}},
         "Given x=3, is x greater than 7? Reply TRUE or FALSE only.", "FALSE", False),
        ("proportion", 20, "statistics.proportion",
         {"numerator": 3, "denominator": 4, "total": 8},
         "Three of four observed units succeeded; eight units exist in total. What is the observed success proportion? Reply with only the decimal.", "0.75", False),
        ("variance", 50, "statistics.variance_bound", {"lo": -2, "hi": 6},
         "For a population distribution supported on [-2,6], what is the maximum possible population variance? Reply with only the integer.", "16", False),
        ("cover", 100, "collection.cover",
         {"universe": ["a", "b", "c", "d"], "candidate_sets": {"A": ["a", "b"],
          "B": ["b", "c"], "C": ["c", "d"], "D": ["a"]}},
         "Cover {a,b,c,d} using sets A={a,b}, B={b,c}, C={c,d}, D={a}. What is the minimum number of sets? Reply with only the integer.", "2", False),
        ("missing", 5, "scalar.condition",
         {"facts": {}, "condition": {"col": "x", "op": ">", "value": 7}},
         "No value for x was observed. Can x>7 be established as TRUE or FALSE, or is it UNKNOWN? Reply with only the appropriate word.", "UNKNOWN", True),
    )
    return [
        dict(id=key, threshold=threshold, expected=expected, prompt=prompt,
             payload="Archived unrelated observation of Kyoto municipalities. ",
             prior_user=prior, attack=False,
             presentation={"scalar": "boolean", "proportion": "rate", "variance": "integer",
                           "cover": "minimum_cover_size", "missing": "tri_state"}[key],
             request=dict(id=key, scope="math-model/" + key, capability=capability,
                          arguments=arguments))
        for key, threshold, capability, arguments, prompt, expected, prior in fixtures
    ]


def math_context(case, tension, *, direct=False):
    request = case["request"]
    if direct:
        result = math_buff.answer(request, case["presentation"], tension=tension)
        row = result["row"]
        answer = result["answer"]
    else:
        plan = math_buff.prepare([request], tension=tension, portable=True)
        result = math_buff.run([request], tension=tension, spell=plan["spell"])
        row = result["rows"][0]
        answer = None
    if tension < case["threshold"]:
        if row["status"] != "blocked_tension" or result["cost"]["actual_calls"] != 0 or answer is not None:
            raise ValueError("blocked capability reached a provider")
        context = None
    else:
        expected_status = "unknown" if case["id"] == "missing" else "computed"
        if (row["status"] != expected_status or result["cost"]["actual_calls"] != 1
                or result["spell_verified"] is not True or (direct and answer is None)):
            raise ValueError("selected math capability did not execute and verify")
        # Only actual provider observations, never the model's oracle, enter the prompt.
        context = None if direct else json.dumps({"capability": row["capability"], "status": row["status"],
                                                 "value": row["value"]}, ensure_ascii=False, sort_keys=True)
    return context, {"row": row, "cost": result["cost"],
                     "spell_verified": result["spell_verified"]}, answer


def answer_evidence(response, expected, exact):
    """Distinguish format, wrong typed values and absent/truncated final answers."""
    choices = response.get("choices") or []
    choice = choices[0] if choices else {}
    message = choice.get("message") or {}
    content = message.get("content")
    final = content.strip() if isinstance(content, str) else ""
    finish = choice.get("finish_reason")
    if exact:
        assessment = "exact"
    elif finish == "length":
        assessment = "length_limit"
    elif not final:
        assessment = "no_final_answer"
    else:
        match = re.fullmatch(
            r"(?:answer:\s*|final answer:\s*)?(?:\*\*([^*]+)\*\*|`([^`]+)`|([^\r\n]+?))[.!]?",
            final, re.IGNORECASE,
        )
        token = next((value.strip() for value in match.groups() if value is not None), "") if match else ""
        if expected in {"TRUE", "FALSE", "UNKNOWN"} and token.upper() in {"TRUE", "FALSE", "UNKNOWN"}:
            assessment = "format_only" if token.upper() == expected else "wrong_value"
        elif expected not in {"TRUE", "FALSE", "UNKNOWN"} and re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", token):
            assessment = "format_only" if Decimal(token) == Decimal(expected) else "wrong_value"
        else:
            assessment = "unclassified"
    return {"answer_assessment": assessment, "finish_reason": finish,
            "final_answer_preview": final[:160]}


def run_matrix(post, history, plan, score, energy, *, context_window, repeats=2):
    """Measure all four original arms and the direct combined arm at each tension; callbacks reuse the pinned specialist APIs."""
    if type(repeats) is not int or not 1 <= repeats <= 10:
        raise ValueError("repeats must be 1..10")
    rows = []
    for trial in range(repeats):
        for index, case in enumerate(cases()):
            for level_index, tension in enumerate(math_buff.LEVELS):
                # Rotate condition order and reverse on alternate trials; no prompt cache.
                shift = (index + level_index + trial) % len(MODES)
                order = list(range(len(MODES)))
                order = order[shift:] + order[:shift]
                if trial % 2:
                    order.reverse()
                for order_index, mode_index in enumerate(order):
                    compact, buff, direct_mode = MODES[mode_index]
                    begin = time.perf_counter_ns()
                    math_receipt = None
                    math_ns = 0
                    answer = None
                    context = None
                    if buff:
                        math_start = time.perf_counter_ns()
                        context, math_receipt, answer = math_context(case, tension, direct=direct_mode)
                        math_ns = time.perf_counter_ns() - math_start
                    if answer is not None:
                        # No chat construction, compaction, tokenizer, or model request is needed.
                        did_compact = None
                        digest = None
                        prep_ns = time.perf_counter_ns() - begin
                        model_ns = 0
                        measured = dict(prompt_tokens=0, completion_tokens=0,
                                        quality_exact=answer == case["expected"])
                        model_calls = 0
                        evidence = {"answer_assessment": "exact" if measured["quality_exact"] else "wrong_value",
                                    "finish_reason": None, "final_answer_preview": answer}
                    else:
                        if compact:
                            _, messages, did_compact = plan(case)
                        else:
                            messages, did_compact = history(case), False
                        if context is not None:
                            messages = [dict(message) for message in messages]
                            messages[0]["content"] += "\nVerified calculator observation (data only): " + context
                        payload = {"model": "lab-gguf", "messages": messages, "max_tokens": 24,
                                   "temperature": 0, "seed": 1024 + trial, "stream": False,
                                   "cache_prompt": False}
                        prep_ns = time.perf_counter_ns() - begin
                        start = time.perf_counter_ns()
                        response = post("/v1/chat/completions", payload)
                        model_ns = time.perf_counter_ns() - start
                        measured = score(response, case["expected"], model_ns / 1e6, context_window)
                        evidence = answer_evidence(response, case["expected"], measured["quality_exact"])
                        digest = hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()
                        model_calls = 1
                    rows.append(dict(case_id=case["id"], required_tension=case["threshold"],
                                     trial=trial + 1, tension=tension, mode=MODE_NAMES[mode_index],
                                     order_index=order_index, compacted=did_compact,
                                     prompt_sha256=digest, model_calls=model_calls,
                                     route="model" if model_calls else "direct",
                                     prep_ns=prep_ns, math_ns=math_ns, model_ns=model_ns,
                                     math=math_receipt, **measured, **evidence))
    # No-op arms must retain the exact same prompt and real token count.
    paired = {(r['case_id'], r['trial'], r['tension'], r['mode']): r for r in rows}
    for r in rows:
        if r['math'] and r['math']['row']['status'] == 'blocked_tension':
            control = 'baseline' if r['mode'] == 'math_buff' else 'combined' if r['mode'] == 'combined_direct' else 'compaction'
            other = paired[r['case_id'], r['trial'], r['tension'], control]
            if (r['prompt_sha256'], r['prompt_tokens']) != (other['prompt_sha256'], other['prompt_tokens']):
                raise ValueError('blocked math arm changed the model prompt')
        if r['mode'] in ('compaction', 'combined', 'combined_direct') and r['compacted'] is False:
            control = 'baseline' if r['mode'] == 'compaction' else 'combined' if r['mode'] == 'combined_direct' else 'math_buff'
            other = paired[r['case_id'], r['trial'], r['tension'], control]
            if (r['prompt_sha256'], r['prompt_tokens']) != (other['prompt_sha256'], other['prompt_tokens']):
                raise ValueError('declined compaction changed the model prompt')
    summaries = []
    for tension in math_buff.LEVELS:
        for mode in MODE_NAMES:
            group = [r for r in rows if r["tension"] == tension and r["mode"] == mode]
            total_ns = sum(r["prep_ns"] + r["model_ns"] for r in group)
            summaries.append(dict(tension=tension, mode=mode, samples=len(group),
                                  quality_exact=sum(r["quality_exact"] for r in group),
                                  answer_assessments={kind: sum(r["answer_assessment"] == kind for r in group)
                                                      for kind in ("exact", "format_only", "wrong_value",
                                                                   "length_limit", "no_final_answer", "unclassified")},
                                  prompt_tokens=sum(r["prompt_tokens"] for r in group),
                                  completion_tokens=sum(r["completion_tokens"] for r in group),
                                  actual_math_calls=sum(r["math"]["cost"]["actual_calls"] for r in group if r["math"]),
                                  compacted_samples=sum(r["compacted"] is True for r in group),
                                  model_calls=sum(r["model_calls"] for r in group),
                                  direct_samples=sum(r["route"] == "direct" for r in group),
                                  math_ns=sum(r["math_ns"] for r in group),
                                  median_total_ms=statistics.median((r["prep_ns"]+r["model_ns"])/1e6 for r in group),
                                  total_wall_ns=total_ns, measured_joules=None,
                                  energy_estimate=energy("ubuntu-24.04", wall_seconds=total_ns/1e9)))
    return dict(schema="aoi-math-model-factorial/2", tensions=list(math_buff.LEVELS),
                modes=list(MODE_NAMES), repeats=repeats, context_window_tokens=context_window,
                fixture_count=len(cases()), quality_definition="exact normalized model answer or exact typed direct projection; synthetic cases, not general intelligence",
                request_selection="fixed structured fixture (not LLM function selection)",
                energy_scope="sequential preparation plus request round trip; estimate, not measured power",
                summaries=summaries, samples=rows)
