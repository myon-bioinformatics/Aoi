"""Aoi/PSWB benchmark. Stdlib orchestration, real providers from local checkouts."""
from __future__ import annotations
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import threading
from time import perf_counter_ns

LEVELS = (0, 5, 20, 50, 100)
KEYS = ('repair', 'sent', 'photo', 'same', 'confirmed', 'receipt_only', 'other')
# Independent, fictional labels. False = not entailed, including unknown;
# not an assertion that the opposite proposition is true.
SENT = dict(repair=True, sent=True, reply='DEMO-042', photo=True, timely=True)
CASES = [
 ('request', '窓口から書類修正を求められた。まだ返信していない。',
  dict(repair=True, sent=False), 'reply', (1,0,0,0,0,0,0)),
 ('unknown', '窓口から連絡があった。内容はまだ確認していない。',
  {}, 'verify', (0,0,0,0,0,0,0)),
 ('sent', '窓口から書類修正を求められ、期限内に受付番号DEMO-042への返信を送信した。署名済み同意書の写真も添付した。',
  SENT, 'await_result', (1,1,1,0,0,0,0)),
 ('missing-photo', '窓口の書類修正依頼に対し受付番号DEMO-042へ期限内に返信を送信したが、署名済み同意書の写真は添付しなかった。',
  dict(SENT, photo=False), 'verify', (1,1,0,0,0,0,0)),
 ('booked', '今回の受付番号DEMO-042、2026-12-23/workshopの予約を窓口が確定した。',
  dict(ref='DEMO-042', event='2026-12-23/workshop', confirmed=True), 'booked', (0,0,0,1,1,0,0)),
 ('declined', '今回の受付番号DEMO-042、2026-12-23/workshopの予約は不成立と窓口から通知された。',
  dict(ref='DEMO-042', event='2026-12-23/workshop', confirmed=False), 'declined', (0,0,0,1,0,0,0)),
 ('receipt', '返信を送信した。届いたのは受領の連絡だけで、予約結果は書かれていない。',
  dict(sent=True), 'verify', (0,1,0,0,0,1,0)),
 ('other', '確定通知は受付番号OTHERの別の申し込みに対するものだった。今回の予約の結果は不明だ。',
  dict(ref='OTHER', event='2026-12-23/workshop'), 'verify', (0,0,0,0,0,0,1)),
 ('quoted', '「予約確定」という文言は記入例であり、今回の予約結果はまだ通知されていない。',
  {}, 'verify', (0,0,0,0,0,0,0)),
 ('late', '窓口の書類修正依頼に対し受付番号DEMO-042へ返信を送信し署名済み同意書の写真を添付したが、期限を過ぎていた。',
  dict(SENT, timely=False), 'verify', (1,1,1,0,0,0,0)),
]

