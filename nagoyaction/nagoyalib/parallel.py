"""Bounded, explicitly selected local parallel work (Python 3.15+).

Standalone stdlib-only specialist; copy this file alone using the reviewed
vendor mechanism. No GitHub runner, command execution, cache or diagnosis.
"""
from __future__ import annotations

import concurrent.futures as futures
from collections.abc import Mapping
from graphlib import TopologicalSorter
import math
import multiprocessing
import os
import sys


MODES = ("thread", "interpreter", "process")


def _positive_int(value, label):
    if type(value) is not int or value < 1:
        raise ValueError(f"{label} must be a positive integer")
    return value


def _require_runtime():
    if sys.version_info < (3, 15):
        raise RuntimeError("parallel execution requires Python 3.15+")


def worker_budget(*, mode, workers=4, resource_facts=None,
                  memory_budget_bytes=None, memory_per_worker_bytes=None):
    """Choose at most the requested count from explicit limits.

    CPU modes honor the usable CPU count and optional yourself.resource_facts()
    CPU observations. I/O concurrency is caller-selected, not CPU-limited.
    The caller supplies an already reserved available memory budget and its
    measured per-worker estimate; a configured ceiling is not free memory.
    This is a planning estimate, not a resource enforcement guarantee.
    """
    _require_runtime()
    if mode not in MODES:
        raise ValueError("unknown execution mode")
    count = _positive_int(workers, "workers")
    if resource_facts is not None and not isinstance(resource_facts, Mapping):
        raise ValueError("resource_facts must be a mapping")
    facts = resource_facts if resource_facts is not None else {}
    if mode != "thread":
        count = min(count, os.process_cpu_count() or 1)
        usable = facts.get("usable_cpus")
        if usable is not None:
            count = min(count, _positive_int(usable, "usable_cpus"))
        quota = facts.get("cpu_limit")
        if quota is not None:
            if type(quota) not in (int, float) or not math.isfinite(quota) or quota <= 0:
                raise ValueError("invalid CPU quota")
            count = min(count, max(1, math.floor(quota)))
        if mode == "process" and sys.platform == "win32":
            count = min(count, 61)
    if (memory_budget_bytes is None) != (memory_per_worker_bytes is None):
        raise ValueError("memory budget and per-worker estimate must be paired")
    if memory_budget_bytes is not None:
        memory = _positive_int(memory_budget_bytes, "memory budget")
        estimate = _positive_int(memory_per_worker_bytes, "per-worker memory")
        count = min(count, memory // estimate)
        if count == 0:
            raise ValueError("insufficient budget for even one worker")
    return count


def parallel_map(fn, items, *, mode, workers=4, buffersize=None, timeout=None,
                 resource_facts=None, memory_budget_bytes=None,
                 memory_per_worker_bytes=None, on_error="wait",
                 max_tasks_per_child=None):
    """Return results in input order with bounded native map submission.

    Callers assert independence and isolate mutable outputs. No automatic
    mode selection or retry. Process/interpreter callables and values must
    be serializable; process mode uses spawn, not inherited fork state.
    Timeout is the native map-wide deadline, not a hard thread-kill deadline.
    On error, cancel pending work and wait for active work by default.
    Explicit process-only terminate/kill attempts stop pool workers, not
    arbitrary descendant processes. Results are retained in memory.
    """
    count = worker_budget(mode=mode, workers=workers, resource_facts=resource_facts,
                          memory_budget_bytes=memory_budget_bytes,
                          memory_per_worker_bytes=memory_per_worker_bytes)
    limit = count * 2 if buffersize is None else _positive_int(buffersize, "buffersize")
    if on_error not in ("wait", "terminate", "kill"):
        raise ValueError("unknown error policy")
    if mode != "process" and (on_error != "wait" or max_tasks_per_child is not None):
        raise ValueError("worker termination and recycling require process mode")
    if max_tasks_per_child is not None:
        _positive_int(max_tasks_per_child, "max_tasks_per_child")
    if timeout is not None and (type(timeout) not in (int, float)
                                or not math.isfinite(timeout) or timeout <= 0):
        raise ValueError("timeout must be finite and positive")
    if not callable(fn):
        raise TypeError("fn must be callable")

    if mode == "thread":
        pool = futures.ThreadPoolExecutor(max_workers=count, thread_name_prefix="nagoya")
    elif mode == "interpreter":
        pool = futures.InterpreterPoolExecutor(max_workers=count,
                                               thread_name_prefix="nagoya")
    else:
        pool = futures.ProcessPoolExecutor(max_workers=count,
                    mp_context=multiprocessing.get_context("spawn"),
                    max_tasks_per_child=max_tasks_per_child)
    try:
        result = list(pool.map(fn, items, buffersize=limit, timeout=timeout, chunksize=1))
    except BaseException:
        if on_error == "terminate":
            pool.terminate_workers()
        elif on_error == "kill":
            pool.kill_workers()
        else:
            pool.shutdown(wait=True, cancel_futures=True)
        raise
    else:
        pool.shutdown(wait=True)
        return result


def dependency_batches(dependencies):
    """Return deterministic ready layers for an explicitly declared DAG.

    Planning only, not a scheduler: unknown prerequisites and cycles are
    errors, never synthesized nodes. Native GitHub needs remains authoritative.
    A caller may execute a layer only after its prerequisites really succeed.
    """
    if not isinstance(dependencies, Mapping):
        raise ValueError("dependencies must be a mapping")
    order = {}
    graph = {}
    for index, (key, values) in enumerate(dependencies.items()):
        if not isinstance(key, str) or not key:
            raise ValueError("invalid task identity")
        if isinstance(values, (str, bytes)):
            raise ValueError("dependencies must be an iterable of task IDs")
        order[key] = index
        graph[key] = tuple(dict.fromkeys(values))
    for key, needs in graph.items():
        if any(not isinstance(dep, str) or dep not in order for dep in needs):
            raise ValueError(f"unknown prerequisite for {key}")
    sorter = TopologicalSorter(graph)
    sorter.prepare()
    layers = []
    while sorter.is_active():
        ready = sorted(sorter.get_ready(), key=order.__getitem__)
        layers.append(ready)
        sorter.done(*ready)
    return layers
