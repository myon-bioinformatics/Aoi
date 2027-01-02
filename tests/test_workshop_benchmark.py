"""Offline contract tests: no model scores or timings are claimed as observations."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from scripts.workshop_benchmark import instrument, replace_once, CASES, KEYS, prepare, apply_energy_estimates

# A syntax fixture for the exact insertion anchors, not a model implementation.
ANCHORS='''async function loadJudge(dtype, source) {
    const entailment = [0];
    const index = Number(entailment[0]);
    return async (question, hypotheses) => {
        const pairs = Object.entries(hypotheses);
        const input = tokenizer(pairs.map(() => question), {
            text_pair: pairs.map(([, hypothesis]) => hypothesis),
            padding: true, truncation: true, max_length: 256,
        });
        const rows = (await model(input)).logits.tolist();
        return Object.fromEntries(pairs.map(([family], row) => {
            return [family, rows[row][index]];
        }));
    };
}
'''

class TestBenchmark(unittest.TestCase):
    def test_anchors_fail_closed(self):
        self.assertRaises(ValueError, replace_once, 'missing', 'anchor', 'new')
        self.assertRaises(ValueError, replace_once, 'aa', 'a', 'new')
        self.assertRaises(ValueError, instrument, ANCHORS.replace('padding: true','padding: true').replace('const rows =','let rows ='))

    def test_instrumentation(self):
        actual=instrument(ANCHORS)
        self.assertIn('input.attention_mask.tolist()',actual)
        self.assertIn('const scores = Object.fromEntries',actual)
        self.assertIn('return {scores, tokens, padded',actual)
        self.assertIn('padding: true, truncation: true, max_length: 256',actual)
        if shutil.which('node'):
            with tempfile.TemporaryDirectory() as temp:
                p=Path(temp)/'fixture.mjs';p.write_text(actual)
                subprocess.run(['node','--check',str(p)],check=True)

    def test_cases(self):
        self.assertEqual(len(CASES),10)
        self.assertEqual(len({r[0] for r in CASES}),len(CASES))
        self.assertTrue(all(len(r[4])==len(KEYS) for r in CASES))

    def test_actual_aoi_preparation(self):
        from scripts import workshop_buff
        cases, spell=prepare(workshop_buff)
        self.assertEqual(len(cases),10)
        self.assertEqual([sum(len(c['plans'][str(level)]['hypotheses']) for c in cases)
                          for level in (0,5,20,50,100,'auto')],[0,10,30,50,70,18])
        self.assertGreater(spell['bytes'],0)
        self.assertGreater(spell['packed_bytes'],0)
        for c in cases:
            self.assertTrue(all(p['state']==c['expected_state'] for p in c['plans'].values()))

    def test_reference_energy_estimate_scope(self):
        from nagoyaction import ci_energy_estimate
        result={'sessions':[{'wall_ns':None,'error':'missing'}], 'rows':[{'first_ms':1000,'reuse_ms':None}]}
        apply_energy_estimates(result,reference_runner_label='ubuntu-24.04')
        self.assertEqual(result['energy_scope'],'reference_runner_scenario')
        self.assertEqual(result['rows'][0]['first_energy_estimate'],
                         ci_energy_estimate('ubuntu-24.04',wall_seconds=1))
        self.assertIsNone(result['rows'][0]['reuse_estimated_j'])
        self.assertIsNone(result['sessions'][0]['energy_estimate'])

    @unittest.skipUnless(shutil.which('node'),'Node not available')
    def test_runner_mock_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'js').mkdir();(root/'package.json').write_text('{"type":"module"}')
            shutil.copy(Path(__file__).resolve().parents[1]/'scripts'/'workshop_benchmark_runner.mjs',root/'runner.mjs')
            (root/'js/nli-judge.js').write_text('''export function createNliJudge(){let w;return {async score(q,h){if(!Object.keys(h).length)return {};w??=new Worker();if(q==='bad')throw Error('offline');return {scores:{repair:.8},tokens:[4],padded:5,tokenizeMs:2,inferenceMs:3,startupMs:1,resources:null}},close(){w=null}}}''')
            (root/'test.mjs').write_text('''import assert from 'node:assert/strict';
import {run,runGroups} from './runner.mjs';
globalThis.Worker=class {};
const original=globalThis.Worker;
const cases=['empty','first','warm','bad','again'].map((premise,id)=>({id,premise,level:'5',rep:0,hypotheses:premise==='empty'?{}:{repair:'test'},cost:{hypothesis_bytes:70}}));
globalThis.fetch=async()=>({json:async()=>cases});
const result=await run();
assert.deepEqual(result.map(r=>r.status),['skipped','measured','measured','failed','measured']);
assert.deepEqual(result.map(r=>r.worker_starts),[0,1,0,0,1]);
assert.equal(result[0].tokens,0);
assert.equal(result[3].tokens,null);
assert.equal(result[3].scores,null);
assert.equal(result[1].tokens,4);
assert.equal(result[1].padded_tokens,5);
assert.equal(result[2].first_ms,null);
assert.notEqual(result[2].reuse_ms,null);
assert.equal(globalThis.Worker,original);
const checkpoints=[];
globalThis.fetch=async (url,opts)=>url==='./checkpoint'?
  (checkpoints.push(JSON.parse(opts.body)),{ok:true}):{json:async()=>[cases.slice(0,2),cases.slice(2,3)]};
assert.equal(await runGroups(),true);
assert.equal(checkpoints.length,2);
assert.deepEqual(checkpoints.map(x=>x.rows.map(r=>r.worker_starts)),[[0,1],[1]]);
assert.equal(globalThis.Worker,original);''')
            subprocess.run(['node',str(root/'test.mjs')],check=True)



class TestPrecisionComparison(unittest.TestCase):
    def test_descendant_rss_scope(self):
        from scripts.workshop_benchmark import descendant_rss
        snapshot={"complete":True,"rows":[
            {"pid":1,"ppid":0,"resident_rss_bytes":10},
            {"pid":2,"ppid":1,"resident_rss_bytes":20},
            {"pid":3,"ppid":2,"resident_rss_bytes":30},
            {"pid":4,"ppid":3,"resident_rss_bytes":40},
            {"pid":5,"ppid":1,"resident_rss_bytes":1000}]}
        self.assertEqual(descendant_rss(snapshot,2),70)
        self.assertIsNone(descendant_rss(snapshot,4))
        self.assertIsNone(descendant_rss({**snapshot,"complete":False},2))

    def test_conditions_and_missing_observations(self):
        from scripts.workshop_benchmark import precision_conditions, precision_summary
        from sakalib import metrics
        cases=[{"id":"case","gold":{"a":1,"b":0}}]
        conditions=precision_conditions({"wllama":"runtime","model":"model"}, True)
        self.assertEqual(len(conditions),14)
        self.assertNotIn("int8",{c["dtype"] for c in conditions})
        self.assertEqual({c["nCtx"] for c in conditions},{None,1024,2048})
        rows=[dict(c,rep=0,status="not_measured",rows=[]) for c in conditions]
        summary=precision_summary(rows,cases,metrics)
        self.assertTrue(all(v["paired_scores"]==0 and v["max_absolute_score_delta"] is None
                            for v in summary.values()))
        for r in rows:
            if r["nCtx"] is None and r["source"]=="community" and r["dtype"] in ("fp32","q8"):
                r.update(status="measured",rows=[{"id":"case","scores":{"a":.9 if r["dtype"]=="fp32" else .4,"b":.1}}])
        from scripts.workshop_benchmark import evidence_conditions
        evidence=evidence_conditions({"lite":"lite.gguf"})
        self.assertEqual([(c["evidenceOnly"],c["nli"]) for c in evidence],[(True,True),(True,False)])
        self.assertRaises(ValueError,evidence_conditions,None)
        from scripts.workshop_benchmark import select_conditions
        self.assertEqual(select_conditions({"lite":"lite.gguf"},evidence_only=True),evidence)
        self.assertEqual(select_conditions(None),precision_conditions(None))
        self.assertRaises(ValueError,select_conditions,{"lite":"lite.gguf"},True,True)
        self.assertRaises(ValueError,select_conditions,None,evidence_only=True)
        # Evidence rows must not collide with or pair into precision rows.
        mixed=rows+[dict(c,rep=0,status="not_measured",rows=[]) for c in evidence]
        self.assertEqual(precision_summary(mixed,cases,metrics), precision_summary(rows,cases,metrics))
        comparison=precision_summary(rows,cases,metrics)["None/community:fp32/community:q8"]
        self.assertEqual(comparison["paired_scores"],2)
        self.assertAlmostEqual(comparison["max_absolute_score_delta"],.5)
        rows[1]["rows"][0]["scores"]["a"]=float("nan")
        with self.assertRaises(ValueError):
            precision_summary(rows,cases,metrics)

    def test_runtime_evidence_cli_validation(self):
        import sys
        script=Path(__file__).resolve().parents[1]/"scripts"/"workshop_benchmark.py"
        base=[sys.executable,str(script),"--aoi","unused","--pswb","unused","--btk","unused","--out","unused"]
        for options in (["--evidence-only"], ["--compare-precision","--evidence-only"],
                        ["--compare-precision","--evidence-only","--runtime-json","unused","--all-precisions"]):
            result=subprocess.run(base+options,capture_output=True,text=True)
            self.assertEqual(result.returncode,2)
            self.assertIn("error:",result.stderr)

    def test_runtime_evidence_cli_dry_run(self):
        import sys
        from scripts import workshop_buff
        aoi=Path(workshop_buff.__file__).resolve().parents[1]
        script=Path(__file__).resolve().parents[1]/"scripts"/"workshop_benchmark.py"
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            subprocess.run(["git","init","-q",str(root)],check=True)
            subprocess.run(["git","-C",str(root),"-c","user.name=Fixture","-c","user.email=fixture@example.invalid",
                            "commit","--allow-empty","-qm","fixture"],check=True)
            (root/"pswlib").mkdir()
            (root/"pswlib/__init__.py").write_text("")
            (root/"pswlib/sources.py").write_text(
                "def write_js(root):\n"
                "    (root / 'js').mkdir()\n"
                "    for name in ('nli-judge.js', 'local-model.js', 'async-task.js'):\n"
                "        (root / 'js' / name).write_text('// fixture')\n")
            runtime=root/"runtime.json"; out=root/"out.json"
            runtime.write_text(json.dumps({"wllama":"https://invalid.example/runtime/",
                                          "model":"https://invalid.example/full.gguf",
                                          "lite":"https://invalid.example/lite.gguf"}))
            subprocess.run([sys.executable,str(script),"--aoi",str(aoi),"--pswb",str(root),"--btk",str(root),
                            "--compare-precision","--evidence-only","--runtime-json",str(runtime),"--repeat","1","--out",str(out)],check=True)
            result=json.loads(out.read_text())
            self.assertEqual(result["schema"],"workshop-runtime-evidence/1")
            self.assertEqual(result["model_status"],"not_measured")
            self.assertEqual(result["summary"],{})
            self.assertEqual([(r["status"],r["nli"],r["evidenceOnly"]) for r in result["rows"]],
                             [("not_measured",True,True),("not_measured",False,True)])

    @unittest.skipUnless(shutil.which('node'),'Node not available')
    def test_precision_runner_mock_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'js').mkdir();(root/'package.json').write_text('{"type":"module"}')
            shutil.copy(Path(__file__).resolve().parents[1]/'scripts'/'workshop_benchmark_runner.mjs',root/'runner.mjs')
            (root/'js/nli-judge.js').write_text('export function createNliJudge(){throw Error("must inject mock")}')
            (root/'test.mjs').write_text("""
