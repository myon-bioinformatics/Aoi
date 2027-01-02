"""Read-only browser Python runtime experiment. No runtime files are shipped.

Explicit prepare downloads only the pinned, hash-checked upstream distributions
and reviewed repository source, into a caller-owned directory. Explicit run
requires an existing Playwright/Chromium installation; nothing is installed by
this module and the ordinary Aoi test path never accesses the network.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import runpy
import subprocess
import sys
import tarfile
import urllib.request

PACKAGES = {'pyodide': {'package': 'pyodide',
             'version': '314.0.8',
             'license': 'MPL-2.0',
             'dist_url': 'https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz',
             'dist_integrity': 'sha512-74Wq1kXOC+CCEzAfxuRAO701nAcCMLjf8NrwvWpu8S41dVMXwXmLQ05dYB+F4e46AdnGo0oq7YHSVUpHsoarLQ==',
             'tar_bytes': 6487361,
             'tar_sha256': '9a52704e0ae5b07aaacb8e4fed9f1658e8024694a078695ea45ac79dee4cefcb',
             'files': [{'path': 'pyodide-lock.json',
                        'bytes': 119077,
                        'sha256': '5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010'},
                       {'path': 'pyodide.asm.mjs',
                        'bytes': 1250259,
                        'sha256': '22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972'},
                       {'path': 'pyodide.mjs',
                        'bytes': 17758,
                        'sha256': '1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70'},
                       {'path': 'pyodide.asm.wasm',
                        'bytes': 9597892,
                        'sha256': 'e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329'},
                       {'path': 'python_stdlib.zip',
                        'bytes': 2545550,
                        'sha256': '2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28'}]},
 'micropython': {'package': '@micropython/micropython-webassembly-pyscript',
                 'version': '1.29.0-6',
                 'license': 'MIT',
                 'dist_url': 'https://registry.npmjs.org/@micropython/micropython-webassembly-pyscript/-/micropython-webassembly-pyscript-1.29.0-6.tgz',
                 'dist_integrity': 'sha512-kLwGPJFsLY/2aUPmzZxpvauFSmKc0SlJWVvvEttULR0poVQ6W9HV//1fUJyxrGWAxCVDw9aYqJ0LAog0ZLjYVA==',
                 'tar_bytes': 934024,
                 'tar_sha256': '416fd43c3ff9c60c871e520cda90e725ad866339b5f59668ef79388330454444',
                 'files': [{'path': 'micropython.mjs',
                            'bytes': 110120,
                            'sha256': '26cc7a99064a16518ab9a695e848efb248bfce504aee56ae73b2af35f3dcbf8b'},
                           {'path': 'micropython.wasm',
                            'bytes': 449553,
                            'sha256': 'd5913c9327072e71d3e7a2e9384ea326f7d784bcc2f50a01b602c52bd2bdcafd'}]},
 'brython': {'package': 'brython',
             'version': '3.15.1',
             'license': 'BSD-3-Clause',
             'dist_url': 'https://registry.npmjs.org/brython/-/brython-3.15.1.tgz',
             'dist_integrity': 'sha512-EhVKC0Kye2EVTfcBr+K2hNNnXjZv+h52/EKGvUKKfFHkklMSfjsU7MNW3ZqxjkdkY30ejgHwCHSMILmSBN1C6Q==',
             'tar_bytes': 1934652,
             'tar_sha256': '295e5d947cf64b39b7b26e539f6aa3234076c83a14d066cdf8ab663d9dbcd284',
             'files': [{'path': 'brython_stdlib.js',
                        'bytes': 5093141,
                        'sha256': 'b0c80e3d4f6c4fb15985ae3f0be7edb25ccc0f14a4922366920674800128743f'},
                       {'path': 'brython.js',
                        'bytes': 1510254,
                        'sha256': 'b92640ba03909e99a0ae6a7ed2f21f8fa367c293b7cf52a483daacaa68c4b634'},
                       {'path': 'brython.min.js',
                        'bytes': 1025107,
                        'sha256': '73b0829c3c05e2282258d73adff7fe9e4687540889a5e110ecc740bc4014c12a'},
                       {'path': 'unicode.txt',
                        'bytes': 1940157,
                        'sha256': 'e429909c3e9ffa8d7938af22efea8579b50b3fa44aae1da013a46053d76d8aa0'}]}}

RUST_DEMO = [{'path': '384.index.js',
  'url': 'https://rustpython.github.io/demo/384.index.js',
  'bytes': 24564,
  'sha256': '400fb2ddf835c9f89777542d5720ea715bf7082bf2e5c7a4db16e2ab1665fa43'},
 {'path': '81ee2fa2e9bc578adec4.module.wasm',
  'url': 'https://rustpython.github.io/demo/81ee2fa2e9bc578adec4.module.wasm',
  'bytes': 60192745,
  'sha256': '95070465b0af13ecf865926f9ec9544d59b65d6c173a95234f9044f9fdbadfee'},
 {'path': 'index.html',
  'url': 'https://rustpython.github.io/demo/',
  'bytes': 2243,
  'sha256': 'd5ca9bbf0087304a6c83b8b0dae615554eeb0c466090ca37027ecf23061c90e4'},
 {'path': 'index.js',
  'url': 'https://rustpython.github.io/demo/index.js',
  'bytes': 820699,
  'sha256': '2fddf54dee78290b4f8d89ab5099f6c3c8db5cd2d62023ccec43ea4607816703'},
 {'path': 'styles.css',
  'url': 'https://rustpython.github.io/demo/styles.css',
  'bytes': 7628,
  'sha256': '5d63f61f4e3f1bbab02a4a6bc516c5c7410d2776554f06b66573ad9343033624'}]

SOURCES = [{'path': 'vendor/json_structure.py',
  'bytes': 16882,
  'sha256': '04e441860e29e0e69295a1fed4bd732c88ffdb02577768b614aa261af1f96a5c',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/Aoi/91ba714ec0af8b3e93bde9758dbc335f80c0ddb0/vendor/json_structure.py'},
 {'path': 'aoi_paths.py',
  'bytes': 9672,
  'sha256': '9bd1d98cc38b433294f43817e0d8e2568f918e814d1a3118360e4d109adcc9b4',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/Aoi/91ba714ec0af8b3e93bde9758dbc335f80c0ddb0/aoi_paths.py'},
 {'path': 'research/epicycle_fourier_math.py',
  'bytes': 7521,
  'sha256': '8f1c3535c29a516903dfc16072374ac9822ea0b506bf1436b9aff1b8d188fca0',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/Aoi/91ba714ec0af8b3e93bde9758dbc335f80c0ddb0/research/epicycle_fourier_math.py'},
 {'path': 'cccc.py',
  'bytes': 71287,
  'sha256': '29452f35fed2d61872111dc9b596c9cbe1b1bf4de7ebcf63b5fed5dac77468e8',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/CaChereCyCle/35e68c5b0a663be8d255765a24ae6923180b173c/cccc.py'},
 {'path': 'vendor/toon_format/__init__.py',
  'bytes': 1287,
  'sha256': '5b6550985ffe3b2e1178087ec442ce4f5a9f67a5e3779d2e82f000e1946d864f',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/Aoi/91ba714ec0af8b3e93bde9758dbc335f80c0ddb0/vendor/toon_format/__init__.py'},
 {'path': 'vendor/toon_format/_errors.py',
  'bytes': 1127,
  'sha256': '8a2730b09fb67e844db45462ba875c732eae73311b8110a2c91e72bc6c9aed27',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/Aoi/91ba714ec0af8b3e93bde9758dbc335f80c0ddb0/vendor/toon_format/_errors.py'},
 {'path': 'vendor/toon_format/_text.py',
  'bytes': 4289,
  'sha256': 'b6e1fc249ee473be80768d608b63cef193ff609c33e6623af5db301960b467cd',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/Aoi/91ba714ec0af8b3e93bde9758dbc335f80c0ddb0/vendor/toon_format/_text.py'},
 {'path': 'vendor/toon_format/_encoder.py',
  'bytes': 14028,
  'sha256': '39be8b180e4991cc02fba743707151485fac87e2b8350296c67f1ed7214b50bd',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/Aoi/91ba714ec0af8b3e93bde9758dbc335f80c0ddb0/vendor/toon_format/_encoder.py'},
 {'path': 'vendor/toon_format/_decoder.py',
  'bytes': 25143,
  'sha256': '20800ade21b98e5699f4e849ab1ace39c8649f4ce41edefce26248de7228eda3',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/Aoi/91ba714ec0af8b3e93bde9758dbc335f80c0ddb0/vendor/toon_format/_decoder.py'},
 {'path': 'vendor/toon_format/_api.py',
  'bytes': 6222,
  'sha256': '3eedb3fb29a7c3b1d5dad2814154f59391bb7120f19310eff36bf7bb09b6b55d',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/Aoi/91ba714ec0af8b3e93bde9758dbc335f80c0ddb0/vendor/toon_format/_api.py'},
 {'path': 'portfolio/vendor/xprobe.py',
  'bytes': 242275,
  'sha256': 'b1ef30e007201555bb3f95e634375b2a2a4e70f3ba09eda0a4ce7a74a4fee981',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/myon-bioinformatics.github.io/d2a6eb98664553caabae9bf2939f61d08abe7d38/vendor/xprobe.py'},
 {'path': 'portfolio/vendor/onto.py',
  'bytes': 20371,
  'sha256': 'dfd8b8bef9465f83603e43ba2dffbc04c8b9cc0f6d0550b88ab9bd9383c56366',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/myon-bioinformatics.github.io/d2a6eb98664553caabae9bf2939f61d08abe7d38/vendor/onto.py'},
 {'path': 'portfolio/scripts/discovery.py',
  'bytes': 16478,
  'sha256': 'd3938b7a8523d9824ff669f4b8683d48dfe1ced3a6e21442750760ebadca9f17',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/myon-bioinformatics.github.io/d2a6eb98664553caabae9bf2939f61d08abe7d38/scripts/discovery.py'},
 {'path': 'portfolio/vendor/ontolib/knowledgegraph.py',
  'bytes': 42707,
  'sha256': 'cd30af6767ea461f46c896ff34407ed56f4fa2ea62f80ab102f2651b8b4dfaa3',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/myon-bioinformatics.github.io/d2a6eb98664553caabae9bf2939f61d08abe7d38/vendor/ontolib/knowledgegraph.py'},
 {'path': 'portfolio/vendor/ontolib/graph_algorithms.py',
  'bytes': 159969,
  'sha256': 'e444fe49e6c601bf89f995134977ba4cef34af55e320e8dca34d39f457f3d21d',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/myon-bioinformatics.github.io/d2a6eb98664553caabae9bf2939f61d08abe7d38/vendor/ontolib/graph_algorithms.py'}]

PSWB = [{'path': 'async-task.js',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/PySaiyanWeBoo/faf72b2f2b8bf893637bc21de2fe5989d9f4b1ff/pswlib/assets/async-task.js',
  'bytes': 3462,
  'sha256': '54bec29f131e683fb222bac5c73fcaad3ef57f15f8c21acd2317416fb8511d05'},
 {'path': 'makimono_pyodide.py',
  'url': 'https://raw.githubusercontent.com/myon-bioinformatics/PySaiyanWeBoo/faf72b2f2b8bf893637bc21de2fe5989d9f4b1ff/pswlib/makimono_pyodide.py',
  'bytes': 7970,
  'sha256': '5f02a1b8228198f863bc6b211acfd05cc5991f4b8ddccb4d8f9f52d37704ec72'}]

GOLDEN_RESULTS = {'numeric_builtin': {'status': 'ok', 'value': ['333283335000', '9007199254740993', 1.414213562373]},
 'json_hooks': {'status': 'ok', 'value': ['9007199254740993', 'ValueError', '1.2300']},
 'unicode_nfkc': {'status': 'ok', 'value': 'ABC カナ'},
 'canonical_json_toon': {'status': 'ok',
                         'value': {'numbers': ['9007199254740993', '1.2300e-2'],
                                   'exact': True,
                                   'encoded': 'rows[2]{name,n,ok}:\n'
                                              '  東京,9007199254740993,true\n'
                                              '  板橋,3,false\n'
                                              'note: "a,b"\n',
                                   'duplicate_json': 'ValueError',
                                   'nonfinite': 'ValueError',
                                   'duplicate_toon': 'ToonDecodeError'}},
 'canonical_numeric': {'status': 'ok', 'value': {'rms': 0.0, 'invalid': 'ValueError'}},
 'canonical_compression': {'status': 'ok',
                           'value': {'original': 15872,
                                     'compressed': 105,
                                     'sha256': 'e640c8d003a553cf767843b09994ccab9f4e7881fb11bd6284d84cf0e377b27b',
                                     'exact': True,
                                     'trailing': 'IntegrityError',
                                     'wrong_size': 'IntegrityError'}},
 'canonical_discovery': {'status': 'ok',
                         'value': {'japanese': ['Tool:other', 'Tool:pdf-studio'],
                                   'nfkc': ['Tool:other'],
                                   'unknown': 'ValueError',
                                   'unavailable_reference': False}}}

HARNESS_FILES = {'benchmark.py': 'import '
                 'argparse,concurrent.futures,functools,gzip,hashlib,http.server,json,mimetypes,os,pathlib,statistics,threading,time,urllib.parse\n'
                 'from playwright.sync_api import sync_playwright\n'
                 'ROOT=pathlib.Path(__file__).resolve().parent\n'
                 "CHROME=os.environ.get('AOI_BENCH_CHROME')\n"
                 "mimetypes.add_type('application/wasm','.wasm');mimetypes.add_type('text/javascript','.mjs');mimetypes.add_type('text/javascript','.js')\n"
                 "manifest=json.loads((ROOT/'source_manifest.json').read_text());workload=(ROOT/'workloads.py').read_text()\n"
                 "golden=json.loads((ROOT/'golden.json').read_text())['results']\n"
                 'cache={}\n'
                 "for f in ROOT.rglob('*'):\n"
                 " if f.is_file() and '.venv' not in f.parts and f.suffix in "
                 "{'.wasm','.js','.mjs','.json','.css','.html','.py'}:\n"
                 '  # Only precompress needed actual network assets, not private scripts/receipts.\n'
                 "  if f.parts[-2] in {'pyodide','micropython','brython','rustdemo'} or 'sources-layout' in "
                 "f.parts or f.name in {'runtime.html','brython.html','brython-worker.html'}:\n"
                 '   '
                 'data=f.read_bytes();cache[str(f.relative_to(ROOT))]=(data,gzip.compress(data,compresslevel=6,mtime=0))\n'
                 'class Handler(http.server.BaseHTTPRequestHandler):\n'
                 ' def log_message(self,*a):pass\n'
                 ' def do_GET(self):\n'
                 "  path=urllib.parse.unquote(urllib.parse.urlsplit(self.path).path).lstrip('/')\n"
                 '  p=(ROOT/path).resolve()\n'
                 '  if not p.is_relative_to(ROOT) or not p.is_file():\n'
                 '   self.send_error(404);return\n'
                 "  if path.startswith('.venv/') or path.endswith('receipt.json'):self.send_error(404);return\n"
                 '  if path in cache:\n'
                 "   data,gz=cache[path];compressed='gzip' in self.headers.get('Accept-Encoding','') and "
                 'len(gz)<len(data)\n'
                 '   body=gz if compressed else data\n'
                 '  else:body=p.read_bytes();compressed=False\n'
                 "  self.send_response(200);self.send_header('Content-Type',mimetypes.guess_type(str(p))[0] or "
                 "'application/octet-stream')\n"
                 "  if compressed:self.send_header('Content-Encoding','gzip')\n"
                 '  '
                 "self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.end_headers()\n"
                 '  try:self.wfile.write(body)\n'
                 '  except BrokenPipeError:pass\n'
                 '\n'
                 'def rss_tree(root_pid):\n'
                 ' # Sum descendant resident pages, including driver/browser/renderer. Shared pages can be '
                 'counted more than once.\n'
                 ' # This is a coarse process-tree RSS proxy, not Wasm-specific heap or device RAM.\n'
                 ' parents={}\n'
                 " for p in pathlib.Path('/proc').iterdir():\n"
                 '  if not p.name.isdigit():continue\n'
                 '  try:\n'
                 '   '
                 "txt=(p/'stat').read_text();parent=int(txt.rsplit(')',1)[1].split()[1]);rss=int((p/'statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE');parents[int(p.name)]=(parent,rss)\n"
                 '  except (OSError,ValueError,IndexError):pass\n'
                 ' selected={root_pid}\n'
                 ' for _ in range(30):\n'
                 '  now={pid for pid,(par,rss) in parents.items() if par in selected}\n'
                 '  if now<=selected:break\n'
                 '  selected|=now\n'
                 ' return sum(parents[x][1] for x in selected if x!=root_pid and x in parents)\n'
                 'def timings(page):\n'
                 ' return page.evaluate("""() => {const '
                 "es=performance.getEntriesByType('resource').map(x=>({name:new "
                 'URL(x.name).pathname,transfer:x.transferSize,encoded:x.encodedBodySize,decoded:x.decodedBodySize})); '
                 "const n=performance.getEntriesByType('navigation')[0];return (n?[{name:new "
                 'URL(n.name).pathname,transfer:n.transferSize,encoded:n.encodedBodySize,decoded:n.decodedBodySize}]:[]).concat(es)}""")\n'
                 'def total(entries):return {k:sum(v[k] for v in entries) for k in '
                 "('transfer','encoded','decoded')}\n"
                 'def direct_sources(page):\n'
                 ' return page.evaluate("""async manifest=>Promise.all(manifest.map(async x=>[x.path, new '
                 'Uint8Array(await (await fetch(\'/sources-layout/\'+x.path)).arrayBuffer())]))""",manifest)\n'
                 '\n'
                 'def run_one(p,kind,ix,origin):\n'
                 " browser=p.chromium.launch(**({'executable_path':CHROME} if CHROME else "
                 "{}),args=['--no-sandbox','--disable-background-networking'])\n"
                 " context=browser.new_context(viewport={'width':1280,'height':800})\n"
                 ' page=context.new_page()\n'
                 " page.add_init_script('performance.setResourceTimingBufferSize(2000)')\n"
                 ' # No external media or network content. The Rust demo ribbon image is not needed and is '
                 'blocked.\n'
                 " context.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin+'/') else "
                 'r.abort())\n'
                 " logs=[];page.on('console',lambda m:logs.append([m.type,m.text[:160]]) if m.type=='error' "
                 'else None)\n'
                 " page.on('pageerror',lambda e:logs.append(['pageerror',str(e)[:220]]))\n"
                 ' baseline=rss_tree(os.getpid());stop=threading.Event();samples=[]\n'
                 ' def sampler():\n'
                 '  while not stop.is_set():samples.append(rss_tree(os.getpid()));stop.wait(.1)\n'
                 ' th=threading.Thread(target=sampler,daemon=True);th.start()\n'
                 " result={'runtime':kind,'run':ix,'baseline_rss_proxy':baseline}\n"
                 ' start=time.perf_counter()\n'
                 ' try:\n'
                 "  page.goto(origin+('/rustdemo/index.html' if kind=='rustpython' else '/brython-worker.html' "
                 "if kind=='brython_worker' else '/brython.html' if kind=='brython' else "
                 "'/runtime.html?mode='+kind),wait_until='domcontentloaded')\n"
                 "  if kind=='rustpython':\n"
                 '   page.wait_for_function("Boolean(window.rp && window.rp.vmStore)",timeout=180000)\n'
                 '   app_ms=(time.perf_counter()-start)*1000\n'
                 "   result['official_demo_ui_boot_ms']=app_ms\n"
                 '   page.evaluate("""() => '
                 "{window.benchVm=rp.vmStore.init('benchmark');window.benchVm.setStdout(()=>{});window.runBench=code=>{benchVm.exec(code);return "
                 'benchVm.eval(\'result_json\')};window.runApi=code=>benchVm.exec(code);window.runtimeMem=()=>({wasmHeapBytes:null});}""")\n'
                 '  else:\n'
                 "   page.wait_for_function('window.benchReady || window.benchError',timeout=120000)\n"
                 "   err=page.evaluate('window.benchError || null')\n"
                 '   if err:raise RuntimeError(err)\n'
                 "   result['boot_js_ms']=page.evaluate('window.bootMs')\n"
                 "  result['cold_start_ms']=(time.perf_counter()-start)*1000\n"
                 '  '
                 "result['cold_resources']=timings(page);result['cold_bytes']=total(result['cold_resources'])\n"
                 '  result[\'browser_api_environment\']=page.evaluate("""() => '
                 '({crossOriginIsolated,worker:typeof Worker,sharedArrayBuffer:typeof '
                 'SharedArrayBuffer,wasm:typeof '
                 'WebAssembly,jsHeap:performance.memory?.usedJSHeapSize??null,heap:runtimeMem()})""")\n'
                 '  # Compare browser-facing API via documented runtime-specific object bridges.\n'
                 '  code={\'pyodide\':"from js import '
                 'document\\ndocument.getElementById(\'probe\').textContent=\'確認\'",\'micropython\':"import '
                 'js\\njs.document.getElementById(\'probe\').textContent=\'確認\'",\'brython\':"from browser '
                 'import document\\ndocument[\'probe\'].text=\'確認\'",\'rustpython\':"import '
                 'browser\\nresult_json=str(hasattr(browser,\'fetch\'))",\'brython_worker\':"from browser '
                 'import self\\nresult_json=str(hasattr(self,\'send\'))"}[kind]\n'
                 '  try:\n'
                 "   page.evaluate('async code=>await runApi(code)',code)\n"
                 "   result['browser_api_result']=page.locator('#probe').text_content() if kind not in "
                 '(\'rustpython\',\'brython_worker\') else page.evaluate("benchVm.eval(\'result_json\')") if '
                 'kind==\'rustpython\' else page.evaluate("async()=>await runBench(\'result_json\')")\n'
                 "  except Exception as e:result['browser_api_result']='error:'+str(e)[:180]\n"
                 '  # Fetch exact same 639k sources first. Keep installation and execution distinct.\n'
                 '  t=time.perf_counter()\n'
                 "  if kind in ('pyodide','micropython'):\n"
                 '   errors=page.evaluate("""async manifest=>{const list=await Promise.all(manifest.map(async '
                 'x=>[x.path,new Uint8Array(await (await '
                 "fetch('/sources-layout/'+x.path)).arrayBuffer())]));return "
                 'installSources(list)}""",manifest)\n'
                 "  elif kind in ('brython','brython_worker'):\n"
                 '   # Actual browser import from unchanged same-origin module files, not fake module '
                 'contents.\n'
                 '   errors=page.evaluate("async()=>installSources([])")\n'
                 '  else:\n'
                 '   # Official VM injectModule is its actual in-memory source entry. Do not bypass '
                 '__file__/filesystem validation.\n'
                 '   errors=page.evaluate("""async manifest=>{const result=[];const '
                 "names={'vendor/json_structure.py':'json_structure','aoi_paths.py':'aoi_paths','research/epicycle_fourier_math.py':'epicycle_fourier_math','cccc.py':'cccc','portfolio/scripts/discovery.py':'discovery','portfolio/vendor/ontolib/knowledgegraph.py':'knowledgegraph','portfolio/vendor/xprobe.py':'xprobe'};for(const "
                 'x of manifest){if(!names[x.path])continue;try{const code=await(await '
                 "fetch('/sources-layout/'+x.path)).text();benchVm.injectModule(names[x.path],code,x.path)}catch(e){result.push([x.path,String(e).slice(0,180)])}}return "
                 'result}""",manifest)\n'
                 '  '
                 "result['source_setup_ms']=(time.perf_counter()-t)*1000;result['source_setup_errors']=errors\n"
                 '  before=timings(page)\n'
                 "  result['source_bytes']={k:total(before)[k]-result['cold_bytes'][k] for k in "
                 "result['cold_bytes']}\n"
                 "  result['warm_runs']=[]\n"
                 '  for repeat in range(3):\n'
                 '   t=time.perf_counter()\n'
                 '   try:\n'
                 '    out=page.evaluate("async code=>await runBench(code)",workload)\n'
                 '    parsed=json.loads(out)\n'
                 "    vals=parsed['results'];comparison={k:('match' if vals.get(k)==v else "
                 "'unsupported_or_mismatch') for k,v in golden.items()}\n"
                 '    '
                 "result['warm_runs'].append({'ms':(time.perf_counter()-t)*1000,'python':parsed['version'],'results':vals,'comparison':comparison})\n"
                 '   except Exception as e:\n'
                 '    '
                 "result['warm_runs'].append({'ms':(time.perf_counter()-t)*1000,'error':str(e)[:400]});break\n"
                 "  result['final_resources']=timings(page)\n"
                 '  '
                 "result['lazy_or_warm_resource_bytes']={k:total(result['final_resources'])[k]-total(before)[k] "
                 "for k in result['cold_bytes']}\n"
                 '  # Same successful builtin numeric calculation only, excluding the non-equivalent failed '
                 'provider paths.\n'
                 '  numeric_code = "import json,math\\nresult_json=json.dumps([str(sum(i*i for i in '
                 'range(10000))),str(9007199254740993),round(math.sqrt(2),12)])"\n'
                 "  result['numeric_only']=[]\n"
                 '  for i in range(5):\n'
                 '   t=time.perf_counter()\n'
                 '   try:\n'
                 '    out=page.evaluate("async code=>await runBench(code)",numeric_code)\n'
                 '    '
                 "value=json.loads(out);result['numeric_only'].append({'ms':(time.perf_counter()-t)*1000,'match':value==golden['numeric_builtin']['value']})\n"
                 '   except Exception as '
                 "e:result['numeric_only'].append({'ms':(time.perf_counter()-t)*1000,'error':str(e)[:200]});break\n"
                 "  strict_code = 'import json\\ntry:\\n import json_structure as j\\n try:\\n  "
                 'j.parse_json(\\\'{"a":1,"a":2}\\\')\\n  neg=\\\'ACCEPTED\\\'\\n except Exception as e: '
                 'neg=type(e).__name__\\n '
                 'v=j.parse_json(\\\'{"n":9007199254740993,"x":1.2300e-2}\\\',preserve_numbers=True)\\n '
                 "result_json=json.dumps({\\'status\\':\\'ok\\',\\'n\\':v[\\'n\\'][0],\\'x\\':v[\\'x\\'][0],\\'dup\\':neg})\\nexcept "
                 'Exception as e: '
                 "result_json=json.dumps({\\'status\\':\\'error\\',\\'type\\':type(e).__name__,\\'detail\\':str(e)[:180]})\\n'\n"
                 '  try:result[\'strict_json_only\']=json.loads(page.evaluate("async code=>await '
                 'runBench(code)",strict_code))\n'
                 "  except Exception as e:result['strict_json_only']={'status':'error','detail':str(e)[:200]}\n"
                 "  result['js_heap_final']=page.evaluate('performance.memory?.usedJSHeapSize??null')\n"
                 "  result['wasm_heap_final']=page.evaluate('runtimeMem()')\n"
                 " except Exception as e:result['error']=str(e)[:550]\n"
                 ' finally:\n'
                 '  '
                 "stop.set();th.join();result['peak_rss_proxy']=max(samples,default=baseline);result['console_errors']=logs[-8:];context.close();browser.close()\n"
                 ' return result\n'
                 '\n'
                 'def main():\n'
                 ' '
                 "a=argparse.ArgumentParser();a.add_argument('--runtime',choices=['pyodide','micropython','brython','rustpython','all'],default='all');a.add_argument('--cycles',type=int,default=2);args=a.parse_args()\n"
                 ' '
                 "server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start();origin=f'http://127.0.0.1:{server.server_port}'\n"
                 ' with sync_playwright() as p:\n'
                 "  for kind in (['pyodide','micropython','brython','rustpython'] if args.runtime=='all' else "
                 '[args.runtime]):\n'
                 '   for ix in range(args.cycles):\n'
                 '    '
                 "r=run_one(p,kind,ix,origin);(ROOT/f'{kind}-run-{ix}.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))\n"
                 "    print(kind,ix,'cold "
                 "ms',r.get('cold_start_ms'),'bytes',r.get('cold_bytes'),'error',r.get('error'),'runs',[(x.get('ms'),x.get('comparison'),x.get('error')) "
                 "for x in r.get('warm_runs',[])],flush=True)\n"
                 ' server.shutdown()\n'
                 "if __name__=='__main__':main()\n",
 'runtime.html': '<!doctype html><meta charset="utf-8"><title>Local runtime benchmark</title><div '
                 'id="probe">未確認</div><script type="module">\n'
                 "const mode = new URLSearchParams(location.search).get('mode');\n"
                 'const '
                 "paths=['','/vendor','/research','/portfolio/scripts','/portfolio/vendor','/portfolio/vendor/ontolib'];\n"
                 'const setPath=(prefix)=>"import '
                 'sys\\nsys.path.extend("+JSON.stringify(paths.map(x=>prefix+x))+")";\n'
                 'window.bootStart=performance.now();\n'
                 'const loadScript=src=>new Promise((resolve,reject)=>{const '
                 "s=document.createElement('script');s.src=src;s.onload=resolve;s.onerror=reject;document.head.append(s)});\n"
                 'async function startup(){\n'
                 ' let rt;\n'
                 " if(mode==='pyodide'){\n"
                 "  const {loadPyodide}=await import('/pyodide/pyodide.mjs');\n"
                 "  rt=await loadPyodide({indexURL:location.origin+'/pyodide/'});\n"
                 "  window.runBench=async code=>{rt.runPython(code);return rt.globals.get('result_json')};\n"
                 '  window.runApi=async code=>rt.runPython(code);\n'
                 '  window.installSources=async entries=>{for(const [p,s] of entries){const '
                 "full='/bench/'+p;rt.FS.mkdirTree(full.slice(0,full.lastIndexOf('/')));rt.FS.writeFile(full,s)}rt.runPython(setPath('/bench'));return "
                 '[]};\n'
                 '  window.runtimeMem=()=>({wasmHeapBytes:rt._module?.HEAP8?.buffer?.byteLength??null});\n'
                 " }else if(mode==='micropython'){\n"
                 "  const {loadMicroPython}=await import('/micropython/micropython.mjs');\n"
                 '  rt=await loadMicroPython();\n'
                 "  window.runBench=async code=>{rt.runPython(code);return rt.globals.get('result_json')};\n"
                 '  window.runApi=async code=>rt.runPython(code);\n'
                 '  window.installSources=async entries=>{for(const [p,s] of entries){const '
                 "full='/bench/'+p;rt.FS.mkdirTree(full.slice(0,full.lastIndexOf('/')));rt.FS.writeFile(full,s)}rt.runPython(setPath('/bench'));return "
                 '[]};\n'
                 '  window.runtimeMem=()=>({wasmHeapBytes:null});\n'
                 " }else if(mode==='brython'){\n"
                 "  await loadScript('/brython/brython.min.js');\n"
                 "  await loadScript('/brython/brython_stdlib.js');\n"
                 '  const s=document.createElement(\'script\');s.type=\'text/python\';s.textContent="from '
                 'browser import window\\nimport sys\\n_namespace = {}\\ndef run(code):\\n    exec(str(code), '
                 "_namespace)\\n    return _namespace.get('result_json')\\ndef run_api(code):\\n    "
                 'exec(str(code), _namespace)\\nwindow.runBench = run\\nwindow.runApi = '
                 'run_api\\nwindow.benchReady = True\\n";document.body.append(s);\n'
                 '  brython({debug:0});\n'
                 '  window.installSources=async '
                 "entries=>{window.runApi(setPath(location.origin+'/sources-layout'));return []};\n"
                 '  window.runtimeMem=()=>({wasmHeapBytes:null});\n'
                 " }else throw new Error('unknown');\n"
                 " if(mode!=='brython')window.benchReady=true;\n"
                 ' window.bootMs=performance.now()-window.bootStart;\n'
                 '}\n'
                 'startup().catch(e=>{window.benchError=String(e.stack||e);console.error(e)});\n'
                 '</script>\n',
 'brython.html': '<!doctype html><meta charset="utf-8"><title>Brython local benchmark</title>\n'
                 '<script>window.bootStart=performance.now();window.onerror=(msg)=>window.benchError=String(msg);</script>\n'
                 '<script src="/brython/brython.min.js"></script><script '
                 'src="/brython/brython_stdlib.js"></script>\n'
                 '<body onload="brython({debug:0})"><div id="probe">未確認</div>\n'
                 '<script type="text/python">\n'
                 'from browser import window\n'
                 'import sys\n'
                 '_namespace = {}\n'
                 'def run(code):\n'
                 '    exec(str(code), _namespace)\n'
                 "    return _namespace.get('result_json')\n"
                 'def run_api(code):\n'
                 '    exec(str(code), _namespace)\n'
                 'window.runBench = run\n'
                 'window.runApi = run_api\n'
                 'window.benchReady = True\n'
                 'window.bootMs = window.performance.now() - window.bootStart\n'
                 '</script>\n'
                 '<script>\n'
                 'window.installSources=async entries=>{const '
                 "paths=['','/vendor','/research','/portfolio/scripts','/portfolio/vendor','/portfolio/vendor/ontolib'];window.runApi('import "
                 "sys\\nsys.path.extend('+JSON.stringify(paths.map(x=>location.origin+'/sources-layout'+x))+')');return "
                 '[]};\n'
                 'window.runtimeMem=()=>({wasmHeapBytes:null});\n'
                 '</script>\n',
 'workloads.py': '# Shared Python benchmark code. No runtime-specific implementation substitutions.\n'
                 'import sys, json, math\n'
                 'results = {}\n'
                 'def trial(name, func):\n'
                 '    try:\n'
                 '        results[name] = {"status":"ok", "value":func()}\n'
                 '    except Exception as exc:\n'
                 '        results[name] = '
                 '{"status":"error","error_type":type(exc).__name__,"detail":str(exc)[:200]}\n'
                 'def negative(fn):\n'
                 '    try:\n'
                 '        fn()\n'
                 '    except Exception as exc:\n'
                 '        return type(exc).__name__\n'
                 '    return "ACCEPTED"\n'
                 'def numerical():\n'
                 '    total = sum(i*i for i in range(10000))\n'
                 '    n = 9007199254740993\n'
                 '    return [str(total),str(n),round(math.sqrt(2),12)]\n'
                 'trial("numeric_builtin",numerical)\n'
                 'def native_json():\n'
                 '    return [str(json.loads(\'{"n":9007199254740993}\')["n"]),\n'
                 '            negative(lambda:json.loads(\'{"a":1,"a":2}\', object_pairs_hook=lambda p: (_ for '
                 '_ in ()).throw(ValueError("duplicate")))),\n'
                 "            json.loads('1.2300',parse_float=lambda x:x)]\n"
                 'trial("json_hooks",native_json)\n'
                 'def unicode():\n'
                 '    import unicodedata\n'
                 '    return unicodedata.normalize("NFKC","ＡＢＣ\u3000ｶﾅ")\n'
                 'trial("unicode_nfkc",unicode)\n'
                 'def codec():\n'
                 '    import json_structure as j\n'
                 '    '
                 'obj={"rows":[{"name":"東京","n":9007199254740993,"ok":True},{"name":"板橋","n":3,"ok":False}],"note":"a,b"}\n'
                 '    '
                 'strict=j.parse_json(\'{"n":9007199254740993,"decimal":1.2300e-2}\',preserve_numbers=True)\n'
                 '    encoded=j.dump_toon(obj)\n'
                 '    decoded=j.parse_toon(encoded)\n'
                 '    return '
                 '{"numbers":[strict["n"][0],strict["decimal"][0]],"exact":decoded==obj,"encoded":encoded,\n'
                 '            "duplicate_json":negative(lambda:j.parse_json(\'{"a":1,"a":2}\')),\n'
                 '            "nonfinite":negative(lambda:j.parse_json(\'{"n":NaN}\')),\n'
                 '            "duplicate_toon":negative(lambda:j.parse_toon("a: 1\\na: 2\\n"))}\n'
                 'trial("canonical_json_toon",codec)\n'
                 'def pure_numeric():\n'
                 '    import epicycle_fourier_math as f\n'
                 '    rows=f.circle_samples(64)\n'
                 '    return '
                 '{"rms":round(f.rms_error(rows,1),12),"invalid":negative(lambda:f.circle_samples(4))}\n'
                 'trial("canonical_numeric",pure_numeric)\n'
                 'def compression():\n'
                 '    import cccc, io, hashlib\n'
                 '    raw=("保育施設TOON: 値を記録\\n"*512).encode("utf-8")\n'
                 '    '
                 'dest=io.BytesIO();writer=cccc.DeflateWriter(dest,max_bytes=len(raw));writer.write(raw[:91]);writer.write(raw[91:]);receipt=writer.finish()\n'
                 '    packed=dest.getvalue();restored=io.BytesIO()\n'
                 '    '
                 'cccc.inflate_verified(io.BytesIO(packed),restored,size=receipt["bytes"],sha256=receipt["sha256"])\n'
                 '    return '
                 '{"original":len(raw),"compressed":len(packed),"sha256":receipt["sha256"],"exact":restored.getvalue()==raw,\n'
                 '            '
                 '"trailing":negative(lambda:cccc.inflate_verified(io.BytesIO(packed+b"x"),io.BytesIO(),size=len(raw),sha256=receipt["sha256"])),\n'
                 '            '
                 '"wrong_size":negative(lambda:cccc.inflate_verified(io.BytesIO(packed),io.BytesIO(),size=len(raw)-1,sha256=receipt["sha256"]))}\n'
                 'trial("canonical_compression",compression)\n'
                 'def discovery():\n'
                 '    import discovery as d, knowledgegraph as kg, xprobe\n'
                 '    data={"schema":d.SCHEMA,"rows":[{"id":"Tool:pdf-studio","kind":"workshop","label":"保育施設 '
                 '申請書","href":d.SITE+"tools/#pdf-studio"},{"id":"Tool:unit-studio","kind":"workshop","label":"単位換算","href":d.SITE+"tools/#unit-studio"},{"id":"Tool:other","kind":"workshop","label":"保育施設 '
                 'ＡＢＣ","href":d.SITE+"tools/#other"}]}\n'
                 '    item=d.Discovery(data,kg,xprobe.search_text)\n'
                 '    _,accepted=d.with_pdf_receipt(data,None,"a"*40)\n'
                 '    return {"japanese":[r["id"] for r in item.search("保育施設")],"nfkc":[r["id"] for r in '
                 'item.search("ABC")],"unknown":negative(lambda:item.search("保育",topic="not-known")),\n'
                 '            "unavailable_reference":accepted}\n'
                 'trial("canonical_discovery",discovery)\n'
                 'result_json=json.dumps({"version":sys.version,"results":results})\n',
 'pswb_worker_bench.py': 'from concurrent.futures import ThreadPoolExecutor\n'
                         'from playwright.sync_api import sync_playwright\n'
                         'import '
                         'functools,gzip,http.server,json,mimetypes,os,pathlib,threading,time,urllib.parse,statistics\n'
                         'ROOT=pathlib.Path(__file__).resolve().parent\n'
                         "CHROME=os.environ.get('AOI_BENCH_CHROME')\n"
                         "mimetypes.add_type('application/wasm','.wasm');mimetypes.add_type('text/javascript','.mjs')\n"
                         'entries={}\n'
                         'for p in '
                         "list((ROOT/'pyodide').iterdir())+list((ROOT/'pswb').iterdir())+[ROOT/'pswb.html']:\n"
                         " if p.is_file() and p.suffix in {'.mjs','.js','.wasm','.zip','.json','.html'}:\n"
                         '  '
                         'b=p.read_bytes();g=gzip.compress(b,compresslevel=6,mtime=0);entries[str(p.relative_to(ROOT))]=(b,g)\n'
                         'events=[];lock=threading.Lock()\n'
                         'class H(http.server.BaseHTTPRequestHandler):\n'
                         ' def log_message(self,*a):pass\n'
                         ' def do_GET(self):\n'
                         "  p=urllib.parse.urlsplit(self.path).path.lstrip('/')\n"
                         '  if p not in entries:self.send_error(404);return\n'
                         "  b,g=entries[p];enc='gzip' in self.headers.get('Accept-Encoding','') and "
                         'len(g)<len(b);body=g if enc else b;t=time.perf_counter()\n'
                         "  self.send_response(200);self.send_header('Content-Type',mimetypes.guess_type(p)[0] "
                         "or 'application/octet-stream')\n"
                         "  if enc:self.send_header('Content-Encoding','gzip')\n"
                         '  '
                         "self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.end_headers()\n"
                         '  try:self.wfile.write(body)\n'
                         '  except BrokenPipeError:pass\n'
                         '  with '
                         "lock:events.append({'path':p,'start':t,'finish':time.perf_counter(),'encoded_body_bytes':len(body),'decoded_bytes':len(b)})\n"
                         "srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=srv.serve_forever,daemon=True).start();origin=f'http://127.0.0.1:{srv.server_port}'\n"
                         "gold=json.loads((ROOT/'golden.json').read_text())['results']\n"
                         'allruns=[]\n'
                         'with sync_playwright() as p:\n'
                         ' for i in range(3):\n'
                         "  b=p.chromium.launch(**({'executable_path':CHROME} if CHROME else "
                         "{}),args=['--no-sandbox','--disable-background-networking']);c=b.new_context(viewport={'width':1280,'height':800});c.route('**/*',lambda "
                         "r:r.continue_() if r.request.url.startswith(origin+'/') else "
                         "r.abort());page=c.new_page();errors=[];page.on('pageerror',lambda "
                         'e:errors.append(str(e)))\n'
                         '  with lock:events.clear()\n'
                         '  '
                         "t=time.perf_counter();page.goto(origin+'/pswb.html',wait_until='domcontentloaded');page.wait_for_function('window.benchReady',timeout=180000)\n"
                         '  boot=(time.perf_counter()-t)*1000\n'
                         '  '
                         "r={'run':i,'boot_ms':boot,'boot_js_ms':page.evaluate('window.bootMs'),'python':page.evaluate('window.benchBoot.python'),'isolated':page.evaluate('crossOriginIsolated'),'calls':[]}\n"
                         '  with '
                         "lock:r['boot_requests']=[{**e,'start_ms':(e['start']-t)*1000,'finish_ms':(e['finish']-t)*1000} "
                         'for e in events]\n'
                         '  for j in range(3):\n'
                         "   t0=time.perf_counter();out=page.evaluate('async()=>await "
                         "runBench()');r['calls'].append({'ms':(time.perf_counter()-t0)*1000,'match':out['results']==gold})\n"
                         '  '
                         "r['pageerrors']=errors;r['worker_ready']=page.evaluate('room.ready');allruns.append(r);print(i,boot,r['calls'],flush=True);page.evaluate('room.close()');c.close();b.close()\n"
                         "srv.shutdown();(ROOT/'pswb-worker-results.json').write_text(json.dumps(allruns,ensure_ascii=False,indent=2))\n",
 'pswb.html': '<!doctype html><meta charset="utf-8"><title>Actual PSWB Python worker benchmark</title><script '
              'type="module">\n'
              "import {pythonRoom} from '/pswb/room.mjs';\n"
              'window.bootStart=performance.now();\n'
              "window.room=pythonRoom({runtime:'/pyodide/',sources:['/pswb/providers.json','/pswb/room-source.json'],module:'makimono_pyodide',onLost:e=>window.benchLost=String(e)});\n"
              'window.benchBoot=await '
              'room.boot();window.benchReady=true;window.bootMs=performance.now()-bootStart;\n'
              'window.runBench=async()=>JSON.parse(await '
              "room.call('invoke_json',['bench_workloads','run_cases','{}']));\n"
              '</script>\n',
 'worker.html': '<!doctype html><meta charset="utf-8"><title>Brython documented Worker benchmark</title>\n'
                '<script>window.bootStart=performance.now();window.benchTicks=0;setInterval(()=>window.benchTicks++,20);window.onerror=(msg)=>window.benchError=String(msg);</script>\n'
                '<script src="/brython/brython.min.js"></script><script '
                'src="/brython/brython_stdlib.js"></script>\n'
                '<body onload="brython({debug:0})"><div id="probe">Worker not ready</div>\n'
                '<script type="text/python" class="webworker" id="bench-worker">\n'
                'from browser import bind, self, scope, is_webworker\n'
                '_namespace = {}\n'
                'def timing():\n'
                '    try:\n'
                '        return [[str(e.name), int(e.transferSize), int(e.encodedBodySize), '
                "int(e.decodedBodySize)] for e in scope.performance.getEntriesByType('resource')]\n"
                '    except Exception as exc:\n'
                '        return [["timing unavailable: " + type(exc).__name__, 0, 0, 0]]\n'
                '@bind(self, "message")\n'
                'def on_message(e):\n'
                '    op, payload = e.data\n'
                '    start = scope.performance.now()\n'
                '    try:\n'
                '        if op == "probe":\n'
                '            try:\n'
                '                from browser import document\n'
                "                doc_import = 'available: ' + str(document)\n"
                '            except Exception as exc:\n'
                "                doc_import = type(exc).__name__ + ': ' + str(exc)\n"
                "            value = [bool(is_webworker), hasattr(self, 'send'), doc_import, "
                'str(scope.document)]\n'
                '        elif op == "setup":\n'
                '            import sys\n'
                '            sys.path.extend(payload.splitlines())\n'
                '            value = "ready"\n'
                '        elif op == "run":\n'
                '            exec(payload, _namespace)\n'
                '            value = _namespace.get("result_json", "")\n'
                '        else:\n'
                '            raise ValueError("unknown benchmark operation")\n'
                '        self.send([op, "ok", value, scope.performance.now()-start, timing()])\n'
                '    except Exception as exc:\n'
                '        self.send([op, "error", type(exc).__name__ + ": " + str(exc), '
                'scope.performance.now()-start, timing()])\n'
                '</script>\n'
                '<script type="text/python">\n'
                'from browser import window, worker\n'
                'def opened(w):\n'
                '    def send(op, payload):\n'
                '        w.send([str(op), str(payload)])\n'
                '    window.sendBench = send\n'
                '    window.bootMs = window.performance.now() - window.bootStart\n'
                '    window.benchReady = True\n'
                'def onmessage(e):\n'
                '    window.completeBench(e.data)\n'
                'def onerror(e):\n'
                '    window.benchError = str(e)\n'
                'worker.create_worker("bench-worker", opened, onmessage, onerror)\n'
                '</script>\n'
                '<script>\n'
                'window.runWorker=(op,payload)=>new '
                'Promise((resolve,reject)=>{window.completeBench=value=>resolve(value);window.sendBench(op,payload)});\n'
                '</script>\n',
 'worker_bench.py': 'import '
                    'argparse,gzip,hashlib,http.server,json,mimetypes,os,pathlib,threading,time,urllib.parse\n'
                    'from playwright.sync_api import sync_playwright\n'
                    'ROOT=pathlib.Path(__file__).resolve().parent\n'
                    "CHROME=os.environ.get('AOI_BENCH_CHROME')\n"
                    "mimetypes.add_type('text/javascript','.js')\n"
                    "manifest=json.loads((ROOT/'source_manifest.json').read_text())\n"
                    "receipt=json.loads((ROOT/'brython/receipt.json').read_text())\n"
                    'for row in manifest:\n'
                    " data=(ROOT/'sources-layout'/row['path']).read_bytes();assert len(data)==row['bytes'] and "
                    "hashlib.sha256(data).hexdigest()==row['sha256']\n"
                    "for row in receipt['files']:\n"
                    " data=(ROOT/'brython'/row['path']).read_bytes();assert len(data)==row['bytes'] and "
                    "hashlib.sha256(data).hexdigest()==row['sha256']\n"
                    "workload=(ROOT/'workloads.py').read_text();golden=json.loads((ROOT/'golden.json').read_text())['results']\n"
                    'cache={}\n'
                    "for f in (ROOT/'sources-layout').rglob('*.py'):\n"
                    ' data=f.read_bytes(); '
                    'cache[str(f.relative_to(ROOT))]=(data,gzip.compress(data,compresslevel=6,mtime=0))\n'
                    "for f in [ROOT/'worker.html', *(ROOT/'brython').glob('*.js'), "
                    "ROOT/'brython/unicode.txt']:\n"
                    ' '
                    'data=f.read_bytes();cache[str(f.relative_to(ROOT))]=(data,gzip.compress(data,compresslevel=6,mtime=0))\n'
                    "lock=threading.Lock();events=[];phase='none'\n"
                    'class Handler(http.server.BaseHTTPRequestHandler):\n'
                    ' def log_message(self,*a):pass\n'
                    ' def '
                    'send_response(self,status,message=None):self.status=status;super().send_response(status,message)\n'
                    ' def send_header(self,key,value):\n'
                    "  if key.lower()=='content-length':self.bodybytes=int(value)\n"
                    '  super().send_header(key,value)\n'
                    ' def do_GET(self):\n'
                    "  path=urllib.parse.unquote(urllib.parse.urlsplit(self.path).path).lstrip('/')\n"
                    '  self.bodybytes=0;decoded=0;compressed=False\n'
                    '  p=(ROOT/path).resolve()\n'
                    '  try:\n'
                    '   if not p.is_relative_to(ROOT) or path not in cache:\n'
                    '    self.send_error(404);decoded=self.bodybytes;return\n'
                    "   data,gz=cache[path];decoded=len(data);compressed='gzip' in "
                    "self.headers.get('Accept-Encoding','') and len(gz)<len(data);body=gz if compressed else "
                    'data\n'
                    '   '
                    "self.send_response(200);self.send_header('Content-Type',mimetypes.guess_type(str(p))[0] "
                    "or 'application/octet-stream')\n"
                    "   if compressed:self.send_header('Content-Encoding','gzip')\n"
                    '   '
                    "self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.end_headers()\n"
                    '   try:self.wfile.write(body)\n'
                    '   except BrokenPipeError:pass\n'
                    '  finally:\n'
                    '   with '
                    "lock:events.append({'phase':phase,'path':path,'status':getattr(self,'status',0),'encoded':self.bodybytes,'decoded':decoded,'gzip':compressed})\n"
                    'def rss_tree(root_pid):\n'
                    ' parents={}\n'
                    " for p in pathlib.Path('/proc').iterdir():\n"
                    '  if not p.name.isdigit():continue\n'
                    '  try:\n'
                    '   '
                    "txt=(p/'stat').read_text();parent=int(txt.rsplit(')',1)[1].split()[1]);rss=int((p/'statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE');parents[int(p.name)]=(parent,rss)\n"
                    '  except (OSError,ValueError,IndexError):pass\n'
                    ' selected={root_pid}\n'
                    ' for _ in range(30):\n'
                    '  now={pid for pid,(par,rss) in parents.items() if par in selected}\n'
                    '  if now<=selected:break\n'
                    '  selected|=now\n'
                    ' return sum(parents[x][1] for x in selected if x!=root_pid and x in parents)\n'
                    'def totals(rows):\n'
                    " return {'requests':len(rows),'ok':sum(r['status']==200 for r in "
                    "rows),'errors':sum(r['status']!=200 for r in rows),'encoded_body_bytes':sum(r['encoded'] "
                    "for r in rows),'decoded_body_bytes':sum(r['decoded'] for r in rows)}\n"
                    'def run_one(p,ix,origin):\n'
                    ' global phase\n'
                    " browser=p.chromium.launch(**({'executable_path':CHROME} if CHROME else "
                    "{}),args=['--no-sandbox','--disable-background-networking']); "
                    "context=browser.new_context(viewport={'width':1280,'height':800});page=context.new_page()\n"
                    " context.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin+'/') or "
                    "r.request.url.startswith('blob:'+origin+'/') else r.abort())\n"
                    ' workers=[];logs=[];requests=[]\n'
                    " page.on('worker',lambda w:workers.append(w.url));page.on('console',lambda "
                    "m:logs.append([m.type,m.text[:300]]) if m.type=='error' else "
                    "None);page.on('pageerror',lambda "
                    "e:logs.append(['pageerror',str(e)[:600]]));context.on('request',lambda "
                    'r:requests.append(r.url))\n'
                    ' baseline=rss_tree(os.getpid());stop=threading.Event();samples=[]\n'
                    ' def sampler():\n'
                    '  while not stop.is_set():samples.append(rss_tree(os.getpid()));stop.wait(.1)\n'
                    ' '
                    "th=threading.Thread(target=sampler,daemon=True);th.start();result={'runtime':'brython_worker','version_receipt':receipt['version'],'run':ix,'baseline_rss_proxy':baseline,'source_fixture_bytes':sum(x['bytes'] "
                    'for x in '
                    "manifest),'fixture_workload_sha256':hashlib.sha256(workload.encode()).hexdigest()}\n"
                    ' def set_phase(name):\n'
                    '  global phase\n'
                    '  with lock:phase=name\n'
                    ' def rpc(op,data):\n'
                    '  t=time.perf_counter();res=page.evaluate("async ([op,data])=>{const '
                    'before=window.benchTicks;const reply=await runWorker(op,data);return '
                    '[reply,window.benchTicks-before]}",[op,data]);return '
                    "{'elapsed_ms':(time.perf_counter()-t)*1000,'response':res[0],'main_ticks_20ms':res[1]}\n"
                    " set_phase('cold');start=time.perf_counter()\n"
                    ' try:\n'
                    '  '
                    "page.goto(origin+'/worker.html',wait_until='domcontentloaded');page.wait_for_function('window.benchReady "
                    "|| window.benchError',timeout=120000)\n"
                    "  if page.evaluate('window.benchError || null'):raise "
                    "RuntimeError(page.evaluate('window.benchError'))\n"
                    '  '
                    "result['cold_start_ms']=(time.perf_counter()-start)*1000;result['boot_js_ms']=page.evaluate('window.bootMs')\n"
                    "  set_phase('probe');result['probe']=rpc('probe','');assert "
                    "result['probe']['response'][1]=='ok' and "
                    "result['probe']['response'][2][0:2]==[True,True],result['probe']\n"
                    '  '
                    "set_phase('source_setup');paths=['','/vendor','/research','/portfolio/scripts','/portfolio/vendor','/portfolio/vendor/ontolib'];result['setup']=rpc('setup','\\n'.join(origin+'/sources-layout'+x "
                    "for x in paths));assert result['setup']['response'][1]=='ok',result['setup']\n"
                    "  result['warm_runs']=[]\n"
                    '  for repeat in range(3):\n'
                    "   set_phase('workload_'+str(repeat)); "
                    "obs=rpc('run',workload);reply=obs.pop('response');obs['worker_status']=reply[1];obs['worker_ms']=reply[3];obs['worker_resources']=reply[4]\n"
                    "   if reply[1]=='ok':\n"
                    '    '
                    "parsed=json.loads(reply[2]);vals=parsed['results'];obs.update(python=parsed['version'],results=vals,comparison={k:('match' "
                    "if vals.get(k)==v else 'unsupported_or_mismatch') for k,v in golden.items()})\n"
                    "   else:obs['worker_error']=reply[2]\n"
                    "   result['warm_runs'].append(obs)\n"
                    "  set_phase('diagnostics')\n"
                    '  diagnostic="""import traceback, json\n'
                    'traces={}\n'
                    "for name in ('codec','pure_numeric','compression','discovery'):\n"
                    '    try:\n'
                    '        globals()[name]()\n'
                    '    except Exception as exc:\n'
                    '        '
                    "traces[name]={'error_type':type(exc).__name__,'detail':str(exc),'traceback':traceback.format_exc()[-4500:]}\n"
                    'result_json=json.dumps(traces)"""\n'
                    "  diag=rpc('run',diagnostic);result['diagnostic']=diag\n"
                    '  '
                    'result[\'main_resources\']=page.evaluate("""()=>performance.getEntriesByType(\'resource\').map(x=>[new '
                    'URL(x.name).pathname,x.transferSize,x.encodedBodySize,x.decodedBodySize])""")\n'
                    "  result['main_js_heap']=page.evaluate('performance.memory?.usedJSHeapSize??null')\n"
                    " except Exception as exc:result['error']=str(exc)[:1000]\n"
                    ' finally:\n'
                    '  '
                    "stop.set();th.join();result['peak_rss_proxy']=max(samples,default=baseline);result['worker_urls']=workers;result['browser_error_logs']=logs;result['browser_requests']=requests;context.close();browser.close()\n"
                    '  with lock:\n'
                    "   result['server_requests']=list(events);events.clear()\n"
                    "  result['phase_bytes']={name:totals([e for e in result['server_requests'] if "
                    "e['phase']==name]) for name in dict.fromkeys(e['phase'] for e in "
                    "result['server_requests'])}\n"
                    ' return result\n'
                    "if __name__=='__main__':\n"
                    ' '
                    "a=argparse.ArgumentParser();a.add_argument('--cycles',type=int,default=2);arg=a.parse_args();server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start();origin=f'http://127.0.0.1:{server.server_port}'\n"
                    ' with sync_playwright() as p:\n'
                    '  for ix in range(arg.cycles):\n'
                    '   '
                    "r=run_one(p,ix,origin);(ROOT/f'worker-run-{ix}.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print(ix,'cold',r.get('cold_start_ms'),'workers',r.get('worker_urls'),'error',r.get('error'),'phase "
                    "bytes',r['phase_bytes'],'runs',[(x.get('elapsed_ms'),x.get('worker_ms'),x.get('comparison'),x.get('worker_error')) "
                    "for x in r.get('warm_runs',[])],flush=True)\n"
                    ' server.shutdown()\n'}


