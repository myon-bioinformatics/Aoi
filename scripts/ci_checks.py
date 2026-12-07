"""Aoi's declared primary-CI adapters; use existing repo checks and canonical CLIs."""
from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import importlib
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib

import repo_checks

ROOT = Path(__file__).resolve().parents[1]
PARENT = "myon-bioinformatics/myon-bioinformatics"
SHA = re.compile(r"[0-9a-f]{40}")
NATIVE_VERSION = "3.12.1-7ubuntu1"


def append(path, value):
    with Path(path).open("a", encoding="utf-8") as stream:
        stream.write(value)


def resolve_parent(expected_id):
    """Resolve only canonical parent main; verify repository identity and commit."""
    sha = repo_checks.cli.ls_remote(PARENT, "refs/heads/main", timeout=60)
    if not isinstance(sha, str) or not SHA.fullmatch(sha):
        raise ValueError("could not resolve parent main")
    repository_id, name = repo_checks._repository_id(PARENT, require_public_active=True)
    if (repository_id, name) != (expected_id, PARENT):
        raise ValueError("parent repository identity mismatch")
    return sha


def child_heads_report():
    result = subprocess.run([sys.executable, "-S", "scripts/check_child_heads.py", "--fail-on-diff"],
                            cwd=ROOT, stdout=subprocess.PIPE, check=False)
    sys.stdout.buffer.write(result.stdout)
    (ROOT / "build-child-heads.json").write_bytes(result.stdout)
    if result.returncode == 0:
        append(os.environ["GITHUB_STEP_SUMMARY"],
               "## Child heads\n```json\n" + result.stdout.decode("utf-8") + "```\n")
    return result.returncode

def checkout_sha(checkout):
    return subprocess.check_output(
        ["git", "-C", str(checkout), "rev-parse", "HEAD"], cwd=ROOT, text=True,
    ).strip()


def verify_checkout(checkout, sha):
    if not SHA.fullmatch(sha) or checkout_sha(checkout) != sha:
        raise ValueError("tool checkout is not the resolved SHA")


def native_platform():
    release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines()
                   if "=" in line and not line.startswith("#"))
    arch = subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
    if (release.get("ID", "").strip('"'), release.get("VERSION_ID", "").strip('"'), arch) != ("ubuntu", "26.04", "amd64"):
        raise ValueError("expected Ubuntu 26.04 amd64 for the pinned native runtime")


def native_paths():
    for name in ("lapack", "blas"):
        package = f"lib{name}3"
        version = subprocess.check_output(["dpkg-query", "-W", "-f=${Version}", package], text=True)
        paths = [Path(line) for line in subprocess.check_output(["dpkg-query", "-L", package], text=True).splitlines()
                 if line.endswith(f"/lib{name}.so.3")]
        if version != NATIVE_VERSION or len(paths) != 1 or not paths[0].is_file():
            raise ValueError(f"unexpected pinned native library: {package}")
        append(os.environ["GITHUB_ENV"], f"NUMPY_MIN_{name.upper()}={paths[0]}\n")


