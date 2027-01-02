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

// Opt-in precision comparison uses the unmodified generated PSWB modules.
// The browser observes its own guard; never simulate extra memory for real weights.
export async function comparePrecision(condition, cases, {makeJudge=createNliJudge, makeLocal=null}={}) {
    const {dtype, source=dtype==="fp32"?"original":"community", runtime, nCtx,
        evidenceOnly=false, nli=true}=condition;
    if(runtime && !makeLocal) makeLocal=(await import('./js/local-model.js')).createLocalModel;
    // Evidence runs may isolate the LLM (nli:false): no judge is created at all,
    // so its stages record as skipped instead of silently combined.
    const judge=nli?makeJudge({dtype,source}):null;
    let waking, judgeStartupMs=null, llmWarmMs=null;
    const coordinated=judge?{
        warm(){return waking??=(async()=>{
            const begin=performance.now();await judge.warm();judgeStartupMs=performance.now()-begin;
        })()},
        close(){judge.close();waking=null}
    }:null;
    const generate=runtime?makeLocal(runtime,{nCtx,judge:coordinated}):null;
    const plan=generate?.plan()??null;
    const out={dtype,source,nCtx:nCtx??null,plan,
        ...(evidenceOnly||!nli?{evidenceOnly:!!evidenceOnly,nli:!!nli}:{}),
        status:'not_measured',rows:[],judge_startup_ms:null,
        llm_warm_ms:null,combined_warm_ms:null,first_inference_output_chars:null,selective_release:null,cache_files:null,
        // JS heap does not include all native/WASM/worker allocations.
        page_js_heap_bytes:{before:null,resident:null,after_llm:null,after_all:null},
        total_process_peak_ram_bytes:null};
    // Record browser observations without starting a second runtime or assuming a UA implies support.
    // A page Resource Timing entry can be missing for a Worker fetch, cached response or failed load.
    // Environment fields are verbatim observations for telling Chromium/WebKit/Safari runs apart;
    // they never estimate RAM or admit a model (the PSWB guard alone decides that).
    const nav=globalThis.navigator??{};
    const uaData=nav.userAgentData??null;
    // Wall-clock stamps let a hand-recorded device/iOS note be matched to the
    // exact run; recording them must never break the run itself.
    const stamp=()=>{try{return new Date().toISOString()}catch{return null}};
    let timeZone=null;
    try{timeZone=Intl.DateTimeFormat().resolvedOptions().timeZone??null}catch{timeZone=null}
    const evidence=generate?out.runtime_evidence={
        recorded_at:stamp(),finished_at:null,time_zone:timeZone,
        cross_origin_isolated:typeof globalThis.crossOriginIsolated==="boolean"?globalThis.crossOriginIsolated:null,
        jspi_api:typeof globalThis.WebAssembly?.Suspending==="function"&&typeof globalThis.WebAssembly?.promising==="function",
        webgpu_api:!!nav.gpu,
        environment:{
            user_agent:typeof nav.userAgent==="string"?nav.userAgent:null,
            ua_platform:typeof uaData?.platform==="string"?uaData.platform:null,
            ua_mobile:typeof uaData?.mobile==="boolean"?uaData.mobile:null,
            ua_brands:Array.isArray(uaData?.brands)?uaData.brands.map(b=>({brand:String(b.brand),version:String(b.version)})):null,
            device_memory_gb:Number.isFinite(nav.deviceMemory)?nav.deviceMemory:null,
            device_memory_observed:Number.isFinite(nav.deviceMemory),
            hardware_concurrency:Number.isFinite(nav.hardwareConcurrency)?nav.hardwareConcurrency:null
        },
        lite_specified:typeof runtime?.lite==="string"&&runtime.lite.length>0,
        nli_combined:!!judge,
        evidence_only:!!evidenceOnly,
        // The model the PSWB guard actually admitted (null = refused before download).
        admitted_model:plan?.model??null,
        phase:"memory_guard",last_warm_status:null,stages:[],page_wasm_resources:[],
        page_resource_is_execution_evidence:false
    }:null;
    const notePhase=phase=>{if(evidence)evidence.phase=phase};
    const warmShow=label=>{if(evidence)evidence.last_warm_status=String(label)};
    // Per-stage success/failure with the raw error, so a real Safari run shows
    // exactly which stage stopped instead of only the last phase reached.
    const runStage=async(stage,fn)=>{
        notePhase(stage);
        try{const value=await fn();evidence?.stages.push({stage,status:"ok",error:null});return value}
        catch(e){evidence?.stages.push({stage,status:"failed",error:String(e)});throw e}
    };
    const skipStage=stage=>{evidence?.stages.push({stage,status:"skipped",error:null})};
    const heap=()=>{const n=globalThis.performance?.memory?.usedJSHeapSize;return Number.isFinite(n)&&n>0?n:null};
    // Benchmark semantics stay full-only. Evidence runs follow the guard itself:
    // plan.model is non-null exactly when PSWB admits a model, which includes
    // explicit lite with no memory hint (level "none") and lean plans. Refusing
    // those here would make the hint-missing x lite evidence unrecordable.
    if(generate && (evidenceOnly?!plan.model:plan.level!=='full')){
        out.status='blocked';
        out.error=evidenceOnly?'actual browser guard admitted no model'
            :'actual browser guard did not admit full model';
        evidence.stages.push({stage:"memory_guard",status:"blocked",error:out.error});
        evidence.finished_at=stamp();
        return out;
    }
    if(evidence)evidence.stages.push({stage:"memory_guard",status:"ok",error:null});
    const messages=[{role:'user',content:'Reply with OK.'}], show=()=>{};
    const originalWorker=globalThis.Worker;
    let nliStarts=0, nliStops=0;
    if(typeof originalWorker==="function"){
        globalThis.Worker=new Proxy(originalWorker,{construct(target,args){
            const worker=Reflect.construct(target,args);
            if(String(args[0]).endsWith('/nli-judge.js')){
                nliStarts++;
                const terminate=worker.terminate.bind(worker);
                worker.terminate=()=>{nliStops++;return terminate()};
            }
            return worker;
        }});
    }
    try {
        out.page_js_heap_bytes.before=heap();
        const begin=performance.now();
        if(generate){
            // llm_warm covers WASM/Worker/CDN init and GGUF load inside PSWB warm;
            // last_warm_status keeps PSWB's own label for splitting those further.
            await runStage("llm_warm",async()=>{await generate.warm(messages,warmShow);llmWarmMs=performance.now()-begin});
            if(judge)await runStage("judge_warm",async()=>{
                if(!waking)throw Error('coordinated judge did not start');
                await waking;
            });else skipStage("judge_warm");
            out.combined_warm_ms=performance.now()-begin;
        } else if(coordinated)await coordinated.warm();
        out.judge_startup_ms=judgeStartupMs;out.llm_warm_ms=llmWarmMs;
        out.page_js_heap_bytes.resident=heap();
        if(judge)await runStage("judge_score",async()=>{
            for(const c of cases){
                const start=performance.now(), scores=await judge.score(c.premise,c.hypotheses);
                out.rows.push({id:c.id,scores,score_ms:performance.now()-start});
            }
        });else skipStage("judge_score");
        if(generate){
            // First LLM inference as its own stage (output length only, not content),
            // before the selective-release dance generates again.
            out.first_inference_output_chars=await runStage("first_inference",async()=>{
                const {output}=await generate(messages,show,8);
                if(typeof output!=='string'||!output.length)throw Error('first inference returned no output');
                return output.length;
            });
            // Release NLI only first; LLM can still answer. Explicitly warm NLI again,
            // then release only the LLM and check the same judge still answers.
            if(!judge)skipStage("selective_release");
            else await runStage("selective_release",async()=>{
                const startCount=nliStarts, stopCount=nliStops;
                await generate.unload('nli');
                const {output}=await generate(messages,show,8);
                const llmStillAnswers=typeof output==='string' && output.length>0;
                const nliStopped=typeof originalWorker==="function"?nliStops===stopCount+1&&nliStarts===startCount:null;
                await coordinated.warm();
                const reopened=nliStarts;
                await generate.unload('llm');
                out.page_js_heap_bytes.after_llm=heap();
                const c=cases[0], after=await judge.score(c.premise,c.hypotheses);
                out.selective_release={llm_still_answers:llmStillAnswers,nli_stopped:nliStopped,
                    nli_worker_reused:typeof originalWorker==="function"?reopened===startCount+1&&nliStarts===reopened:null,
                    nli_scores:after,case_id:c.id};
            });
        }
        notePhase("completed");
        out.status='measured';
    } catch(e){out.error=String(e);out.status='failed'}
    finally{
        try {if(generate)await generate.unload();else coordinated?.close()}
        catch(e){out.cleanup_error=String(e);out.status='failed'}
        out.page_js_heap_bytes.after_all=heap();
        out.nli_worker_starts=typeof originalWorker==="function"?nliStarts:null;
        out.nli_worker_stops=typeof originalWorker==="function"?nliStops:null;
        if(typeof originalWorker==="function")globalThis.Worker=originalWorker;
        if(evidence){
            evidence.finished_at=stamp();
            const entries=globalThis.performance?.getEntriesByType?.("resource")??[];
            evidence.page_wasm_resources=entries.flatMap(entry=>{
                if(!/\/(?:@wllama\/wllama(?:-compat)?@[^/]+\/.*\/)?wllama\.wasm(?:[?#]|$)/.test(entry.name))return [];
                // Classify the observed fetch only; it does not prove that binary executed.
                const variant=/\/@wllama\/wllama-compat@/.test(entry.name)?"compat":
                    /\/@wllama\/wllama@/.test(entry.name)?"normal":"unknown";
                return [{url:entry.name.split(/[?#]/)[0],variant,duration_ms:entry.duration,
                    response_status:entry.responseStatus>0?entry.responseStatus:null}];
            });
        }
    }
    // Model payload sizes are not memory or network transfer: decoded CacheStorage inventory only.
    try{
        const files=[];
        for(const name of await caches.keys()){
            const cache=await caches.open(name);
            for(const req of await cache.keys()){
                const response=await cache.match(req);
                if(!response?.body){files.push({url:req.url.split('?')[0],bytes:null});continue}
                const reader=response.body.getReader();let bytes=0;
                try{for(;;){const {done,value}=await reader.read();if(done)break;bytes+=value.byteLength}}
                finally{reader.releaseLock()}
                files.push({url:req.url.split('?')[0],bytes});
            }
        }
        out.cache_files=files;
    }catch(e){out.cache_error=String(e)}
    return out;
}