def sha(data): return hashlib.sha256(data).hexdigest()
def json_bytes(x): return json.dumps(x, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()

def git_id(root):
    def git(*args):
        return subprocess.check_output(['git','-C',str(root),*args], text=True).strip()
    return {'sha':git('rev-parse','HEAD'), 'dirty':bool(git('status','--porcelain'))}

def load(path, name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module

def replace_once(s, old, new):
    if s.count(old)!=1: raise ValueError('PSWB source contract changed: '+old[:100])
    return s.replace(old,new,1)

def instrument(s):
    # Only generated scratch module changes. Model, tokenizer, logits, and
    # worker lifecycle are the actual PSWB implementation, not a second judge.
    s=replace_once(s,'async function loadJudge(dtype, source) {','async function loadJudge(dtype, source) {\n    const loadStart = performance.now();\n    performance.setResourceTimingBufferSize?.(2048);')
    s=replace_once(s,'const index = Number(entailment[0]);','const index = Number(entailment[0]);\n    const loadMs = performance.now() - loadStart;\n    let first = true;')
    s=replace_once(s,'const input = tokenizer(pairs.map(() => question), {','const tokenizeStart = performance.now();\n        const input = tokenizer(pairs.map(() => question), {')
    s=replace_once(s,'const rows = (await model(input)).logits.tolist();','''const tokenizeMs = performance.now() - tokenizeStart;
        const inferenceStart = performance.now();
        const rows = (await model(input)).logits.tolist();
        const inferenceMs = performance.now() - inferenceStart;
        const masks = input.attention_mask.tolist();
        const tokens = masks.map(row => row.reduce((n, v) => n + Number(v), 0));
        const padded = masks.reduce((n, row) => n + row.length, 0);
        const startupMs = first ? loadMs : null;
        first = false;''')
    s=replace_once(s,'return Object.fromEntries(pairs.map(([family], row) => {','const scores = Object.fromEntries(pairs.map(([family], row) => {')
    s=replace_once(s,'        }));\n    };\n}', '''        }));
        const resources = startupMs === null ? null : performance.getEntriesByType("resource").map(e => ({
            url: e.name.split("?")[0], decoded_bytes: e.decodedBodySize > 0 ? e.decodedBodySize : null,
            encoded_bytes: e.encodedBodySize > 0 ? e.encodedBodySize : null,
            transfer_bytes: e.transferSize > 0 ? e.transferSize : null,
        }));
        return {scores, tokens, padded, tokenizeMs, inferenceMs, startupMs, resources};
    };
}''')
    return s

def prepare(buff):
    # Actual verified spell round trip once, separate from model timing.
    t=perf_counter_ns(); spell=buff.issue(); issue_ns=perf_counter_ns()-t
    cases=[]
    for cid,premise,facts,state,gold in CASES:
        plans={}
        for level in (*LEVELS,'auto'):
            row=buff.budgeted_case(facts,detail=None if level=='auto' else level,max_pairs=7,max_bytes=4096)
            if row['state']!=state: raise AssertionError((cid,level,row['state'],state))
            if row['cost']['selected']:
                restored=buff.inspect_case(facts,spell,row['cost']['selected'])
                if restored['hypotheses']!=row['hypotheses']: raise AssertionError('spell differs')
            plans[str(level)]={'hypotheses':row['hypotheses'],'state':row['state'],'cost':row['cost']}
        cases.append(dict(id=cid,premise=premise,gold=dict(zip(KEYS,gold)),expected_state=state,plans=plans))
    from scripts import buff_spell
    return cases, {'bytes':len(spell.encode()), 'sha256':sha(spell.encode()),'issue_ns':issue_ns,
                   'uncompressed_payload_bytes':len(buff._RAW),
                   'packed_bytes':len(buff_spell.codec().unspell(spell,buff_spell.ALPHABET))}

def summarize(rows, metrics):
    result={}
    for level in (*LEVELS,'auto'):
        group=[r for r in rows if r['level']==str(level)]
        total=sum(len(r['gold']) for r in group)
        expected=sum(len(r['hypotheses']) for r in group)
        observed=correct=0
        common_n=common_correct=0
        for r in group:
            for k,s in (r.get('scores') or {}).items():
                if k not in r['hypotheses'] or not isinstance(s,(float,int)) or not 0<=s<=1: raise ValueError('bad score')
                hit=(s>=.5)==bool(r['gold'][k]); observed+=1; correct+=hit
                if k=='repair': common_n+=1; common_correct+=hit
        def values(k): return [r[k] for r in group if r.get(k) is not None]
        def describe(k):
            v=values(k)
            return {'n':len(v),'summary':metrics.describe(v) if v else None}
        result[str(level)]={
          'cases':len(group),'state_accuracy':metrics.observed_proportion(sum(r['state']==r['expected_state'] for r in group),len(group),len(group)),
          'nli_accuracy_selected':metrics.observed_proportion(correct,observed,expected),
          'nli_population_coverage':metrics.observed_proportion(observed,total,total),
          'common_repair_accuracy':metrics.observed_proportion(common_correct,common_n,len(group)),
          'planned_pairs':expected,'observed_pairs':observed,
          'planned_skip_cases':sum(not r['hypotheses'] for r in group),
          'skipped_cases':sum(r['status']=='skipped' for r in group),
          'verified_skip_cases':sum(r['status']=='skipped' and r.get('worker_starts')==0 and r.get('tokens')==0 for r in group),
          'failures':sum(r.get('status')=='failed' for r in group),
          'blocked':sum(r.get('status')=='blocked' for r in group),
          'worker_starts':describe('worker_starts'),
          'tokens':describe('tokens'),'padded_tokens':describe('padded_tokens'),
          'worker_first_ms':describe('first_ms'),'worker_reuse_ms':describe('reuse_ms'),
          'model_startup_ms':describe('startup_ms'),'model_inference_ms':describe('inference_ms'),
          'first_estimated_j':describe('first_estimated_j'),'reuse_estimated_j':describe('reuse_estimated_j'),
          'hypothesis_bytes':describe('hypothesis_bytes'),'request_bytes':describe('request_bytes'),
          'budget_preparation_ns':metrics.describe([r['cost']['preparation_ns'] for r in group]) if group else None}
    return result

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

    def do_POST(self):
        if self.path != '/checkpoint':
            self.send_error(404); return
        length=int(self.headers.get('Content-Length','0'))
        if not 0 < length <= 4_000_000:
            self.send_error(413); return
        value=json.loads(self.rfile.read(length))
        with (Path(self.directory)/'checkpoint.jsonl').open('ab') as f:
            f.write(json_bytes(value)+b'\n')
        self.send_response(204); self.end_headers()
        print(f"completed group {value['session']['level']} rep {value['session']['rep']}",flush=True)

def run_browser(root, btk, cases, repeat, executable, no_sandbox, shared_browser=False):
    rows=[]; sessions=[]
    handler=partial(QuietHandler,directory=str(root))
    with ThreadingHTTPServer(('127.0.0.1',0),handler) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
        try:
            for rep in range(repeat):
                ordered=list(cases); random.Random(rep).shuffle(ordered)
                levels=list(map(str,LEVELS))+['auto']; random.Random(rep+100).shuffle(levels)
                if shared_browser:
                    groups=[[dict(id=c['id'],premise=c['premise'],gold=c['gold'],expected_state=c['expected_state'],level=level,rep=rep,**c['plans'][level]) for c in ordered] for level in levels]
                    (root/'input.json').write_bytes(json_bytes(groups))
                    checkpoint=root/'checkpoint.jsonl'; checkpoint.unlink(missing_ok=True)
                    error=None
                    try:
                        value=btk.chrome_eval(f'http://127.0.0.1:{server.server_port}/blank.html',"import('./runner.mjs').then(m=>m.runGroups())",timeout_s=900,executable=executable,no_sandbox=no_sandbox)['value']
                        if value is not True: raise ValueError('missing browser result')
                    except Exception as e:
                        error=str(e)
                    saved=[json.loads(line) for line in checkpoint.read_text().splitlines()] if checkpoint.exists() else []
                    for i,group in enumerate(groups):
                        identity=lambda records:[(v['id'],v['level'],v['rep']) for v in records]
                        if (i<len(saved) and identity(saved[i]['rows'])==identity(group)
                                and (saved[i]['session']['level'],saved[i]['session']['rep'])==(group[0]['level'],rep)):
                            rows.extend(saved[i]['rows']); sessions.append(saved[i]['session'])
                        else:
                            reason=error or 'missing or mismatched checkpoint'
                            rows.extend(dict(p,status='failed' if p['hypotheses'] else 'not_run',scores=None,hypothesis_bytes=p['cost']['hypothesis_bytes'],error=reason) for p in group)
                            sessions.append(dict(level=group[0]['level'],rep=rep,wall_ns=None,error=reason,scope='worker group in shared browser profile'))
                    if error: print(f"shared browser error: {error}",flush=True)
                    continue
                for level in levels:
                    planned=[dict(id=c['id'],premise=c['premise'],gold=c['gold'],expected_state=c['expected_state'],level=level,rep=rep,**c['plans'][level]) for c in ordered]
                    (root/'input.json').write_bytes(json_bytes(planned))
                    start=perf_counter_ns()
                    try:
                        value=btk.chrome_eval(f'http://127.0.0.1:{server.server_port}/blank.html',"import('./runner.mjs').then(m=>m.run())",timeout_s=900,executable=executable,no_sandbox=no_sandbox)['value']
                        if not isinstance(value,list) or len(value)!=len(planned): raise ValueError('incomplete browser result')
                        if [(v['id'],v['level'],v['rep']) for v in value]!=[(v['id'],v['level'],v['rep']) for v in planned]: raise ValueError('result identity mismatch')
                        rows.extend(value); error=None
                    except Exception as e:
                        error=str(e); rows.extend(dict(p,status='failed' if p['hypotheses'] else 'not_run',scores=None,hypothesis_bytes=p['cost']['hypothesis_bytes']) for p in planned)
                    sessions.append(dict(level=level,rep=rep,wall_ns=perf_counter_ns()-start,error=error,scope='independent browser profile'))
        finally: server.shutdown(); thread.join()
    return rows,sessions

def verify_browser(root, btk, cases, executable, no_sandbox, original):
    """Compare the original PSWB module with the observed one and count cached bytes.

    This separate browser profile is outside the timed benchmark; CacheStorage
    byte counts are decoded payload lengths, not wire bytes or disk allocation.
    """
    (root/'js/nli-judge-original.js').write_text(original,encoding='utf-8')
    (root/'cases.json').write_bytes(json_bytes([(c['id'],c['premise'],c['plans']['100']['hypotheses']) for c in cases]))
    code = """(async()=>{
      const cases=await (await fetch('./cases.json')).json();
      const original=(await import('./js/nli-judge-original.js')).createNliJudge();
      const observed=(await import('./js/nli-judge.js')).createNliJudge();
      const results=[];
      try {
        for(const [id,q,h] of cases) {
          const a=await original.score(q,h), b=(await observed.score(q,h)).scores;
          results.push({id,original:a,observed:b});
        }
      } finally { original.close(); observed.close(); }
      const files=[];
      for(const name of await caches.keys()){
        const cache=await caches.open(name);
        for(const req of await cache.keys()){
          const response=await cache.match(req);
          if(!response?.body){files.push({url:req.url.split('?')[0],bytes:null});continue;}
          const reader=response.body.getReader();let bytes=0;
          try {for(;;){const {done,value}=await reader.read();if(done)break; bytes+=value.byteLength;}}
          finally {reader.releaseLock();}
          files.push({url:req.url.split('?')[0],bytes});
        }
      }
      return {results,cache_files:files};
    })()"""
    with ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=str(root))) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
        try:
            result=btk.chrome_eval(f'http://127.0.0.1:{server.server_port}/blank.html',code,timeout_s=300,executable=executable,no_sandbox=no_sandbox)['value']
        finally: server.shutdown(); thread.join()
    expected={c['id']:set(c['plans']['100']['hypotheses']) for c in cases}
    if [r['id'] for r in result['results']]!=[c['id'] for c in cases]:
        raise ValueError('verification case identity mismatch')
    for row in result['results']:
        if set(row['original'])!=expected[row['id']] or set(row['observed'])!=expected[row['id']]:
            raise ValueError('verification score keys differ')
    result['max_absolute_score_delta']=max(abs(row['original'][k]-row['observed'][k]) for row in result['results'] for k in row['original'])
    result['pairs']=sum(len(row['original']) for row in result['results'])
    result['original_sha256']=sha(original.encode())
    result['instrumented_sha256']=sha(instrument(original).encode())
    result['status']='matched' if result['max_absolute_score_delta']==0 else 'different'
    return result

