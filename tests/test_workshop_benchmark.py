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
        comparison=precision_summary(rows,cases,metrics)["None/community:fp32/community:q8"]
        self.assertEqual(comparison["paired_scores"],2)
        self.assertAlmostEqual(comparison["max_absolute_score_delta"],.5)
        rows[1]["rows"][0]["scores"]["a"]=float("nan")
        with self.assertRaises(ValueError):
            precision_summary(rows,cases,metrics)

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
let level="full";
const mock={
 makeJudge({dtype,source}){events.push([dtype,source]);return {
  warm:async()=>{events.push("judge warm")},close(){events.push("judge close")},
  async score(){events.push("score");return {a:.9}}
 }},
 makeLocal(runtime,{nCtx,judge}){events.push(["context",nCtx]);
  const gen=async()=>({output:"ok"});
  gen.plan=()=>({level,n_ctx:nCtx});
  gen.warm=async()=>{events.push("llm warm");await judge.warm()};
  gen.unload=async(target="all")=>{events.push(target);if(target!=="llm")judge.close()};
  return gen;
 }
};
const row=await comparePrecision({dtype:"q8",source:"community",runtime:{},nCtx:1024},cases,mock);
assert.equal(row.status,"measured");
assert.equal(row.selective_release.llm_still_answers,true);
assert.deepEqual(row.selective_release.nli_scores,{a:.9});
assert.equal(row.total_process_peak_ram_bytes,null);
assert.deepEqual(events,[["q8","community"],["context",1024],"llm warm","judge warm","score","nli","judge close","judge warm","llm","score","all","judge close"]);
level="none";events.length=0;
const blocked=await comparePrecision({dtype:"fp32",source:"original",runtime:{},nCtx:2048},cases,mock);
assert.equal(blocked.status,"blocked");
assert.deepEqual(events,[["fp32","original"],["context",2048]]);
""")
            subprocess.run(['node',str(root/'test.mjs')],check=True)

if __name__=='__main__':unittest.main()