DIRECT_HARNESS = {'runbench.py': 'import '
                'concurrent.futures,gzip,hashlib,http.server,json,mimetypes,os,pathlib,statistics,threading,time,urllib.parse\n'
                'from playwright.sync_api import sync_playwright\n'
                "ROOT=pathlib.Path(__file__).resolve().parent; SITE=ROOT/'site'\n"
                "CHROME=pathlib.Path(os.environ['AOI_BENCH_CHROME']) if 'AOI_BENCH_CHROME' in os.environ else None\n"
                "mimetypes.add_type('application/wasm','.wasm');mimetypes.add_type('text/javascript','.mjs');mimetypes.add_type('text/javascript','.js')\n"
                'cache={}\n'
                "for f in SITE.rglob('*'):\n"
                ' if f.is_file():\n'
                '  d=f.read_bytes();cache[str(f.relative_to(SITE))]=(d,gzip.compress(d,compresslevel=6,mtime=0))\n'
                'class Handler(http.server.BaseHTTPRequestHandler):\n'
                ' def log_message(self,*a):pass\n'
                ' def do_GET(self):\n'
                "  path=urllib.parse.unquote(urllib.parse.urlsplit(self.path).path).lstrip('/') or 'index.html'\n"
                '  if path not in cache:self.send_error(404);return\n'
                "  data,gz=cache[path];compressed='gzip' in self.headers.get('Accept-Encoding','') and "
                'len(gz)<len(data)\n'
                '  body=gz if compressed else data\n'
                "  self.send_response(200);self.send_header('Content-Type',mimetypes.guess_type(path)[0] or "
                "'application/octet-stream')\n"
                "  if compressed:self.send_header('Content-Encoding','gzip')\n"
                '  '
                "self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.end_headers()\n"
                '  try:self.wfile.write(body)\n'
                '  except BrokenPipeError:pass\n'
                '\n'
                'def rss_tree(root_pid):\n'
                ' parents={}\n'
                " for p in pathlib.Path('/proc').iterdir():\n"
                '  if not p.name.isdigit():continue\n'
                '  try:\n'
                '   '
                "txt=(p/'stat').read_text();parent=int(txt.rsplit(')',1)[1].split()[1]);rss=int((p/'statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE');parents[int(p.name)]=(parent,rss)\n"
                '  except (OSError,ValueError,IndexError):pass\n'
                ' selected={root_pid}\n'
                ' for _ in range(30):\n'
                '  now={pid for pid,(par,rss) in parents.items() if par in selected}\n'
                '  if now<=selected:break\n'
                '  selected|=now\n'
                ' return sum(parents[x][1] for x in selected if x!=root_pid and x in parents)\n'
                '\n'
                "server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler); "
                "threading.Thread(target=server.serve_forever,daemon=True).start();origin=f'http://127.0.0.1:{server.server_port}'\n"
                "golden=json.loads((SITE/'golden.json').read_text())['results'];results=[]\n"
                'with sync_playwright() as p:\n'
                " for mode in ['index.html','strict.html']:\n"
                '  for ix in range(3):\n'
                '   browser=p.chromium.launch(executable_path=str(CHROME) if CHROME else '
                "None,args=['--no-sandbox','--disable-background-networking']);context=browser.new_context(viewport={'width':1280,'height':800});context.route('**/*',lambda "
                "r:r.continue_() if r.request.url.startswith(origin+'/') else "
                "r.abort());page=context.new_page();errors=[];page.on('pageerror',lambda "
                "e:errors.append(str(e)[:300]));page.on('console',lambda m:errors.append(m.text[:300]) if "
                "m.type=='error' else None)\n"
                '   baseline=rss_tree(os.getpid());stop=threading.Event();samples=[]\n'
                '   def sampler():\n'
                '    while not stop.is_set():samples.append(rss_tree(os.getpid()));stop.wait(.1)\n'
                '   threading.Thread(target=sampler,daemon=True).start();started=time.perf_counter()\n'
                '   try:\n'
                "    page.goto(origin+'/'+mode);deadline=time.monotonic()+180\n"
                "    while page.locator('#status').inner_text()=='pending' and "
                'time.monotonic()<deadline:time.sleep(.05)\n'
                "    if page.locator('#status').inner_text()=='pending':raise TimeoutError('worker did not finish')\n"
                "    got=page.evaluate('() => window.result');elapsed=(time.perf_counter()-started)*1000\n"
                '    '
                "got.update(mode=mode,run=ix,page_to_result_ms=elapsed,browser_version=browser.version,host_environment=page.evaluate('({crossOriginIsolated,sharedArrayBuffer:typeof "
                "SharedArrayBuffer,worker:typeof Worker,wasm:typeof WebAssembly})'))\n"
                '    '
                'got[\'page_resources\']=page.evaluate("performance.getEntriesByType(\'resource\').map(e=>({name:new '
                'URL(e.name).pathname,encoded:e.encodedBodySize,decoded:e.decodedBodySize,transfer:e.transferSize}))")\n'
                "    got['exact_workloads']=[{k:v==golden[k] for k,v in x['results'].items()} for x in "
                "got.get('result',{}).get('runs',[])]\n"
                "   except Exception as e:got={'status':'error','mode':mode,'run':ix,'exception':str(e)[:500]}\n"
                '   stop.set(); '
                'got.update(baseline_rss_proxy=baseline,peak_process_tree_rss_proxy=max(samples,default=baseline),peak_delta_rss_proxy=max(samples,default=baseline)-baseline,console_errors=errors)\n'
                '   '
                "(ROOT/f'run-{mode}-{ix}.json').write_text(json.dumps(got,ensure_ascii=False,indent=2));results.append(got);print(mode,ix,got['status'],got.get('measure',{}),got.get('exact_workloads',[])[:1],flush=True);browser.close()\n"
                "   if got['status']!='ok':break\n"
                'server.shutdown()\n'
                "assets={f:{'bytes':len(a),'gzip_bytes':len(b),'sha256':hashlib.sha256(a).hexdigest()} for f,(a,b) in "
                "cache.items() if f in ('python.mjs','python.wasm','python3.15.zip','worker.mjs','main.mjs')}\n"
                "output={'assets':assets,'results':results,'rss_note':'Process-tree RSS samples at 100ms; shared pages "
                'may count multiple times, not device or Wasm-specific RAM. Worker reports final allocated Wasm heap '
                "only.','host_note':'No COOP/COEP or response CSP, correct MIME; second variant uses pinned PSWB "
                "same-origin WASM-worker meta CSP, not a change to production.'}\n"
                "(ROOT/'result.json').write_text(json.dumps(output,ensure_ascii=False,indent=2));print('assets',assets)\n",
 'site/driver.py': 'import sys, json, time\n'
                   "sys.path[:0]=['/fixtures','/fixtures/vendor','/fixtures/research','/fixtures/portfolio/scripts','/fixtures/portfolio/vendor','/fixtures/portfolio/vendor/ontolib']\n"
                   "source=open('/workloads.py',encoding='utf-8').read()\n"
                   '# The same unchanged source, with fresh globals per execution; warm imports remain in '
                   'sys.modules.\n'
                   'results=[]; timings=[]\n'
                   'for i in range(6):\n'
                   "    scope={}; start=time.perf_counter();exec(compile(source,'/workloads.py','exec'),scope); "
                   "timings.append((time.perf_counter()-start)*1000);results.append(json.loads(scope['result_json']))\n"
                   "print('__BENCH_RESULT__'+json.dumps({'cold_workload_ms':timings[0],'warm_workload_ms':timings[1:],'runs':results,'emscripten_info':str(getattr(sys,'_emscripten_info',None)),'platform':sys.platform},ensure_ascii=False),flush=True)\n",
 'site/worker.mjs': "import createEmscriptenModule from './python.mjs';\n"
                    'const started=performance.now(), messages=[], out=[];\n'
                    'let Module;\n'
                    'try {\n'
                    " const stdlib=await fetch('python3.15.zip');\n"
                    " if(!stdlib.ok)throw Error('stdlib HTTP '+stdlib.status);\n"
                    ' const stdbytes=new Uint8Array(await stdlib.arrayBuffer());\n'
                    ' const initialized=performance.now();\n'
                    ' Module=await '
                    'createEmscriptenModule({noInitialRun:true,print:l=>out.push(String(l)),printErr:l=>messages.push(String(l)),preRun(M){\n'
                    "  M.FS.mkdirTree('/lib/python3.15/lib-dynload');\n"
                    "  M.FS.writeFile('/lib/python315.zip',stdbytes,{canOwn:true});\n"
                    ' }});\n'
                    ' const initMs=performance.now()-initialized;\n'
                    ' const runtimeReadyMs=performance.now()-started;\n'
                    ' const wasmHeapAtBootBytes=Module.HEAPU32?.buffer.byteLength??null;\n'
                    ' const '
                    'cExports=Object.fromEntries(["_Py_Initialize","_PyRun_SimpleStringFlags","_Py_FinalizeEx","_malloc","_free","ccall"].map(k=>[k,typeof '
                    'Module[k]]));\n'
                    ' const fixtureStart=performance.now();\n'
                    " const manifest=await (await fetch('source_manifest.json')).json();\n"
                    ' const sources=await Promise.all(manifest.map(async f=>{\n'
                    "  const r=await fetch('sources-layout/'+f.path);if(!r.ok)throw Error('fixture '+f.path+' HTTP "
                    "'+r.status);\n"
                    "  const a=new Uint8Array(await r.arrayBuffer());if(a.byteLength!==f.bytes)throw Error('fixture "
                    "length '+f.path);\n"
                    '  const digest=Array.from(new Uint8Array(await '
                    "crypto.subtle.digest('SHA-256',a))).map(n=>n.toString(16).padStart(2,'0')).join('');\n"
                    "  if(digest!==f.sha256)throw Error('fixture hash '+f.path);\n"
                    '  return [f.path,a];\n'
                    ' }));\n'
                    " const scripts=await Promise.all(['workloads.py','driver.py'].map(async f=>[f,new "
                    'Uint8Array(await(await fetch(f)).arrayBuffer())]));\n'
                    ' const fixturesMs=performance.now()-fixtureStart;\n'
                    ' for(const [p,a] of sources){const '
                    "full='/fixtures/'+p;Module.FS.mkdirTree(full.slice(0,full.lastIndexOf('/')));Module.FS.writeFile(full,a,{canOwn:true});}\n"
                    " for(const [p,a] of scripts)Module.FS.writeFile('/'+p,a,{canOwn:true});\n"
                    ' const fixtureInstallMs=performance.now()-fixtureStart;\n'
                    ' const callStart=performance.now();\n'
                    " let code=Module.callMain(['/driver.py']);\n"
                    " const line=out.find(x=>x.startsWith('__BENCH_RESULT__'));\n"
                    " if(!line)throw Error('missing output; code '+code+' stdout '+out.slice(-8).join('\\n'));\n"
                    ' '
                    "postMessage({status:'ok',result:JSON.parse(line.slice('__BENCH_RESULT__'.length)),measure:{runtimeReadyMs,fixtureFetchMs:fixturesMs,fixtureInstallMs,initMs,callMs:performance.now()-callStart,elapsedMs:performance.now()-started,wasmHeapAtBootBytes,wasmHeapBytes:Module.HEAPU32?.buffer.byteLength??null,cExports,workerCrossOriginIsolated:self.crossOriginIsolated,sharedArrayBuffer:typeof "
                    "SharedArrayBuffer,workerResources:performance.getEntriesByType('resource').map(e=>({name:new "
                    'URL(e.name).pathname,encoded:e.encodedBodySize,decoded:e.decodedBodySize,transfer:e.transferSize}))},stderr:messages,exitCode:code});\n'
                    "}catch(e){postMessage({status:'error',message:String(e),stack:e.stack,stderr:messages,workerCrossOriginIsolated:self.crossOriginIsolated,sharedArrayBuffer:typeof "
                    'SharedArrayBuffer});}\n',
 'site/main.mjs': "const w=new Worker('./worker.mjs',{type:'module'});window.result=null;window.worker=w;\n"
                  "w.onmessage=e=>{window.result=e.data;document.getElementById('status').textContent=e.data.status;};\n"
                  "w.onerror=e=>{window.result={status:'error',message:e.message};document.getElementById('status').textContent='error';};\n",
 'site/index.html': '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Direct CPython Worker '
                    'Test</title><script type="module" src="main.mjs"></script></head><body><output '
                    'id="status">pending</output></body></html>\n',
 'site/strict.html': '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta '
                     'http-equiv="Content-Security-Policy" content="default-src \'none\'; manifest-src \'self\'; '
                     "script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; style-src 'self'; img-src 'self' data: "
                     "blob:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri "
                     '\'none\'"><title>Direct CPython Worker Test (strict PSWB pattern)</title><script type="module" '
                     'src="main.mjs"></script></head><body><output id="status">pending</output></body></html>\n'}