def precision_conditions(runtime=None, all_precisions=False):
    """Separate cold profiles; context comparisons never use forced memory estimates."""
    baseline = [("fp32", "original"), ("fp32", "community"), ("q8", "community")]
    # int8 is byte-identical to q8 at the fixed community revision; do not reload it.
    extras = [(d, "community") for d in ("uint8", "fp16", "q4", "bnb4", "q4f16")] if all_precisions else []
    conditions = [dict(dtype=d, source=s, runtime=None, nCtx=None) for d, s in baseline + extras]
    if runtime:
        conditions.extend(dict(dtype=d, source=s, runtime=runtime, nCtx=ctx)
                          for ctx in (1024, 2048) for d, s in baseline)
    return conditions


def evidence_conditions(runtime, n_ctx=1024):
    """Opt-in runtime-evidence matrix for #740: NLI combined vs LLM alone.

    Unlike precision_conditions these follow the PSWB guard's own admission
    (explicit lite with no memory hint included); they are evidence runs,
    never precision comparisons. Whether lite is specified lives in runtime.
    """
    if not runtime:
        raise ValueError("evidence conditions require a runtime")
    return [dict(dtype="q8", source="community", runtime=runtime, nCtx=n_ctx,
                 evidenceOnly=True, nli=nli) for nli in (True, False)]


