// Browser-side runner for measured workshop buff tiers and instrumentation checks.
import {createNliJudge} from './js/nli-judge.js';
export async function run(plans=null) {
    plans ??= await (await fetch('./input.json',{cache:'no-store'})).json();
    const judge=createNliJudge(), rows=[];
    let ready=false, starts=0, consecutiveFailures=0;
    const originalWorker=globalThis.Worker;
    if(typeof originalWorker!=="function") throw Error('Worker unavailable');
    globalThis.Worker=new Proxy(originalWorker,{construct(target,args){
        starts++; return Reflect.construct(target,args);
    }});
    try {
        for(const p of plans) {
            const before=starts;
            const r={...p,hypothesis_bytes:p.cost.hypothesis_bytes,
                request_bytes:new TextEncoder().encode(JSON.stringify([p.premise,p.hypotheses])).length,
                scores:null,tokens:null,padded_tokens:null,first_ms:null,reuse_ms:null,
                startup_ms:null,inference_ms:null,tokenize_ms:null};
            if(!Object.keys(p.hypotheses).length) {
                // Exercise actual skip path: no model, no tokenizer, no worker.
                const empty=await judge.score(p.premise,p.hypotheses);
                if(Object.keys(empty).length) throw Error('empty score returned data');
                Object.assign(r,{status:'skipped',tokens:0,padded_tokens:0});
            } else if(consecutiveFailures>=2) {
                r.status='blocked';r.error='two consecutive failures; not retried';
            } else {
                const start=performance.now();
                try {
                    const v=await judge.score(p.premise,p.hypotheses);
                    const elapsed=performance.now()-start;
                    if(Object.keys(v.scores).length!==Object.keys(p.hypotheses).length ||
                       v.tokens.length!==Object.keys(p.hypotheses).length ||
                       !Object.keys(p.hypotheses).every(k=>Object.hasOwn(v.scores,k))) throw Error('incomplete score');
                    Object.assign(r,{status:'measured',scores:v.scores,tokens:v.tokens.reduce((a,b)=>a+b,0),
                        token_counts:v.tokens,padded_tokens:v.padded,startup_ms:v.startupMs,
                        tokenize_ms:v.tokenizeMs,inference_ms:v.inferenceMs,resource_observations:v.resources,
                        first_ms:ready?null:elapsed,reuse_ms:ready?elapsed:null});
                    ready=true;consecutiveFailures=0;
                } catch(e) {r.status='failed';r.error=String(e);ready=false;consecutiveFailures++;judge.close();}
            }
            r.worker_starts=starts-before;
            if(!Object.keys(p.hypotheses).length && r.worker_starts!==0) throw Error("empty hypotheses started Worker");
            rows.push(r);
        }
    } finally {try{judge.close();}finally{globalThis.Worker=originalWorker;}}
    return rows;
}

// Each group owns and closes its worker; the browser cache may be reused.
export async function runGroups() {
    const groups=await (await fetch('./input.json',{cache:'no-store'})).json();
    for(const plans of groups) {
        const start=performance.now();
        let rows, error=null;
        try {rows=await run(plans);}
        catch(e) {
            error=String(e);
            rows=plans.map(p=>({...p,status:p.cost.pairs?'failed':'not_run',
                scores:null,hypothesis_bytes:p.cost.hypothesis_bytes,error}));
        }
        const session={level:plans[0].level,rep:plans[0].rep,
            wall_ns:Math.round((performance.now()-start)*1e6),error,
            scope:'worker group in shared browser profile'};
        const response=await fetch('./checkpoint',{method:'POST',
            headers:{'Content-Type':'application/json'},body:JSON.stringify({rows,session})});
        if(!response.ok) throw Error('checkpoint failed');
    }
    return true;
}