def verify_bytes(data, receipt):
    if len(data) != receipt["bytes"] or hashlib.sha256(data).hexdigest() != receipt["sha256"]:
        raise ValueError("artifact size or SHA-256 differs")
    return data


def fetch_exact(url, receipt):
    # A pinned size is also a hard bound. A changed upstream is a failed
    # observation, not an instruction to silently switch version.
    with urllib.request.urlopen(url, timeout=90) as stream:
        data = stream.read(receipt["bytes"] + 1)
    return verify_bytes(data, receipt)


def package_files(data, receipt):
    verify_bytes(data, {"bytes": receipt["tar_bytes"], "sha256": receipt["tar_sha256"]})
    integrity = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    if integrity != receipt["dist_integrity"]:
        raise ValueError("npm archive integrity differs")
    wanted = {f["path"]: f for f in receipt["files"]}
    result = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for m in archive:
            p = PurePosixPath(m.name)
            if p.is_absolute() or ".." in p.parts:
                raise ValueError("unsafe tar path")
            if len(p.parts) != 2 or p.parts[0] != "package" or p.name not in wanted:
                continue
            if not m.isfile() or p.name in result or m.size != wanted[p.name]["bytes"]:
                raise ValueError("unexpected package member")
            result[p.name] = verify_bytes(archive.extractfile(m).read(), wanted[p.name])
    if result.keys() != wanted.keys():
        raise ValueError("missing runtime member")
    return result


