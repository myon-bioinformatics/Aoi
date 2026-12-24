#!/usr/bin/env python3
"""同じ入力を fresh process で比較し、canonical JSON 一致・時間・メモリを記録する。

python scripts/benchmark_overlap.py --results /path/to/Aoi/cycles/c001-chunichi/outputs
stdout だけに記録する。入力ファイルは変更しない。RSS は yourself の OS 観測値（未観測なら null）。
"""
from __future__ import annotations

import argparse, hashlib, json, platform, statistics, subprocess, sys, time
from pathlib import Path


def worker(args):
    import tracemalloc

    tracemalloc.start()
    started = time.perf_counter()
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from dragowing import default_conditions, load_overlap
    from dragowing import read_jsonl

    rows = read_jsonl(args.results / 'season.jsonl')
    conds = default_conditions(read_jsonl(args.results / 'propositions.jsonl'), rows)
    cold = load_overlap(args.results / 'season.jsonl', conds)
    cold_seconds = time.perf_counter() - started
    _, cold_traced_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    durations = []
    for _ in range(args.warm_repeats):
        started = time.perf_counter()
        result = load_overlap(args.results / 'season.jsonl', conds)
        durations.append(time.perf_counter() - started)
        if not (result == cold):
            raise SystemExit('benchmark_overlap: result mismatch')
    text = json.dumps(cold, ensure_ascii=False, sort_keys=True, allow_nan=False)
    # Observe after timing: provider import is not part of the timed overlap calls.
    from dragolib import load_vendored
    rss = load_vendored('dragowing_yourself', 'vendor/yourself/yourself.py').process_peak_rss()
    print(json.dumps(dict(
        canonical_sha256=hashlib.sha256(text.encode()).hexdigest(),
        rows=len(rows), regions=len(cold['regions']), cold_seconds=cold_seconds,
        warm_median_seconds=statistics.median(durations),
        python_peak_bytes=cold_traced_peak,
        process_peak_rss_bytes=rss['peak_rss_bytes'],
        process_peak_rss_reason=rss['reason'],
        imported_libraries={name: getattr(sys.modules[name], '__version__', None)
                            for name in ('numpy', 'polars') if name in sys.modules},
    )))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--repeats', type=int, default=5)
    parser.add_argument('--warm-repeats', type=int, default=7)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.repeats < 1 or args.warm_repeats < 1:
        parser.error('repeats must be positive')
    if args.worker:
        return worker(args)
    measurements = []
    for _ in range(args.repeats):
        started = time.perf_counter()
        proc = subprocess.run([
            sys.executable, str(Path(__file__).resolve()), '--results', str(args.results.resolve()),
            '--worker', '--warm-repeats', str(args.warm_repeats),
        ], capture_output=True, text=True, check=True)
        measurement = json.loads(proc.stdout)
        measurement['process_wall_seconds'] = time.perf_counter() - started
        measurements.append(measurement)
    if not (len({m['canonical_sha256'] for m in measurements}) == 1):
        raise SystemExit('fresh-process JSON differs')
    metrics = ('cold_seconds', 'warm_median_seconds', 'python_peak_bytes',
               'process_peak_rss_bytes', 'process_wall_seconds')
    print(json.dumps(dict(
        python=sys.version, platform=platform.platform(), repeats=args.repeats,
        warm_repeats=args.warm_repeats,
        input_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                      (args.results / 'season.jsonl', args.results / 'propositions.jsonl')},
        medians={key: (statistics.median(m[key] for m in measurements)
                       if all(m[key] is not None for m in measurements) else None)
                 for key in metrics},
        samples=measurements,
        memory_note='RSS includes native allocations and process overhead (including the observation provider); an unmeasured sample leaves the RSS median null. tracemalloc peak covers Python-tracked cold allocations only. Cold timing includes tracemalloc overhead; warm timing does not.',
    ), ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