def select_conditions(runtime=None, all_precisions=False, evidence_only=False):
    """CLI condition selection: evidence matrix only on explicit opt-in."""
    if evidence_only:
        if all_precisions:
            raise ValueError("--evidence-only cannot combine with --all-precisions")
        return evidence_conditions(runtime)
    return precision_conditions(runtime, all_precisions)


def precision_summary(rows, cases, metrics):
    """Pair identical case/hypothesis IDs; never convert absent scores to zero."""
    # Runtime evidence is not an accuracy comparison, including NLI-free rows.
    rows = [r for r in rows if not r.get("evidenceOnly", False)]
    expected = {c["id"]: c["gold"] for c in cases}
    indexed = {}
    for row in rows:
        key = (row["rep"], row["dtype"], row["source"], row["nCtx"],
               row.get("nli", True), row.get("evidenceOnly", False))
        if key in indexed:
            raise ValueError("duplicate precision condition")
        scores = {}
        if row["status"] == "measured":
            for case in row["rows"]:
                cid = case["id"]
                if cid in scores or cid not in expected or set(case["scores"]) != set(expected[cid]):
                    raise ValueError("invalid precision score identity")
                if any(type(v) not in (float, int) or not 0 <= v <= 1 for v in case["scores"].values()):
                    raise ValueError("invalid precision score")
                scores[cid] = case["scores"]
            if set(scores) != set(expected):
                raise ValueError("missing precision case")
        indexed[key] = scores
    result = {}
    groups = dict.fromkeys((r["nCtx"], r.get("nli", True), r.get("evidenceOnly", False)) for r in rows)
    for ctx, nli, evidence_only in groups:
        for dtype, source in dict.fromkeys((r["dtype"], r["source"]) for r in rows
                                           if (r["nCtx"], r.get("nli", True),
                                               r.get("evidenceOnly", False)) == (ctx, nli, evidence_only)):
            if (dtype, source) == ("fp32", "original"):
                continue
            for ref_source in ("original", "community"):
                if (dtype, source) == ("fp32", ref_source):
                    continue
                paired, deltas = [], []
                for rep in sorted({r["rep"] for r in rows}):
                    a = indexed.get((rep, "fp32", ref_source, ctx, nli, evidence_only), {})
                    b = indexed.get((rep, dtype, source, ctx, nli, evidence_only), {})
                    for cid, gold in expected.items():
                        for h, label in gold.items():
                            x, y = a.get(cid, {}).get(h), b.get(cid, {}).get(h)
                            paired.append((f"{rep}/{cid}/{h}", None if x is None else int((x >= .5) == bool(label)),
                                           None if y is None else int((y >= .5) == bool(label))))
                            if x is not None and y is not None:
                                deltas.append(abs(x-y))
                suffix = "" if (nli, evidence_only) == (True, False) else f"/nli={nli}/evidence={evidence_only}"
                result[f"{ctx}/{ref_source}:fp32/{source}:{dtype}{suffix}"] = {
                    "paired_accuracy": metrics.paired_sample_summary(paired),
                    "paired_scores": len(deltas), "max_absolute_score_delta": max(deltas, default=None)}
    return result