def verify_backend():
    sys.path.insert(0, str(ROOT / "queryu"))
    from queryulib import suggest

    module = suggest.np
    source = Path(module.__file__).resolve()
    expected = (ROOT / "queryu/vendor/numpy_min.py").resolve()
    if (source != expected or module.BACKEND != "lapack"
            or module._lapack._name != os.environ["NUMPY_MIN_LAPACK"]
            or module._blas._name != os.environ["NUMPY_MIN_BLAS"]):
        raise ValueError("unexpected shipped mini backend or native library")
    print(json.dumps({"backend": module.BACKEND, "source": str(source),
                      "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                      "lapack": module._lapack._name, "blas": module._blas._name}))


def pytest_targets(root, run_all, selected_suites):
    config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    testpaths = config["tool"]["pytest"]["ini_options"]["testpaths"]
    targets = {path.split("/", 1)[0]: path for path in testpaths if "/" in path}
    targets.update(aoi="tests", distributions="tests/test_distributions.py", unitcalc="tests/test_unitcalc.py")
    if run_all != "false":
        return []
    try:
        suites = json.loads(selected_suites)
    except (TypeError, ValueError):
        return []
    if not isinstance(suites, list) or not all(isinstance(suite, str) and suite in targets for suite in suites):
        return []
    selected = list(dict.fromkeys(targets[suite] for suite in suites))
    if "tests" in selected:
        selected = [path for path in selected if not path.startswith("tests/")]
        contracts = ("tests/test_ci_status_label.py", "tests/test_vendor_tools.py", "tests/test_workflows.py")
        diff = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", "HEAD^1", "HEAD"],
                              cwd=root, capture_output=True)
        changed = set(diff.stdout.rstrip(b"\0").split(b"\0"))
        if diff.returncode == 0 and changed <= {os.fsencode(path) for path in contracts}:
            selected = list(contracts)
    return selected if all((root / path).exists() for path in selected) else []


def run_pytest(junitxml):
    selected = pytest_targets(ROOT, os.environ.get("RUN_ALL"), os.environ.get("SELECTED_SUITES"))
    junitxml.parent.mkdir(parents=True, exist_ok=True)
    print(f"pytest targets: {selected or 'full suite'}", flush=True)
    # A module entry (not Python stdin/pytest.main) permits multiprocessing spawn.
    return subprocess.run([sys.executable, "-m", "pytest", "-c", "pyproject.toml", "-q",
                           "--junitxml=" + str(junitxml), *selected], cwd=ROOT).returncode


def verify_lab():
    verify_checkout(ROOT / ".test-deps/lab", os.environ["LAB_SHA"])
    from mcp_toolcall_lab.adapters import css_inspect, html_snapshot
    from mcp_toolcall_lab import source_access

    root = Path(os.environ["AOI_LAB_SOURCE_ROOT"]).resolve()
    for module in (html_snapshot, css_inspect, source_access):
        expected = root.joinpath(*module.__name__.split(".")).with_suffix(".py")
        if Path(module.__file__).resolve() != expected:
            raise ValueError(f"unexpected source origin: {module.__file__}")
        print(module.__name__, module.__file__)



def require_absent(names):
    for name in names:
        if importlib.util.find_spec(name) is not None:
            raise ValueError(f"unexpected installed module: {name}")


def native_absent():
    for name in ("lapack", "blas"):
        if ctypes.util.find_library(name) is not None:
            raise ValueError(f"unexpected native library: {name}")
        try:
            ctypes.CDLL(f"lib{name}.so.3")
        except OSError:
            continue
        raise ValueError(f"unexpected loadable lib{name}.so.3")


def checked(argv, *, expected=0):
    result = subprocess.run(argv, cwd=ROOT, check=False)
    if result.returncode != expected:
        raise RuntimeError(f"unexpected exit {result.returncode}, expected {expected}: {argv!r}")


def backend_tests(log):
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-rsP", "-p", "no:cacheprovider",
         "tests/test_numpy_min.py", "queryu/tests/test_queryu_numpy_min.py"],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
    )
    log.write_bytes(result.stdout)
    sys.stdout.buffer.write(result.stdout)
    if result.returncode:
        return result.returncode
    # Native xerbla may exit(0) before pytest reports completion.
    if (not re.search(rb"^(?:=+ )?[0-9]+ passed", result.stdout, re.MULTILINE)
            or re.search(rb" failed| error|illegal value", result.stdout, re.IGNORECASE)):
        return 1
    return 0