import assert from 'node:assert/strict';
import {comparePrecision} from './runner.mjs';
const events=[],cases=[{id:"one",premise:"q",hypotheses:{a:"h"}}];
let level="full",failWarm=false,failGenerate=false;
Object.defineProperty(globalThis,"navigator",{configurable:true,value:{
 userAgent:"Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) AppleWebKit/605.1.15",
 hardwareConcurrency:6}});
const mock={
 makeJudge({dtype,source}){events.push([dtype,source]);return {
  warm:async()=>{events.push("judge warm")},close(){events.push("judge close")},
  async score(){events.push("score");return {a:.9}}
 }},
 makeLocal(runtime,{nCtx,judge}){events.push(["context",nCtx]);
  const gen=async()=>{if(failGenerate)throw Error("first token OOM");return {output:"ok"}};
  gen.plan=()=>({level,n_ctx:nCtx,
   model:level==="full"?(runtime.model??"full.gguf"):(runtime.lite??null)});
  gen.warm=async(_messages,show)=>{events.push("llm warm");show("initializing");if(failWarm)throw Error("WASM compile failed");await judge?.warm()};
  gen.unload=async(target="all")=>{events.push(target);if(target!=="llm")judge?.close()};
  return gen;
 }
};
const row=await comparePrecision({dtype:"q8",source:"community",runtime:{},nCtx:1024},cases,mock);
assert.equal(row.status,"measured");
assert.equal(row.runtime_evidence.phase,"completed");
assert.equal(row.runtime_evidence.last_warm_status,"initializing");
assert.deepEqual(row.runtime_evidence.stages.map(s=>[s.stage,s.status]),[
 ["memory_guard","ok"],["llm_warm","ok"],["judge_warm","ok"],["judge_score","ok"],
 ["first_inference","ok"],["selective_release","ok"]]);