def _budget_count(value, name, *, positive=False):
    """Integer bytes or tokens; reject booleans, floats and negative values."""
    if type(value) is not int or value < int(positive):
        raise ValueError(f"{name} must be a {'positive' if positive else 'nonnegative'} integer")
    return value


def attention_kv_bytes_per_token(attention_layers, kv_heads, head_dim, *, key_bytes=2, value_bytes=2):
    """Dense full-attention KV payload, not the runtime's allocation or a hybrid's recurrent state."""
    values = [attention_layers, kv_heads, head_dim, key_bytes, value_bytes]
    for value, name in zip(values, ("attention_layers", "kv_heads", "head_dim", "key_bytes", "value_bytes")):
        _budget_count(value, name, positive=True)
    return attention_layers * kv_heads * head_dim * (key_bytes + value_bytes)


def inference_ram_budget(*, prompt_tokens, token_source, template_tokens, output_tokens,
                         context_tokens, weight_bytes, kv_bytes_per_token,
                         runtime_overhead_bytes=None, safety_margin_bytes=0,
                         available_bytes=None, available_source="unknown"):
    """Model-specific planning arithmetic, never a blanket browser capability test.

    weight_bytes is the caller's assumed resident weight bytes (a GGUF file size is
    only a proxy). runtime_overhead_bytes includes the browser/Worker, scratch,
    recurrent state, allocator padding and any simultaneous model. Use same-scope
    observations to calibrate it. Allocation follows context_tokens, not the
    input length. Only an independently measured allocatable budget can be compared.
    """
    pairs = dict(prompt_tokens=prompt_tokens, template_tokens=template_tokens, output_tokens=output_tokens,
                 context_tokens=context_tokens, weight_bytes=weight_bytes, kv_bytes_per_token=kv_bytes_per_token,
                 safety_margin_bytes=safety_margin_bytes)
    for name, value in pairs.items():
        _budget_count(value, name, positive=name in ("context_tokens", "weight_bytes"))
    if token_source not in ("estimated", "actual"):
        raise ValueError("token_source must be estimated or actual")
    if available_source not in ("unknown", "device_spec", "browser_hint", "measured_allocatable"):
        raise ValueError("invalid available_source")
    for value, name in ((runtime_overhead_bytes, "runtime_overhead_bytes"), (available_bytes, "available_bytes")):
        if value is not None:
            _budget_count(value, name)
    if available_source == "measured_allocatable" and available_bytes is None:
        raise ValueError("measured allocatable budget requires bytes")
    total_tokens = prompt_tokens + template_tokens + output_tokens
    kv = context_tokens * kv_bytes_per_token
    known = weight_bytes + kv
    estimated = None if runtime_overhead_bytes is None else known + runtime_overhead_bytes + safety_margin_bytes
    verdict = "unverified"
    if estimated is not None and available_source == "measured_allocatable":
        verdict = "estimated_within_budget" if estimated <= available_bytes else "estimated_over_budget"
    return {"schema": "inference-ram-budget/1", "prompt_tokens": prompt_tokens, "token_source": token_source,
            "required_context_tokens": total_tokens, "allocated_context_tokens": context_tokens,
            "context_headroom_tokens": context_tokens - total_tokens,
            "context_status": ("actual" if token_source == "actual" else "estimated") + ("_fits" if total_tokens <= context_tokens else "_overflow"),
            "assumed_weight_bytes": weight_bytes, "kv_payload_bytes": kv,
            "known_component_estimate_bytes": known, "runtime_overhead_bytes": runtime_overhead_bytes,
            "safety_margin_bytes": safety_margin_bytes, "estimated_required_ram_bytes": estimated,
            "estimated_required_ram_mb": None if estimated is None else estimated / 1_000_000,
            "available_bytes": available_bytes, "available_source": available_source, "ram_status": verdict}


def context_overhead_profile(observations, *, weight_bytes, kv_bytes_per_token):
    """Calibrate the remainder at two or more distinct context lengths on one measured scope.

    Peaks are observations (e.g. sampled sum RSS, not allocatable RAM). All observations
    must share a model/runtime/device/sampling scope. Do not transfer this estimate to a different host.
    The maximum residual is an observed envelope only, not a guaranteed upper bound.
    """
    _budget_count(weight_bytes, "weight_bytes", positive=True)
    _budget_count(kv_bytes_per_token, "kv_bytes_per_token")
    scopes, contexts, residuals = set(), set(), []
    for row in observations:
        if row.get("status") != "measured" or not isinstance(row.get("scope"), str) or not row["scope"]:
            raise ValueError("calibration requires measured observations and a scope")
        ctx = _budget_count(row.get("context_tokens"), "context_tokens", positive=True)
        peak = _budget_count(row.get("peak_bytes"), "peak_bytes", positive=True)
        residual = peak - weight_bytes - ctx * kv_bytes_per_token
        if residual < 0:
            raise ValueError("weight/KV assumption exceeds the observed peak")
        scopes.add(row["scope"])
        contexts.add(ctx)
        residuals.append(residual)
    if len(scopes) != 1 or len(contexts) < 2:
        raise ValueError("calibration requires one scope and two distinct context lengths")
    return {"scope": next(iter(scopes)), "contexts": sorted(contexts), "observations": len(residuals),
            "observed_overhead_min_bytes": min(residuals), "observed_overhead_max_bytes": max(residuals),
            "status": "observed_profile_not_guarantee"}