def write_once(root, name, data):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("unsafe output path")
    target = root.joinpath(*path.parts)
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError("output escapes experiment directory")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if not target.is_file() or target.read_bytes() != data:
            raise ValueError("refusing to overwrite different local file: " + name)
        return
    target.write_bytes(data)


def prepare(root, from_cache=None):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    cache = Path(from_cache).resolve() if from_cache else None
    def acquire(name, row):
        key = name + "/" + row["path"]
        data = verify_bytes((cache / key).read_bytes(), row) if cache else fetch_exact(row["url"], row)
        write_once(root, key, data)
    for name, receipt in PACKAGES.items():
        if cache:
            for file in receipt["files"]:
                acquire(name, file)
        else:
            data = fetch_exact(receipt["dist_url"], {"bytes": receipt["tar_bytes"], "sha256": receipt["tar_sha256"]})
            for path, source in package_files(data, receipt).items():
                write_once(root, name + "/" + path, source)
        write_once(root, name + "/receipt.json", json.dumps(receipt, ensure_ascii=False, indent=2).encode())
    for name, rows in (("rustdemo", RUST_DEMO), ("sources-layout", SOURCES), ("pswb", PSWB)):
        for row in rows:
            acquire(name, row)
    for name, text in HARNESS_FILES.items():
        write_once(root, name, text.encode("utf-8"))
    write_once(root, "source_manifest.json", json.dumps(SOURCES, ensure_ascii=False, indent=2).encode())
    # No browser or external runtime executes during preparation. The golden
    # receipt is the recorded independent local CPython fixture, not a weaker
    # implementation for another runtime.
    write_once(root, "golden.json", json.dumps({"results": GOLDEN_RESULTS}, ensure_ascii=False, indent=2).encode())
    pswb = root / "pswb"
    room_source = runpy.run_path(str(pswb / "makimono_pyodide.py"))["python_room_source"]()
    write_once(root, "pswb/room.mjs", ((pswb / "async-task.js").read_text() + room_source).encode())
    providers = {row["path"]: (root / "sources-layout" / row["path"]).read_text() for row in SOURCES}
    write_once(root, "pswb/providers.json", json.dumps(providers, ensure_ascii=False, separators=(",", ":")).encode())
    code = "import sys,json\nfor p in ('/py','/py/vendor','/py/research','/py/portfolio/scripts','/py/portfolio/vendor','/py/portfolio/vendor/ontolib'):\n    if p not in sys.path: sys.path.append(p)\ndef run_cases():\n"
    code += "".join("    " + line + "\n" for line in HARNESS_FILES["workloads.py"].splitlines())
    code += "    return json.loads(result_json)\n"
    source = {"makimono_pyodide.py": (pswb / "makimono_pyodide.py").read_text(), "bench_workloads.py": code}
    write_once(root, "pswb/room-source.json", json.dumps(source, ensure_ascii=False, separators=(",", ":")).encode())
    print("Prepared hash-verified research input:", root)