def audit_imports():
    tool = ".test-deps/xprobe-import-audit/xprobe.py"
    baseline = ".test-deps/aoi-import-baseline"
    verify_checkout(ROOT / ".test-deps/xprobe-import-audit", "8ce48e0bc651fa0e877150f061ed6f05e1264f3a")
    verify_checkout(ROOT / baseline, "7169b6241af38f5994077ff415ddea4fd093257b")
    entry = [sys.executable, "-S", tool]
    names = ("ask", "bank", "suggest", "inbox", "cache_core", "npb_calendar", "npb_team_annual",
             "npb_team_batting", "npb_team_fielding", "npb_game_linescore", "npb_schedule_current",
             "npb_patterns", "dragowing.overlap", "dragowing.dragowing", "dragowing.draglib")
    sources = ("aoi.py", "aoi_paths.py", "aoi_npb.py", "annual_scope.py", "conftest.py", "research_loop/feedback.py")
    roots = lambda paths: [arg for path in paths for arg in ("--root", path)]
    flags = [arg for name in names for arg in ("--retired-import", name)]
    flags += ["--python-code-call", "self.run_python", "--brief"]
    checked([*entry, *roots(f"{baseline}/{path}" for path in sources), *flags], expected=1)
    checked([*entry, *roots((*sources, "tests/test_canonical_package_integration.py")), *flags])
    checked([*entry, *roots(("dragowing/conftest.py", "conftest.py", "aoi_paths.py")),
             "--search", "keep_dragowing_as_package|_register_dragowing_package", "--regex", "--brief"], expected=1)
    pattern = r'queryu/(ask|core)(/|")|blueprobe/npb(/|")|nagoyaction/(inbox|npb)(/|")|dragowing/overlap\.py|"npb_(calendar|team_annual|team_batting|team_fielding|game_linescore|schedule_current)"'
    search = ["--search", pattern, "--regex", "--brief"]
    checked([*entry, *roots((baseline + "/pyproject.toml", baseline + "/cycles/c001-chunichi/pipeline.toml")), *search])
    checked([*entry, *roots(("pyproject.toml", "cycles/c001-chunichi/pipeline.toml",
                            "cycles/c001-chunichi/from-cycle-001/pipeline.toml", "nagoyaction/pipelines/inbox.toml")), *search], expected=1)


def inbox_target(cycle, ref):
    if not re.fullmatch(r"[A-Za-z0-9._-]+", cycle) or cycle in (".", ".."):
        raise ValueError("invalid research cycle")
    if not re.fullmatch(r"[A-Za-z0-9._/-]+", ref) or ".." in ref:
        raise ValueError("invalid results ref")
    return cycle, ref


def inbox_stage(cycle):
    inbox_target(cycle, "main")
    source_root = ROOT / ".aoi-results-source"
    source = source_root / "cycles" / cycle
    outputs = source / "outputs"
    if not outputs.is_dir() or not any((outputs / name).is_file() for name in ("propositions.jsonl", "sets.jsonl")):
        raise ValueError("missing research results")
    sha = checkout_sha(source_root)
    if not SHA.fullmatch(sha):
        raise ValueError("invalid research checkout SHA")
    destination = ROOT / ".aoi-results" / cycle
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination, symlinks=True, dirs_exist_ok=True)
    return sha


def follow_main_after():
    from sync_child_heads import promote_reviewed_holdout_transition

    report = Path(os.environ["RUNNER_TEMP"]) / "follow-main-before.json"
    promote_reviewed_holdout_transition(ROOT, json.loads(report.read_text(encoding="utf-8")))
    checked([sys.executable, "-S", "scripts/stdlib_min.py", "survey", "--json", "docs/evidence/third-party-survey.json"])
    # Child line numbers and surfaces move with each sync; the stdlib_min gate compares a fresh trace.
    checked(["uv", "run", "--locked", "python", "scripts/stdlib_min.py", "trace-surface", "collect",
             "--out", "docs/evidence/trace-surfaces.json"])