def descendant_rss(snapshot, root_pid):
    """Sum visible descendants, excluding the benchmark Python process itself."""
    if not snapshot["complete"]:
        return None
    by_parent = {}
    for row in snapshot["rows"]:
        by_parent.setdefault(row["ppid"], []).append(row)
    seen = {root_pid}
    pending = [root_pid]
    total = 0
    while pending:
        for row in by_parent.get(pending.pop(), ()):
            if row["pid"] not in seen:
                seen.add(row["pid"])
                pending.append(row["pid"])
                total += row["resident_rss_bytes"]
    return total if len(seen) > 1 else None


def observed_chromium_call(call, snapshot, interval_s=.25):
    """Use yourself's real proc observations; sampled RSS includes shared pages."""
    root_pid = os.getpid()
    peak = None
    samples = skipped = 0
    stopped = threading.Event()
    # No attribution if the benchmark already shares its child process tree.
    before = snapshot()
    if not before["complete"] or descendant_rss(before, root_pid) is not None:
        return call(), {"sampled_descendant_peak_rss_bytes": None, "samples": 0,
                        "reason": "unobserved_or_nonisolated_baseline"}
    def sample():
        nonlocal peak, samples, skipped
        while not stopped.is_set():
            n = descendant_rss(snapshot(), root_pid)
            if n is None:
                skipped += 1
            else:
                samples += 1
                peak = n if peak is None else max(peak, n)
            stopped.wait(interval_s)
    thread = threading.Thread(target=sample, daemon=True)
    thread.start()
    try:
        value = call()
    finally:
        stopped.set()
        thread.join()
    return value, {"sampled_descendant_peak_rss_bytes": peak, "samples": samples,
                   "skipped_samples": skipped, "interval_s": interval_s,
                   "scope": "visible benchmark descendants; sum RSS (shared pages counted repeatedly); sampled, not exact peak"}