def validate_prepared(root):
    """Fail closed before executing prepared scripts or source with changed bytes."""
    root = Path(root).resolve()
    for name, receipt in PACKAGES.items():
        for row in receipt["files"]:
            verify_bytes((root / name / row["path"]).read_bytes(), row)
    for name, rows in (("rustdemo", RUST_DEMO), ("sources-layout", SOURCES), ("pswb", PSWB)):
        for row in rows:
            verify_bytes((root / name / row["path"]).read_bytes(), row)
    for name, text in HARNESS_FILES.items():
        if (root / name).read_bytes() != text.encode("utf-8"):
            raise ValueError("generated harness differs: " + name)
    if json.loads((root / "source_manifest.json").read_text()) != SOURCES:
        raise ValueError("source manifest differs")
    if json.loads((root / "golden.json").read_text()) != {"results": GOLDEN_RESULTS}:
        raise ValueError("golden result differs")
    pswb = root / "pswb"
    providers = {row["path"]: (root / "sources-layout" / row["path"]).read_text() for row in SOURCES}
    if json.loads((pswb / "providers.json").read_text()) != providers:
        raise ValueError("provider bundle differs")
    room_source = runpy.run_path(str(pswb / "makimono_pyodide.py"))["python_room_source"]()
    if (pswb / "room.mjs").read_text() != (pswb / "async-task.js").read_text() + room_source:
        raise ValueError("worker adapter differs")
    code = "import sys,json\nfor p in ('/py','/py/vendor','/py/research','/py/portfolio/scripts','/py/portfolio/vendor','/py/portfolio/vendor/ontolib'):\n    if p not in sys.path: sys.path.append(p)\ndef run_cases():\n"
    code += "".join("    " + line + "\n" for line in HARNESS_FILES["workloads.py"].splitlines())
    code += "    return json.loads(result_json)\n"
    if json.loads((pswb / "room-source.json").read_text()) != {
            "makimono_pyodide.py": (pswb / "makimono_pyodide.py").read_text(), "bench_workloads.py": code}:
        raise ValueError("room source differs")