assert.ok(row.runtime_evidence.stages.every(s=>s.error===null));
assert.equal(row.first_inference_output_chars,2);
assert.match(row.runtime_evidence.recorded_at,/^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[.][0-9]{3}Z$/);
assert.ok(row.runtime_evidence.finished_at>=row.runtime_evidence.recorded_at);
assert.ok(row.runtime_evidence.time_zone===null||typeof row.runtime_evidence.time_zone==="string");
assert.equal(row.runtime_evidence.lite_specified,false);
assert.equal(row.runtime_evidence.nli_combined,true);
assert.equal(row.runtime_evidence.page_resource_is_execution_evidence,false);
assert.match(row.runtime_evidence.environment.user_agent,/iPhone/);
assert.equal(row.runtime_evidence.environment.device_memory_gb,null);
assert.equal(row.runtime_evidence.environment.device_memory_observed,false);
assert.equal(row.runtime_evidence.environment.ua_brands,null);
assert.equal(row.runtime_evidence.environment.hardware_concurrency,6);
assert.equal(row.selective_release.llm_still_answers,true);
assert.deepEqual(row.selective_release.nli_scores,{a:.9});
assert.equal(row.total_process_peak_ram_bytes,null);
assert.deepEqual(events,[["q8","community"],["context",1024],"llm warm","judge warm","score","nli","judge close","judge warm","llm","score","all","judge close"]);
level="none";events.length=0;
const blocked=await comparePrecision({dtype:"fp32",source:"original",runtime:{lite:"lite.gguf"},nCtx:2048},cases,mock);
assert.equal(blocked.status,"blocked");
assert.deepEqual(events,[["fp32","original"],["context",2048]]);
assert.equal(blocked.runtime_evidence.phase,"memory_guard");
assert.equal(blocked.runtime_evidence.last_warm_status,null);
assert.match(blocked.runtime_evidence.recorded_at,/^[0-9]{4}-/);
assert.ok(blocked.runtime_evidence.finished_at>=blocked.runtime_evidence.recorded_at);
assert.equal(blocked.runtime_evidence.lite_specified,true);
assert.deepEqual(blocked.runtime_evidence.stages,
 [{stage:"memory_guard",status:"blocked",error:"actual browser guard did not admit full model"}]);