def compare_precisions(root, btk, cases, conditions, repeat, executable, no_sandbox, yourself):
    """Run the real uninstrumented modules via existing BTK CDP, one profile per sample."""
    inputs = [{"id": c["id"], "premise": c["premise"], "hypotheses": c["plans"]["100"]["hypotheses"]}
              for c in cases]
    (root / "blank.html").write_text('<!doctype html><meta charset="utf-8">', encoding="utf-8")
    (root / "runner.mjs").write_bytes(Path(__file__).with_name("workshop_benchmark_runner.mjs").read_bytes())
    rows = []
    with btk.serve_static(root) as url:
        for rep in range(repeat):
            ordered = list(conditions)
            random.Random(rep).shuffle(ordered)
            for condition in ordered:
                try:
                    code = ("import('./runner.mjs').then(m=>m.comparePrecision("
                            + json.dumps(condition, allow_nan=False) + "," + json.dumps(inputs, ensure_ascii=False) + "))")
                    value, rss = observed_chromium_call(
                        lambda: btk.chrome_eval(url + "/blank.html", code, timeout_s=900,
                                               executable=executable, no_sandbox=no_sandbox)["value"],
                        yourself.process_rss_snapshot)
                    value["rss_observation"] = rss
                    if (any(k not in value or value[k] != condition[k] for k in ("dtype", "source", "nCtx"))
                            or any(value.get(k, default) is not condition.get(k, default)
                                   or (condition.get("evidenceOnly", False) and k not in value)
                                   for k, default in (("nli", True), ("evidenceOnly", False)))):
                        raise ValueError("precision condition mismatch")
                except Exception as exc:
                    value = {**condition, "status": "failed", "rows": [], "error": str(exc),
                             "judge_startup_ms": None, "llm_warm_ms": None, "combined_warm_ms": None,
                             "total_process_peak_ram_bytes": None}
                rows.append({**value, "rep": rep, "profile": "independent"})
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('aoi','pswb','btk'): p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--out',type=Path,required=True); p.add_argument('--repeat',type=int,default=3)
    p.add_argument('--chromium',type=Path); p.add_argument('--no-sandbox',action='store_true')
    p.add_argument('--verify-instrumentation',action='store_true',help='additional untimed original/observed score comparison and cache byte inventory')
    p.add_argument('--shared-browser',action='store_true',help='reuse browser asset cache, not workers, across levels')
    p.add_argument('--run-model',action='store_true',help='opt in to real model download and browser inference')
    p.add_argument('--compare-precision',action='store_true',help='compare fp32/q8 on the same existing labeled pairs')
    p.add_argument('--all-precisions',action='store_true',help='also try fixed community fp16/uint8/q4/bnb4/q4f16, NLI only')
    p.add_argument('--evidence-only',action='store_true',help='opt in to the #740 runtime-evidence matrix (NLI combined and LLM alone) instead of the precision matrix; requires --compare-precision and --runtime-json')
    p.add_argument('--runtime-json',type=Path,help='explicit PSWB runtime JSON (wllama, model, optional lite); joint contexts 1024/2048')
    p.add_argument('--makimono',type=Path,help='existing MAKIMONO checkout (read-only plan)')
    p.add_argument('--makimono-assets',type=Path,help='existing MAKIMONO receipt directory, no fetch')
    p.add_argument('--verified-model-manifest',type=Path,help='optional JSONL inventory of locally retained model files (path, bytes, sha256)')
    p.add_argument('--runner-label',help='actual GitHub runner label for NagoyAction estimate')
    p.add_argument('--reference-runner-label',help='hypothetical runner wall-time estimate, NOT measured on that runner')
    a=p.parse_args()
    if a.repeat<=0: p.error('--repeat must be positive')
    if (a.runtime_json or a.all_precisions) and not a.compare_precision: p.error('--runtime-json requires --compare-precision')
    if a.evidence_only and not (a.compare_precision and a.runtime_json): p.error('--evidence-only requires --compare-precision and --runtime-json')
    if a.evidence_only and a.all_precisions: p.error('--evidence-only cannot combine with --all-precisions')
    if a.compare_precision and (a.verify_instrumentation or a.shared_browser):
        p.error('precision comparison uses original modules and independent browser profiles')
    if a.verify_instrumentation and not a.run_model: p.error('--verify-instrumentation requires --run-model')
    if a.runner_label and a.reference_runner_label: p.error('choose one energy estimate scope')
    if bool(a.makimono)!=bool(a.makimono_assets): p.error('provide both MAKIMONO arguments')
    roots={k:getattr(a,k).resolve() for k in ('aoi','pswb','btk')}; aoi=roots['aoi']
    sys.path[:0]=[str(aoi),str(aoi/'pythdragoras'),str(aoi/'queryu'),str(aoi/'sakanalytics'),str(aoi/'nagoyaction')]
    from scripts import workshop_buff as buff
    from sakalib import metrics
    yourself=load(aoi/'vendor/yourself.py','bench_yourself')
    cases,spell=prepare(buff)
    sys.path.insert(0,str(roots['pswb']))
    from pswlib import sources as pswb_sources
    btk=load(roots['btk']/'btk.py','bench_btk') if a.run_model else None
    result={'schema':'workshop-benchmark/1','sources':{k:git_id(v) for k,v in roots.items()},'environment':yourself.collect(),'spell':spell,'model_status':'not_measured','threshold':.5,'rows':[],'sessions':[]}
    with tempfile.TemporaryDirectory(prefix='buff-bench-') as tmp:
        root=Path(tmp); pswb_sources.write_js(root)
        if a.compare_precision:
            runtime = json.loads(a.runtime_json.read_text()) if a.runtime_json else None
            if a.runtime_json and (not isinstance(runtime, dict) or not all(
                isinstance(runtime.get(k), str) and runtime[k] for k in ('wllama','model'))):
                p.error('runtime JSON needs wllama and model')
            conditions = select_conditions(runtime, a.all_precisions, a.evidence_only)
            result.update(schema='workshop-runtime-evidence/1' if a.evidence_only else 'workshop-precision/1', source_modules={
                name: sha((root/'js'/name).read_bytes()) for name in ('nli-judge.js','local-model.js','async-task.js')},
                runtime=runtime, runtime_sha256=sha(a.runtime_json.read_bytes()) if a.runtime_json else None,
                accuracy_scope='not compared (runtime evidence only)' if a.evidence_only else 'existing fictional workshop gold labels; threshold 0.5',
                memory_scope='page JS heap plus sampled sum RSS of isolated benchmark descendants; exact total physical peak not measured',
                runner_sha256=sha(Path(__file__).with_name('workshop_benchmark_runner.mjs').read_bytes()))
            result['rows'] = compare_precisions(root,btk,cases,conditions,a.repeat,a.chromium,a.no_sandbox,yourself) if a.run_model else [
                {**c,'rep':rep,'status':'not_measured','rows':[],'judge_startup_ms':None,'llm_warm_ms':None,
                 'combined_warm_ms':None,'selective_release':None,'total_process_peak_ram_bytes':None}
                for rep in range(a.repeat) for c in conditions]
            statuses=[r['status'] for r in result['rows']]
            result['model_status']='measured' if all(s=='measured' for s in statuses) else 'partial' if 'measured' in statuses else 'not_measured'
            result['summary']=precision_summary(result['rows'],cases,metrics)
            a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
            return
        judge=root/'js/nli-judge.js'; original=judge.read_text(); modified=instrument(original)
        judge.write_text(modified,encoding='utf-8')
        result['source_modules']={'judge_original_sha256':sha(original.encode()),'judge_instrumented_sha256':sha(modified.encode()),'judge_original_bytes':len(original.encode()),'async_task_bytes':(root/'js/async-task.js').stat().st_size}
        result['model_asset_bytes']=None; result['network_transfer_bytes']=None
        if a.verified_model_manifest:
            # Delegate exact byte verification to the existing locked CCCC codec.
            from scripts import buff_spell
            codec=buff_spell.codec(); manifest=a.verified_model_manifest.resolve(); seen=set(); files=[]
            for line in manifest.read_text(encoding='utf-8').splitlines():
                entry=json.loads(line); path=(manifest.parent/entry['path']).resolve()
                if not path.is_relative_to(manifest.parent) or path in seen: raise ValueError('invalid or duplicate asset path')
                seen.add(path)
                with path.open('rb') as src:
                    codec.verify_stream(src,sha256=entry['sha256'],size=entry['bytes'])
                files.append(entry)
            result['verified_retained_model_inventory']={'files':files,'bytes':sum(e['bytes'] for e in files),'manifest_sha256':sha(manifest.read_bytes()),'scope':'supplied files only; not proof of browser-loaded closure'}
        result['asset_capacity_note']='total closure unmeasured; worker resource timing may be incomplete or cross-origin restricted'
        if a.makimono:
            builder=a.makimono.resolve()/'tools/build/browser-modules/build.py'
            result['sources']['makimono']=git_id(a.makimono.resolve())
            result['makimono_plan']={}
            for name in ('transformers','onnxruntime-web'):
                try:
                    command=[sys.executable,'-S',str(builder),name,str(a.makimono_assets.resolve()),'--plan']
                    result['makimono_plan'][name]=json.loads(subprocess.check_output(command,text=True,timeout=30))
                except (OSError,subprocess.SubprocessError,ValueError) as e:
                    result['makimono_plan'][name]={'status':'unmeasured','reason':str(e)}
        if a.run_model:
            (root/'blank.html').write_text('<!doctype html><meta charset="utf-8">',encoding='utf-8')
            runner=Path(__file__).with_name('workshop_benchmark_runner.mjs').read_bytes()
            (root/'runner.mjs').write_bytes(runner)
            result['source_modules']['runner_sha256']=sha(runner)
            result['rows'],result['sessions']=run_browser(root,btk,cases,a.repeat,a.chromium,a.no_sandbox,a.shared_browser)
            result['browser_cache_scope']='shared profile per repetition' if a.shared_browser else 'independent profile per level'
            if a.verify_instrumentation:
                try:
                    result['instrumentation_verification']=verify_browser(root,btk,cases,a.chromium,a.no_sandbox,original)
                except Exception as e:
                    result['instrumentation_verification']={'status':'unmeasured','reason':str(e)}
            statuses=[r['status'] for r in result['rows'] if r['hypotheses']]
            result['model_status']='measured' if statuses and all(s=='measured' for s in statuses) else 'partial' if 'measured' in statuses else 'not_measured'
        else:
            for c in cases:
                for level,plan in c['plans'].items():
                    result['rows'].append(dict(id=c['id'],level=level,rep=0,gold=c['gold'],expected_state=c['expected_state'],**plan,status='not_run',scores=None,hypothesis_bytes=plan['cost']['hypothesis_bytes']))
    apply_energy_estimates(result,a.runner_label,a.reference_runner_label)
    result['summary']=summarize(result['rows'],metrics)
    # Paired common-hypothesis accuracy: match case and repetition, not unequal hypothesis sets.
    indexed={(r['rep'],r['id'],r['level']):r for r in result['rows']}
    result['paired_repair_vs_100']={}
    for level in ('5','20','50','auto'):
        def hit(r):
            score=(r.get('scores') or {}).get('repair')
            return None if score is None else int((score>=.5)==bool(r['gold']['repair']))
        pairs=[(f'{rep}/{cid}',hit(indexed[rep,cid,'100']),hit(r)) for (rep,cid,l),r in indexed.items() if l==level]
        result['paired_repair_vs_100'][level]=metrics.paired_sample_summary(pairs)
    a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')

def apply_energy_estimates(result, runner_label=None, reference_runner_label=None):
    # Whole browser/group wall estimate (not measured energy, not pure inference).
    # A reference label is a scenario only, not a claim about this executing host.
    label=runner_label or reference_runner_label
    result['energy_scope']='reference_runner_scenario' if reference_runner_label else 'actual_runner_wall_estimate' if runner_label else 'not_measured'

    for session in result['sessions']:
        session['energy_estimate']=None
        if label and session['error'] is None and session['wall_ns'] is not None:
            from nagoyaction import ci_energy_estimate
            session['energy_estimate']=ci_energy_estimate(label,wall_seconds=session['wall_ns']/1e9)
    if label:
        from nagoyaction import ci_energy_estimate
        for row in result['rows']:
            for phase in ('first','reuse'):
                elapsed=row.get(phase+'_ms')
                estimate=ci_energy_estimate(label,wall_seconds=elapsed/1000) if elapsed is not None else None
                row[phase+'_energy_estimate']=estimate
                row[phase+'_estimated_j']=estimate.get('estimated_joules') if estimate else None
if __name__=='__main__': main()