def compare(results):
    """Keep unsupported/error/mismatch distinct. Missing is never a pass."""
    if not isinstance(results, dict):
        raise ValueError("expected workload result mapping")
    return {name: "match" if results.get(name) == value else "unsupported_or_mismatch"
            for name, value in GOLDEN_RESULTS.items()}


def run(root, runtime, cycles, chrome, worker, brython_worker=False):
    root = Path(root).resolve()
    if not 1 <= cycles <= 10:
        raise ValueError("cycles must be 1..10")
    if worker and cycles != 3:
        raise ValueError("the PSWB worker receipt uses exactly three cycles")
    validate_prepared(root)
    # The optional existing BrowserTestKit/Playwright environment is supplied
    # by the caller. Tests do not auto-install or execute browsers.
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if chrome:
        env["AOI_BENCH_CHROME"] = str(Path(chrome).resolve())
    if worker:
        subprocess.run([sys.executable, str(root / "pswb_worker_bench.py")], check=True, env=env)
    elif brython_worker:
        subprocess.run([sys.executable, str(root / "worker_bench.py"), "--cycles", str(cycles)], check=True, env=env)
    else:
        subprocess.run([sys.executable, str(root / "benchmark.py"), "--runtime", runtime, "--cycles", str(cycles)], check=True, env=env)