def follow_main_check():
    temp = Path(os.environ["RUNNER_TEMP"])
    checked([sys.executable, "-S", "scripts/sync_child_heads.py", "--verify", str(temp / "follow-main-before.json")])
    return subprocess.run(
        ["uv", "run", "--locked", "python", "-m", "pytest", "-c", "pyproject.toml", "-q",
         "--deselect", "tests/test_child_registry.py::test_mutations_all_killed",
         "--junitxml=" + str(temp / "follow-main-junit.xml")], cwd=ROOT, check=False,
    ).returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("resolve-parent", "verify-uv", "native-platform", "native-paths", "verify-backend",
                 "verify-lab", "cache-size", "native-absent", "sync-backend",
                 "audit-imports", "inbox-target", "inbox-stage", "follow-main-after", "follow-main-check",
                 "node-floor", "child-heads-report", "audit-loader-references"):
        sub.add_parser(name)
    for name in ("require-absent", "require-importable"):
        modules = sub.add_parser(name)
        modules.add_argument("names", nargs="+")
    backend = sub.add_parser("backend-tests")
    backend.add_argument("--log", type=Path, required=True)
    checkout = sub.add_parser("verify-checkout")
    checkout.add_argument("--checkout", type=Path, required=True)
    checkout.add_argument("--sha", required=True)
    tests = sub.add_parser("pytest")
    tests.add_argument("--junitxml", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "resolve-parent":
        expected_id = int(os.environ["PARENT_REPOSITORY_ID"])
        sha = resolve_parent(expected_id)
        append(os.environ["GITHUB_OUTPUT"], f"sha={sha}\n")
        append(os.environ["GITHUB_STEP_SUMMARY"], f"## Resolved parent\n{PARENT} {sha}\nrepository_id {expected_id}\n")
    elif args.command == "node-floor":
        print(repo_checks.cli.resolve_node("node"))
    elif args.command == "child-heads-report":
        return child_heads_report()
    elif args.command == "verify-checkout":
        verify_checkout(args.checkout, args.sha)
    elif args.command == "verify-uv":
        if sys.version_info < (3, 12) or sys.flags.no_site or shutil.which("uv") is None:
            raise ValueError("uv lane requires Python 3.12+ with site and uv")
        print("python", ".".join(map(str, sys.version_info[:3])))
    elif args.command == "native-platform":
        native_platform()
    elif args.command == "native-paths":
        native_paths()
    elif args.command == "verify-backend":
        verify_backend()
    elif args.command == "pytest":
        return run_pytest(args.junitxml)
    elif args.command == "verify-lab":
        verify_lab()
    elif args.command == "cache-size":
        cache = subprocess.check_output(["uv", "cache", "dir"], text=True).strip()
        subprocess.run(["du", "-sk", ".venv", cache], cwd=ROOT, check=True)
    elif args.command == "require-absent":
        require_absent(args.names)
    elif args.command == "require-importable":
        for name in args.names:
            importlib.import_module(name)
    elif args.command == "native-absent":
        native_absent()
    elif args.command == "sync-backend":
        checked(["uv", "sync", "--frozen", "--only-group", "min-backend", "--python", sys.executable])
    elif args.command == "backend-tests":
        return backend_tests(args.log)
    elif args.command == "audit-imports":
        audit_imports()
    elif args.command == "inbox-target":
        cycle, ref = inbox_target(os.environ.get("DEFAULT_CYCLE", ""), os.environ.get("DEFAULT_REF", ""))
        append(os.environ["GITHUB_OUTPUT"], f"cycle={cycle}\nref={ref}\n")
    elif args.command == "inbox-stage":
        sha = inbox_stage(os.environ["CYCLE"])
        append(os.environ["GITHUB_OUTPUT"], f"sha={sha}\n")
    elif args.command == "follow-main-after":
        follow_main_after()
    elif args.command == "follow-main-check":
        return follow_main_check()
    elif args.command == "audit-loader-references":
        audit_loader_references()
    return 0


def loader_audit_evaluation(plan, cases, mutations, manual, *, probe, coordinator, statistics):
    """Apply Aoi's loader-audit policy to independently planned observations."""
    kinds = ("seeded", "normal", "recurrence", "manual_replay")
    inventory = {
        "cases": coordinator.reconcile_evidence_ids(list(plan["cases"]), [row["id"] for row in cases]),
        "mutation_reports": coordinator.reconcile_evidence_ids(
            list(plan["mutations"]), [row["id"] for row in mutations]),
        "manual_findings": coordinator.reconcile_evidence_ids(
            list(plan["manual_findings"]), [row["id"] for row in manual]),
    }
    for kind in kinds:
        inventory[f"cases:{kind}"] = coordinator.reconcile_evidence_ids(
            [key for key, value in plan["cases"].items() if value == kind],
            [row["id"] for row in cases if row["kind"] == kind])
    if any("flagged" not in row or
           (row["flagged"] is not None and type(row["flagged"]) is not bool) for row in cases):
        raise ValueError("loader observations require boolean or unobserved verdicts")
    by_id = {row["id"]: row for row in cases}
    flags = {key: (by_id[key]["flagged"] if key in by_id
                   and key not in inventory["cases"]["duplicates"]
                   and by_id[key]["kind"] == kind else None)
             for key, kind in plan["cases"].items()}
    metrics = {}
    for name, kind in (("deliberate_detection", "seeded"), ("false_positive", "normal"),
                       ("recurrence_detection", "recurrence")):
        values = [flags[key] for key, value in plan["cases"].items() if value == kind]
        metrics[name] = statistics.observed_proportion(
            sum(value is True for value in values), sum(value is not None for value in values), len(values))

    reports = {row["id"]: row["report"] for row in mutations}
    detected = survived = errors = candidates = selected = verified_reports = 0
    incomplete = []
    for key, context in plan["mutations"].items():
        if key not in reports or key in inventory["mutation_reports"]["duplicates"]:
            incomplete.append(key)
            continue
        report = reports[key]
        # Context belongs to the expected source ID, never to an observed row.
        probe.verify_reference_mutation_receipt(report, context=context)
        verified_reports += 1
        detected += report["detected"]
        survived += report["survived"]
        errors += report["errors"]
        candidates += report["candidate_total"]
        selected += report["selected_count"]
        if (report["baseline"]["accepted"] is not True or report["missing_rules"]
                or not report["all_candidates_selected"] or report["errors"]):
            incomplete.append(key)
    # A missing receipt cannot supply a candidate total. Do not present a
    # received-only rate as a campaign rate or invent the missing counts.
    mutation_stats = statistics.observed_proportion(detected, detected + survived, candidates)
    planned_reports = len(plan["mutations"])
    metrics["mutation_detection"] = {
        "observed": mutation_stats,
        "campaign_rate": (mutation_stats["rate"]
                          if inventory["mutation_reports"]["complete"] and not incomplete else None),
        "report_coverage": statistics.observed_proportion(
            verified_reports, planned_reports, planned_reports),
        "selected": selected, "errors": errors, "unselected": candidates - selected,
    }

    findings = {row["id"]: row for row in manual}
    pending, wrong_links = [], []
    prior_misses = not_run = 0
    for key, replay_id in plan["manual_findings"].items():
        finding = findings.get(key)
        if finding is None or key in inventory["manual_findings"]["duplicates"]:
            pending.append(key)
            continue
        if finding.get("prior_scan") not in ("missed", "not_run"):
            raise ValueError("loader finding requires an explicit prior scan state")
        prior_misses += finding["prior_scan"] == "missed"
        not_run += finding["prior_scan"] == "not_run"
        if finding.get("regression_id") != replay_id:
            wrong_links.append(key)
        if finding.get("regression_id") != replay_id or flags[replay_id] is not True:
            pending.append(key)
    metrics["manual_discoveries"] = {
        "count": len(plan["manual_findings"]), "confirmed_prior_misses": prior_misses,
        "prior_scan_not_run": not_run, "covered": len(plan["manual_findings"]) - len(pending),
        "pending_regressions": pending,
    }
    complete = (all(row["complete"] for row in inventory.values()) and not incomplete
                and not wrong_links and all(value is not None for value in flags.values())
                and mutation_stats["denominator"]
                and all(metrics[name]["denominator"] for name in
                        ("deliberate_detection", "false_positive", "recurrence_detection")))
    passed = (complete and not pending and metrics["false_positive"]["numerator"] == 0
              and mutation_stats["numerator"] == mutation_stats["denominator"]
              and all(metrics[name]["numerator"] == metrics[name]["denominator"] for name in
                      ("deliberate_detection", "recurrence_detection")))
    return {"schema": "aoi-loader-evaluation/2", "complete": bool(complete), "passed": bool(passed),
            "metrics": metrics, "evidence_inventory": inventory,
            "incomplete_mutation_reports": incomplete, "manual_replay_mismatches": wrong_links}


def audit_loader_references():
    """Replay retired Aoi loaders and reject their direct or import-aliased return."""
    import ast
    from copy import deepcopy

    tool = ROOT / ".test-deps/xprobe-import-audit"
    baseline = ROOT / ".test-deps/aoi-loader-baseline"
    provider_commit = "8ce48e0bc651fa0e877150f061ed6f05e1264f3a"
    coordinator_commit = "8f69dbcda08aeeac0a889d024389818f369168c8"
    baseline_commit = "2065eb221d39b9abf6f87eb49dc05ddc9458e82f"
    verify_checkout(tool, provider_commit)
    verify_checkout(baseline, baseline_commit)
    probe = repo_checks.cli.load_vendored("aoi_xprobe_detection", tool / "xprobe.py")
    coordinator_root = ROOT / ".test-deps/nagoyaction-evidence-audit"
    verify_checkout(coordinator_root, coordinator_commit)
    coordinator = repo_checks.cli.load_vendored("aoi_loader_evidence_coordinator",
                                               coordinator_root / "nagoyaction.py")
    statistics_source = ROOT / "sakanalytics/sakanalytics.py"
    statistics = repo_checks.cli.load_vendored("aoi_loader_evidence_statistics", statistics_source)
    sources = ("aoi.py", "scripts/repo_checks.py",
               "research/epsilon-generality/fetch_physical.py")
    options = {"names": ("runpy.run_path",), "resolve_imports": True,
               "argument_patterns": ("cli_args.py", "*/cli_args.py")}
    imports = ("\nimport runpy\nfrom runpy import run_path\n"
               "import runpy as _retired_runpy\n"
               "from runpy import run_path as _retired_run_path\n")
    spellings = ("run_path", "runpy.run_path", "_retired_run_path", "_retired_runpy.run_path")
    normal_sources = (
        ("script-entry", 'import runpy; runpy.run_path("worker.py", run_name="__main__")'),
        ("shadowed-import", 'import runpy\ndef run(runpy):\n    runpy.run_path("vendor/cli_args.py")'),
    )
    current = {rel: (ROOT / rel).read_bytes() for rel in sources}
    # Declare the expected campaign before collecting any observations.
    plan = {"cases": {}, "mutations": {}, "manual_findings": {}}
    for rel in sources:
        plan["cases"].update({f"history:{rel}": "manual_replay", f"clean:{rel}": "normal",
                              f"recurrence:{rel}": "recurrence"})
        plan["cases"].update({f"seed:{rel}:{name}": "seeded" for name in spellings})
        plan["manual_findings"][rel] = f"history:{rel}"
        plan["mutations"][rel] = {
            "source": current[rel].decode("utf-8") + imports + '\napproved_loader("vendor/cli_args.py")\n',
            "replacements": [("approved_loader", name) for name in spellings], "seed": 42, "count": 32}
    plan["cases"].update({name: "normal" for name, _ in normal_sources})

    def scan(source):
        return bool(probe.python_call_references(source, **options))

    cases, manual, mutations, provenance = [], [], [], []
    for rel in sources:
        before, after = (baseline / rel).read_bytes(), current[rel]
        before_text, after_text = before.decode("utf-8"), after.decode("utf-8")
        known = probe.python_call_references(before, **options)
        live = probe.python_call_references(after, **options)
        replay_id = f"history:{rel}"
        cases.extend([
            {"id": replay_id, "kind": "manual_replay", "flagged": bool(known)},
            {"id": f"clean:{rel}", "kind": "normal", "flagged": bool(live)},
        ])
        for spelling in spellings:
            seeded = after_text + imports + f'\n{spelling}("vendor/cli_args.py")\n'
            cases.append({"id": f"seed:{rel}:{spelling}", "kind": "seeded",
                          "flagged": scan(seeded)})
        # Reinsert the actual retired expressions into each current complete source.
        old_calls = {(node.lineno, node.col_offset + 1): ast.get_source_segment(before_text, node)
                     for node in ast.walk(ast.parse(before_text)) if isinstance(node, ast.Call)}
        expressions = [old_calls.get((row["line"], row["column"])) for row in known]
        if not expressions or not all(expressions):
            raise ValueError(f"historical loader expressions unavailable: {rel}")
        restored = after_text + imports + "\n" + "\n".join(expressions) + "\n"
        recurrence = probe.python_call_references(restored, **options)
        cases.append({"id": f"recurrence:{rel}", "kind": "recurrence",
                      "flagged": bool(recurrence)})
        manual.append({"id": rel, "prior_scan": "not_run", "regression_id": replay_id})
        mutations.append({"id": rel, "report": probe.probe_reference_mutations(
            **plan["mutations"][rel], check=lambda text: not scan(text))})
        provenance.append({"path": rel, "before_sha256": hashlib.sha256(before).hexdigest(),
                           "after_sha256": hashlib.sha256(after).hexdigest(),
                           "historical_references": known, "live_references": live,
                           "reintroduced_expressions": expressions, "recurrence_references": recurrence,
                           "recurrence_sha256": hashlib.sha256(restored.encode("utf-8")).hexdigest()})
    for name, source in normal_sources:
        cases.append({"id": name, "kind": "normal", "flagged": scan(source)})
    inventory = probe.discover_call_references(
        ROOT, **options, exclude_dirs=(".git", ".venv", ".test-deps", "__pycache__", "build", "dist",
            "node_modules", "vendor", "blueprobe", "queryu", "nagoyaction",
            "dragowing", "pythdragoras", "sakanalytics"))
    metrics = loader_audit_evaluation(plan, cases, mutations, manual,
        probe=probe, coordinator=coordinator, statistics=statistics)
    # Exercise the actual campaign inventory through its canonical providers.
    observed = {"cases": cases, "mutations": mutations, "manual": manual}
    damaged = {name: deepcopy(observed) for name in (
        "missing-report", "missing-all-reports", "duplicate-report", "unexpected-report", "swapped-reports",
        "missing-case", "reclassified-case", "missing-finding", "wrong-replay",
        "changed-plan-count", "forged-plan-digest",
        "pending-replay", "reordered", "surviving-mutations", "execution-errors", "partial-selection")}
    damaged["missing-report"]["mutations"].pop()
    damaged["missing-all-reports"]["mutations"].clear()
    damaged["duplicate-report"]["mutations"][1] = deepcopy(mutations[0])
    damaged["unexpected-report"]["mutations"][0]["id"] = "undeclared-source.py"
    swapped = damaged["swapped-reports"]["mutations"]
    swapped[0]["report"], swapped[1]["report"] = swapped[1]["report"], swapped[0]["report"]
    swapped[0]["context"] = plan["mutations"][sources[1]]
    swapped[1]["context"] = plan["mutations"][sources[0]]
    damaged["missing-case"]["cases"].pop()
    next(row for row in damaged["reclassified-case"]["cases"] if row["kind"] == "seeded")["kind"] = "normal"
    damaged["missing-finding"]["manual"].pop()
    damaged["wrong-replay"]["manual"][0]["regression_id"] = manual[1]["regression_id"]
    damaged["pending-replay"]["cases"][0]["flagged"] = False
    for rows in damaged["reordered"].values():
        rows.reverse()
    context = plan["mutations"][sources[0]]
    # Every candidate was already selected: raising the declared count leaves
    # the observed rows unchanged, but must invalidate the receipt.
    changed_plan = deepcopy(plan)
    changed_plan["mutations"][sources[0]]["count"] += 1
    damaged["changed-plan-count"]["plan"] = changed_plan
    damaged["forged-plan-digest"]["mutations"][0]["report"]["plan_sha256"] = "0" * 64
    damaged["surviving-mutations"]["mutations"][0]["report"] = probe.probe_reference_mutations(
        **context, check=lambda _: True)
    def broken(value):
        if value != context["source"]:
            raise RuntimeError("no mutation verdict")
        return True
    damaged["execution-errors"]["mutations"][0]["report"] = probe.probe_reference_mutations(
        **context, check=broken)
    partial_plan = deepcopy(plan)
    partial_plan["mutations"][sources[0]]["count"] = 1
    damaged["partial-selection"]["plan"] = partial_plan
    damaged["partial-selection"]["mutations"][0]["report"] = probe.probe_reference_mutations(
        **partial_plan["mutations"][sources[0]], check=lambda text: not scan(text))

    def verdict(observation):
        result = loader_audit_evaluation(observation.get("plan", plan), observation["cases"],
            observation["mutations"], observation["manual"],
            probe=probe, coordinator=coordinator, statistics=statistics)
        return result["complete"], result["passed"]
    trials = probe.run_cases(verdict, [
        {"name": name, "value": rows,
         **({"raises": ValueError} if name in ("swapped-reports", "changed-plan-count", "forged-plan-digest") else
            {"expected": (True, True) if name == "reordered" else
                         (True, False) if name in ("pending-replay", "surviving-mutations") else (False, False)})}
        for name, rows in damaged.items()])

    def rate_verdict(observation):
        result = loader_audit_evaluation(observation.get("plan", plan), observation["cases"],
            observation["mutations"], observation["manual"],
            probe=probe, coordinator=coordinator, statistics=statistics)
        metric = result["metrics"]["mutation_detection"]
        coverage = metric["report_coverage"]
        return (metric["campaign_rate"], metric["observed"]["rate"],
                coverage["numerator"], coverage["total"])

    # Test the numeric representation on the same actual source-bound receipts
    # as the verdict regressions; even 100% observed is not full coverage.
    rate_trials = probe.run_cases(rate_verdict, [
        {"name": name, "value": damaged[name], "expected": expected}
        for name, expected in (
            ("reordered", (1.0, 1.0, 3, 3)),
            ("missing-report", (None, 1.0, 2, 3)),
            ("missing-all-reports", (None, None, 0, 3)),
            ("duplicate-report", (None, 1.0, 1, 3)),
            ("unexpected-report", (None, 1.0, 2, 3)),
            ("execution-errors", (None, 1.0, 3, 3)),
            ("partial-selection", (None, 1.0, 3, 3)),
        )])
    evidence = {"schema": "aoi-loader-detection/1", "provider_commit": provider_commit,
                "baseline_commit": baseline_commit, "commit": checkout_sha(ROOT),
                "coordinator_commit": coordinator_commit,
                "statistics_source": "sakanalytics/sakanalytics.py",
                "statistics_sha256": hashlib.sha256(statistics_source.read_bytes()).hexdigest(),
                "scope": options, "provenance": provenance, "inventory": inventory,
                "cases": cases, "manual_findings": manual, "mutation_reports": mutations,
                "plan": plan, "evaluation": metrics, "inventory_regressions": trials,
                "mutation_rate_regressions": rate_trials}
    output = ROOT / "build/test-results/loader-detection.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(evidence, ensure_ascii=False, sort_keys=True, indent=2)
                      + "\n", encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=True, sort_keys=True))
    if (not inventory["scanned"]
            or any(inventory[key] for key in ("errors", "skipped", "truncated", "references"))
            or not metrics["passed"] or not trials["passed"] or not rate_trials["passed"]):
        raise ValueError("loader reference detection incomplete or failed")


if __name__ == "__main__":
    raise SystemExit(main())