level="full";failWarm=true;
Object.defineProperty(performance,"getEntriesByType",{value:()=>[
 {name:"https://cdn.jsdelivr.net/npm/@wllama/wllama-compat@4.0.0/wasm/wllama.wasm?cache=1",duration:12,responseStatus:200},
 {name:"https://example.test/other.wasm",duration:1,responseStatus:200},
 {name:"https://cdn.jsdelivr.net/npm/@wllama/wllama@4.0.0/esm/wasm/wllama.wasm",duration:3,responseStatus:0}
]});
const failure=await comparePrecision({dtype:"q8",source:"community",runtime:{},nCtx:1024},cases,mock);
assert.equal(failure.status,"failed");
assert.match(failure.error,/WASM compile failed/);
assert.equal(failure.runtime_evidence.phase,"llm_warm");
assert.equal(failure.runtime_evidence.last_warm_status,"initializing");
assert.deepEqual(failure.runtime_evidence.page_wasm_resources,[
 {url:"https://cdn.jsdelivr.net/npm/@wllama/wllama-compat@4.0.0/wasm/wllama.wasm",variant:"compat",duration_ms:12,response_status:200},
 {url:"https://cdn.jsdelivr.net/npm/@wllama/wllama@4.0.0/esm/wasm/wllama.wasm",variant:"normal",duration_ms:3,response_status:null}
]);
assert.deepEqual(failure.runtime_evidence.stages.map(s=>[s.stage,s.status]),
 [["memory_guard","ok"],["llm_warm","failed"]]);