def direct_exact(receipt):
    """Accept only all 6 fresh contexts and all raw canonical results."""
    if not isinstance(receipt, dict) or not isinstance(receipt.get("results"), list):
        return False
    contexts = receipt["results"]
    if len(contexts) != 6:
        return False
    modes = {(row.get("mode"), row.get("run")) for row in contexts}
    if modes != {(mode, i) for mode in ("index.html", "strict.html") for i in range(3)}:
        return False
    for row in contexts:
        if row.get("status") != "ok":
            return False
        runs = row.get("result", {}).get("runs", [])
        if len(runs) != 6 or any(run.get("results") != GOLDEN_RESULTS for run in runs):
            return False
    return True


def run_direct(root, assets, chrome):
    """Run the stock CPython build explicitly supplied by the experimenter."""
    root = Path(root).resolve()
    assets = Path(assets).resolve()
    validate_prepared(root)
    direct = root / "direct-cpython"
    for name, text in DIRECT_HARNESS.items():
        write_once(direct, name, text.encode("utf-8"))
    for name in ("python.mjs", "python.wasm", "python3.15.zip"):
        blob = assets / name
        # A fresh local upstream build may differ from the observation receipt.
        # The runner records the exact SHA and size rather than silently treating
        # new builds as byte-identical to the historical benchmark.
        if not blob.is_file() or not 0 < blob.stat().st_size <= 128 * 1024 * 1024:
            raise ValueError("missing or oversized explicit CPython build asset: " + name)
        write_once(direct, "site/" + name, blob.read_bytes())
    for name in ("workloads.py", "golden.json", "source_manifest.json"):
        write_once(direct, "site/" + name, (root / name).read_bytes())
    for row in SOURCES:
        name = "sources-layout/" + row["path"]
        write_once(direct, "site/" + name, verify_bytes((root / name).read_bytes(), row))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    if chrome:
        env["AOI_BENCH_CHROME"] = str(Path(chrome).resolve())
    subprocess.run([sys.executable, str(direct / "runbench.py")], env=env, check=True)
    if not direct_exact(json.loads((direct / "result.json").read_text())):
        raise ValueError("direct browser result incomplete or differs from golden")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare", help="fetch and verify pinned local experiment inputs")
    prep.add_argument("directory", type=Path)
    prep.add_argument("--from-cache", type=Path, help="reuse a local input directory only after checking each file")
    native = sub.add_parser("native", help="recompute the independent CPython golden from prepared sources")
    native.add_argument("directory", type=Path)
    execute = sub.add_parser("run", help="run existing browser against prepared experiment")
    execute.add_argument("directory", type=Path)
    execute.add_argument("--runtime", choices=("all", "pyodide", "micropython", "brython", "rustpython"), default="all")
    execute.add_argument("--cycles", type=int, default=3)
    execute.add_argument("--chrome", type=Path)
    modes = execute.add_mutually_exclusive_group()
    modes.add_argument("--pswb-worker", action="store_true")
    modes.add_argument("--brython-worker", action="store_true")
    modes.add_argument("--cpython-assets", type=Path, help="explicit locally built stock CPython web_example directory")
    args = parser.parse_args(argv)
    if args.command == "prepare":
        prepare(args.directory, args.from_cache)
    elif args.command == "native":
        root = args.directory.resolve()
        validate_prepared(root)
        paths = ["", "vendor", "research", "portfolio/scripts", "portfolio/vendor", "portfolio/vendor/ontolib"]
        sys.path[:0] = [str(root / "sources-layout" / path) for path in paths]
        actual = json.loads(runpy.run_path(str(root / "workloads.py"))["result_json"])
        if actual["results"] != GOLDEN_RESULTS:
            raise ValueError("native result differs from recorded golden")
        print(json.dumps(actual, ensure_ascii=False, indent=2))
    elif args.cpython_assets:
        if args.cycles != 3:
            raise ValueError("direct CPython experiment uses exactly three contexts per mode")
        run_direct(args.directory, args.cpython_assets, args.chrome)
    else:
        run(args.directory, args.runtime, args.cycles, args.chrome, args.pswb_worker, args.brython_worker)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