assert.match(failure.runtime_evidence.stages[1].error,/WASM compile failed/);
level="full";failWarm=false;failGenerate=true;
const inferenceFailure=await comparePrecision({dtype:"q8",source:"community",runtime:{},nCtx:1024},cases,mock);
assert.equal(inferenceFailure.status,"failed");
assert.equal(inferenceFailure.runtime_evidence.phase,"first_inference");
assert.deepEqual(inferenceFailure.runtime_evidence.stages.map(s=>[s.stage,s.status]),[
 ["memory_guard","ok"],["llm_warm","ok"],["judge_warm","ok"],["judge_score","ok"],
 ["first_inference","failed"]]);
assert.match(inferenceFailure.runtime_evidence.stages.at(-1).error,/first token OOM/);
assert.equal(inferenceFailure.first_inference_output_chars,null);
// Evidence runs follow guard admission: hint-missing explicit lite (level
// "none") and lean proceed; no admitted model stays blocked before download.
level="none";failGenerate=false;events.length=0;
const liteEvidence=await comparePrecision(
 {dtype:"q8",source:"community",runtime:{lite:"lite.gguf"},nCtx:1024,evidenceOnly:true},cases,mock);
assert.equal(liteEvidence.status,"measured");
assert.equal(liteEvidence.runtime_evidence.evidence_only,true);
assert.equal(liteEvidence.runtime_evidence.admitted_model,"lite.gguf");
assert.equal(liteEvidence.evidenceOnly,true);assert.equal(liteEvidence.nli,true);
assert.equal(liteEvidence.runtime_evidence.nli_combined,true);
level="lean";
const leanEvidence=await comparePrecision(
 {dtype:"q8",source:"community",runtime:{lite:"lite.gguf"},nCtx:1024,evidenceOnly:true},cases,mock);
assert.equal(leanEvidence.status,"measured");
level="none";events.length=0;
const refused=await comparePrecision(
 {dtype:"q8",source:"community",runtime:{},nCtx:1024,evidenceOnly:true},cases,mock);
assert.equal(refused.status,"blocked");
assert.equal(refused.runtime_evidence.admitted_model,null);
assert.deepEqual(refused.runtime_evidence.stages,
 [{stage:"memory_guard",status:"blocked",error:"actual browser guard admitted no model"}]);
assert.deepEqual(events,[["q8","community"],["context",1024]]);
// NLI-free evidence: no judge is created and its stages record as skipped.
level="none";events.length=0;
const llmOnly=await comparePrecision(
 {dtype:"q8",source:"community",runtime:{lite:"lite.gguf"},nCtx:1024,evidenceOnly:true,nli:false},cases,mock);
assert.equal(llmOnly.status,"measured");
assert.equal(llmOnly.runtime_evidence.nli_combined,false);
assert.equal(llmOnly.evidenceOnly,true);assert.equal(llmOnly.nli,false);
assert.deepEqual(llmOnly.rows,[]);
assert.equal(llmOnly.first_inference_output_chars,2);
assert.deepEqual(llmOnly.runtime_evidence.stages.map(s=>[s.stage,s.status]),[
 ["memory_guard","ok"],["llm_warm","ok"],["judge_warm","skipped"],["judge_score","skipped"],
 ["first_inference","ok"],["selective_release","skipped"]]);
assert.deepEqual(events,[["context",1024],"llm warm","all"]);
assert.equal(Object.hasOwn(row,"evidenceOnly"),false); // legacy shape
assert.equal(Object.hasOwn(row,"nli"),false);
console.log(JSON.stringify([liteEvidence,llmOnly]));
""")
            # Run the actual JS and then the existing Python driver with its actual
            # responses (offline CDP boundary, no browser/model/network startup).
            from contextlib import nullcontext
            from types import SimpleNamespace
            from scripts.workshop_benchmark import compare_precisions, evidence_conditions, precision_summary
            from sakalib import metrics
            proc=subprocess.run(['node',str(root/'test.mjs')],check=True,capture_output=True,text=True)
            evidence=json.loads(proc.stdout)
            conditions=evidence_conditions({"lite":"lite.gguf"})
            self.assertEqual([(r["nli"],r["evidenceOnly"]) for r in evidence],[(True,True),(False,True)])
            cases=[{"id":"one","premise":"q","gold":{"a":1},"plans":{"100":{"hypotheses":{"a":"h"}}}}]
            host=SimpleNamespace(process_rss_snapshot=lambda:{"complete":False})
            def chrome_eval(_url,code,**_kwargs):
                return {"value":dict(evidence[1 if '"nli": false' in code else 0])}
            btk=SimpleNamespace(serve_static=lambda _root:nullcontext("http://unused.invalid"),chrome_eval=chrome_eval)
            received=compare_precisions(root,btk,cases,conditions,1,None,False,host)
            self.assertEqual({(r["nli"],r["evidenceOnly"],r["status"]) for r in received},
                             {(True,True,"measured"),(False,True,"measured")})
            self.assertEqual(precision_summary(received,cases,metrics),{})
            # A mislabeled response is a failed observation, not a mislabeled measurement.
            btk.chrome_eval=lambda *args,**kwargs:{"value":dict(evidence[0],nli=False)}
            invalid=compare_precisions(root,btk,cases,conditions[:1],1,None,False,host)
            self.assertEqual([(r["status"],r["nli"],r["evidenceOnly"]) for r in invalid],[("failed",True,True)])
            self.assertIn("condition mismatch",invalid[0]["error"])
            for field in ("dtype", "source", "nCtx", "evidenceOnly", "nli"):
                def incomplete(*args, **kwargs):
                    value=dict(evidence[0]); value.pop(field)
                    return {"value":value}
                btk.chrome_eval=incomplete
                invalid=compare_precisions(root,btk,cases,conditions[:1],1,None,False,host)
                self.assertEqual(invalid[0]["status"],"failed",field)
            btk.chrome_eval=lambda *args,**kwargs:{"value":dict(evidence[0],nli=1)}
            self.assertEqual(compare_precisions(root,btk,cases,conditions[:1],1,None,False,host)[0]["status"],"failed")




class InferenceRamBudget(unittest.TestCase):
    def test_model_specific_context_allocation_and_unknown_runtime(self):
        from scripts.workshop_benchmark import inference_ram_budget, attention_kv_bytes_per_token
        # Qwen2.5-0.5B dense attention: 24 layers, 2 KV heads, 896/14=64,
        # FP16 K and V are an assumption, not observed Wllama allocation.
        per_token = attention_kv_bytes_per_token(24, 2, 64)
        self.assertEqual(per_token, 12288)
        params = dict(prompt_tokens=1349, token_source="estimated", template_tokens=32,
                      output_tokens=128, context_tokens=2048, weight_bytes=491400032,
                      kv_bytes_per_token=per_token, available_bytes=8_000_000_000,
                      available_source="device_spec")
        full = inference_ram_budget(**params)
        self.assertEqual(full["kv_payload_bytes"], 24 * 2**20)
        self.assertIsNone(full["estimated_required_ram_bytes"])
        self.assertEqual(full["ram_status"], "unverified")
        short = inference_ram_budget(**dict(params, prompt_tokens=100))
        self.assertEqual(short["kv_payload_bytes"], full["kv_payload_bytes"])
        half = inference_ram_budget(**dict(params, prompt_tokens=100, context_tokens=1024))
        self.assertEqual(half["kv_payload_bytes"], 12 * 2**20)
        self.assertEqual(half["context_status"], "estimated_fits")
        self.assertEqual(inference_ram_budget(**dict(params, context_tokens=1024))["context_status"], "estimated_overflow")
        # Hybrid Qwen3.5 has six full-attention layers with the remaining state
        # deliberately counted separately in runtime overhead; it is not 24 dense layers.
        self.assertEqual(attention_kv_bytes_per_token(6, 2, 256), 12288)

    def test_calibrated_overhead_requires_scope_and_distinct_observations(self):
        from scripts.workshop_benchmark import context_overhead_profile, inference_ram_budget
        # Synthetic arithmetic checks: these are NOT measured Pixel or model data.
        weight, slope = 500_000_000, 12_288
        samples = [{"status": "measured", "scope": "synthetic-fixture",
                    "context_tokens": ctx, "peak_bytes": weight + ctx * slope + overhead}
                   for ctx, overhead in ((1024, 200_000_000), (2048, 210_000_000))]
        profile = context_overhead_profile(samples, weight_bytes=weight, kv_bytes_per_token=slope)
        self.assertEqual(profile["observed_overhead_max_bytes"], 210_000_000)
        kwargs = dict(prompt_tokens=128, token_source="estimated", template_tokens=32, output_tokens=64,
                      context_tokens=1536, weight_bytes=weight, kv_bytes_per_token=slope,
                      runtime_overhead_bytes=profile["observed_overhead_max_bytes"], safety_margin_bytes=20_000_000)
        bounded = inference_ram_budget(**kwargs, available_bytes=1_000_000_000, available_source="measured_allocatable")
        self.assertEqual(bounded["estimated_required_ram_bytes"], 748874368)
        self.assertEqual(bounded["ram_status"], "estimated_within_budget")
        self.assertEqual(inference_ram_budget(**kwargs, available_bytes=700_000_000,
                         available_source="browser_hint")["ram_status"], "unverified")
        self.assertEqual(inference_ram_budget(**kwargs, available_bytes=700_000_000,
                         available_source="measured_allocatable")["ram_status"], "estimated_over_budget")
        for invalid in ([samples[0]], [samples[0], dict(samples[1], scope="different")],
                        [samples[0], dict(samples[1], status="not_measured")]):
            with self.assertRaises(ValueError):
                context_overhead_profile(invalid, weight_bytes=weight, kv_bytes_per_token=slope)
        with self.assertRaises(ValueError):
            inference_ram_budget(**dict(kwargs, prompt_tokens=True))

if __name__=='__main__':unittest.main()
