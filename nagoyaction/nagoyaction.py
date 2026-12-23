"""NagoyAction — 研究を、続けられる仕組みに。

パイプラインを TOML に一度だけ書き、ローカルでも GitHub Actions でも同じコマンドで動かす。
GitHub Actions のワークフローは `python nagoyaction/nagoyaction.py run <pipeline>` を呼ぶだけにする。
データを外に出せない案件では、同じ定義をローカルで実行すればよい。

  doctor <pipeline>  実行前の確認。Python の版、必要なツール（git, uv, gh など）、
                     オフライン実行に必要な成果物の有無。足りないものがあれば終了コード 1
  show <pipeline>    パイプラインの構造（変数・ステップ・コマンド・出力・ネットワーク要求）を表示する
  run <pipeline>     doctor のあと、手順を順に実行する。各手順の結果を受領記録(JSONL)に残す
    --offline        network = true の手順は実行しない（成果物が既にあれば飛ばす。なければ止まる）
    --only / --from / --until  一部の手順だけ実行する
    -v KEY=VALUE     変数をコマンドラインから設定・上書きする
    --dry-run        何を実行するかだけ表示する
    --format json    成功は stdout の JSON。失敗は stderr の nagoyaction-error/1（--json は短い書き方）
    --format toon    📜 同じ文書を TOON で（Ironmate の vendor/ironlib/json_structure.py を使うときだけ読む）

終了コード（--help にも書く）:
  0      成功。doctor の warn は成功。run は選んだ手順がすべて成功
  1      doctor が fail を出した。run は実行しない
  2      使い方、TOML、パイプライン定義、ファイル読み込みの誤り
  その他  run が、失敗した手順自身の終了コードを返す。手順が 2 で終わったときと
          定義の誤り（2）は、stderr の error.code（step か pipeline / usage / toml / io）で区別する

標準ライブラリだけで書く（Python 3.12+、tomllib）。1ファイルをコピーすれば他のリポジトリでも使える。

パイプライン定義:
  name = "..."
  root = "../.."                       # 手順を実行するディレクトリ（定義ファイルからの相対）
  [requires]
  python = "3.12"
  tools = ["git", "uv"]                # 必須
  optional = ["gh"]                    # なくても実行できる（警告のみ）
  [vars]
  years = "2012-2025"                  # 手順の中で {years} として使える
  [[step]]
  name = "fetch"
  run = ["uv", "run", "python", "queryu/queryu.py", "--years", "{years}"]
  network = true                       # 外部にアクセスする手順
  outputs = ["data/observations/x.jsonl"]

failure_policy = "collect" は明示的な依存関係と工程別時間予算を要求する。
全 step に needs（先行 step 名の配列）と timeout_seconds（1..3600）を宣言し、
run --receipt PATH のテキストモードで全工程を実行する。非ゼロ終了でも
独立工程は続行し、依存工程は保留する。タイムアウト・シグナルで子孫停止を
証明できない場合は後続工程を保留する。失敗の終了コードは消さない。
"""

from __future__ import annotations

import argparse, base64, contextlib, copy, datetime as dt, hashlib, importlib.util, io, json, os, posixpath, random, re, secrets
import shutil, signal, stat, subprocess, sys, tarfile, tempfile, time, tomllib, urllib.error, urllib.request, zipfile
from dataclasses import dataclass
from http.client import RemoteDisconnected
from threading import Lock
from types import SimpleNamespace

# 終了コード（sysexits.h の慣習、Aoi Issue #30）。この節では 64 = 使用法エラーのみを使う。
EX_USAGE = 64
from pathlib import Path


class PipelineError(ValueError):
    pass


def load(path: Path) -> dict:
    with Path(path).open("rb") as f:
        p = tomllib.load(f)
    steps = p.get("step", [])
    if not steps:
        raise PipelineError("step が1つもない")
    names = [s.get("name") for s in steps]
    if len(set(names)) != len(names) or not all(names):
        raise PipelineError(f"step の name は必須で一意: {names}")
    for s in steps:
        if not isinstance(s.get("run"), list) or not all(isinstance(a, str) for a in s["run"]):
            raise PipelineError(f"{s['name']}: run は文字列の配列（シェルは使わない）")
    _collect_dependencies(p)
    p["_path"] = Path(path).resolve()
    p["_root"] = (p["_path"].parent / p.get("root", ".")).resolve()
    return p


def _collect_dependencies(p: dict):
    """The explicit collect policy never guesses independence from file names."""
    policy = p.get("failure_policy", "stop")
    if policy not in ("stop", "collect"):
        raise PipelineError("unknown failure_policy")
    if policy == "stop":
        if any("needs" in step or "timeout_seconds" in step for step in p["step"]):
            raise PipelineError("needs and timeout_seconds require failure_policy=collect")
        return None
    dependencies = {}
    for step in p["step"]:
        name = step["name"]
        needs = step.get("needs")
        timeout = step.get("timeout_seconds")
        if (not isinstance(needs, list) or any(not isinstance(dep, str) for dep in needs)
                or len(set(needs)) != len(needs) or any(dep not in dependencies for dep in needs)):
            raise PipelineError(f"{name}: declare unique earlier needs, including [] for independent steps")
        if type(timeout) is not int or not 1 <= timeout <= 3600:
            raise PipelineError(f"{name}: timeout_seconds must be an integer in [1, 3600]")
        dependencies[name] = tuple(needs)
    return dependencies


def _version(tool: str) -> str:
    try:
        out = subprocess.run([tool, "--version"], capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        return "?"
    return (out.stdout or out.stderr).strip().splitlines()[0] if (out.stdout or out.stderr).strip() else "?"


def doctor(p: dict, *, offline: bool = False, which=shutil.which) -> list[dict]:
    """確認結果の一覧。level は ok / warn / fail。"""
    req = p.get("requires", {})
    checks = []
    need = tuple(int(x) for x in str(req.get("python", "3.12")).split("."))
    have = sys.version_info[: len(need)]
    checks.append({"check": "python", "level": "ok" if have >= need else "fail",
                   "detail": f"{sys.version.split()[0]} (requires >= {'.'.join(map(str, need))})"})
    for tool in req.get("tools", []):
        path = which(tool)
        checks.append({"check": tool, "level": "ok" if path else "fail",
                       "detail": _version(tool) if path else "見つからない（インストールが必要）"})
    for tool in req.get("optional", []):
        path = which(tool)
        checks.append({"check": tool, "level": "ok" if path else "warn",
                       "detail": _version(tool) if path else "見つからない（なくても実行できる）"})
    if offline:
        for s in p["step"]:
            if s.get("network"):
                missing = [o for o in s.get("outputs", []) if not (p["_root"] / o).exists()]
                checks.append({"check": f"offline:{s['name']}", "level": "fail" if missing else "ok",
                               "detail": f"成果物がない: {missing}" if missing else "成果物あり（取得を飛ばす）"})
    return checks


def _expand(argv: list[str], vars_: dict) -> list[str]:
    try:
        return [a.format(**vars_) for a in argv]
    except KeyError as e:
        raise PipelineError(f"未定義の変数: {e}") from None


def _parse_override_vars(var_list: list[str] | None) -> dict[str, str]:
    res = {}
    if not var_list:
        return res
    for item in var_list:
        if "=" not in item:
            raise PipelineError(f"変数指定の形式が不正: {item} (KEY=VALUE の形式で指定)")
        k, v = item.split("=", 1)
        k = k.strip()
        if not k:
            raise PipelineError(f"変数名が空: {item}")
        res[k] = v
    return res


def _select(steps, only=None, start=None, until=None):
    names = [s["name"] for s in steps]
    for n in [*(only or []), *([start] if start else []), *([until] if until else [])]:
        if n not in names:
            raise PipelineError(f"そんな step はない: {n}（{names}）")
    if only:
        return [s for s in steps if s["name"] in only]
    s_idx = names.index(start) if start else 0
    e_idx = names.index(until) + 1 if until else len(steps)
    if s_idx >= e_idx:
        raise PipelineError(f"--from ({start}) は --until ({until}) より前でなければならない")
    return steps[s_idx:e_idx]


def run(p: dict, *, offline=False, only=None, start=None, until=None, var_overrides=None,
        dry_run=False, receipt: Path | None = None, runner=subprocess.run,
        quiet: bool = False, records: list | None = None,
        ledger: Path | None = None, ledger_retry=None) -> int:
    vars_ = {k: str(v) for k, v in p.get("vars", {}).items()}
    if var_overrides:
        vars_.update(var_overrides)
    dependencies = _collect_dependencies(p)
    if ledger is not None:
        if receipt is not None or dependencies is None:
            raise PipelineError("--ledger requires collect and replaces --receipt")
        receipt = ledger
    elif ledger_retry is not None:
        raise PipelineError("ledger retry requires a ledger")
    if dependencies is not None and (offline or only is not None or start is not None or until is not None):
        raise PipelineError("collect requires a full run with explicit dependency evidence")
    if dependencies is not None and (receipt is None or quiet):
        raise PipelineError("collect requires --receipt and text mode (child logs remain streamed)")
    selected = _select(p["step"], only, start, until)
    # Validate all command expansions before the first side effect in collect mode.
    commands = [_expand(s["run"], vars_) for s in selected] if dependencies is not None else None
    outcomes = {}
    run_id = secrets.token_hex(16) if dependencies is not None else None
    if ledger is not None:
        declaration = json.loads(show(p, var_overrides=var_overrides, json_output=True))
        _begin_ledger_attempt(ledger, declaration, run_id, ledger_retry)

    def append_receipt(entry):
        if ledger is not None:
            _append_ledger_bytes(ledger, _ledger_line(entry))
        elif receipt is not None:
            _append(receipt, entry)

    first_failure = 0
    unsafe_boundary = None
    for index, s in enumerate(selected):
        argv = commands[index] if commands is not None else _expand(s["run"], vars_)
        entry = {"pipeline": p.get("name"), "step": s["name"], "argv": argv,
                 "started": dt.datetime.now(dt.UTC).isoformat(timespec="seconds")}
        if dependencies is not None:
            entry.update(run_id=run_id, sequence=index + 1, needs=list(dependencies[s["name"]]),
                         timeout_seconds=s["timeout_seconds"], failure_policy="collect")
        blocked = ([name for name in dependencies[s["name"]] if outcomes.get(name) != "completed"]
                   if dependencies is not None else [])
        if dependencies is not None and unsafe_boundary is not None:
            blocked = list(dict.fromkeys([*blocked, unsafe_boundary]))
        if dependencies is not None and blocked and not dry_run:
            entry.update(skipped=True, reason="blocked: prerequisite or process termination unverified",
                         status="blocked", blocked_by=blocked)
            outcomes[s["name"]] = "blocked"
            if not quiet:
                print(f"[blocked] {s['name']}: {', '.join(blocked)}")
        elif offline and s.get("network"):
            entry.update(skipped=True, reason="offline: network step")
            if not quiet:
                print(f"[skip] {s['name']}（オフライン。取得済みの成果物を使う）")
        elif dry_run:
            entry.update(skipped=True, reason="dry-run")
            if dependencies is not None:
                entry["status"] = "not_run"
            if not quiet:
                print(f"[dry-run] {s['name']}: {' '.join(argv)}")
        else:
            if not quiet:
                print(f"[run] {s['name']}: {' '.join(argv)}", flush=True)
            if dependencies is None:
                rc = runner(argv, cwd=p["_root"], check=False).returncode
                entry.update(returncode=rc, ended=dt.datetime.now(dt.UTC).isoformat(timespec="seconds"))
            else:
                # Preserve a start record before entering the child process.
                # An abrupt runner shutdown leaves a visible unmatched boundary.
                started = time.monotonic()
                append_receipt({**entry, "status": "started"})
                try:
                    rc = runner(argv, cwd=p["_root"], check=False,
                                timeout=s["timeout_seconds"]).returncode
                    entry["returncode"] = rc
                    if rc < 0:
                        entry["failure_kind"] = "signal"
                        unsafe_boundary = s["name"]
                except subprocess.TimeoutExpired:
                    rc = 124
                    entry["failure_kind"] = "timeout"
                    # subprocess.run guarantees a direct-child wait, not that
                    # every descendant terminated. Do not launch more commands.
                    unsafe_boundary = s["name"]
                except (FileNotFoundError, PermissionError) as error:
                    rc = 127 if isinstance(error, FileNotFoundError) else 126
                    entry.update(failure_kind="launch_error", exception_type=type(error).__name__)
                except (OSError, subprocess.SubprocessError) as error:
                    # An arbitrary process-control error does not establish
                    # that the child or its descendants have stopped.
                    rc = 125
                    unsafe_boundary = s["name"]
                    entry.update(failure_kind="process_control_error", exception_type=type(error).__name__)
                entry.update(status="completed" if rc == 0 else "failed",
                             effective_exit_code=rc,
                             elapsed_ms=int((time.monotonic() - started) * 1000),
                             ended=dt.datetime.now(dt.UTC).isoformat(timespec="seconds"))
                if rc and "failure_kind" not in entry:
                    entry["failure_kind"] = "nonzero_exit"
                outcomes[s["name"]] = entry["status"]
            if records is not None:
                records.append(entry)
            append_receipt(entry)
            if rc != 0:
                if not quiet:
                    print(f"[fail] {s['name']} (exit {rc})", file=sys.stderr)
                if dependencies is None:
                    return rc
                first_failure = first_failure or rc
            continue
        if records is not None:
            records.append(entry)
        append_receipt(entry)
    return first_failure


def _append(path: Path, entry: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def show(p: dict, *, var_overrides=None, json_output: bool = False) -> str:
    """パイプラインの構造（変数・ステップ・コマンド・出力・ネットワーク要求）を表示形式で返す。"""
    vars_ = {k: str(v) for k, v in p.get("vars", {}).items()}
    if var_overrides:
        vars_.update(var_overrides)
    req = p.get("requires", {})
    dependencies = _collect_dependencies(p)
    steps_data = []
    for s in p.get("step", []):
        expanded = _expand(s["run"], vars_)
        steps_data.append({
            "name": s["name"],
            "network": bool(s.get("network")),
            "run": s["run"],
            "expanded_run": expanded,
            "outputs": s.get("outputs", []),
        })
        if dependencies is not None:
            steps_data[-1].update(needs=list(dependencies[s["name"]]),
                                  timeout_seconds=s["timeout_seconds"])

    data = {
        "schema": "nagoyaction-pipeline/1",
        "name": p.get("name", ""),
        "root": str(p["_root"]),
        "requires": {
            "python": req.get("python", "3.12"),
            "tools": req.get("tools", []),
            "optional": req.get("optional", []),
        },
        "vars": vars_,
        "steps": steps_data,
    }

    if dependencies is not None:
        data["failure_policy"] = "collect"
    if json_output:
        return _doc_text(data, json_output, indent=2)

    lines = [
        f"Pipeline: {data['name']}",
        f"Root: {data['root']}",
        "Requires:",
        f"  Python: >= {data['requires']['python']}",
        f"  Tools: {', '.join(data['requires']['tools']) or 'なし'}",
        f"  Optional: {', '.join(data['requires']['optional']) or 'なし'}",
    ]

    if vars_:
        lines.append("Vars:")
        for k, v in vars_.items():
            lines.append(f"  {k} = {v}")
    else:
        lines.append("Vars: なし")

    lines.append(f"Steps ({len(steps_data)}):")
    for idx, s in enumerate(steps_data, 1):
        net_tag = " (network)" if s["network"] else ""
        cmd_str = " ".join(s["expanded_run"])
        lines.append(f"  {idx}. [{s['name']}]" + net_tag)
        lines.append(f"     command: {cmd_str}")
        if s["outputs"]:
            lines.append(f"     outputs: {', '.join(s['outputs'])}")
        if dependencies is not None:
            lines.append(f"     needs: {s['needs']} | timeout: {s['timeout_seconds']}s")

    return "\n".join(lines)


# Pipeline identity, receipts and verified replay (provider callbacks; no optional imports).

def pipeline_step_ids(plan):
    """Stable step IDs within one caller-verified pipeline."""

    if plan.get("schema") != "nagoyaction-pipeline/1":
        raise ValueError("expected nagoyaction-pipeline/1")
    if plan.get("failure_policy") == "collect":
        raise ValueError("serial diagram/checkpoint projection cannot verify collect dependencies")
    steps = plan["steps"]
    if not isinstance(steps, list) or not 1 <= len(steps) <= 64:
        raise ValueError("diagram supports 1..64 declared steps; partition explicitly")
    names = [s["name"] for s in steps]
    if any(not isinstance(n, str) or not n.strip() for n in names) or len(set(names)) != len(names):
        raise ValueError("step names must be unique")
    return {name: "step-" + hashlib.sha256(name.encode("utf-8")).hexdigest() for name in names}


def _pipeline_receipt_step(plan, record, steps):
    if not isinstance(record, dict):
        raise ValueError("expected a step receipt")
    name = record.get("step")
    if not isinstance(name, str) or not name:
        raise ValueError("missing step name")
    recorded_name = record.get("pipeline")
    if recorded_name != plan["name"] and not (recorded_name is None and plan["name"] == ""):
        raise ValueError("receipt belongs to another pipeline")
    if name in steps and record.get("argv") != steps[name]["expanded_run"]:
        raise ValueError("receipt command differs from declared command")
    return name


def _pipeline_receipt_status(record):
    """Classify exactly one terminal receipt state; contradictory fields fail."""
    if record.get("restored") is True and "returncode" not in record and "skipped" not in record:
        return "restored"
    if record.get("skipped") is True and "returncode" not in record and "restored" not in record:
        return "skipped"
    if type(record.get("returncode")) is int and "skipped" not in record and "restored" not in record:
        return "completed" if record["returncode"] == 0 else "failed"
    raise ValueError("invalid step receipt")


def pipeline_execution_conformance(plan, records, *, graph_factory, compare,
                                   verified_restorations=()):
    """Project actual serial run receipts onto the same IDs used by the diagram.

    ONTO owns dependency validation. This adapter uses the order of NagoyAction's
    serial run(), not a guessed dependency graph for parallel executors. The
    caller owns run provenance and verification of restoration evidence.
    """
    ids = pipeline_step_ids(plan)
    steps = {step["name"]: step for step in plan["steps"]}
    graph = graph_factory()
    previous = None
    for identity in ids.values():
        graph.add(identity, "Step")
        if previous is not None:
            graph.link(identity, "depends", previous)
        previous = identity
    observations = []
    for record in records:
        name = _pipeline_receipt_step(plan, record, steps)
        identity = ids.get(name, "unexpected:" + name)
        status = _pipeline_receipt_status(record)
        observations.append({"id": identity, "status": status})
    return {**compare(graph, observations, step_type="Step",
                      dependency_predicate="depends",
                      verified_restorations=verified_restorations),
            "observations": observations}


def checkpoint_input_identity(plan, name, *, ghi, paths, runtime_sha256,
                              contract_sha256, max_input_bytes=64 * 1024 * 1024):
    """Observe explicit regular Git files and a caller-verified replay contract.

    GHI owns committed object identity and blob hashing. This is limited to
    the first local step; later-step prerequisite state is not established.
    The trusted caller independently verifies the full dependency closure,
    runtime and contract digests and captures this evidence at execution.
    """
    ids = pipeline_step_ids(plan)
    if name != next(iter(ids)) or plan["steps"][0]["network"]:
        raise ValueError("checkpoint identity requires the first local step")
    if any(not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None
           for value in (runtime_sha256, contract_sha256)):
        raise ValueError("checkpoint requires runtime and contract digests")
    if type(max_input_bytes) is not int or max_input_bytes < 1:
        raise ValueError("invalid checkpoint input byte budget")
    root = Path(plan["root"]).resolve(strict=True)
    scope = ghi.git_scope_identity(root, paths=paths)
    if scope.get("schema") != "git-scope/1":
        raise ValueError("unexpected Git scope schema")
    remaining = max_input_bytes
    for entry in scope["entries"]:
        if (entry["mode"] not in ("100644", "100755") or entry["kind"] != "blob"
                or re.fullmatch(r"[0-9a-f]{40}", entry["oid"]) is None):
            raise ValueError("checkpoint requires explicit regular SHA-1 Git files")
        path = root
        for part in entry["path"].split("/"):
            path /= part
            if path.is_symlink():
                raise ValueError("symlink in checkpoint input path")
        info = path.stat()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("checkpoint input is not a regular file")
        mode = "100755" if info.st_mode & stat.S_IXUSR else "100644"
        if mode != entry["mode"]:
            raise ValueError("checkpoint worktree mode differs from committed input")
        if info.st_size > remaining:
            raise ValueError("checkpoint input byte budget exceeded")
        with path.open("rb") as stream:
            data = stream.read(remaining + 1)
        if len(data) > remaining:
            raise ValueError("checkpoint input byte budget exceeded")
        remaining -= len(data)
        if ghi.git_blob_sha(data) != entry["oid"]:
            raise ValueError("checkpoint worktree bytes differ from committed input")
    return {"schema": "nagoyaction-checkpoint-input/1",
            "commit_sha": scope["commit_sha"], "root_tree_sha": scope["root_tree_sha"],
            "identity": {"step": name, "scope_sha256": scope["scope_sha256"],
                         "entries": copy.deepcopy(scope["entries"]),
                         "plan": copy.deepcopy({k: v for k, v in plan.items() if k != "root"}),
                         "runtime_sha256": runtime_sha256, "contract_sha256": contract_sha256}}


def restore_checkpoint(plan, baseline_record, *, cache, expected, baseline_identity,
                       ghi, paths, runtime_sha256, contract_sha256):
    """Restore one declared local output into a trusted private replay directory.

    Only a caller-verified successful baseline receipt and an independently
    recorded key/digest/size may be used. The caller must independently capture
    baseline_identity at baseline execution and verify run provenance, full
    dependency closure, runtime/contract digests and complete output state.
    Re-observe current committed inputs and actual bytes before any restore.
    No network steps, undeclared outputs, overwrite, or implicit fallback.
    Return the restoration receipt and its shared step ID after publication.
    """
    ids = pipeline_step_ids(plan)
    steps = {step["name"]: step for step in plan["steps"]}
    name = _pipeline_receipt_step(plan, baseline_record, steps)
    if (name not in steps or type(baseline_record.get("returncode")) is not int
            or baseline_record["returncode"] != 0 or "skipped" in baseline_record
            or "restored" in baseline_record):
        raise ValueError("checkpoint requires a successful baseline step")
    step = steps[name]
    outputs = step["outputs"]
    if step["network"] or not isinstance(outputs, list) or len(outputs) != 1:
        raise ValueError("checkpoint requires one declared local output")
    output = outputs[0]
    if (not isinstance(output, str) or output in ("", ".", "..")
            or any(c in output for c in ("/", "\\", ":", "\x00"))):
        raise ValueError("checkpoint output must be a direct filename")
    if not isinstance(expected, dict) or set(expected) != {"key", "sha256", "size"}:
        raise ValueError("checkpoint requires independent key, sha256 and size")
    workspace = Path(plan["root"]).resolve(strict=True)
    if not workspace.is_dir():
        raise ValueError("checkpoint workspace must be a directory")
    target = workspace / output
    if os.path.lexists(target):
        raise FileExistsError(target)
    if (not isinstance(baseline_identity, dict)
            or baseline_identity.get("schema") != "nagoyaction-checkpoint-input/1"
            or any(not isinstance(baseline_identity.get(key), str)
                   or re.fullmatch(r"[0-9a-f]{40}", baseline_identity[key]) is None
                   for key in ("commit_sha", "root_tree_sha"))):
        raise ValueError("checkpoint requires independent baseline input evidence")
    current = checkpoint_input_identity(plan, name, ghi=ghi, paths=paths,
                                        runtime_sha256=runtime_sha256,
                                        contract_sha256=contract_sha256)
    if baseline_identity.get("identity") != current["identity"]:
        raise ValueError("checkpoint input identity differs from baseline")
    data = cache.restore_verified(expected["key"], sha256=expected["sha256"],
                                  size=expected["size"])
    # All bytes are verified before publication. Exclusive link refuses races
    # with existing paths. The private staging directory is always cleaned up.
    with tempfile.TemporaryDirectory(prefix=".checkpoint-", dir=workspace) as staging:
        staged = Path(staging) / "output"
        staged.write_bytes(data)
        os.link(staged, target)
    return ({"pipeline": baseline_record["pipeline"], "step": name,
             "argv": list(baseline_record["argv"]), "restored": True,
             "checkpoint_sha256": expected["sha256"], "checkpoint_size": expected["size"],
             "baseline_commit_sha": baseline_identity["commit_sha"],
             "replay_commit_sha": current["commit_sha"],
             "scope_sha256": current["identity"]["scope_sha256"]},
            ids[name])


def workflow_cache_plan(reference, observed, *, dependency_order):
    """Conservative reuse candidates for explicitly resolved job instances.

    Each inventory maps a job instance ID to exactly {needs, input_sha256,
    cacheable}. The caller verifies the complete input/runtime/command/dependency
    contract and resolves matrix/conditional jobs and their actual dependencies.
    None means unavailable evidence. cacheable=False is required for jobs whose
    side effects or complete outputs cannot be replayed. The ONTO dependency
    order provider validates the DAG. No jobs are executed, restored or passed.
    Even a candidate requires independently verified successful output evidence
    and the actual restoration/consumer contract before it may satisfy a job.
    """
    def normalize(inventory):
        if not isinstance(inventory, dict):
            raise ValueError("expected a job inventory")
        result = {}
        for name, spec in inventory.items():
            if not isinstance(name, str) or not name.strip():
                raise ValueError("invalid job instance ID")
            if not isinstance(spec, dict) or set(spec) != {"needs", "input_sha256", "cacheable"}:
                raise ValueError("expected needs, input_sha256 and cacheable")
            needs = spec["needs"]
            if (not isinstance(needs, list)
                    or any(not isinstance(dep, str) or dep not in inventory for dep in needs)
                    or len(needs) != len(set(needs))):
                raise ValueError("invalid job prerequisites")
            digest = spec["input_sha256"]
            if digest is not None and (not isinstance(digest, str)
                                       or re.fullmatch(r"[0-9a-f]{64}", digest) is None):
                raise ValueError("expected a SHA-256 input identity or None")
            if type(spec["cacheable"]) is not bool:
                raise ValueError("cacheable must be a bool")
            result[name] = {"needs": sorted(needs), "input_sha256": digest,
                            "cacheable": spec["cacheable"]}
        order = dependency_order({name: spec["needs"] for name, spec in result.items()})
        return result, order

    before, _ = normalize(reference)
    after, order = normalize(observed)
    execute = set()
    jobs = {}
    for name in order:
        current = after[name]
        previous = before.get(name)
        reasons = []
        if not current["cacheable"]:
            reasons.append("not_cacheable")
        if current["input_sha256"] is None:
            reasons.append("unknown_input")
        if previous is None:
            reasons.append("new_job")
        else:
            if not previous["cacheable"]:
                reasons.append("baseline_not_cacheable")
            if previous["input_sha256"] is None:
                reasons.append("unknown_baseline_input")
            if current["input_sha256"] != previous["input_sha256"]:
                reasons.append("input_changed")
            if current["needs"] != previous["needs"]:
                reasons.append("dependencies_changed")
        upstream = sorted(set(current["needs"]) & execute)
        if upstream:
            reasons.append("prerequisite_requires_execution")
        if reasons:
            execute.add(name)
        jobs[name] = {"decision": "execute" if reasons else "reuse_candidate",
                      "reasons": reasons, "upstream_execute": upstream}
    return {"schema": "nagoyaction-workflow-cache-plan/1",
            "order": list(order), "jobs": jobs,
            "execute": [name for name in order if name in execute],
            "reuse_candidates": [name for name in order if name not in execute],
            "removed": sorted(before.keys() - after.keys())}


def workflow_cache_replay(reference, observed, *, baseline_receipts, cache, run_job,
                          dependency_order, graph_factory, compare, execute_dependencies, workers=4,
                          max_output_bytes=16 * 1024 * 1024):
    """Replay an explicit local DAG of single byte-output jobs using verified evidence.

    The caller supplies the canonical bounded executor from nagoyalib.parallel.
    The trusted caller establishes complete job identities, actual dependencies
    and successful baseline receipts independently of the cache. run_job(id,
    inputs) executes the job and returns its complete bytes, or raises on
    failure. The caller guarantees isolation, output completeness, determinism,
    runtime identity and side-effect policy. Not an Actions runner or sandbox.

    Return (report, outputs). Populate CCCC separately from successful cold
    output bytes and retain receipts independently. Missing evidence/CCZ
    executes normally and forces dependents to execute. Inconsistent evidence
    or corruption fails and blocks dependents. Restored jobs keep the original
    execution receipt. The per-output byte limit is not an aggregate RSS limit.
    """
    if not isinstance(baseline_receipts, dict) or not callable(run_job):
        raise ValueError("expected baseline receipts and a job callback")
    if type(max_output_bytes) is not int or max_output_bytes < 1:
        raise ValueError("invalid output byte limit")
    reference, observed = copy.deepcopy(reference), copy.deepcopy(observed)
    baseline_receipts = copy.deepcopy(baseline_receipts)
    plan = workflow_cache_plan(reference, observed, dependency_order=dependency_order)
    if not observed:
        raise ValueError("replay requires at least one job")
    dependencies = {name: sorted(observed[name]["needs"]) for name in plan["order"]}
    graph = graph_factory()
    for name, needs in dependencies.items():
        graph.add(name, "Step")
        for dep in needs:
            graph.link(name, "depends", dep)
    graph.validate()

    outputs, states, observations, restored = {}, {}, [], []
    lock = Lock()

    def finish(name, row, data=None):
        with lock:
            states[name] = row["status"]
            if data is not None:
                outputs[name] = data
            status = row["status"]
            if status == "restored":
                restored.append(name)
            observations.append({"id": name, "status": (
                "skipped" if status == "blocked" else "failed" if status == "error" else status)})
        return row

    def work(name):
        with lock:
            inputs = {dep: outputs[dep] for dep in dependencies[name]}
            upstream_executed = any(states[dep] != "restored" for dep in dependencies[name])
        prereq_sha = {dep: hashlib.sha256(data).hexdigest() for dep, data in inputs.items()}
        identity = observed[name]["input_sha256"]
        reason = "planned_execution"
        if plan["jobs"][name]["decision"] == "reuse_candidate":
            if upstream_executed:
                reason = "prerequisite_executed"
            elif name not in baseline_receipts:
                reason = "missing_receipt"
            else:
                receipt = baseline_receipts[name]
                if (not isinstance(receipt, dict)
                        or set(receipt) != {"job", "status", "input_sha256",
                                           "prerequisite_sha256", "key", "sha256", "size"}
                        or receipt["job"] != name or receipt["status"] != "completed"
                        or receipt["input_sha256"] != identity
                        or receipt["prerequisite_sha256"] != prereq_sha
                        or not isinstance(receipt["sha256"], str)
                        or re.fullmatch(r"[0-9a-f]{64}", receipt["sha256"]) is None
                        or receipt["key"] != receipt["sha256"]
                        or type(receipt["size"]) is not int
                        or not 0 <= receipt["size"] <= max_output_bytes):
                    raise ValueError("invalid independent baseline output receipt")
                try:
                    data = cache.restore_verified(receipt["key"], sha256=receipt["sha256"],
                                                  size=receipt["size"])
                except KeyError:
                    reason = "missing_cache"
                else:
                    return finish(name, {"status": "restored", "reason": "verified_cache",
                                         "receipt": receipt}, data)
        data = run_job(name, inputs)
        if type(data) is not bytes or len(data) > max_output_bytes:
            raise ValueError("job must return bounded complete bytes")
        digest = hashlib.sha256(data).hexdigest()
        receipt = {"job": name, "status": "completed", "input_sha256": identity,
                   "prerequisite_sha256": prereq_sha,
                   "key": digest, "sha256": digest, "size": len(data)}
        return finish(name, {"status": "completed", "reason": reason,
                             "receipt": receipt}, data)

    jobs = execute_dependencies(
        dependencies, work, workers=workers,
        accepts=lambda row: row["status"] in ("completed", "restored"),
        on_blocked=lambda name, blockers: finish(
            name, {"status": "blocked", "blocked_by": sorted(blockers)}),
        on_error=lambda name, error: finish(
            name, {"status": "error", "error_type": type(error).__name__}))
    conformance = compare(graph, observations, step_type="Step",
                          dependency_predicate="depends", verified_restorations=restored)
    return ({"schema": "nagoyaction-workflow-cache-replay/1", "plan": plan,
             "jobs": jobs, "observations": observations,
             "verified_restorations": sorted(restored), "conformance": conformance},
            outputs)


def pipeline_diagram_data(plan, *, records=None):
    """Project actual show/run data for ascii_artist without executing or rendering.

    The caller verifies single-run provenance. Do not disclose arguments, paths,
    variables or raw output; missing receipts are not proof of nonexecution.
    """
    identities = pipeline_step_ids(plan)
    steps = plan["steps"]
    names = list(identities)
    by_name = {}
    positions = {name: i for i, name in enumerate(names)}
    by_step = {step["name"]: step for step in steps}
    last, failed = -1, False
    if records is not None:
        for record in records:
            if not isinstance(record, dict) or "pipeline" not in record:
                raise ValueError("expected a step receipt")
            name = _pipeline_receipt_step(plan, record, by_step)
            if name not in positions or positions[name] <= last or failed:
                raise ValueError("receipt does not match an ordered single-run plan")
            state = _pipeline_receipt_status(record)
            if state == "skipped":
                reason = record.get("reason")
                if reason not in ("offline: network step", "dry-run"):
                    raise ValueError("unknown skip reason")
                status, tone = "skipped: " + reason, "neutral"
            elif state in ("completed", "failed"):
                rc = record["returncode"]
                failed = rc != 0
                status, tone = f"exit {rc}", "danger" if failed else "success"
            else:
                raise ValueError("invalid step receipt")
            last = positions[name]
            by_name[name] = status, tone
    nodes, edges = [], []
    for i, step in enumerate(steps, 1):
        name = step["name"]
        status, tone = by_name.get(name, ("宣言のみ" if records is None else "実行証跡なし", "neutral"))
        network = "network" if step["network"] else "local"
        note = f"{network} | 成果物宣言 {len(step['outputs'])} | {status}"
        nodes.append({"id": identities[name], "label": name, "note": note, "tone": tone,
                      "step": i})
        if i > 1:
            edges.append({"source": identities[names[i - 2]], "target": identities[name],
                          "label": "宣言順"})
    return {"title": "パイプラインの宣言と証跡", "layout": "cards",
            "appearance": "tinted", "nodes": nodes, "edges": edges,
            "rows": [[n["id"]] for n in nodes],
            "caption": "矢印は宣言順。証跡なしは未実行の証明ではない。実行の同一性は呼出側で検証する。"}


# CI energy estimate. Hosted runners expose no power meter, so every joule
# below is an estimate, never a measurement. This block is the only place
# holding the vCPU table, the per-vCPU watt coefficient and their sources.
#
# vCPU per workflow label: GitHub Docs, "GitHub-hosted runners reference",
# table "Standard GitHub-hosted runners for public repositories"
# (https://docs.github.com/en/actions/reference/runners/github-hosted-runners).
# Public-repository figures; the same labels get 2 CPUs (ubuntu-slim 1) in
# private repositories. Only the Linux x64 labels are listed; an unlisted
# label is refused rather than guessed.
CI_ENERGY_RUNNER_VCPUS = {"ubuntu-slim": 1, "ubuntu-latest": 4, "ubuntu-22.04": 4,
                          "ubuntu-24.04": 4, "ubuntu-26.04": 4}
# Watts per vCPU at full utilization: Cloud Carbon Footprint methodology,
# "Energy Estimate (Watt-Hours)" > Compute, provider "Average/Median Max Watts"
# derived from the SPECpower database
# (https://www.cloudcarbonfootprint.org/docs/methodology/).
CI_ENERGY_MAX_WATTS_PER_VCPU_BY_CLOUD = {"aws": 3.5, "azure": 3.76, "gcp": 4.26}
# The same GitHub Docs page says eligible Linux runners use a multi-cloud
# compute pool, so the host cloud of a job is unknown: take the largest
# provider figure, making each estimate an upper bound for its time basis.
CI_ENERGY_WATTS_PER_VCPU = max(CI_ENERGY_MAX_WATTS_PER_VCPU_BY_CLOUD.values())
# Default for ci_energy_rise_exceeds: a policy choice for issue filing, not a
# published figure. Callers pass threshold_percent to use another value.
CI_ENERGY_RISE_THRESHOLD_PERCENT = 20


def ci_energy_estimate(runner_label, *, cpu_seconds=None, wall_seconds=None, measured_vcpus=None) -> dict:
    """Estimate the joules of one CI ledger row from its time and runner label.

    With cpu_seconds (preferred) the basis is "cpu": joules = cpu_seconds x
    CI_ENERGY_WATTS_PER_VCPU. CPU time is already summed over cores
    (core-seconds), so the vCPU count is not multiplied in again. Otherwise the
    basis is "wall": joules = wall_seconds x vCPUs of the label x
    CI_ENERGY_WATTS_PER_VCPU, treating every vCPU as busy for the whole time.
    Values are unrounded floats in joules. Totals of different bases are not
    comparable; compare like with like.

    The vCPU count is the caller's measured_vcpus (a positive int observed on
    the executing runner, e.g. by the pinned yourself.py) with vcpus_source
    "measured"; without it the label's CI_ENERGY_RUNNER_VCPUS entry is used
    and vcpus_source is "table". The label must be in the table either way.
    """
    import math

    if runner_label not in CI_ENERGY_RUNNER_VCPUS:
        raise ValueError(f"unknown runner label {runner_label!r}")
    basis, seconds = ("cpu", cpu_seconds) if cpu_seconds is not None else ("wall", wall_seconds)
    if (type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0):
        raise ValueError("CI energy needs finite nonnegative cpu_seconds or wall_seconds")
    if measured_vcpus is None:
        vcpus, source = CI_ENERGY_RUNNER_VCPUS[runner_label], "table"
    elif type(measured_vcpus) is int and measured_vcpus >= 1:
        vcpus, source = measured_vcpus, "measured"
    else:
        raise ValueError("measured_vcpus must be a positive integer")
    cores = 1 if basis == "cpu" else vcpus
    return {"estimated_joules": seconds * cores * CI_ENERGY_WATTS_PER_VCPU,
            "energy_time_basis": basis, "runner_label": runner_label,
            "vcpus": vcpus, "vcpus_source": source}


def ci_energy_rise_exceeds(previous_joules, current_joules, *,
                           threshold_percent=CI_ENERGY_RISE_THRESHOLD_PERCENT) -> dict:
    """Report whether energy rose from the previous to the current period by
    more than threshold_percent.

    Both totals are joules of the same time basis and scope. The comparison is
    exact (fractions of the given floats); rise_percent is None when the
    previous period is zero and the current one is not (an unbounded rise,
    which exceeds any threshold). Returns {"exceeded", "rise_percent",
    "threshold_percent"}.
    """
    import math
    from fractions import Fraction

    for label, value in (("previous_joules", previous_joules), ("current_joules", current_joules),
                         ("threshold_percent", threshold_percent)):
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"{label} must be finite and nonnegative")
    previous, current = Fraction(previous_joules), Fraction(current_joules)
    if previous == 0:
        rise = None if current else Fraction(0)
    else:
        rise = (current - previous) * 100 / previous
    exceeded = current > 0 if rise is None else rise > Fraction(threshold_percent)
    return {"exceeded": exceeded, "rise_percent": None if rise is None else float(rise),
            "threshold_percent": threshold_percent}


def pipeline_xray(jobs: dict[str, dict], *, graph_factory, critical_path, receipt_run=None,
                  run_started_s=None, run_finished_s=None) -> dict:
    """Analyze a resolved DAG and optional single-run timing evidence.

    duration_s is a model weight, not evidence of execution. Missing weights
    stay None; incomplete models cannot establish global slack or critical paths.
    Supply ONTO's Graph and critical_path as explicit providers; ONTO owns CPM.
    Optional receipt_run is one plan-matched Err-o-RoadRunner observation; its sequence
    numbers (as strings) must be the job IDs. The caller verifies provenance,
    attempt identity, boundary scope and a common clock for all *_s timestamps.
    Optional per-job runner (a CI_ENERGY_RUNNER_VCPUS label) and cpu_s add an
    estimated_joules / energy_time_basis / vcpus / vcpus_source group via
    ci_energy_estimate (vcpus_source is always "table" here); without a runner
    or any time evidence all four stay None.
    """
    import math
    from graphlib import CycleError

    def seconds(raw, label):
        if raw is None:
            return None
        if type(raw) not in (int, float):
            raise ValueError(f"{label} must be finite and nonnegative")
        try:
            value = float(raw)
        except OverflowError as error:
            raise ValueError(f"{label} must be finite and nonnegative") from error
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{label} must be finite and nonnegative")
        return value

    if not isinstance(jobs, dict) or not jobs:
        raise ValueError("jobs must be a non-empty dict")

    needs_map, dur_map = {}, {}
    for name, spec in jobs.items():
        if not isinstance(name, str) or not name or not isinstance(spec, dict):
            raise ValueError(f"invalid job spec for {name!r}")
        needs = spec.get("needs", [])
        if not isinstance(needs, list) or any(not isinstance(n, str) or n not in jobs for n in needs):
            raise ValueError(f"job {name!r} has unknown or invalid needs")
        raw = spec.get("duration_s")
        seconds(raw, f"job {name!r} duration_s")
        # Preserve the original numeric representation for ONTO's exact arithmetic.
        dur_map[name] = raw
        needs_map[name] = sorted(set(needs))

    graph = graph_factory()
    for n in sorted(jobs):
        graph.add(n, "Job")
    for n in sorted(jobs):
        for d in needs_map[n]:
            graph.link(n, "depends", d)
    try:
        model = critical_path(graph, durations=dur_map, predicates=["depends"], direction="in")
    except CycleError as error:
        raise ValueError("job dependency graph contains a cycle") from error
    # Use ONTO's canonical dependency order without a second graph traversal.
    order = tuple(model["earliest_start"])

    # Reuse the diagnostic projection, never parse raw receipts or JUnit here.
    receipts, run_id = {}, None
    if receipt_run is not None:
        if not isinstance(receipt_run, dict):
            raise ValueError("expected a single Err-o-RoadRunner observation run")
        run_id, rows = receipt_run.get("run_id"), receipt_run.get("declared_steps")
        if (not isinstance(run_id, str) or len(run_id) != 32
                or any(c not in "0123456789abcdef" for c in run_id)
                or not isinstance(rows, list)):
            raise ValueError("expected a plan-matched Err-o-RoadRunner observation run")
        for row in rows:
            if (not isinstance(row, dict) or type(row.get("sequence")) is not int
                    or row["sequence"] < 1 or not isinstance(row.get("needs"), list)
                    or any(type(d) is not int or d < 1 for d in row["needs"])):
                raise ValueError("invalid observation step identity")
            n = str(row["sequence"])
            if n in receipts or n not in jobs or sorted(map(str, row["needs"])) != needs_map[n]:
                raise ValueError("observation inventory differs from jobs")
            receipts[n] = row
        if receipts.keys() != jobs.keys():
            raise ValueError("observation inventory differs from jobs")

    origin = seconds(run_started_s, "run_started_s")
    end = seconds(run_finished_s, "run_finished_s")
    if origin is not None and end is not None and end < origin:
        raise ValueError("run finishes before it starts")
    terminal = {"completed", "failed"}
    unexecuted = {"blocked", "not_run", "skipped"}
    observations = {}
    for n in order:
        spec = jobs[n]
        status = spec.get("status", "evidence_missing")
        observed = seconds(spec.get("observed_duration_s"), f"job {n!r} observed_duration_s")
        failure_kind = None
        if n in receipts:
            row = receipts[n]
            status = row.get("status")
            if not isinstance(status, str):
                raise ValueError("invalid observation status")
            if "status" in spec and spec["status"] != status:
                raise ValueError("job status contradicts observation")
            elapsed = row.get("elapsed_ms")
            if status in terminal:
                if type(elapsed) is not int or elapsed < 0:
                    raise ValueError("terminal observation requires elapsed_ms")
                measured = seconds(elapsed, "elapsed_ms") / 1000
                if observed is not None and observed != measured:
                    raise ValueError("job duration contradicts observation")
                observed = measured
            elif "elapsed_ms" in row:
                raise ValueError("nonterminal observation has elapsed_ms")
            failure_kind = row.get("failure_kind")
        if not isinstance(status, str) or status not in terminal | unexecuted | {"evidence_missing", "outcome_unobserved"}:
            raise ValueError(f"job {n!r} has invalid observation status")
        start = seconds(spec.get("started_s"), f"job {n!r} started_s")
        finish = seconds(spec.get("finished_s"), f"job {n!r} finished_s")
        cpu = seconds(spec.get("cpu_s"), f"job {n!r} cpu_s")
        runner = spec.get("runner")
        if runner is not None and runner not in CI_ENERGY_RUNNER_VCPUS:
            raise ValueError(f"job {n!r} has unknown runner label")
        if status not in terminal and (observed is not None or finish is not None
                                       or cpu is not None):
            raise ValueError("nonterminal job has terminal timing evidence")
        if status in unexecuted | {"evidence_missing"} and start is not None:
            raise ValueError("unexecuted or unobserved job has start evidence")
        for timestamp in (start, finish):
            if timestamp is not None and ((origin is not None and timestamp < origin)
                                           or (end is not None and timestamp > end)):
                raise ValueError("job timestamp outside run boundaries")
        if start is not None and finish is not None and finish < start:
            raise ValueError("job finishes before it starts")
        interval = None if start is None or finish is None else finish - start
        duration = interval if observed is None else observed
        energy = {"estimated_joules": None, "energy_time_basis": None,
                  "vcpus": None, "vcpus_source": None}
        if runner is not None and (cpu is not None or duration is not None):
            estimate = ci_energy_estimate(runner, cpu_seconds=cpu, wall_seconds=duration)
            energy = {key: estimate[key] for key in energy}
        observations[n] = {"status": status, "started_s": start, "finished_s": finish,
                           "observed_duration_s": duration,
                           "observed_interval_s": interval, "wait_s": None,
                           "failure_kind": failure_kind, **energy}

    for n, row in observations.items():
        start = row["started_s"]
        boundaries = [observations[d]["finished_s"] for d in needs_map[n]] or [origin]
        if start is not None:
            if any(t is not None and start < t for t in boundaries):
                raise ValueError("job starts before a prerequisite finishes")
            if None not in boundaries:
                row["wait_s"] = start - max(boundaries)

    return {
        "total_duration_s": model["total_duration"],
        "missing_duration_jobs": model["missing_duration_nodes"],
        "earliest_start_s": model["earliest_start"],
        "earliest_finish_s": model["earliest_finish"],
        "critical_jobs": model["critical_nodes"],
        "shadowed_jobs": model["shadowed_nodes"],
        "critical_edges": (None if model["critical_edges"] is None else
                           [list(edge) for edge in model["critical_edges"]]),
        "critical_path_count": model["critical_path_count"],
        "slack_s": model["slack"],
        "observed_run_id": run_id,
        "observed_wall_time_s": None if origin is None or end is None else end - origin,
        "observations": observations,
        "unexecuted_jobs": [n for n in order if observations[n]["status"] in unexecuted],
    }


def _print_checks(checks: list[dict]) -> None:
    mark = {"ok": "✓", "warn": "!", "fail": "✗"}
    for c in checks:
        print(f"[{mark[c['level']]}] {c['check']}: {c['detail']}")


EXIT_EPILOG = """
終了コード:
  0      成功。doctor の warn は成功。run は選んだ手順がすべて成功
  1      doctor が fail を出した。run は実行しない
  2      使い方、TOML、パイプライン定義、ファイル読み込みの誤り
  その他  run が、失敗した手順自身の終了コードを返す。手順が 2 で終わったときと
          定義の誤りは、--json の stderr にある error.code で区別する
          （step か、pipeline / usage / toml / io）
""".strip("\n")

JSON_PARENT_HELP = (
    "doctor、show、run の出力を JSON にする。サブコマンドの前でも後ろでも同じ。"
    " 失敗は stderr の schema nagoyaction-error/1（tool, ok, exit, error.code, error.message）。"
)


class _SchemaHelpFormatter(argparse.RawDescriptionHelpFormatter):
    """schema 名（nagoyaction-error/1 など）をハイフンで折り返さない。端末の幅が変わっても --help を検索できる。"""

    def _split_lines(self, text: str, width: int) -> list[str]:
        import textwrap
        return textwrap.wrap(" ".join(text.split()), width, break_on_hyphens=False)


class JsonArgumentParser(argparse.ArgumentParser):
    """--format json（--json）のとき、使い方の誤りを nagoyaction-error/1 で stderr に書く。"""

    json_mode = False
    tool = "nagoyaction"

    def error(self, message: str) -> None:
        if self.json_mode:
            emit_error(self.tool, 2, "usage", message)
            self.exit(2)
        super().error(message)


def emit_error(tool: str, exit_code: int, code: str, message: str) -> None:
    """エージェントが stderr だけを読んで失敗を区別するための1オブジェクト。"""
    payload = {
        "schema": "nagoyaction-error/1",
        "tool": tool,
        "ok": False,
        "exit": exit_code,
        "error": {"code": code, "message": message},
    }
    print(json.dumps(payload, ensure_ascii=False), file=sys.stderr)


def _arm_json(parser: JsonArgumentParser, enabled: bool) -> None:
    parser.json_mode = enabled
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for sub in action.choices.values():
                _arm_json(sub, enabled)


class _FormatAction(argparse.Action):
    """--format text|json|toon を、--json と同じ宛先へ書く: text は False、ほかはその名前（"json" / "toon"）。"""

    def __call__(self, parser, namespace, value, option_string=None) -> None:
        setattr(namespace, self.dest, value != "text" and value)


def _json_asked(argv: list[str]) -> str:
    # argparse が誤りを報告するより前に形式を知る必要があるので、生の argv を見る。"toon" / "json" / ""（text）。
    pairs = list(zip(argv, argv[1:]))
    for fmt in ("toon", "json"):
        if f"--format={fmt}" in argv or ("--format", fmt) in pairs:
            return fmt
    return "json" if "--json" in argv else ""


def _add_json_flag(parser: argparse.ArgumentParser, help_text: str, *, dest: str = "json_output", default=argparse.SUPPRESS,
                   formats=("text", "json", "toon")) -> None:
    # 親とサブコマンドの両方に置く。サブコマンド側は未指定のとき親の値を上書きしない。
    # JSON だけを書くコマンドは formats=("json", "toon") と default="json" で --format だけを置く。
    parser.add_argument("--format", dest=dest, choices=formats, action=_FormatAction, default=default,
                        help=f"📤 出力の形式（既定: {formats[0]}）。📜 toon は json と同じ文書を TOON で"
                             + ("" if "text" in formats else "。" + help_text))
    if "text" in formats:
        parser.add_argument("--json", dest=dest, action="store_const", const="json", default=default,
                            help="--format json の短い書き方。" + help_text)


def _doc_text(doc, fmt, **json_style) -> str:
    """📤 one report as JSON (default) or 📜 TOON. Ironmate's vendored json_structure loads only when TOON is asked,
    so single-file use (python -S nagoyaction.py) keeps writing JSON without nagoyalib/ or vendor/."""
    if fmt != "toon":
        return json.dumps(doc, ensure_ascii=False, **json_style)
    return _json_structure().dump_toon(doc).rstrip("\n")


def _doc_value(text: str):
    """📥 one received document: JSON, else 📜 TOON through Ironmate's parse_json_or_toon (loaded only then)."""
    try:
        return json.loads(text)
    except ValueError:
        return _json_structure().parse_json_or_toon(text)


def _json_structure():
    try:
        from nagoyalib import load_json_structure
        return load_json_structure()
    except (ImportError, OSError) as exc:
        raise OSError("📜 TOON needs nagoyalib/ and vendor/ironlib + vendor/toon_format beside nagoyaction.py") from exc


_LEDGER_SCHEMA = "nagoyaction-pipeline-ledger/1"
_LEDGER_LIMIT = 8 * 1024 * 1024
# Err-o-RoadRunner observe_pipeline_receipts accepts at most 5000 rows.
# Reserve its worst-case two receipt rows per declared collect step.
_LEDGER_MAX_RECEIPTS = 5000


def _read_ledger(path):
    if path.is_symlink() or not path.is_file():
        raise PipelineError("ledger must be a regular local file")
    with path.open("rb") as stream:
        raw = stream.read(_LEDGER_LIMIT + 1)
    if not raw or len(raw) > _LEDGER_LIMIT or not raw.endswith(b"\n"):
        raise PipelineError("empty, oversized or incomplete ledger")
    return raw


def _ledger_json(line):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("duplicate JSON key")
            value[key] = item
        return value
    def nonfinite(value):
        raise ValueError("nonfinite JSON number")
    try:
        row = json.loads(line.decode("utf-8"), object_pairs_hook=unique,
                         parse_constant=nonfinite)
    except (ValueError, UnicodeError) as error:
        raise PipelineError("invalid ledger JSON") from error
    if not isinstance(row, dict):
        raise PipelineError("ledger records must be objects")
    return row


def _ledger_line(row):
    return (json.dumps(row, ensure_ascii=False, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


_LEDGER_HISTORY_LIMIT = 64 * 1024 * 1024


def _ledger_archive_digest(row):
    return hashlib.sha256(_ledger_line({k: v for k, v in row.items()
                                       if k != "record_sha256"})).hexdigest()


def _ledger_scan(raw, *, closed=False):
    """Read physical ledger and retain live attempts; archives stay compressed.

    Historical diagnosis hashes bind the exact physical prefix at the time
    of diagnosis, including earlier archive records, not a flattened export.
    Archive envelopes detect accidental changes; the local ledger is trusted.
    """
    if not raw or not raw.endswith(b"\n") or len(raw) > _LEDGER_LIMIT:
        raise PipelineError("empty, oversized or incomplete ledger")
    attempts, archives, seen = [], [], set()
    prefix = hashlib.sha256()
    original, first_id, previous_id = None, None, None
    offset = archive_end = latest_start = expanded_bytes = 0
    for line in raw.split(b"\n")[:-1]:
        row = _ledger_json(line)
        if row.get("schema") == _LEDGER_SCHEMA and row.get("kind") == "archive":
            ids = row.get("run_ids")
            if (attempts or set(row) != {"schema", "kind", "run_ids", "retry_of", "original_plan",
                                         "raw_bytes", "raw_sha256", "data", "record_sha256"}
                    or not isinstance(ids, list) or not ids
                    or any(not isinstance(n, str) or re.fullmatch(r"[0-9a-f]{32}", n) is None
                           for n in ids)
                    or len(set(ids)) != len(ids) or seen.intersection(ids)
                    or row["retry_of"] != previous_id
                    or type(row["raw_bytes"]) is not int or not 0 < row["raw_bytes"] <= _LEDGER_LIMIT
                    or not isinstance(row["raw_sha256"], str)
                    or re.fullmatch(r"[0-9a-f]{64}", row["raw_sha256"]) is None
                    or not isinstance(row["data"], str) or not row["data"]
                    or row["record_sha256"] != _ledger_archive_digest(row)):
                raise PipelineError("invalid ledger archive envelope")
            if not archives:
                original = row["original_plan"]
                if (not isinstance(original, dict) or original.get("schema") != "nagoyaction-pipeline/1"
                        or original.get("failure_policy") != "collect"):
                    raise PipelineError("invalid archived original declaration")
                first_id = ids[0]
            elif row["original_plan"] is not None:
                raise PipelineError("duplicate archived original declaration")
            seen.update(ids)
            previous_id = ids[-1]
            archives.append((offset, row))
            archive_end = offset + len(line) + 1
            expanded_bytes += row["raw_bytes"]
        elif row.get("schema") == _LEDGER_SCHEMA and row.get("kind") == "plan":
            run_id = row.get("run_id")
            if (set(row) != {"schema", "kind", "run_id", "retry_of", "plan"}
                    or not isinstance(run_id, str) or re.fullmatch(r"[0-9a-f]{32}", run_id) is None
                    or run_id in seen or not isinstance(row["plan"], dict)
                    or row["plan"].get("schema") != "nagoyaction-pipeline/1"
                    or row["plan"].get("failure_policy") != "collect"
                    or row["retry_of"] != previous_id
                    or (attempts and attempts[-1]["diagnosis"] is None)):
                raise PipelineError("invalid ledger attempt header")
            seen.add(run_id)
            if original is None:
                original, first_id = row["plan"], run_id
            previous_id, latest_start = run_id, offset
            attempts.append({"run_id": run_id, "plan": row["plan"],
                             "receipts": [], "diagnosis": None})
        elif row.get("schema") == _LEDGER_SCHEMA and row.get("kind") == "diagnosis":
            if (not attempts or set(row) != {"schema", "kind", "run_id", "prefix_sha256", "observation"}
                    or row["run_id"] != attempts[-1]["run_id"]
                    or not attempts[-1]["receipts"] or attempts[-1]["diagnosis"] is not None
                    or row["prefix_sha256"] != prefix.hexdigest()
                    or not isinstance(row["observation"], dict)):
                raise PipelineError("invalid or stale ledger diagnosis")
            attempts[-1]["diagnosis"] = row["observation"]
        elif row.get("failure_policy") == "collect":
            if (not attempts or row.get("run_id") != attempts[-1]["run_id"]
                    or attempts[-1]["diagnosis"] is not None):
                raise PipelineError("ledger receipt belongs to another attempt")
            attempts[-1]["receipts"].append(row)
        else:
            raise PipelineError("unknown ledger record")
        prefix.update(line + b"\n")
        offset += len(line) + 1
    if (not attempts or not attempts[-1]["receipts"]
            or (attempts[-1]["diagnosis"] is not None) != closed):
        raise PipelineError("ledger has no complete diagnosable attempt; review manually")
    # Reserve a full physical ledger of headroom so ordinary bounded appends
    # cannot create an expanded history that the reader refuses.
    if (expanded_bytes > _LEDGER_HISTORY_LIMIT - _LEDGER_LIMIT
            or expanded_bytes + len(raw) - archive_end > _LEDGER_HISTORY_LIMIT):
        raise PipelineError("expanded ledger history exceeds byte limit")
    return {"attempts": attempts, "archives": archives, "archive_end": archive_end,
            "latest_start": latest_start, "original_plan": original, "first_run_id": first_id}


def _ledger_cccc():
    provider = _link_provider("makimonolib/_cacherecycle")
    if provider is None:
        raise PipelineError("ledger compression requires the enrolled CCCC provider")
    return provider


def _verified_ledger_history(raw, scan, archived_attempts=None):
    """Explicitly restore all old segments and validate their at-time chains.

    A caller-supplied archived_attempts list receives each segment's verified
    attempts in order (a flattened export cannot be rescanned, because
    diagnosis hashes bind the physical prefix at their time).
    """
    if not scan["archives"]:
        return raw
    provider = _ledger_cccc()
    blocks = []
    for offset, row in scan["archives"]:
        try:
            compressed = base64.b64decode(row["data"], validate=True)
            restored = io.BytesIO()
            provider.inflate_verified(io.BytesIO(compressed), restored,
                                      size=row["raw_bytes"], sha256=row["raw_sha256"])
        except (ValueError, OSError) as error:
            raise PipelineError("ledger archive restoration failed") from error
        data = restored.getvalue()
        historical = _ledger_scan(raw[:offset] + data, closed=True)
        if ([a["run_id"] for a in historical["attempts"]] != row["run_ids"]
                or historical["original_plan"] != scan["original_plan"]):
            raise PipelineError("ledger archive declaration or run identity differs")
        if archived_attempts is not None:
            archived_attempts.extend(historical["attempts"])
        blocks.append(data)
    blocks.append(raw[scan["archive_end"]:])
    return b"".join(blocks)


def _compact_ledger(path):
    """Replace closed live prefix with one CCCC segment only if smaller."""
    raw = _read_ledger(path)
    scan = _ledger_scan(raw)
    # Do not rewrite a ledger with an unverified historical archive.
    expanded = _verified_ledger_history(raw, scan)
    start, end = scan["archive_end"], scan["latest_start"]
    report = {"schema": "nagoyaction-ledger-compaction/1", "before_bytes": len(raw),
              "after_bytes": len(raw), "expanded_bytes": len(expanded),
              "compacted": False, "archives": len(scan["archives"])}
    if start == end:
        return report
    old = raw[start:end]
    archived_bytes = sum(row["raw_bytes"] for _, row in scan["archives"])
    if archived_bytes + len(old) > _LEDGER_HISTORY_LIMIT - _LEDGER_LIMIT:
        return {**report, "reason": "archive_budget"}
    provider = _ledger_cccc()
    compressed = io.BytesIO()
    writer = provider.DeflateWriter(compressed, max_bytes=_LEDGER_LIMIT)
    writer.write(old)
    receipt = writer.finish()
    previous_id = scan["archives"][-1][1]["run_ids"][-1] if scan["archives"] else None
    archive = {"schema": _LEDGER_SCHEMA, "kind": "archive",
               "run_ids": [a["run_id"] for a in scan["attempts"][:-1]],
               "retry_of": previous_id,
               "original_plan": None if scan["archives"] else scan["original_plan"],
               "raw_bytes": receipt["bytes"], "raw_sha256": receipt["sha256"],
               "data": base64.b64encode(compressed.getvalue()).decode("ascii")}
    archive["record_sha256"] = _ledger_archive_digest(archive)
    candidate = raw[:start] + _ledger_line(archive) + raw[end:]
    if len(candidate) >= len(raw):
        return report
    candidate_scan = _ledger_scan(candidate)
    if _verified_ledger_history(candidate, candidate_scan) != expanded:
        raise PipelineError("ledger compaction changed historical bytes")
    # Same-directory private staging, then atomic replacement. The caller
    # owns the trusted path and single-writer contract; no durability claim.
    staged = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".ledger-", delete=False) as stream:
            staged = Path(stream.name)
            stream.write(candidate)
        if _read_ledger(path) != raw:
            raise PipelineError("ledger changed before compaction")
        os.replace(staged, path)
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)
    return {**report, "after_bytes": len(candidate), "compacted": True,
            "archives": len(candidate_scan["archives"])}


def _ledger_energy(path, runner_label):
    """Estimated joules per attempt of one trusted retry ledger; read-only.

    Archived history is restored and verified first. Each completed or failed
    receipt's elapsed_ms is wall-clock time on the caller-named runner label
    (ci_energy_estimate, basis "wall"); started, skipped and restored records
    add nothing. wasted_retry_joules is the energy of the failed receipts of
    an attempt that a later retry superseded; the latest attempt has none yet.
    """
    raw = _read_ledger(path)
    scan = _ledger_scan(raw)
    attempts = []
    _verified_ledger_history(raw, scan, attempts)
    attempts.extend(scan["attempts"])
    rows = []
    for index, attempt in enumerate(attempts):
        spent = wasted = 0.0
        for receipt in attempt["receipts"]:
            if receipt.get("status") not in ("completed", "failed"):
                continue
            elapsed = receipt.get("elapsed_ms")
            if type(elapsed) is not int or elapsed < 0:
                raise PipelineError("ledger receipt has invalid elapsed_ms")
            joules = ci_energy_estimate(runner_label, wall_seconds=elapsed / 1000)["estimated_joules"]
            spent += joules
            if receipt["status"] == "failed" and index < len(attempts) - 1:
                wasted += joules
        rows.append({"run_id": attempt["run_id"],
                     "retry_of": attempts[index - 1]["run_id"] if index else None,
                     "energy_time_basis": "wall", "estimated_joules": spent,
                     "wasted_retry_joules": wasted})
    return {"schema": "nagoyaction-ledger-energy/1", "estimate": True,
            "runner_label": runner_label, "vcpus": CI_ENERGY_RUNNER_VCPUS[runner_label],
            "vcpus_source": "table", "attempts": rows}


def _ledger_main(argv):
    parser = argparse.ArgumentParser(prog="nagoyaction ledger",
                                     description="Compact or inspect one trusted local retry ledger")
    parser.add_argument("action", choices=("compact", "verify", "history", "energy"))
    parser.add_argument("path", type=Path)
    parser.add_argument("--runner-label", choices=sorted(CI_ENERGY_RUNNER_VCPUS),
                        help="energy only: runner label whose vCPU count prices the elapsed time")
    _add_json_flag(parser, "compact / verify / energy report (history stays raw JSONL)", dest="fmt", default="json",
                   formats=("json", "toon"))
    args = parser.parse_args(argv)
    if (args.action == "energy") != (args.runner_label is not None):
        parser.error("--runner-label is required by, and only accepted with, energy")
    try:
        if args.action == "compact":
            report = _compact_ledger(args.path)
        elif args.action == "energy":
            report = _ledger_energy(args.path, args.runner_label)
        else:
            raw = _read_ledger(args.path)
            scan = _ledger_scan(raw)
            expanded = _verified_ledger_history(raw, scan)
            if args.action == "history":
                sys.stdout.buffer.write(expanded)
                return 0
            report = {"schema": "nagoyaction-ledger-verification/1",
                      "stored_bytes": len(raw), "expanded_bytes": len(expanded),
                      "archives": len(scan["archives"]), "archive_integrity_verified": True,
                      "execution_verified": False}
        print(_doc_text(report, args.fmt, separators=(",", ":")))
        return 0
    except (ValueError, OSError) as error:
        print(f"ledger error: {error}", file=sys.stderr)
        return 2


def _append_ledger_bytes(path, payload, *, prefix_sha256=None):
    """Append complete bounded records to the existing private single-writer ledger."""
    if path.is_symlink() or not path.is_file():
        raise PipelineError("ledger must be an existing regular local file")
    flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "r+b") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise PipelineError("ledger must be a regular local file")
        size = stream.seek(0, os.SEEK_END)
        if not size:
            raise PipelineError("ledger is empty")
        if size + len(payload) > _LEDGER_LIMIT:
            raise PipelineError("ledger byte limit exceeded; no further steps executed")
        stream.seek(-1, os.SEEK_END)
        if stream.read(1) != b"\n":
            raise PipelineError("ledger ends with an incomplete record")
        if prefix_sha256 is not None:
            stream.seek(0)
            if hashlib.sha256(stream.read(size)).hexdigest() != prefix_sha256:
                raise PipelineError("ledger changed after diagnosis; review before retry")
        stream.seek(0, os.SEEK_END)
        stream.write(payload)


def _begin_ledger_attempt(path, plan, run_id, retry):
    if 2 * len(plan["steps"]) > _LEDGER_MAX_RECEIPTS:
        raise PipelineError("ledger attempt exceeds diagnostic receipt row budget")
    header = {"schema": _LEDGER_SCHEMA, "kind": "plan", "run_id": run_id,
              "retry_of": None if retry is None else retry["run_id"], "plan": plan}
    payload = _ledger_line(header)
    if retry is None:
        if len(payload) > _LEDGER_LIMIT:
            raise PipelineError("ledger declaration exceeds byte limit")
        path.parent.mkdir(parents=True, exist_ok=True)
        # Exclusive creation; owner-only permissions on POSIX. Do not
        # truncate existing evidence or follow an existing symlink.
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        with os.fdopen(os.open(path, flags, 0o600), "wb") as stream:
            stream.write(payload)
        return
    diagnosis = {"schema": _LEDGER_SCHEMA, "kind": "diagnosis", **retry}
    _append_ledger_bytes(path, _ledger_line(diagnosis) + payload,
                         prefix_sha256=retry["prefix_sha256"])


def _diagnose_attempt(attempt, command):
    # Use the existing Err-o-RoadRunner CLI, not a second receipt interpreter.
    # Its input/output files are private transient transport only.
    with tempfile.TemporaryDirectory(prefix="nagoya-diagnosis-") as directory:
        root = Path(directory)
        plan, receipts, report = (root / name for name in ("plan.json", "receipts.jsonl", "report.json"))
        plan.write_bytes(_ledger_line(attempt["plan"]))
        receipts.write_bytes(b"".join(_ledger_line(row) for row in attempt["receipts"]))
        try:
            result = subprocess.run([*command, "squad", "--pipeline-plan", str(plan),
                                     "--pipeline-receipt", str(receipts), "--report-json", str(report),
                                     "--project-root", attempt["plan"]["root"],
                                     "--offline", "--squads", "none", "--format", "short"],
                                    capture_output=True, timeout=60, check=False)
        except (OSError, subprocess.SubprocessError) as error:
            raise PipelineError("Err-o-RoadRunner diagnostic command unavailable or interrupted") from error
        if result.returncode or not report.is_file():
            raise PipelineError("Err-o-RoadRunner could not diagnose the ledger attempt")
        with report.open("rb") as stream:
            raw = stream.read(_LEDGER_LIMIT + 1)
        if len(raw) > _LEDGER_LIMIT:
            raise PipelineError("diagnostic output exceeds byte limit")
        return _ledger_json(raw).get("pipeline_observation")


def _retry_pipeline_steps(plan, observation, *, run_id=None):
    """Select failed/blocked steps and their declared prerequisite closure.

    Accept the read-only Err-o-RoadRunner pipeline observation, not executable
    commands from an error report. Its sequence numbers are matched to a
    caller-verified, unchanged NagoyAction collect plan. This is a selection
    hint, not authenticated run provenance or cached success evidence. Re-run
    every selected prerequisite. Incomplete or unsafe process boundaries need
    manual review; never silently interpret them as an ordinary retry.
    """
    if not isinstance(plan, dict) or plan.get("schema") != "nagoyaction-pipeline/1" or plan.get("failure_policy") != "collect":
        raise ValueError("retry requires a collect plan")
    if not isinstance(observation, dict) or observation.get("schema") != "errorr-pipeline-observation/1":
        raise ValueError("expected Err-o-RoadRunner pipeline observation")
    runs = observation.get("runs")
    if not isinstance(runs, list) or not runs or any(not isinstance(row, dict) for row in runs):
        raise ValueError("invalid observation runs")
    ids = [row.get("run_id") for row in runs]
    if any(not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{32}", value) is None for value in ids) or len(set(ids)) != len(ids):
        raise ValueError("invalid observation run IDs")
    if run_id is None:
        if len(runs) != 1:
            raise ValueError("choose an explicit retry run ID")
        run_id = ids[0]
    if run_id not in ids:
        raise ValueError("unknown retry run ID")
    run = runs[ids.index(run_id)]
    if run.get("plan_coverage_verified") is not True:
        raise ValueError("incomplete observation requires manual review")
    steps = plan["steps"]
    declared = run.get("declared_steps")
    if (not isinstance(declared, list) or not isinstance(steps, list)
            or len(declared) != len(steps) or run.get("steps") != declared):
        raise ValueError("observation inventory differs from plan")
    names = {}
    selected = set()
    for seq, (step, row) in enumerate(zip(steps, declared), 1):
        name, needs = step["name"], step["needs"]
        if (not isinstance(name, str) or name in names or not isinstance(needs, list)
                or any(dep not in names for dep in needs)):
            raise ValueError("invalid collect plan dependency")
        if (not isinstance(row, dict) or type(row.get("sequence")) is not int
                or row["sequence"] != seq or row.get("step") != name
                or row.get("needs") != [names[dep] for dep in needs]
                or row.get("timeout_seconds") != step["timeout_seconds"]):
            raise ValueError("observation step differs from declared plan")
        names[name] = seq
        status = row.get("status")
        if status == "failed":
            if row.get("failure_kind") not in ("nonzero_exit", "launch_error"):
                raise ValueError("unsafe process boundary requires manual review")
            selected.add(name)
        elif status == "blocked":
            selected.add(name)
        elif status != "completed":
            raise ValueError("unexecuted or unknown step requires manual review")
    if not any(row["status"] == "failed" for row in declared):
        raise ValueError("observation has no retryable failure")
    # Collect plans are already topologically ordered by NagoyAction. Walk
    # backwards once to include prerequisites of every selected step.
    for step in reversed(steps):
        if step["name"] in selected:
            selected.update(step["needs"])
    result = [step["name"] for step in steps if step["name"] in selected]
    if any(step["network"] for step in steps if step["name"] in selected):
        raise ValueError("retry selection includes a network step; execute explicitly instead")
    return result


# CLI help and validation share the retry restrictions. The format alternative
# is value-sensitive: --format text remains valid.
_RETRY_RUN_SELECTIONS = (
    ("offline", "--offline"), ("only", "--only"), ("start", "--from"),
    ("until", "--until"), ("json_output", "--json / --format json"),
    ("dry_run", "--dry-run"),
)
_RETRY_RUN_DESTINATIONS = (("receipt", "--receipt"), ("ledger", "--ledger"))
_RETRY_DIAGNOSTIC_REQUIREMENT = "--diagnose-with requires --retry-ledger"


def _retry_projection(p, args, var_overrides):
    ledger = getattr(args, "retry_ledger", None)
    command = getattr(args, "diagnose_with", None)
    if ledger is None:
        if command is not None:
            raise PipelineError(_RETRY_DIAGNOSTIC_REQUIREMENT)
        return p, None
    if args.cmd == "run":
        if any(getattr(args, attr) for attr, _ in _RETRY_RUN_SELECTIONS):
            raise PipelineError("retry uses the collect text-mode runner, without other selections")
        if any(getattr(args, attr) is not None for attr, _ in _RETRY_RUN_DESTINATIONS):
            raise PipelineError("--retry-ledger supplies the sole receipt destination")
    raw = _read_ledger(ledger)
    scan = _ledger_scan(raw)
    original, previous = scan["original_plan"], scan["attempts"][-1]
    current = json.loads(show(p, var_overrides=var_overrides, json_output=True))

    def declaration(doc):
        return {k: v for k, v in doc.items() if k != "root"}

    if declaration(original) != declaration(current):
        raise PipelineError("saved original plan differs from current declaration")
    if previous["run_id"] != scan["first_run_id"]:
        prior_steps = previous["plan"].get("steps")
        if not isinstance(prior_steps, list):
            raise PipelineError("invalid prior retry declaration")
        names = {step.get("name") for step in prior_steps if isinstance(step, dict)}
        p = {**p, "name": (original["name"] or "") + ":retry",
             "step": [step for step in p["step"] if step["name"] in names]}
        projected = json.loads(show(p, var_overrides=var_overrides, json_output=True))
        if declaration(previous["plan"]) != declaration(projected):
            raise PipelineError("saved retry plan differs from current declaration")
    observation = _diagnose_attempt(previous, command or ["erroroadrunner"])
    try:
        selected = set(_retry_pipeline_steps(previous["plan"], observation,
                                            run_id=previous["run_id"]))
    except ValueError as error:
        raise PipelineError(str(error)) from error
    projected = {**p, "name": (original["name"] or "") + ":retry",
                 "step": [step for step in p["step"] if step["name"] in selected]}
    return projected, {"run_id": previous["run_id"],
                       "prefix_sha256": hashlib.sha256(raw).hexdigest(),
                       "observation": observation}


def _parser() -> JsonArgumentParser:
    ap = JsonArgumentParser(
        description="パイプラインの事前確認と実行（ローカル / GitHub Actions 共通）",
        formatter_class=_SchemaHelpFormatter,
        epilog=EXIT_EPILOG,
    )
    _add_json_flag(ap, JSON_PARENT_HELP, default=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser(
        "doctor",
        help="実行前の確認。fail があれば終了コード 1 で、run はしない",
        formatter_class=_SchemaHelpFormatter,
        epilog=EXIT_EPILOG,
    )
    d.add_argument("pipeline", type=Path, help="パイプライン TOML のパス")
    d.add_argument("--offline", action="store_true",
                   help="network の手順について、outputs のファイルが root にあるかだけを見る。無ければ fail")
    _add_json_flag(d, "チェック結果を stdout の schema nagoyaction-doctor/1 で書く。"
                      " fail のときは終了コード 1 で、stderr に nagoyaction-error/1（error.code=doctor）。")
    s = sub.add_parser(
        "show",
        help="パイプラインの構造（変数・ステップ・コマンド・出力・ネットワーク要求）を表示する",
        formatter_class=_SchemaHelpFormatter,
        epilog=EXIT_EPILOG,
    )
    s.add_argument("pipeline", type=Path, help="パイプライン TOML のパス")
    s.add_argument("-v", "--var", action="append", metavar="KEY=VALUE",
                   help="変数の上書き。繰り返せる。定義の [vars] よりこちらが優先され、展開後のコマンドを見る")
    _add_json_flag(s, "パイプライン構造を stdout の schema nagoyaction-pipeline/1 で書く。"
                      " エラーは stderr の nagoyaction-error/1。")
    r = sub.add_parser(
        "run",
        help="doctor のあと手順を順に実行する。失敗した手順の終了コードを返す",
        formatter_class=_SchemaHelpFormatter,
        epilog=EXIT_EPILOG,
    )
    r.add_argument("pipeline", type=Path, help="パイプライン TOML のパス")
    r.add_argument("--offline", action="store_true",
                   help="network = true の手順は実行しない。成果物が無ければ doctor が終了コード 1 で止める")
    r.add_argument("--only", nargs="+", metavar="STEP",
                   help="この名前の手順だけを、定義の順に実行する")
    r.add_argument("--from", dest="start", metavar="STEP",
                   help="この手順から最後（または --until）まで実行する")
    r.add_argument("--until", dest="until", metavar="STEP",
                   help="この手順まで実行する（この手順を含む）")
    r.add_argument("-v", "--var", action="append", metavar="KEY=VALUE",
                   help="変数の上書き。繰り返せる。KEY=VALUE。定義の [vars] より優先する")
    r.add_argument("--dry-run", action="store_true",
                   help="展開したコマンドを表示するだけで、手順は実行しない")
    r.add_argument("--receipt", type=Path,
                   help="受領記録（JSONL）の追記先。collect では必須、開始と終了を別々に追記")
    _add_json_flag(r, "人間向けの行を出さず、stdout に schema nagoyaction-run/1 を書く。"
                      " doctor が止めたときは、その代わりに nagoyaction-doctor/1 を1つだけ書く。"
                      " 手順が失敗したときは、その終了コードと stderr の nagoyaction-error/1（error.code=step）。")
    r.add_argument("--ledger", type=Path,
                   help="create one collect JSONL containing the declaration and execution receipts")
    retry_help = {
        s: "preview the dependency-closed retry plan after diagnosing the latest ledger attempt; "
           "does not execute pipeline steps",
        r: "execute and append a dependency-closed retry of the latest ledger attempt; "
           "collect text mode only; cannot combine with "
           + ", ".join(flag for _, flag in (*_RETRY_RUN_SELECTIONS, *_RETRY_RUN_DESTINATIONS)),
    }
    for parser, help_text in retry_help.items():
        parser.add_argument("--retry-ledger", type=Path, help=help_text)
        parser.add_argument("--diagnose-with", nargs="+", metavar="ARG",
                            help="explicit Err-o-RoadRunner command prefix (default: erroroadrunner on PATH); "
                                 + _RETRY_DIAGNOSTIC_REQUIREMENT)
    for name, help_text in DELEGATES_HELP.items():  # main() hands these to their module before this parser runs
        sub.add_parser(name, help=help_text, add_help=False).add_argument("rest", nargs=argparse.REMAINDER, help="そのまま各節へ渡す引数")
    for each in (ap, *sub.choices.values()):
        each.suggest_on_error = True  # 🤔 argparse 3.14+: "maybe you meant" for subcommands; older Pythons ignore it
    return ap


def _json_mode(args, argv: list[str]) -> str:
    return _json_asked(argv) or getattr(args, "json_output", False) or ""


def _report(json_mode: bool, exit_code: int, code: str, message: str, *, human: str) -> None:
    if json_mode:
        emit_error("nagoyaction", exit_code, code, message)
    else:
        print(human, file=sys.stderr)


# ──── linkcheck ───────────────────────────────────────────────────────────────────────────────────────────
# Markdown のリンクと画像の参照先を確かめる。
#
#   python nagoyaction/linkcheck.py                          # ローカル: git に登録済みのファイルと照合（ネットワークなし）
#   python nagoyaction/linkcheck.py --remote OWNER/REPO --ref BRANCH
#                                                            # push 後: GitHub 上のそのブランチに実在するか（gh api）
#   python nagoyaction/linkcheck.py --external               # http(s) のリンクも確かめる（404/410 だけを失敗とする）
#   python nagoyaction/linkcheck.py --strict                 # unverified も失敗（終了コード 3）。既定では付けない
#   python nagoyaction/linkcheck.py --json                   # stdout は nagoyaction-linkcheck/1。失敗は stderr の nagoyaction-error/1
#
# ローカルの照合は「git に登録済み」かつ「大文字小文字まで一致」で判定する。
# GitHub は大文字小文字を区別するため、macOS などで開けても GitHub では 404 になる（例: genesis.md と GENESIS.md）。
# git add を忘れたファイルも、手元にはあるが GitHub にはないので失敗にする。
#
# コードブロック・インラインコードの中は対象外。ページ内アンカー（#...）と mailto: は確かめない。
# 外部リンクは、到達できなかっただけ（タイムアウト・403 など）なら失敗にせず unverified として報告する。
# gh api が 404 以外で失敗したときも remote=unverified で、リンク自体は broken にしない。
#
# 終了コード:
#   0  broken がない。unverified は既定では失敗にしない
#   1  broken が1つ以上（--strict でも broken が優先）
#   2  使い方、または git ls-files の失敗
#   3  --strict のときだけ。broken は無く、unverified（status または remote）がある
#
# 既定を 0 のままにするのは、Aoi の Links ワークフローが --strict なしでローカルと
# --remote を実行するため。到達できない外部リンクや gh の一時失敗で、そのジョブを落とさない。
# 標準ライブラリだけで動く。

_LINK = re.compile(r"!?\[(?:[^\]\\]|\\.)*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
_LINK_FENCE = re.compile(r"^(```|~~~).*?^\1[^\n]*$", re.M | re.S)
_LINK_INLINE = re.compile(r"`[^`\n]*`")


def links_in(text: str) -> list[str]:
    text = _LINK_INLINE.sub("", _LINK_FENCE.sub("", text))
    return _LINK.findall(text)


def _link_classify(target: str) -> str:
    if target.startswith(("http://", "https://")):
        return "external"
    if target.startswith(("#", "mailto:")) or ":" in target.split("/")[0]:
        return "skip"
    return "relative"


def _link_resolve(md_path: str, target: str) -> str | None:
    """リポジトリのルートからの POSIX パス。ルートの外を指すなら None。"""
    path = target.split("#", 1)[0].split("?", 1)[0]
    if not path:
        return ""
    base = "" if path.startswith("/") else posixpath.dirname(md_path)
    joined = posixpath.normpath(posixpath.join(base, path.lstrip("/")))
    return None if joined.startswith("..") else joined


class LinkcheckError(RuntimeError):
    def __init__(self, message: str, code: str = "git"):
        super().__init__(message)
        self.code = code


def tracked_files(root: Path, runner=subprocess.run) -> list[str]:
    try:
        out = runner(["git", "ls-files", "-z"], cwd=root, capture_output=True, text=True, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise LinkcheckError(f"git ls-files を実行できない: {exc}") from None
    if getattr(out, "returncode", 1) != 0:
        detail = (getattr(out, "stderr", "") or getattr(out, "stdout", "") or "").strip()
        raise LinkcheckError(detail or f"git ls-files が終了コード {out.returncode}")
    return [f for f in out.stdout.split("\0") if f]


def check_local(root: Path, files: list[str]) -> list[dict]:
    tracked = set(files)
    dirs = {posixpath.dirname(f) for f in files}
    dirs |= {d for f in files for d in _link_parents(f)}
    results = []
    case_index = None
    for md in sorted(f for f in files if f.lower().endswith(".md")):
        for target in links_in((root / md).read_text(encoding="utf-8")):
            kind = _link_classify(target)
            r = {"file": md, "target": target, "kind": kind}
            if kind == "relative":
                path = _link_resolve(md, target)
                if path is None:
                    r.update(status="broken", reason="リポジトリの外を指している")
                elif path == "" or path in tracked or path in dirs:
                    r.update(status="ok", path=path)
                else:
                    if case_index is None:
                        case_index = {}
                        for candidate in tracked | dirs:
                            case_index.setdefault(candidate.lower(), candidate)
                    near = case_index.get(path.lower())
                    reason = f"大文字小文字が違う（実際は {near}）" if near is not None else "git に登録されたファイルがない"
                    r.update(status="broken", path=path, reason=reason)
            else:
                r["status"] = "not-checked"
            results.append(r)
    return results


def _link_parents(f: str):
    p = posixpath.dirname(f)
    while p:
        yield p
        p = posixpath.dirname(p)


def _link_provider(name):
    """Load an enrolled local stdlib provider only when needed."""
    path = Path(__file__).resolve().parent / "vendor" / (name + ".py")
    if not path.is_file():
        return None
    key = "_nagoyaction_link_" + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[key] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(key, None)
            raise
    return sys.modules[key]


@contextlib.contextmanager
def remote_tree_cache():
    """Private temporary CCCC cache; one process and authorization scope only."""
    with tempfile.TemporaryDirectory(prefix="nagoya-link-tree-") as directory:
        yield SimpleNamespace(directory=Path(directory), receipts={})


def _complete_link_tree(doc, repo, ref):
    return (isinstance(doc, dict) and doc.get("schema") == "gh-identity-tree/1"
            and doc.get("repository") == repo and doc.get("ref") == ref
            and doc.get("commit_sha") == ref and doc.get("depth") is None
            and doc.get("exclude_dirs") == [] and doc.get("exclude_files") == []
            and doc.get("complete") is True and doc.get("truncated") is False)


def _remote_tree_index(repo: str, ref: str, runner, cache_scope=None) -> tuple[set[str], set[str]] | None:
    """Use the canonical full-tree API; unavailable evidence is not absence."""
    if not re.fullmatch(r"[0-9a-fA-F]{40}", ref):
        return None
    ref = ref.lower()
    ghi = _link_provider("gh_identity")
    queryu = _link_provider("queryu")
    if ghi is None or queryu is None:
        return None
    source = f"github:gh:{repo}@{ref}:gh-identity-tree/1:full"
    # A caller-provided runner is a different observation scope. Keep the
    # callable alive to avoid reusing an id after its object is collected.
    if cache_scope is not None:
        old_runner = getattr(cache_scope, "runner", runner)
        if old_runner is not runner:
            raise ValueError("remote tree cache requires one runner/authorization scope")
        cache_scope.runner = runner
    key = "NagoyAction.tree-" + hashlib.sha256(source.encode()).hexdigest()
    cccc = _link_provider("makimonolib/_cacherecycle") if cache_scope is not None else None
    store = cache_scope.directory / "store.jsonl" if cccc is not None else None
    receipt = cache_scope.receipts.get(key) if cccc is not None else None

    def fetch(_key):
        if receipt is not None:
            try:
                raw = cccc.get(key, store=store)
                cccc.verify_stream(io.BytesIO(raw), sha256=receipt["sha256"],
                                   size=receipt["bytes"], max_bytes=16 * 1024 * 1024)
                doc = json.loads(raw)
                if _complete_link_tree(doc, repo, ref):
                    return {"state": "observed", "value": doc, "source": source}
            except (OSError, ValueError, KeyError, TypeError):
                pass
            cache_scope.receipts.pop(key, None)
        try:
            if runner is subprocess.run:
                doc = ghi.tree(repo, ref, depth=None, bulk=True, transport="gh")
            else:
                # Preserve the original injected-runner contract for offline
                # tests/custom transport. All Git validation remains in GHI.
                def request(method, endpoint, **kwargs):
                    if method != "GET":
                        raise ghi.Error("unexpected_tree_method")
                    out = runner(["gh", "api", endpoint], capture_output=True,
                                 text=True, check=False, timeout=kwargs["timeout"])
                    if out.returncode:
                        raise ghi.Error("tree_transport_unavailable")
                    return json.loads(out.stdout)
                with ghi.request_stub(request):
                    doc = ghi.tree(repo, ref, depth=None, bulk=True, transport="gh")
        except (ghi.Error, OSError, subprocess.SubprocessError, ValueError) as exc:
            return {"state": "unavailable", "reason": type(exc).__name__, "source": source}
        if not _complete_link_tree(doc, repo, ref):
            return {"state": "unavailable", "reason": "incomplete_tree", "source": source}
        if cccc is not None:
            raw = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            try:
                stage = cache_scope.directory / "tree.json"
                stage.write_bytes(raw)
                try:
                    cache_scope.receipts[key] = cccc.put(
                        stage, key, mime="application/json", store=store,
                        max_bytes=16 * 1024 * 1024)
                finally:
                    stage.unlink(missing_ok=True)
            except (OSError, ValueError, KeyError, TypeError):
                pass
        return {"state": "observed", "value": doc, "source": source}

    acquired = queryu.acquire_required(
        lambda observed: [key] if key not in observed else [], fetch, max_requests=1)
    record = acquired["observations"].get(key, {})
    if record.get("state") != "observed":
        return None
    regular, special = set(), set()
    for entry in record["value"]["entries"]:
        (special if entry["kind"] in ("symlink", "submodule") else regular).add(entry["path"])
    return regular, special


def check_remote(results: list[dict], repo: str, ref: str, runner=subprocess.run, *, cache_scope=None) -> None:
    """Verify relative links against a complete pinned tree when possible."""
    cache: dict[str, tuple[str, str]] = {}
    eligible = [r for r in results if r["kind"] == "relative"
                and r.get("status") != "broken" and r.get("path")]
    index = _remote_tree_index(repo, ref, runner, cache_scope) if len({r["path"] for r in eligible}) > 2 else None
    for r in eligible:
        path = r["path"]
        if path not in cache:
            if index is not None and not any(p in index[1] for p in (path, *_link_parents(path))):
                cache[path] = (("ok", "") if path in index[0] else
                               ("broken", f"GitHub の {ref} に存在しない（tree）"))
            else:
                out = runner(["gh", "api", f"repos/{repo}/contents/{path}?ref={ref}", "--silent"],
                             capture_output=True, text=True, check=False)
                if out.returncode == 0:
                    cache[path] = ("ok", "")
                elif "404" in (out.stderr or ""):
                    cache[path] = ("broken", f"GitHub の {ref} に存在しない（404）")
                else:
                    cache[path] = ("unverified", "gh api で確認できなかった")
        status, reason = cache[path]
        r["remote"] = status
        if status == "broken":
            r.update(status="broken", reason=reason)
        elif status == "unverified":
            r["reason"] = reason


def check_external(results: list[dict], opener=urllib.request.urlopen, timeout: float = 10) -> None:
    for r in results:
        if r["kind"] != "external":
            continue
        req = urllib.request.Request(r["target"], method="HEAD", headers={"User-Agent": "Aoi-linkcheck"})
        try:
            opener(req, timeout=timeout)
            r["status"] = "ok"
        except urllib.error.HTTPError as e:
            r["status"], r["reason"] = ("broken", f"HTTP {e.code}") if e.code in (404, 410) else ("unverified", f"HTTP {e.code}")
        except (urllib.error.URLError, OSError) as e:
            r["status"], r["reason"] = "unverified", type(e).__name__


_LINKCHECK_EPILOG = """
終了コード:
  0  broken がない。unverified は既定では失敗にしない
  1  broken が1つ以上（相対パスの欠落、大文字小文字の不一致、HTTP 404/410、リモートの 404）
  2  使い方の誤り、または git ls-files の失敗
  3  --strict のときだけ。broken は無く、unverified がある（status または remote）

unverified を既定で失敗にしない。Aoi の Links ワークフローは --strict なしで
ローカルと --remote を実行する。gh api の 404 以外（認証、制限、一時失敗）や、
到達できない外部リンクを失敗にすると、そのジョブが壊れる。
--strict を付けたときだけ、broken が無い unverified を終了コード 3 にする。
broken がある場合は --strict でも 1。
""".strip("\n")


def _link_summarize(results: list[dict]) -> dict:
    counts = {s: sum(r["status"] == s for r in results) for s in ("ok", "broken", "unverified", "not-checked")}
    counts["remote_unverified"] = sum(r.get("remote") == "unverified" for r in results)
    return counts


def _link_unverified_count(results: list[dict]) -> int:
    return sum(1 for r in results if r["status"] == "unverified" or r.get("remote") == "unverified")


def _link_exit_code(results: list[dict], *, strict: bool) -> int:
    """broken は 1。--strict で unverified だけが残るときは 3。それ以外は 0。"""
    if any(r["status"] == "broken" for r in results):
        return 1
    if strict and _link_unverified_count(results):
        return 3
    return 0


def _link_problem_label(result: dict) -> str | None:
    if result["status"] in ("broken", "unverified"):
        return result["status"]
    if result.get("remote") == "unverified":
        return "unverified"
    return None


def _linkcheck_parser() -> JsonArgumentParser:
    ap = JsonArgumentParser(
        prog="nagoyaction linkcheck",
        description="🔗 Markdown のリンクと画像の参照先を確かめる",
        formatter_class=_SchemaHelpFormatter,
        epilog=_LINKCHECK_EPILOG,
    )
    ap.tool = "linkcheck"  # nagoyaction-error/1 の tool
    ap.add_argument("--root", type=Path, default=Path("."),
                    help="リポジトリのルート。git ls-files と Markdown の読み込みの基準。既定はカレントディレクトリ。")
    ap.add_argument("--remote", metavar="OWNER/REPO",
                    help="push 後に gh api で repos/OWNER/REPO の contents を見る。--ref が必須。"
                         " 404 は broken。それ以外の失敗は remote=unverified で、既定では終了コードを変えない。")
    ap.add_argument("--ref",
                    help="--remote で確かめる git ref（ブランチ、タグ、またはコミット）。--remote と組で必須。")
    ap.add_argument("--external", action="store_true",
                    help="http と https を HEAD で確かめる。404 と 410 だけ broken。"
                         " タイムアウト、接続失敗、それ以外の HTTP は unverified で、既定の終了コードは 0。")
    _add_json_flag(ap, "走査できたときは stdout に schema nagoyaction-linkcheck/1"
                       "（ok, exit, strict, counts, results）。"
                       " 終了コードが 0 でないとき、および走査前の失敗は stderr の nagoyaction-error/1。",
                   dest="json", default=False)
    ap.add_argument("--strict", action="store_true",
                    help="broken が無く unverified（status または remote）があるとき終了コード 3。"
                         " 既定では unverified だけでは 0。Aoi の Links ワークフローはこれを付けない。")
    return ap


def _linkcheck_main(argv=None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    ap = _linkcheck_parser()
    ap.json_mode = _json_asked(argv)
    args = ap.parse_args(argv)
    if args.remote and not args.ref:
        ap.error("--remote には --ref が必要")

    try:
        results = check_local(args.root, tracked_files(args.root))
        if args.remote:
            check_remote(results, args.remote, args.ref)
        if args.external:
            check_external(results)
    except LinkcheckError as exc:
        if args.json:
            emit_error("linkcheck", 2, exc.code, str(exc))
        else:
            print(f"linkcheck: {exc}", file=sys.stderr)
        return 2

    code = _link_exit_code(results, strict=args.strict)
    counts = _link_summarize(results)
    if args.json:
        try:
            print(_doc_text({
                "schema": "nagoyaction-linkcheck/1",
                "ok": code == 0,
                "exit": code,
                "strict": bool(args.strict),
                "counts": counts,
                "results": results,
            }, args.json, indent=2))
        except (OSError, ValueError) as exc:
            emit_error("linkcheck", 2, "io", str(exc))
            return 2
        if code == 1:
            emit_error("linkcheck", 1, "broken", f"broken が {counts['broken']} 件")
        elif code == 3:
            emit_error("linkcheck", 3, "unverified", f"unverified が {_link_unverified_count(results)} 件（--strict）")
    else:
        for r in results:
            label = _link_problem_label(r)
            if label:
                print(f"[{label}] {r['file']}: {r['target']} — {r.get('reason', '')}")
        print("links: " + " ".join(f"{k}={v}" for k, v in counts.items()))
        if code == 0 and _link_unverified_count(results):
            print("unverified は既定では失敗にしない。--strict で終了コード 3。")
        elif code == 3:
            print("linkcheck: unverified がある（--strict のため終了コード 3）", file=sys.stderr)
    return code



# ====================================================================================================
# 🏠 hub: ローカル Gitea / Forgejo（nagoyaction hub …）
# Local Gitea/Forgejo control, extracted from OneLaunchNumerousModules.
# ====================================================================================================

PY = Path(__file__).resolve()
OLNM_HOME = Path(os.environ.get("OLNM_HOME", Path.home() / ".olnm"))
DIAL_FILE = Path(os.environ.get("DIAL_FILE", OLNM_HOME / "dial"))
DIALS = {0: "🔌 offline", 1: "🏠 local", 2: "🔁 mirror", 3: "☁️ github"}
DIAL_NAMES = {"offline": 0, "local": 1, "mirror": 2, "github": 3}  # the file keeps the digit; names are for people


def dial_level(value: int | str) -> int:
    """offline|local|mirror|github (or 0-3) → 0-3. Raises ValueError for anything else."""
    if isinstance(value, int) and not isinstance(value, bool) and value in DIALS:
        return value
    text = str(value).strip().lower()
    if text in DIAL_NAMES:
        return DIAL_NAMES[text]
    if text.isdigit() and int(text) in DIALS:
        return int(text)
    raise ValueError(f"dial must be one of {', '.join(DIAL_NAMES)} (or 0-3), not {value!r}")


def dial_label(level: int) -> str:
    """'🔁 mirror (2)': the name first, the stored digit after it."""
    return f"{DIALS[level]} ({level})"

def read_dial(default: int = 3) -> int:
    """Current dial (0..3); unset or unreadable = 3 (plain online box)."""
    try:
        return dial_level(DIAL_FILE.read_text().strip())
    except (OSError, ValueError):
        return default


def _write_dial(level: int) -> None:
    DIAL_FILE.parent.mkdir(parents=True, exist_ok=True)
    DIAL_FILE.write_text(f"{level}\n")


def dial(level: int | str | None = None) -> int:
    """Show or set the dial (offline|local|mirror|github or 0-3). When the local forge exists, also start/stop it and re-point every repo's origin."""
    if level is None:
        lv = read_dial()
        print(f"🎛️  {dial_label(lv)}  ({DIAL_FILE})")
        return lv
    try:
        level = dial_level(level)
    except ValueError as error:
        raise SystemExit(f"❌ {error}") from None
    try:
        if FSTATE.exists():
            _hub_apply(level)
        _write_dial(level)
    except (Exception, SystemExit):
        print("❌ dial change did not complete; inspect forge and repository remotes before retrying. "
              "Earlier side effects are not automatically rolled back.", file=sys.stderr)
        raise
    print(f"🎛️  → {dial_label(level)}" + ("  🌍 one-liners stubbed" if level <= 1 else ""))
    return level


# ───────────────────────── 🏠 hub: local GitHub-like forge (Gitea / Forgejo) ─────────────────────────
FORGE = OLNM_HOME / "forge"
BIN, DATA, BARE, LOG = FORGE / "bin" / "forge", FORGE / "data", FORGE / "bare", FORGE / "log"
INI, PID, FSTATE = FORGE / "app.ini", FORGE / "forge.pid", FORGE / "state.json"
# 🧬 flavors: Gitea (default: since 2016, MIT, released on GitHub) or Forgejo (its 2022 fork, GPLv3+, released on Codeberg). Same CLI + API.
FLAVORS = {
    "forgejo": {"urls": ("https://codeberg.org/forgejo/forgejo/releases/download/v{v}/forgejo-{v}-linux-{arch}", "https://code.forgejo.org/forgejo/forgejo/releases/download/v{v}/forgejo-{v}-linux-{arch}"),
                "latest": ("https://codeberg.org/api/v1/repos/forgejo/forgejo/releases/latest", "https://code.forgejo.org/api/v1/repos/forgejo/forgejo/releases/latest")},
    "gitea": {"urls": ("https://github.com/go-gitea/gitea/releases/download/v{v}/gitea-{v}-linux-{arch}", "https://dl.gitea.com/gitea/{v}/gitea-{v}-linux-{arch}"),
              "latest": ("https://api.github.com/repos/go-gitea/gitea/releases/latest", "https://github.com/go-gitea/gitea/releases/latest")},
}
VERIFIED = {"gitea": "1.27.3"}  # ✅ end-to-end checked with olnm; used when the "latest" lookup is blocked but downloads are not
GH_LABELS = {"bug": "d73a4a", "enhancement": "a2eeef", "documentation": "0075ca", "question": "d876e3", "help wanted": "008672", "good first issue": "7057ff", "wontfix": "ffffff", "duplicate": "cfd3d7"}
APP_INI = """\
APP_NAME = NagoyAction hub
RUN_MODE = prod
WORK_PATH = {home}
[server]
PROTOCOL = http
HTTP_ADDR = 127.0.0.1
HTTP_PORT = {port}
ROOT_URL = http://localhost:{port}/
PUBLIC_URL_DETECTION = legacy
DISABLE_SSH = true
OFFLINE_MODE = true
[database]
DB_TYPE = sqlite3
PATH = {data}/forge.db
[repository]
ROOT = {data}/repos
DEFAULT_BRANCH = main
[security]
INSTALL_LOCK = true
SECRET_KEY = {secret}
[service]
DISABLE_REGISTRATION = true
REQUIRE_SIGNIN_VIEW = false
[mailer]
ENABLED = false
[log]
MODE = file
ROOT_PATH = {log}
[actions]
ENABLED = true
[mirror]
ENABLED = true
DEFAULT_INTERVAL = 1h
"""
_NOPROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _sh(*cmd: str, cwd: Path | None = None, check: bool = True) -> str:
    r = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if check and r.returncode:
        raise SystemExit(f"❌ {' '.join(cmd)}\n{r.stderr.strip()}")
    return r.stdout.strip()


def _open(req: urllib.request.Request | str, timeout: int):
    url = req.full_url if isinstance(req, urllib.request.Request) else req
    opener = _NOPROXY if url.startswith(("http://127.0.0.1", "http://localhost")) else urllib.request.build_opener()
    return opener.open(req, timeout=timeout)


def _fetch(url: str, dest: Path | None = None, timeout: int = 120) -> bytes:
    with _open(urllib.request.Request(url, headers={"User-Agent": "nagoyaction"}), timeout) as r:
        data = r.read()
    if dest:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return data


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _fstate() -> dict:
    return json.loads(FSTATE.read_text()) if FSTATE.exists() else {"port": 3000, "user": "admin", "repos": {}}


def _fsave(st: dict) -> None:
    FORGE.mkdir(parents=True, exist_ok=True)
    FSTATE.write_text(json.dumps(st, indent=2, ensure_ascii=False) + "\n")
    FSTATE.chmod(0o600)


def _forge(*args: str, check: bool = True) -> str:
    if not BIN.exists():
        raise SystemExit("❌ forge binary missing → hubdial install")
    return _sh(str(BIN), "--config", str(INI), *args, check=check)


def _running() -> int:
    if PID.exists():
        try:
            pid = int(PID.read_text() or 0)
            os.kill(pid, 0)
            return pid
        except (OSError, ValueError):
            PID.unlink(missing_ok=True)
    return 0


def hub_port() -> int:
    """Port of the local forge."""
    return _fstate()["port"]


def _latest_version(flavor: str = "gitea") -> str:
    for url in FLAVORS[flavor]["latest"]:
        try:
            if url.startswith("https://github.com/"):  # release page redirects to /tag/vX.Y.Z
                with _open(urllib.request.Request(url, headers={"User-Agent": "nagoyaction"}), 20) as r:
                    return r.geturl().rsplit("/v", 1)[1]
            return json.loads(_fetch(url, timeout=20))["tag_name"].lstrip("v")
        except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError, TimeoutError):
            continue
    if v := VERIFIED.get(flavor):
        print(f"↪️  latest {flavor} unknown (lookup blocked) → verified {v}")
        return v
    other = "gitea" if flavor == "forgejo" else "forgejo"
    raise SystemExit(f"❌ cannot reach {flavor} releases → try --flavor {other}, or install --from FILE")


def hub_bundle(dest: str = "carry", version: str = "latest", arch: str = "amd64", flavor: str = "gitea") -> Path:
    """🌍 Download the forge binary + .sha256 into DEST and copy nagoyaction.py beside it — carry DEST into a closed network."""
    if flavor not in FLAVORS:
        raise SystemExit(f"❌ flavor must be one of {', '.join(FLAVORS)}")
    v = _latest_version(flavor) if version == "latest" else version
    out = Path(dest)
    name = f"{flavor}-{v}-linux-{arch}"
    for tmpl in FLAVORS[flavor]["urls"]:
        url = tmpl.format(v=v, arch=arch)
        try:
            print(f"⬇️  {url}")
            binary = _fetch(url, out / name, timeout=900)
            want = _fetch(url + ".sha256", out / f"{name}.sha256", timeout=60).split()[0].decode()
            break
        except urllib.error.URLError as e:
            print(f"⚠️  {url.split('/')[2]}: {e}")
    else:
        raise SystemExit(f"❌ download failed on all hosts → try --flavor {'gitea' if flavor == 'forgejo' else 'forgejo'}")
    if hashlib.sha256(binary).hexdigest() != want:
        raise SystemExit("❌ sha256 mismatch")
    shutil.copy2(PY, out / PY.name)
    print(f"✅ sha256 ok → 🎒 {out}/  (offline: python3 nagoyaction.py hub install --from {out}/{name})")
    return out / name


def hub_install(version: str = "latest", src: str | None = None, sha: str | None = None, flavor: str = "gitea") -> Path:
    """Place the forge binary at ~/.olnm/forge/bin/forge. Online: download+verify. Offline: --from carried file (checked against sha or sidecar .sha256)."""
    if src:
        path = Path(src)
        if not path.is_file():
            raise SystemExit(f"❌ no such file: {src}")
        side = path.with_name(path.name + ".sha256")
        want = sha or (side.read_text().split()[0] if side.exists() else None)
        if want and _sha256(path) != want:
            raise SystemExit("❌ sha256 mismatch for carried binary")
    else:
        path = hub_bundle(str(FORGE / "bundle"), version, flavor=flavor)
    BIN.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, BIN)
    BIN.chmod(0o755)
    print(f"📦 {BIN} ← {path.name}")
    try:
        print(f"🔖 {_forge('--version', check=False) or 'installed'}")
    except OSError as e:
        print(f"⚠️  binary not runnable here: {e}")
    return BIN


def hub_init(port: int = 3000, user: str = "admin", password: str | None = None, email: str = "admin@localhost") -> dict:
    """Write app.ini (sqlite, 127.0.0.1 only, no SSH/mail/sign-up), migrate, create admin + API token, set git auth."""
    for d in (DATA, BARE, LOG):
        d.mkdir(parents=True, exist_ok=True)
    st = _fstate()
    if not INI.exists():
        INI.write_text(APP_INI.format(home=FORGE, port=port, data=DATA, log=LOG, secret=secrets.token_urlsafe(48)))
        INI.chmod(0o600)
    _forge("migrate")
    pw = password or secrets.token_urlsafe(16)
    out = _forge("admin", "user", "create", "--admin", "--username", user, "--password", pw, "--email", email, "--must-change-password=false", check=False)
    created = "already exists" not in out.lower()
    tok = _forge("admin", "user", "generate-access-token", "--username", user, "--token-name", f"nagoyaction-{int(time.time())}", "--scopes", "all", "--raw")
    st.update(port=port, user=user, token=tok.strip().splitlines()[-1])
    if created:
        st["password"] = pw
    _fsave(st)
    if not DIAL_FILE.exists():
        _write_dial(1)
    basic = base64.b64encode(f"{user}:{st['token']}".encode()).decode()
    _sh("git", "config", "--global", "--replace-all", f"http.http://localhost:{port}/.extraHeader", f"Authorization: Basic {basic}")
    print(f"🏗️  http://localhost:{port}  user={user}" + (f"  password={pw}" if created else "  (user existed)"))
    print(f"🔑 token → {FSTATE}   🔐 git auth → ~/.gitconfig")
    return st


def hub_up() -> int:
    """Start the forge in the background."""
    if pid := _running():
        print(f"🏠 already up pid={pid}")
        return pid
    if os.geteuid() == 0:
        print("⚠️  running as root: Gitea / Forgejo refuse to serve as root → run as a normal user")
    LOG.mkdir(parents=True, exist_ok=True)
    with (LOG / "web.out").open("a") as output:
        p = subprocess.Popen([str(BIN), "--config", str(INI), "web"], stdout=output,
                             stderr=subprocess.STDOUT, start_new_session=True)
    try:
        PID.write_text(str(p.pid))
        port = hub_port()
        for _ in range(60):
            if p.poll() is not None:
                raise SystemExit(f"❌ forge exited before becoming healthy → {LOG / 'web.out'}")
            try:
                _fetch(f"http://127.0.0.1:{port}/api/healthz", timeout=2)
                if p.poll() is not None:
                    raise SystemExit(f"❌ forge exited during startup → {LOG / 'web.out'}")
                print(f"🏠 up pid={p.pid} → http://localhost:{port}")
                return p.pid
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                time.sleep(0.5)
        raise SystemExit(f"❌ forge health check timed out → {LOG / 'web.out'}")
    except BaseException:
        # Only stop the child created by this call, never a PID read from shared state.
        stopped = p.poll() is not None
        try:
            if not stopped:
                p.terminate()
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait(timeout=5)
                stopped = True
        except (OSError, subprocess.TimeoutExpired) as exc:
            print(f"⚠️  failed to stop startup child {p.pid}: {exc}; inspect {LOG / 'web.out'}",
                  file=sys.stderr)
        # A different manager may have replaced the PID file during startup.
        if stopped and PID.exists() and PID.read_text().strip() == str(p.pid):
            PID.unlink()
        raise


def hub_down() -> None:
    """Stop the forge."""
    if pid := _running():
        os.kill(pid, signal.SIGTERM)
        PID.unlink(missing_ok=True)
        print(f"🛑 stopped pid={pid}")


def hub_status() -> dict:
    """Dial, forge state, repo count."""
    st, pid, lv = _fstate(), _running(), read_dial()
    print(f"🎛️  {dial_label(lv)} | {'🟢 pid=' + str(pid) if pid else '⚪ down'} | 📚 {len(st['repos'])} | http://localhost:{st['port']}")
    return {"dial": lv, "pid": pid, "repos": st["repos"]}


def hub_logs(n: int = 40) -> str:
    """Tail the forge web log."""
    f = LOG / "web.out"
    out = "\n".join(f.read_text(errors="replace").splitlines()[-n:]) if f.exists() else "(no log yet)"
    print(out)
    return out


def hub_api(method: str, path: str, data: dict | None = None, token: str | None = None, base: str | None = None):
    """Gitea / Forgejo REST v1 (GitHub-shaped): hub_api('GET', '/user/repos')."""
    st = _fstate()
    url = (base or f"http://127.0.0.1:{st['port']}/api/v1") + path
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, method=method.upper(), headers={"Authorization": f"token {token or st.get('token', '')}", "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with _open(req, 30) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raise SystemExit(f"❌ {method} {path} → {e.code} {e.read().decode(errors='replace')[:300]}")


def _github_token() -> str:
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not tok and shutil.which("gh"):
        tok = _sh("gh", "auth", "token", check=False)
    if not tok:
        raise SystemExit("❌ dial 2 mirroring needs GITHUB_TOKEN or `gh auth login`")
    return tok


def _ensure_forge_repo(name: str, private: bool = True) -> None:
    if name not in {r["name"] for r in (hub_api("GET", "/user/repos?limit=200") or [])}:
        hub_api("POST", "/user/repos", {"name": name, "private": private, "default_branch": "main", "auto_init": False})
        print(f"  🆕 forge repo {name}")


def _point_origin(p: Path, level: int, st: dict) -> str:
    r = st["repos"][str(p)]
    target = "bare" if level == 0 else ("github" if level == 3 and r.get("github") else "local")
    url = _sh("git", "remote", "get-url", target, cwd=p, check=False) or _sh("git", "remote", "get-url", "bare", cwd=p)
    _sh("git", "remote", "remove", "origin", cwd=p, check=False)
    _sh("git", "remote", "add", "origin", url, cwd=p)
    print(f"  🎯 {r['name']}: origin → {target}")
    return target


def _ensure_push_mirror(r: dict, st: dict) -> None:
    if not r.get("github"):
        return
    orp, gh_url = f"{st['user']}/{r['name']}", f"https://github.com/{r['github']}.git"
    if any(m.get("remote_address", "").rstrip("/") == gh_url for m in hub_api("GET", f"/repos/{orp}/push_mirrors") or []):
        return
    hub_api("POST", f"/repos/{orp}/push_mirrors", {"remote_address": gh_url, "remote_username": r["github"].split("/")[0], "remote_password": _github_token(), "interval": "1h", "sync_on_commit": True})
    print(f"  🔁 push-mirror → {r['github']}")


def _hub_apply(level: int) -> None:
    st = _fstate()
    if level == 0:
        hub_down()
    elif BIN.exists() and INI.exists():
        hub_up()
    for path, r in st["repos"].items():
        p = Path(path)
        if not p.exists():
            continue
        _point_origin(p, level, st)
        if level >= 1 and _running():
            _ensure_forge_repo(r["name"], r.get("private", True))
            if level == 2:
                _ensure_push_mirror(r, st)


def hub_repo_add(path: str = ".", github: str | None = None, private: bool = True) -> dict:
    """Register a working tree: forge repo + bare backup, remotes `local` `bare` (`github`), origin by dial."""
    p = Path(path).resolve()
    if not (p / ".git").exists():
        _sh("git", "init", "-q", "-b", "main", cwd=p)
    st, name = _fstate(), p.name
    bare = BARE / f"{name}.git"
    if not bare.exists():
        bare.parent.mkdir(parents=True, exist_ok=True)
        _sh("git", "init", "-q", "--bare", "-b", "main", str(bare))
    if _running():
        _ensure_forge_repo(name, private)
    else:
        print("⚠️  forge down; repo is created on next `olnm_dial 1` / `hubdial up`")
    remotes = {"local": f"http://localhost:{st['port']}/{st['user']}/{name}.git", "bare": str(bare)}
    if github:
        remotes["github"] = f"https://github.com/{github}.git"
    for rname, url in remotes.items():
        _sh("git", "remote", "remove", rname, cwd=p, check=False)
        _sh("git", "remote", "add", rname, url, cwd=p)
    st["repos"][str(p)] = {"name": name, "github": github, "private": private}
    _fsave(st)
    print(f"📚 {name}  " + "  ".join(f"{k}={v}" for k, v in remotes.items()))
    _point_origin(p, read_dial(), st)
    return st["repos"][str(p)]


def hub_repo_ls() -> dict:
    """Registered repos."""
    repos = _fstate()["repos"]
    for path, r in repos.items():
        print(f"📚 {r['name']:24} {path}  {('☁️ ' + r['github']) if r.get('github') else ''}")
    return repos


def hub_repo_rm(path: str = ".") -> None:
    """Unregister a working tree (nothing deleted)."""
    st = _fstate()
    st["repos"].pop(str(Path(path).resolve()), None)
    _fsave(st)
    print("🗑️  unregistered")


def hub_sync() -> dict:
    """Push every registered repo to bare / local / github (github only at dial ≥2)."""
    st, lv, res = _fstate(), read_dial(), {}
    for path, r in st["repos"].items():
        p = Path(path)
        if not p.exists():
            continue
        for rem in ("bare", "local", "github"):
            if (rem == "local" and not _running()) or (rem == "github" and lv < 2):
                continue
            if _sh("git", "remote", "get-url", rem, cwd=p, check=False):
                ok = subprocess.run(["git", "push", "-q", "--all", rem], cwd=p, capture_output=True).returncode == 0
                res[f"{r['name']}:{rem}"] = ok
                print(f"  {'✅' if ok else '⚠️ '} {r['name']} → {rem}")
    return res


def _owner_repo(path: str = ".") -> str:
    st = _fstate()
    r = st["repos"].get(str(Path(path).resolve()))
    if not r:
        raise SystemExit("❌ not a registered repo → hubadd")
    return f"{st['user']}/{r['name']}"


def hub_issue_ls(path: str = ".", state: str = "open") -> list:
    """Issues of the current repo."""
    items = hub_api("GET", f"/repos/{_owner_repo(path)}/issues?state={state}&type=issues") or []
    for i in items:
        print(f"🐛 #{i['number']:<4} {i['title']}  {' '.join('🏷️' + l['name'] for l in i.get('labels', []))}")
    return items


def hub_issue_new(title: str, body: str = "", labels: list[str] | None = None, path: str = ".") -> dict:
    """New issue; labels by name (unknown names are skipped)."""
    orp = _owner_repo(path)
    have = {l["name"]: l["id"] for l in hub_api("GET", f"/repos/{orp}/labels") or []} if labels else {}
    it = hub_api("POST", f"/repos/{orp}/issues", {"title": title, "body": body, "labels": [have[n] for n in labels or [] if n in have]})
    print(f"🐛 #{it['number']} {it['html_url']}")
    return it


def hub_pr_ls(path: str = ".") -> list:
    """Open pull requests."""
    items = hub_api("GET", f"/repos/{_owner_repo(path)}/pulls?state=open") or []
    for p in items:
        print(f"🔀 #{p['number']:<4} {p['head']['ref']} → {p['base']['ref']}  {p['title']}")
    return items


def hub_pr_new(title: str, head: str | None = None, base: str = "main", body: str = "", path: str = ".") -> dict:
    """PR from the current branch (pushed to `local` first)."""
    p = Path(path).resolve()
    head = head or _sh("git", "branch", "--show-current", cwd=p)
    _sh("git", "push", "-q", "-u", "local", head, cwd=p)
    orp = _owner_repo(path)
    for _ in range(30):  # the forge indexes pushed branches asynchronously
        with contextlib.suppress(SystemExit):
            hub_api("GET", f"/repos/{orp}/branches/{head}")
            break
        time.sleep(0.5)
    pr = hub_api("POST", f"/repos/{orp}/pulls", {"title": title, "head": head, "base": base, "body": body})
    print(f"🔀 #{pr['number']} {pr['html_url']}")
    return pr


def hub_labels(path: str = ".") -> None:
    """GitHub's default labels (bug, enhancement, …) in the current repo."""
    orp = _owner_repo(path)
    have = {l["name"] for l in hub_api("GET", f"/repos/{orp}/labels") or []}
    for name, color in GH_LABELS.items():
        if name not in have:
            hub_api("POST", f"/repos/{orp}/labels", {"name": name, "color": "#" + color})
    print(f"🏷️  labels ready in {orp}")


def hub_doctor() -> dict:
    """Binary, config, token, forge, git, gh, GitHub reachability."""
    st = _fstate()
    checks = {"binary": BIN.exists(), "app.ini": INI.exists(), "token": bool(st.get("token")), "forge up": bool(_running()), "git": bool(shutil.which("git")), "gh": bool(shutil.which("gh"))}
    try:
        _fetch("https://api.github.com", timeout=5)
        checks["github 🌍"] = True
    except Exception:
        checks["github 🌍"] = False
    print(" ".join(("✅ " if v else "❌ ") + k for k, v in checks.items()))
    return checks



def build_parser(prog: str = "nagoyaction hub"):
    ap = argparse.ArgumentParser(prog=prog)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("hub", prog=prog, help="🏠 local GitHub-like forge"); h = s.add_subparsers(dest="sub", required=True)  # main() adds "hub"; keep it out of usage
    x = h.add_parser("install", help="📦 🌍 download or --from carried binary"); x.add_argument("--version", default="latest", help="🏷️ release number such as 1.27.3 (default: latest)"); x.add_argument("--from", dest="src", help="📁 carried binary to place instead of downloading"); x.add_argument("--sha256", dest="sha", help="🔐 expected sha256 of --from (default: its .sha256 sidecar)"); x.add_argument("--flavor", choices=sorted(FLAVORS), default="gitea", help="🍵 forge to fetch")
    x = h.add_parser("bundle", help="🎒 🌍 binary + .sha256 + nagoyaction.py into DIR"); x.add_argument("dir", help="📁 directory to fill and carry"); x.add_argument("--version", default="latest", help="🏷️ release number such as 1.27.3 (default: latest)"); x.add_argument("--flavor", choices=sorted(FLAVORS), default="gitea", help="🍵 forge to fetch")
    x = h.add_parser("init", help="🏗️ config, db, admin, token"); x.add_argument("--port", type=int, default=3000, help="🔌 HTTP port on 127.0.0.1"); x.add_argument("--user", default="admin", help="👤 admin user name"); x.add_argument("--password", help="🔑 admin password (default: a random one)")
    for name, hp in (("up", "🟢 start"), ("down", "🛑 stop"), ("status", "📊 status"), ("doctor", "🩺 checks"), ("sync", "🔄 push to all remotes"), ("labels", "🏷️ GitHub default labels")):
        h.add_parser(name, help=hp)
    x = h.add_parser("logs", help="📜 tail log"); x.add_argument("-n", type=int, default=40, help="🔢 lines to show")
    x = h.add_parser("dial", help="🎛️ show / set: offline · local · mirror · github (0-3 also work)"); x.add_argument("level", nargs="?", choices=[*DIAL_NAMES, *map(str, DIALS)], metavar="level", help="offline | local | mirror | github (0-3 also work); omit to show")
    x = h.add_parser("repo", help="📚 register working trees"); r = x.add_subparsers(dest="repo_cmd", required=True)
    y = r.add_parser("add", help="➕ register a working tree"); y.add_argument("path", nargs="?", default=".", help="📁 working tree (default: .)"); y.add_argument("--github", help="owner/name"); y.add_argument("--public", action="store_true", help="🌐 public forge repo (default: private)")
    r.add_parser("ls", help="📋 registered trees"); y = r.add_parser("rm", help="➖ unregister a working tree"); y.add_argument("path", nargs="?", default=".", help="📁 working tree (default: .)")
    x = h.add_parser("api", help="🌐 raw REST"); x.add_argument("method", choices=["GET", "POST", "PATCH", "PUT", "DELETE"], help="🔤 HTTP method"); x.add_argument("path", help="🧭 path under /api/v1, e.g. /user/repos"); x.add_argument("--data", help="JSON body")
    x = h.add_parser("issue", help="🐛 issues"); i = x.add_subparsers(dest="issue_cmd", required=True)
    y = i.add_parser("ls", help="📋 list"); y.add_argument("--state", default="open", choices=["open", "closed", "all"], help="🔍 which issues")
    y = i.add_parser("new", help="➕ open"); y.add_argument("title", help="🏷️ title"); y.add_argument("--body", default="", help="📝 body"); y.add_argument("--label", action="append", default=[], help="🏷️ label name, repeatable (unknown names are skipped)")
    x = h.add_parser("pr", help="🔀 pull requests"); p = x.add_subparsers(dest="pr_cmd", required=True)
    p.add_parser("ls", help="📋 open ones"); y = p.add_parser("new", help="➕ open from a branch (pushed to `local` first)"); y.add_argument("title", help="🏷️ title"); y.add_argument("--head", help="🌿 source branch (default: current)"); y.add_argument("--base", default="main", help="🎯 target branch"); y.add_argument("--body", default="", help="📝 body")
    for x in (h.choices["status"], h.choices["doctor"], h.choices["dial"], h.choices["api"], r.choices["ls"], i.choices["ls"], p.choices["ls"]):
        _add_json_flag(x, "📋 the data it shows instead of the lines", default=False)
    _suggest(ap)
    return ap


def _suggest(parser: argparse.ArgumentParser) -> None:
    # 🤔 argparse 3.14+: "maybe you meant 'mirror'?" for choices and subcommands at every level; older Pythons ignore it
    parser.suggest_on_error = True
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for child in action.choices.values():
                _suggest(child)

def _hub_main(a: argparse.Namespace) -> None:
    fmt = getattr(a, "json_output", False)  # 📤 status / doctor / dial / api / ls: --format json|toon prints the data, not the 📋 lines
    with contextlib.redirect_stdout(io.StringIO()) if fmt else contextlib.nullcontext():
        match a.sub:
            case "install": result = hub_install(a.version, a.src, a.sha, a.flavor)
            case "bundle": result = hub_bundle(a.dir, a.version, flavor=a.flavor)
            case "init": result = hub_init(a.port, a.user, a.password)
            case "up": result = hub_up()
            case "down": result = hub_down()
            case "status": result = hub_status()
            case "doctor": result = hub_doctor()
            case "sync": result = hub_sync()
            case "labels": result = hub_labels()
            case "logs": result = hub_logs(a.n)
            case "dial": result = dial(a.level)
            case "repo": result = {"add": lambda: hub_repo_add(a.path, a.github, not a.public), "ls": hub_repo_ls, "rm": lambda: hub_repo_rm(a.path)}[a.repo_cmd]()
            case "api": result = hub_api(a.method, a.path, json.loads(a.data) if a.data else None)
            case "issue": result = hub_issue_ls(state=a.state) if a.issue_cmd == "ls" else hub_issue_new(a.title, a.body, a.label)
            case "pr": result = hub_pr_ls() if a.pr_cmd == "ls" else hub_pr_new(a.title, a.head, a.base, a.body)
    if fmt or a.sub == "api":
        try:
            print(_doc_text(result, fmt or "json", indent=2))
        except (OSError, ValueError) as error:
            raise SystemExit(f"❌ {error}") from None



def local_forge_main(argv=None, prog: str = "nagoyaction hub"):
    args = build_parser(prog).parse_args(["hub", *(sys.argv[1:] if argv is None else argv)])
    _hub_main(args)
    return 0


# ====================================================================================================
# 🧪 localci: ワークフローとテストを手元で検査する（nagoyaction localci … / actionlint）
# ローカル CI。GitHub Actions を待たずに、ワークフローとテストを手元で検査する。
#
#   python nagoyaction.py localci run --repeat 10
#   python nagoyaction.py localci run --repeat 10 --seed 7 --keep-going
#   python nagoyaction.py localci run --self-tests
#   python nagoyaction.py localci run --strict
#   python nagoyaction.py localci resolve --github-output
#
# `--repeat N` は同じ検査を N 回なぞらない。検査の一覧を seed でシャッフルし、
# ほぼ等しい N 個のシャードに分け、1 ラウンドに 1 シャードだけ実行する。
# 全ラウンドが終わると各検査はちょうど一度だけ走る。失敗したラウンドで止まり、
# ラウンド番号・シャードの中身・seed を出す。`--keep-going` で最後まで続ける。
#
# 既定の pytest は Aoi の `tests/` 全体。実行時に解決した SHA を `.localci/aoi`
# に checkout し、HEAD がその SHA であることを確かめてから、このリポジトリの
# tree を `nagoyaction/` に重ねる。`--self-tests` は Aoi を取らず
# `tests/test_localci.py` だけを実行する。
#
# 特定の固定値で通る検査は `substitute` で、そのラウンドの seed から別の値に差し替える。
# pytest では `-p nagoyaction` が同じ差し替えを monkeypatch する。
#
# 参照先（Aoi、myon-bioinformatics/myon-bioinformatics、vendor）の main SHA は
# `git ls-remote` と GitHub API の repository id 照合で実行時に解決する。
# SHA はソースに固定しない。`uses:` のピンが各アクションの最新リリースタグの
# コミットと一致するかは、既定では報告だけする。`--strict` で古い SHA ピンと、
# setup アクションの SHA でないピンを失敗にする。setup 以外の actions/* の
# メジャータグ `vN`（checkout、upload-artifact、download-artifact、cache など）は許す。
#
# workflow linter（jdx/jactionlint）の版もソースに固定しない。実行のたびに最新リリースを解決し、
# タグ・資産名・検証した sha256 を記録する。GitHub Actions では取得か検証に
# 失敗したら停止する。手元では、解決済みのタグだけ `go run ...@<tag>` に戻る。
# `.localci/refs.env` は追記しない。キーごとに1行へ原子的に書き換え、同じキーは
# 後の値を残し、並びはファイルに最初に出た順を保つ。
#
# 標準ライブラリだけ（Python 3.12+）。
# ====================================================================================================

class LocalCIError(Exception):
    pass


class Unreachable(LocalCIError):
    """GitHub が応答しない（経路なし・DNS・タイムアウト）。閉域網はここに来る。"""


SHA_RE = re.compile(r"^[0-9a-f]{40}$")
MAJOR_TAG_RE = re.compile(r"^v[0-9]+$")
# 親は setup をリリースの 40 桁 SHA にする。actions/setup-* と setup-uv。
_SETUP_ACTIONS = frozenset({
    "actions/setup-python",
    "actions/setup-node",
    "astral-sh/setup-uv",
})
_USES = re.compile(r"^[ \t]*(?:-[ \t]*)?uses:[ \t]*(?P<value>.+?)[ \t]*$", re.M)

# repository id はコミット SHA ではなく、取り違えを防ぐための公開の数値 ID。
@dataclass(frozen=True)
class Source:
    key: str
    env: str
    repo: str
    repository_id: int | None


SOURCES = (
    Source("aoi", "AOI_SHA", "myon-bioinformatics/Aoi", 1402862784),
    Source("myon_bioinformatics", "MYON_BIOINFORMATICS_SHA", "myon-bioinformatics/myon-bioinformatics", 638801160),
    Source("markdown", "MARKDOWN_SHA", "myon-bioinformatics/markdown", 1374546518),
    Source("pysaiyanweboo", "PYSAIYANWEBOO_SHA", "myon-bioinformatics/PySaiyanWeBoo", 1382466695),
)

_OS = {"Linux": "linux", "Darwin": "darwin", "Windows": "windows"}
_ARCH = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64", "i386": "386", "i686": "386"}
_active_rng: random.Random | None = None
_substitutions: list[dict] = []


@dataclass(frozen=True)
class Check:
    id: str
    kind: str
    target: str
    file: str = ""
    ref: str = ""
    repo: str = ""
    source: Source | None = None


@dataclass
class Outcome:
    status: str
    detail: str
    inputs: list[dict]

    @property
    def ok(self) -> bool:
        return self.status == "pass"


@dataclass
class Resolved:
    source: Source
    sha: str
    how: str
    repository_id: int


@dataclass(frozen=True)
class ActionlintRecord:
    tag: str
    asset: str
    sha256: str
    binary: Path | None
    via: str  # release | go | path、best effort では cache | none も
    note: str = ""  # best effort: 最新版を使えなかった理由


@dataclass
class RoundReport:
    number: int
    seed: int
    shard: list[str]
    passed: bool
    failed_check: str | None
    lines: list[str]
    skipped: int = 0
    not_run: int = 0
    pytest_skipped: int = 0
    batch_error: str = ""

    @property
    def confirmed_pass(self) -> bool:
        return self.passed and bool(self.shard) and not (self.skipped or self.not_run)


@dataclass
class PlanReport:
    master_seed: int
    rounds: list[RoundReport]
    stopped: bool

    @property
    def passed_rounds(self) -> int:
        return sum(1 for r in self.rounds if r.confirmed_pass)


def substitute(name: str, value, draw):
    """固定値を返す。ラウンドの seed が有効なときは draw(rng) に差し替える。"""
    rng = _active_rng
    if rng is None:
        return value
    drawn = draw(rng)
    _substitutions.append({"name": name, "fixed": value, "value": drawn})
    return drawn


def take_substitutions() -> list[dict]:
    found = list(_substitutions)
    _substitutions.clear()
    return found


class use_seed:
    def __init__(self, seed: int):
        self.seed = seed
        self.previous = None

    def __enter__(self) -> random.Random:
        global _active_rng
        self.previous = _active_rng
        _substitutions.clear()
        _active_rng = random.Random(self.seed)
        return _active_rng

    def __exit__(self, *exc) -> None:
        global _active_rng
        _active_rng = self.previous


def mix_seed(master: int, *parts: object) -> int:
    material = ":".join([str(master), *map(str, parts)]).encode()
    return int.from_bytes(hashlib.sha256(material).digest()[:8], "big")


def split_shards(items: list, repeat: int, seed: int) -> list[list]:
    """seed でシャッフルし、各要素がちょうど一つのシャードに入るよう N 等分する。"""
    if repeat < 1:
        raise ValueError("repeat must be >= 1")
    ordered = list(items)
    random.Random(seed).shuffle(ordered)
    total = len(ordered)
    base, extra = divmod(total, repeat)
    shards: list[list] = []
    start = 0
    for i in range(repeat):
        size = base + (1 if i < extra else 0)
        shards.append(ordered[start:start + size])
        start += size
    return shards


def shard_for_round(items: list, repeat: int, round_no: int, seed: int) -> list:
    if not 1 <= round_no <= repeat:
        raise ValueError(f"round {round_no} is outside 1..{repeat}")
    return split_shards(items, repeat, seed)[round_no - 1]


def confidence_line(passed: int, total: int, completed: int, stopped: bool) -> str:
    text = f"confidence: {passed}/{total} rounds passed, {completed}/{total} completed"
    if stopped:
        return text + "; stopped"
    return text


def _strip_yaml_comment(text: str) -> str:
    if text[:1] in {"'", '"'}:
        quote = text[0]
        end = text.find(quote, 1)
        if end != -1:
            return text[1:end]
    mark = text.find(" #")
    if mark != -1:
        return text[:mark]
    return text


def parse_action_ref(value: str) -> dict | None:
    value = value.strip()
    if not value or value.startswith(("./", "docker://")) or "${{" in value:
        return None
    if "@" in value:
        left, ref = value.rsplit("@", 1)
    else:
        left, ref = value, ""
    parts = [p for p in left.split("/") if p]
    if len(parts) < 2:
        return None
    return {"repo": f"{parts[0]}/{parts[1]}", "path": "/".join(parts[2:]), "ref": ref.strip(), "raw": value}


def parse_uses(text: str) -> list[dict]:
    found = []
    for match in _USES.finditer(text):
        raw = _strip_yaml_comment(match.group("value").strip()).strip()
        parsed = parse_action_ref(raw)
        if parsed is None:
            continue
        parsed["line"] = text.count("\n", 0, match.start()) + 1
        found.append(parsed)
    return found


def is_setup_action(repo: str) -> bool:
    """親が 40 桁 SHA と `# vX.Y.Z` で書く setup アクション。"""
    return repo in _SETUP_ACTIONS or repo.startswith("actions/setup-")


def allows_major_tag(repo: str) -> bool:
    """setup 以外の actions/* は動くメジャータグ vN でよい。"""
    return repo.startswith("actions/") and not is_setup_action(repo)


def classify_pin(ref: str, latest: tuple[str, str] | None, repo: str = "") -> str:
    """latest は (tag, commit SHA)。リリースが無ければ None。

    setup 以外の actions/* のメジャータグ vN は major。
    それ以外で SHA でないピンは unpinned。
    SHA でリリースが無ければ no-release。一致すれば match、違えば outdated。
    🔁 自作（myon-bioinformatics/*）の main は main（固定せず main を追う、2026-11-28）。
    """
    if ref == "main" and repo.split("/")[0].casefold() == "myon-bioinformatics":
        return "main"
    if MAJOR_TAG_RE.fullmatch(ref) and allows_major_tag(repo):
        return "major"
    if not SHA_RE.fullmatch(ref.lower()):
        return "unpinned"
    if latest is None:
        return "no-release"
    _tag, sha = latest
    if ref.lower() == sha.lower():
        return "match"
    return "outdated"


def pin_fails(status: str, strict: bool) -> bool:
    """major は setup 以外の actions/* の動くメジャータグ。`--strict` でも失敗にしない。"""
    return strict and status in {"outdated", "unpinned"}


def github_token(env: dict | None = None) -> str:
    env = os.environ if env is None else env
    return env.get("GITHUB_TOKEN") or env.get("GH_TOKEN") or ""


def github_json(url: str, token: str, opener=urllib.request.urlopen, timeout: float = 60):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "nagoyaction-localci"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, headers=headers)
    try:
        with opener(req, timeout=timeout) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as exc:
        raise LocalCIError(f"GitHub API {exc.code} for {url}") from exc
    except json.JSONDecodeError as exc:
        raise LocalCIError(f"GitHub API failed for {url}: {exc}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise Unreachable(f"GitHub API failed for {url}: {exc}") from exc


def fetch_bytes(url: str, token: str, opener=urllib.request.urlopen, timeout: float = 60) -> bytes:
    headers = {"User-Agent": "nagoyaction-localci"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, headers=headers)
    retried = False
    while True:
        try:
            with opener(req, timeout=timeout) as resp:
                return resp.read()
        except RemoteDisconnected as exc:
            if retried:
                raise LocalCIError(f"download failed for {url}: {exc}") from exc
            retried = True
            print("actionlint download disconnected; retrying once", file=sys.stderr)
        except urllib.error.HTTPError as exc:
            raise LocalCIError(f"download {exc.code} for {url}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise LocalCIError(f"download failed for {url}: {exc}") from exc


def git_env(base: dict | None = None) -> dict:
    env = dict(os.environ if base is None else base)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GCM_INTERACTIVE"] = "never"
    env["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes"
    return env


def sources_for(root: Path) -> list[Source]:
    found = list(SOURCES)
    seen = {s.repo.lower() for s in found}
    lock = root / "vendor.lock.json"
    if not lock.is_file():
        return found
    try:
        data = json.loads(lock.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LocalCIError(f"vendor.lock.json: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema") != "vendor-lock/1" or not isinstance(data.get("files"), list):
        raise LocalCIError("expected vendor-lock/1 files list")
    for item in data["files"]:
        repo = item.get("repository") if isinstance(item, dict) else None
        if not isinstance(repo, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or any(part in (".", "..") for part in repo.split("/")):
            raise LocalCIError("invalid vendor repository identity")
        if repo.lower() not in seen:
            key = re.sub(r"[^A-Za-z0-9]+", "_", repo).strip("_").upper()
            found.append(Source(key.lower(), key + "_SHA", repo, None))
            seen.add(repo.lower())
    return found


def resolve_source(source: Source, ref_input: str = "") -> Resolved:
    """Resolve canonical public repository identity and exact branch or commit."""
    ghi = _link_provider("gh_identity")
    if ghi is None:
        raise LocalCIError("canonical gh_identity.py is not present")
    ref = ref_input.strip() or "main"
    try:
        with ghi.operation(timeout=60):
            repository_id = source.repository_id
            if repository_id is None:
                # A newly enrolled source has no recorded ID yet. Obtain it
                # through GHI, then require the same ID in strict verification.
                repository_id = ghi.repository(source.repo, timeout=60)["id"]
            result = ghi.verified_repo_ref(source.repo, ref, expected_id=repository_id,
                                           expected_branch="main", timeout=60)
    except ghi.Error as exc:
        error = Unreachable if exc.code in ("transport_error", "operation_timeout", "server_error") else LocalCIError
        raise error(f"{source.repo}: {exc.code}") from exc
    except ValueError as exc:
        raise LocalCIError(f"{source.repo}: {exc}") from exc
    how = "commit" if result["ref"] == result["sha"] else result["ref"]
    return Resolved(source, result["sha"], how, result["repository_id"])


def resolve_sources(root: Path, aoi_ref: str = "") -> list[Resolved]:
    return [resolve_source(source, aoi_ref if source.key == "aoi" else "")
            for source in sources_for(root)]


def provenance_mode(event_name: str, github_ref: str) -> str:
    if event_name == "schedule":
        return "strict"
    if event_name == "push" and github_ref == "refs/heads/main":
        return "strict"
    return "report-only"


_ENV_HEADER = "# localci resolved refs. source: gh_identity verified_repo_ref"
_ENV_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def env_pairs(resolved: list[Resolved]) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for item in resolved:
        pairs.append((item.source.env, item.sha))
        pairs.append((f"{item.source.env.removesuffix('_SHA')}_REPOSITORY_ID", str(item.repository_id)))
    return pairs


def actionlint_pairs(record: ActionlintRecord) -> list[tuple[str, str]]:
    pairs = [("ACTIONLINT_TAG", record.tag), ("ACTIONLINT_ASSET", record.asset)]
    if record.sha256:
        pairs.append(("ACTIONLINT_SHA256", record.sha256))
    return pairs


def merge_env_lines(existing: str, updates: list[tuple[str, str]], *,
                    header: str | None = None, drop: tuple[str, ...] = ()) -> str:
    """同じキーは後の値を残す。並びは最初に出た順で、新しいキーは末尾に足す。"""
    order: list[str] = []
    values: dict[str, str] = {}
    kept = header
    for raw in existing.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            if kept is None:
                kept = line
            continue
        key, sep, value = line.partition("=")
        if sep == "" or _ENV_KEY.fullmatch(key) is None:
            continue
        if key not in values:
            order.append(key)
        values[key] = value
    for key, value in updates:
        if key not in values:
            order.append(key)
        values[key] = value
    for key in drop:
        if key in values:
            del values[key]
            order.remove(key)
    lines: list[str] = []
    if kept:
        lines.append(kept)
    lines.extend(f"{key}={values[key]}" for key in order)
    if not lines:
        return ""
    return "\n".join(lines) + "\n"


def atomic_write_text(path: Path, text: str) -> None:
    """同じディレクトリへ書いてから replace する。失敗しても宛先の中身は残る。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(name, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def rewrite_env_file(path: Path, updates: list[tuple[str, str]], *,
                     header: str | None = None, drop: tuple[str, ...] = ()) -> None:
    existing = path.read_text(encoding="utf-8") if path.is_file() else ""
    atomic_write_text(path, merge_env_lines(existing, updates, header=header, drop=drop))


def format_env(resolved: list[Resolved]) -> str:
    return merge_env_lines("", env_pairs(resolved), header=_ENV_HEADER)


def write_env_file(path: Path, resolved: list[Resolved]) -> None:
    rewrite_env_file(path, env_pairs(resolved), header=_ENV_HEADER)


def write_actionlint_env(path: Path, record: ActionlintRecord) -> None:
    drop = () if record.sha256 else ("ACTIONLINT_SHA256",)
    rewrite_env_file(path, actionlint_pairs(record), drop=drop)


def format_github_output(resolved: list[Resolved]) -> str:
    lines = []
    for item in resolved:
        lines.append(f"{item.source.key}_sha={item.sha}")
        if item.source.key == "aoi":
            lines.append(f"sha={item.sha}")
    return "\n".join(lines) + ("\n" if lines else "")


def running_in_github_actions() -> bool:
    return os.environ.get("GITHUB_ACTIONS") == "true"


def format_actionlint_line(record: ActionlintRecord) -> str:
    sha = record.sha256 if record.sha256 else "unverified"
    via = f"go@{record.tag}" if record.via == "go" and record.tag else record.via
    return f"actionlint tag={record.tag} asset={record.asset} sha256={sha} via={via}"


def format_actionlint_env(record: ActionlintRecord) -> str:
    return merge_env_lines("", actionlint_pairs(record))


def format_run_summary(resolved: list[Resolved], actionlint: ActionlintRecord | None) -> str:
    """解決した参照先 SHA と、その隣に actionlint の解決結果を書く。"""
    lines = ["## Resolved repositories"]
    if not resolved:
        lines.append("No repository SHA was resolved.")
    for item in resolved:
        lines.append(f"- `{item.source.repo}` `{item.sha}` ({item.how}), repository id `{item.repository_id}`")
    lines.append("")
    lines.append("## actionlint")
    if actionlint is None or not actionlint.tag:
        lines.append("actionlint was not resolved.")
    else:
        lines.append(f"- Tag: `{actionlint.tag}`")
        lines.append(f"- Asset: `{actionlint.asset}`")
        if actionlint.sha256:
            lines.append(f"- sha256: `{actionlint.sha256}`")
        else:
            lines.append("- sha256: not verified")
        via = f"go@{actionlint.tag}" if actionlint.via == "go" else actionlint.via
        lines.append(f"- via: `{via}`")
    return "\n".join(lines) + "\n"


def append_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(text)


def format_step_summary(resolved: list[Resolved], mode: str) -> str:
    aoi = next((item for item in resolved if item.source.key == "aoi"), None)
    lines = ["## Aoi source"]
    if aoi is None:
        lines.append("Aoi was not resolved.")
    else:
        lines.append(f"Resolved `{aoi.sha}` from `{aoi.how}`.")
        lines.append(f"Repository id `{aoi.repository_id}`.")
        lines.append(f"Source-hash provenance: {mode}.")
    lines.append("")
    lines.append("## Referenced repositories")
    for item in resolved:
        lines.append(f"- `{item.source.repo}` `{item.sha}` ({item.how}), repository id `{item.repository_id}`")
    return "\n".join(lines) + "\n"


def latest_release(repo: str) -> tuple[str, str] | None:
    """Adapt the canonical release commit evidence to the pin policy."""
    ghi = _link_provider("gh_identity")
    if ghi is None:
        raise LocalCIError("canonical gh_identity.py is not present")
    try:
        release = ghi.latest_release_commit(repo, timeout=60)
    except ghi.Error as exc:
        error = Unreachable if exc.code in ("transport_error", "operation_timeout", "server_error") else LocalCIError
        raise error(f"{repo}: {exc.code}") from exc
    except ValueError as exc:
        raise LocalCIError(f"{repo}: {exc}") from exc
    return None if release is None else (release["tag"], release["sha"])


def workflow_files(root: Path) -> list[Path]:
    directory = root / ".github" / "workflows"
    if not directory.is_dir():
        return []
    return sorted(directory.glob("*.yml")) + sorted(directory.glob("*.yaml"))



# RFP checks operate on xprobe's real YAML mapping, never on a second YAML parser.
_RFP_COLLECTOR = "myon-bioinformatics/myon-bioinformatics/.github/workflows/reusable-junit-identity.yml@"
_RFP_FAILURE = "contains(needs.*.result,'failure')"
_RFP_EXPR = re.compile(r"\$\{\{.*?\}\}", re.S)


def _rfp_expression(value):
    if not isinstance(value, str):
        return ""
    value = value.strip()
    if value.startswith("${{") and value.endswith("}}"):
        value = value[3:-2]
    # Ignore expression formatting, never change a quoted string's contents.
    return "".join(part if part.startswith("'") else re.sub(r"\s+", "", part)
                   for part in re.split(r"('(?:[^']|'')*')", value))


def _rfp_needs(job):
    value = job.get("needs", [])
    if isinstance(value, str):
        return {value}
    if isinstance(value, list):
        return {item for item in value if isinstance(item, str)}
    return set()


def _rfp_gate(value):
    """Recognize the supported failure-safe, cancellation-aware gate forms.

    Other expressions need review rather than a guessed boolean evaluation.
    """
    expr = _rfp_expression(value)
    if expr in {"!cancelled()", "!cancelled()&&" + _RFP_FAILURE,
                "!cancelled()&&(" + _RFP_FAILURE + ")"}:
        return True
    prefix = "!cancelled()&&("
    suffix = "||" + _RFP_FAILURE + ")"
    if not (expr.startswith(prefix) and expr.endswith(suffix)):
        return False
    # The failure disjunct must be at the outer group's level, not nested
    # inside a condition or quoted string. GitHub still checks expression syntax.
    middle = expr[len(prefix):-len(suffix)]
    depth = 0
    quote = False
    for char in middle:
        if char == "'":
            quote = not quote
        elif not quote:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth < 0:
                    return False
    return bool(middle) and depth == 0 and not quote


def _rfp_inline_run(run):
    """Conservative direct-command subset, not a shell interpreter."""
    import shlex

    if not isinstance(run, str):
        return True
    # Expressions are data placeholders, not literal shell punctuation.
    # Expression injection/syntax is still checked by actionlint and review.
    command = _RFP_EXPR.sub("EXPRESSION", run)
    command = re.sub(r"\\\r?\n", " ", command)
    lines = [line.strip() for line in command.splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    # Exact platform bootstrap only; no arbitrary prologue or exception.
    if lines[:1] == ["set -euo pipefail"]:
        lines = lines[1:]
    if len(lines) != 1:
        return True
    line = lines[0]
    if "$(" in line or chr(96) in line:
        return True
    try:
        lexer = shlex.shlex(line, posix=False, punctuation_chars=";&|<>")
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return True
    if not tokens or any(re.fullmatch(r"[;&|<>]+", token) for token in tokens):
        return True
    if tokens[0] in {"if", "for", "while", "until", "case", "function", "eval",
                     "source", ".", "set", "export", "trap", "read", "cd"}:
        return True
    if re.match(r"^[A-Za-z_]\w*=", tokens[0]):
        return True  # use step env, not a shell assignment
    for index, token in enumerate(tokens[:-1]):
        executable = token.strip("'\"").replace("\\", "/").rsplit("/", 1)[-1].lower()
        if re.fullmatch(r"python(?:\d+(?:\.\d+)*)?(?:\.exe)?|(?:node|deno|bun|bash|sh|zsh|pwsh|powershell|ruby|perl)(?:\.exe)?", executable):
            for flag in tokens[index + 1:]:
                if flag in {"-c", "-e", "-p", "-Command", "-EncodedCommand",
                            "--eval", "--print", "--command"} or flag.startswith(("--eval=", "--command=")):
                    return True
                if flag in {"-m", "--module", "--"} or not flag.startswith("-"):
                    break
                if re.fullmatch(r"-[A-Za-z]*[ce]", flag):
                    return True
    return False


# These existing parent contracts accept executable shell inputs rather than
# data. Keep their names explicit; arbitrary with-values (JSON, paths, etc.)
# are not shell programs and must not be inspected as such.
_RFP_COMMAND_INPUTS = {
    "reusable-follow-main.yml": ("after", "check"),
    "reusable-stdlib-runtime.yml": ("commands",),
    "reusable-pages-static.yml": ("build",),
}


def _rfp_command_inputs(uses):
    if not isinstance(uses, str):
        return ()
    prefix = "myon-bioinformatics/myon-bioinformatics/.github/workflows/"
    local = "./.github/workflows/"
    if uses.startswith(prefix):
        filename, sep, ref = uses[len(prefix):].partition("@")
        if not sep or not ref:
            return ()
    elif uses.startswith(local):
        filename = uses[len(local):]
    else:
        return ()
    return _RFP_COMMAND_INPUTS.get(filename, ())


def _rfp_command_input(value, *, sequence=False):
    """Check declared commands without evaluating GitHub expressions or shell."""
    if isinstance(value, str) and not value.strip():
        return None  # optional disabled hook
    if not isinstance(value, str) or _RFP_EXPR.fullmatch(value.strip()):
        return "unverified"  # opaque executable input is not a verified command
    if sequence:
        # stdlib-runtime declares an ordered list of shell command lines.
        # Allow each direct invocation, not shell control flow or inline code.
        value = re.sub(r"\\\r?\n", " ", value)
        commands = [line for line in value.splitlines()
                    if line.strip() and not line.lstrip().startswith("#")]
        if not commands:
            return "unverified"
        if all(not _RFP_EXPR.fullmatch(line.strip()) and not _rfp_inline_run(line)
               for line in commands):
            return None
        return "imperative-input"
    return "imperative-input" if _rfp_inline_run(value) else None


def _rfp_steps(steps, location, finding, *, in_parallel=False):
    """Walk decoded steps, retaining native parallel member locations.

    YAML decoding remains with xprobe; native syntax and scheduling remain
    with the workflow linter and GitHub Actions. Containers do not exempt
    their members from command inspection or artifact-producer discovery.
    """
    if not isinstance(steps, list):
        finding("unverified", location, "expected a steps list")
        return
    for index, step in enumerate(steps, 1):
        member = f"{location}[{index}]"
        if not isinstance(step, dict):
            finding("unverified", member, "expected a step mapping")
            continue
        yield member, step
        if "parallel" in step:
            if in_parallel:
                finding("unverified", member + ".parallel",
                        "nested parallel group cannot be inspected")
            else:
                yield from _rfp_steps(step["parallel"], member + ".parallel", finding,
                                      in_parallel=True)


def rfp_workflow_findings(document, path):
    """Return policy findings for a parsed GitHub Actions workflow.

    Artifact names with expressions and arbitrary gate expressions are not
    evaluated. Review still owns semantic relevance and provider identity.
    """
    rows = []

    def finding(code, location, detail):
        rows.append({"code": code, "path": str(path), "location": location,
                     "detail": detail})

    if not isinstance(document, dict) or not isinstance(document.get("jobs"), dict):
        finding("unverified", "jobs", "expected a workflow jobs mapping")
        return rows
    jobs = document["jobs"]
    steps_by_job = {}
    for name, job in jobs.items():
        if not isinstance(job, dict):
            finding("unverified", str(name), "expected a job mapping")
            continue
        steps = job.get("steps", [])
        if not isinstance(steps, list):
            finding("unverified", str(name), "expected a steps list")
            continue
        steps_by_job[name] = list(_rfp_steps(steps, f"{name}.steps", finding))
    for name, steps in steps_by_job.items():
        job = jobs[name]
        for location, step in steps:
            if "run" in step and _rfp_inline_run(step["run"]):
                finding("imperative-run", location,
                        "use a canonical CLI, declared env/conditions or NagoyAction pipeline")
            step_uses = step.get("uses", "")
            if isinstance(step_uses, str) and step_uses.startswith("actions/github-script@"):
                options = step.get("with", {})
                script = options.get("script") if isinstance(options, dict) else None
                if script is not None and script != "":
                    finding("imperative-input", location + ".with.script",
                            "invoke the canonical checked-in CLI instead of embedded JavaScript")
        uses = job.get("uses", "")
        options = job.get("with", {})
        for key in _rfp_command_inputs(uses):
            if not isinstance(options, dict):
                finding("unverified", str(name) + ".with",
                        "expected a mapping of reusable workflow inputs")
                break
            if key in options:
                code = _rfp_command_input(options[key], sequence=key == "commands")
                if code:
                    finding(code, str(name) + ".with." + key,
                            "declare direct canonical commands; do not embed a shell program")
        if not isinstance(uses, str) or not (
            uses.startswith(_RFP_COLLECTOR)
            or uses == "./.github/workflows/reusable-junit-identity.yml"
        ):
            continue
        inputs = job.get("with", {})
        if not isinstance(inputs, dict):
            inputs = {}
        if _rfp_expression(inputs.get("producer-failed")) != _RFP_FAILURE:
            finding("producer-failed", str(name), "declare " + _RFP_FAILURE)
        if not _rfp_gate(job.get("if")):
            finding("failure-gate", str(name),
                    "use !cancelled() or an outer failure disjunct; review other gates")
        permissions = job.get("permissions", {})
        if not isinstance(permissions, dict) or permissions.get("contents") != "read" or permissions.get("actions") != "read" or any(v != "read" for v in permissions.values()):
            finding("collector-permissions", str(name), "declare read-only contents/actions")
        direct = _rfp_needs(job)
        required = set()
        pending = list(direct)
        seen = {name}
        while pending:
            ancestor = pending.pop()
            if ancestor in seen:
                continue
            seen.add(ancestor)
            producer = jobs.get(ancestor)
            if not isinstance(producer, dict):
                finding("unverified", str(name), "unknown needs job: " + ancestor)
                continue
            parents = _rfp_needs(producer)
            required.update(parents)
            pending.extend(parents - seen)
        # Also identify report-producing jobs when the expected artifact name
        # is statically visible. Dynamic matrix paths require human review.
        expected = inputs.get("expected-reports", "")
        if isinstance(expected, str):
            artifacts = set(re.findall(r'"([A-Za-z0-9_.-]+)/[^"]+\.xml"', expected))
            for producer_name, producer_steps in steps_by_job.items():
                for _, step in producer_steps:
                    if not str(step.get("uses", "")).startswith("actions/upload-artifact@"):
                        continue
                    options = step.get("with", {})
                    artifact = options.get("name") if isinstance(options, dict) else None
                    if isinstance(artifact, str) and artifact in artifacts:
                        required.add(producer_name)
        for missing in sorted(required - direct - {name}):
            finding("producer-needs", str(name), "include upstream producer " + missing)
    return rows


def rfp_workflow_check(root, *, load_yaml, paths=None):
    """Inspect actual YAML; no execution, downloads, checkout or repair."""
    root = Path(root).resolve()
    files = workflow_files(root) if paths is None else [root / path for path in paths]
    rows = []
    for path in sorted(set(files)):
        try:
            rel = path.resolve().relative_to(root)
            if path.suffix not in {".yml", ".yaml"} or not path.is_file():
                raise ValueError("not a workflow file")
            document = load_yaml(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError, RuntimeError) as exc:
            rows.append({"code": "unverified", "path": str(path), "location": "",
                         "detail": type(exc).__name__ + ": workflow could not be inspected"})
            continue
        if rel.parent == Path(".github/workflows") and (
                rel.name.lower() in {"ci.yml", "ci.yaml"} and rel.name != "ci.yml"
                or rel.name.lower() in {"python-tests.yml", "python-tests.yaml"}
                and not (root / ".github/workflows/ci.yml").is_file()):
            rows.append({"code": "primary-ci-name", "path": rel.as_posix(),
                         "location": "", "detail": "use ci.yml for the primary CI"})
        rows.extend(rfp_workflow_findings(document, rel.as_posix()))
    return rows


def _rfp_cli(root, args):
    if args.xprobe_source is None:
        raise LocalCIError("--rfp requires --xprobe-source pointing to reviewed xprobe.py")
    source = args.xprobe_source.resolve()
    try:
        spec = importlib.util.spec_from_file_location("_nagoyaction_rfp_xprobe", source)
        if spec is None or spec.loader is None:
            raise ValueError("invalid xprobe source")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        loader = module.load_yaml
        paths = args.paths_file.read_text(encoding="utf-8").splitlines() if args.paths_file else None
        if paths is not None:
            paths = [path for path in paths if path.strip()]
        files = workflow_files(root) if paths is None else paths
        if not files:
            raise LocalCIError("no workflows selected; RFP not verified")
        findings = rfp_workflow_check(root, load_yaml=loader, paths=files)
    except (OSError, ValueError, AttributeError, ImportError) as exc:
        raise LocalCIError("RFP inspection unavailable: " + type(exc).__name__) from exc
    try:
        report = _doc_text({"schema": "nagoyaction-rfp-workflow/1", "checked": len(files), "ok": not findings,
                            "findings": findings}, args.fmt, indent=2) + "\n"
    except (OSError, ValueError) as exc:
        raise LocalCIError("RFP report could not be written as " + args.fmt + ": " + type(exc).__name__) from exc
    # Emit exactly the same evidence to the original stdout and an optional
    # exclusive byte-preserving artifact; never rerun the inspection.
    sys.stdout.write(report)
    if args.rfp_report is not None:
        try:
            with args.rfp_report.open("xb") as stream:
                stream.write(report.encode("utf-8"))
        except OSError as exc:
            raise LocalCIError("RFP report could not be saved: " + type(exc).__name__) from exc
    return 1 if findings else 0


def actionlint_archive(version: str, system: str, machine: str) -> str:
    goos = _OS.get(system)
    goarch = _ARCH.get(machine)
    if not goos or not goarch:
        raise LocalCIError(f"unsupported platform {system}/{machine}")
    ext = "zip" if goos == "windows" else "tar.gz"
    return f"jactionlint_{version}_{goos}_{goarch}.{ext}"


def checksum_for(text: str, filename: str) -> str:
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 2 or not re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            continue
        name = parts[-1][1:] if parts[-1].startswith("*") else parts[-1]
        if name == filename:
            return parts[0].lower()
    raise LocalCIError(f"no checksum for {filename}")


def verify_bytes(data: bytes, expected: str, label: str) -> None:
    got = hashlib.sha256(data).hexdigest()
    if got != expected.lower():
        raise LocalCIError(f"checksum mismatch for {label}")


def _asset_digest(asset: dict) -> str | None:
    digest = str(asset.get("digest", ""))
    if digest.startswith("sha256:"):
        return digest.split(":", 1)[1].lower()
    return None


def extract_actionlint(archive: bytes, filename: str) -> bytes:
    name = "jactionlint.exe" if filename.endswith(".zip") else "jactionlint"
    if filename.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(archive)) as zf:
            member = next((info for info in zf.infolist() if Path(info.filename).name == name), None)
            if member is None or member.is_dir():
                raise LocalCIError("jactionlint binary missing from archive")
            return zf.read(member)
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        member = next((info for info in tar.getmembers() if Path(info.name).name == name and info.isfile()), None)
        if member is None or member.issym() or member.islnk():
            raise LocalCIError("jactionlint binary missing from archive")
        extracted = tar.extractfile(member)
        if extracted is None:
            raise LocalCIError("jactionlint binary missing from archive")
        return extracted.read()


_ACTIONLINT_RECORD = "jactionlint.record.json"
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _read_actionlint_record(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    sha = str(data.get("sha256", "")).lower()
    if not _HEX64.fullmatch(sha):
        return None
    return {"tag": str(data.get("tag", "")), "asset": str(data.get("asset", "")), "sha256": sha}


def _install_actionlint(cache: Path, release: dict, tag: str, version: str, filename: str, *,
                        token: str, opener) -> ActionlintRecord:
    dest = cache / "jactionlint" / version / ("jactionlint.exe" if filename.endswith(".zip") else "jactionlint")
    record_path = dest.parent / _ACTIONLINT_RECORD
    saved = _read_actionlint_record(record_path)
    if dest.is_file() and os.access(dest, os.X_OK) and saved and saved["tag"] == tag and saved["asset"] == filename:
        return ActionlintRecord(tag, filename, saved["sha256"], dest, "release")
    assets = {item.get("name"): item for item in release.get("assets", [])}
    archive_asset = assets.get(filename)
    checksum_name = f"jactionlint_{version}_checksums.txt"
    checksum_asset = assets.get(checksum_name)
    if not archive_asset or not checksum_asset:
        raise LocalCIError(f"jactionlint release is missing {filename}")
    archive = fetch_bytes(archive_asset["browser_download_url"], token, opener)
    checksum_bytes = fetch_bytes(checksum_asset["browser_download_url"], token, opener)
    archive_digest = _asset_digest(archive_asset)
    checksum_digest = _asset_digest(checksum_asset)
    if archive_digest:
        verify_bytes(archive, archive_digest, filename)
    if checksum_digest:
        verify_bytes(checksum_bytes, checksum_digest, checksum_name)
    expected = checksum_for(checksum_bytes.decode("utf-8", "replace"), filename).lower()
    verify_bytes(archive, expected, filename)
    payload = extract_actionlint(archive, filename)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(payload)
    dest.chmod(0o755)
    record_path.write_text(
        json.dumps({"tag": tag, "asset": filename, "sha256": expected}) + "\n",
        encoding="utf-8",
    )
    return ActionlintRecord(tag, filename, expected, dest, "release")


def ensure_actionlint(cache: Path, *, token: str = "", opener=urllib.request.urlopen,
                      system: str | None = None, machine: str | None = None) -> ActionlintRecord:
    """ネイティブ CI と同じ jactionlint v2.7.1 を解決する。

    取得と checksum/digest の検証に成功した sha256 だけを記録する。
    GitHub Actions では失敗したらそこで止まる。手元では、タグを解決できたときだけ
    Go のそのタグへ戻す（`@latest` には戻さない）。
    """
    system = system or sys.platform
    if system == "linux":
        system = "Linux"
    elif system == "darwin":
        system = "Darwin"
    elif system in {"win32", "windows"}:
        system = "Windows"
    if machine is None:
        if system == "Windows":
            machine = os.environ.get("PROCESSOR_ARCHITECTURE", "amd64")
        else:
            machine = os.uname().machine
    release = github_json("https://api.github.com/repos/jdx/arbitre/releases/tags/v2.7.1", token, opener)
    tag = str(release.get("tag_name", ""))
    version = tag[1:] if tag.startswith("v") else tag
    if not version:
        raise LocalCIError("jactionlint release has no tag")
    if tag != "v2.7.1":
        raise LocalCIError(f"expected jactionlint v2.7.1, got {tag}")
    try:
        filename = actionlint_archive(version, system, machine)
        return _install_actionlint(cache, release, tag, version, filename, token=token, opener=opener)
    except (LocalCIError, OSError) as exc:
        if running_in_github_actions():
            raise LocalCIError(f"jactionlint {tag}: {exc}") from exc
        asset = ""
        try:
            asset = actionlint_archive(version, system, machine)
        except LocalCIError:
            asset = ""
        return ActionlintRecord(tag, asset, "", None, "go")


def cached_actionlint(cache: Path) -> ActionlintRecord | None:
    """以前の実行が取得して検証した中で、いちばん新しい版。"""
    found = []
    for record_path in (cache / "jactionlint").glob(f"*/{_ACTIONLINT_RECORD}"):
        saved = _read_actionlint_record(record_path)
        binary = next((path for name in ("jactionlint", "jactionlint.exe")
                       if (path := record_path.parent / name).is_file() and os.access(path, os.X_OK)), None)
        if saved and binary:
            version = tuple(int(part) for part in re.findall(r"\d+", record_path.parent.name))
            found.append((version, ActionlintRecord(saved["tag"], saved["asset"], saved["sha256"], binary, "cache")))
    return max(found, key=lambda item: item[0])[1] if found else None


def local_actionlint(cache: Path, note: str, which=None) -> ActionlintRecord:
    """best effort: 最新版を使えないとき、検証済み版 → PATH の jactionlint → 無し（skip）。"""
    if record := cached_actionlint(cache):
        return ActionlintRecord(record.tag, record.asset, record.sha256, record.binary, "cache", note)
    if found := (which or shutil.which)("jactionlint"):
        return ActionlintRecord("", "", "", Path(found), "path", note)
    return ActionlintRecord("", "", "", None, "none", note)


def format_best_effort_line(record: ActionlintRecord) -> str:
    use = {"cache": f"取得済みの {record.tag} を使う", "path": f"PATH の {record.binary} を使う"}.get(record.via, "使えるものが無いので検査しない。jactionlint を PATH に置けば使う")
    return f"actionlint: 最新版を使えない（{record.note}）→ {use}"


def actionlint_argv(binary: Path | None, files: list[str], shellcheck: str | None,
                    go_ref: str | None = None) -> list[str]:
    if binary is not None:
        cmd = [str(binary)]
    elif go_ref and go_ref not in {"latest", "@latest"}:
        ref = go_ref[1:] if go_ref.startswith("@") else go_ref
        cmd = ["go", "run", f"github.com/jdx/jactionlint/v2/cmd/jactionlint@{ref}"]
    else:
        raise LocalCIError("actionlint tag was not resolved")
    # The correctness profile validates native parallel/background controls.
    # Runner labels and new syntax are checked, never hidden by an ignore rule.
    cmd.extend(["--profile", "correctness", "--color"])
    if shellcheck:
        cmd.extend(["--shellcheck", shellcheck])
    else:
        cmd.append("--shellcheck=")
    cmd.extend(files)
    return cmd


def shellcheck_path(which=shutil.which) -> str | None:
    return which("shellcheck")


def parse_collect_only(stdout: str) -> list[str]:
    """`--collect-only -q` の各行を node id として読む。空白や括弧を含む id も切らない。"""
    nodeids = []
    for line in stdout.splitlines():
        text = line.strip()
        if "::" not in text or text.startswith(("=", "-", "ERROR", "collected", "warning", "!", "<")):
            continue
        if " collected in " in text or text.endswith(" collected"):
            continue
        nodeids.append(text)
    return nodeids


def collect_pytest(paths: list[str], root: Path, runner=subprocess.run) -> tuple[list[str], list[str]]:
    if importlib_pytest() is None:
        return [], ["pytest が見つからない"]
    try:
        out = runner(
            [sys.executable, "-m", "pytest", "--collect-only", "-q", "--continue-on-collection-errors", *paths],
            cwd=root, capture_output=True, text=True, check=False, timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return [], [f"pytest collection failed: {exc}"]
    nodeids = parse_collect_only(out.stdout or "")
    limits = []
    for line in ((out.stdout or "") + "\n" + (out.stderr or "")).splitlines():
        if "ERROR collecting" in line or line.startswith("ERROR "):
            limits.append(line.strip())
    if out.returncode != 0 and not limits:
        limits.append(f"pytest collection failed (exit {out.returncode})")
    if not nodeids and not limits:
        limits.append("pytest collection is empty")
    return nodeids, limits


def importlib_pytest():
    import importlib.util
    return importlib.util.find_spec("pytest")


def _read_input_log(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    found = []
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        found.append({"name": parts[0], "fixed": parts[1], "value": parts[2]})
    return found


AOI_PYTEST_PREFIX = ["uv", "run", "--locked", "--python", "3.12", "pytest", "-c", "pyproject.toml"]


def _git(runner, argv: list[str], *, cwd: Path, timeout: int, text: bool = True):
    try:
        out = runner(argv, cwd=cwd, capture_output=True, text=text, check=False, timeout=timeout, env=git_env())
    except (OSError, subprocess.SubprocessError) as exc:
        raise LocalCIError(f"{' '.join(argv)} failed: {exc}") from exc
    if out.returncode != 0:
        err = out.stderr or out.stdout or ""
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        raise LocalCIError(f"{' '.join(argv)} failed: {str(err).strip()}")
    return out


def checkout_aoi(root: Path, resolved: Resolved, *, runner=subprocess.run, remote: str | None = None) -> Path:
    """解決済み SHA を `.localci/aoi` に checkout し、HEAD が一致しなければ失敗する。"""
    if not SHA_RE.fullmatch(resolved.sha):
        raise LocalCIError(f"resolved Aoi SHA is not 40 hex digits: {resolved.sha}")
    dest = root / ".localci" / "aoi"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not (dest / ".git").exists():
        if dest.exists():
            shutil.rmtree(dest)
        url = remote or f"https://github.com/{resolved.source.repo}"
        _git(runner, ["git", "clone", "--no-checkout", url, str(dest)], cwd=root, timeout=600)
    fetch = resolved.how if resolved.how.startswith("refs/") else resolved.sha
    _git(runner, ["git", "fetch", "--no-tags", "origin", fetch], cwd=dest, timeout=600)
    _git(runner, ["git", "checkout", "-f", "--detach", resolved.sha], cwd=dest, timeout=180)
    head = _git(runner, ["git", "rev-parse", "HEAD"], cwd=dest, timeout=60).stdout.strip().lower()
    if head != resolved.sha:
        raise LocalCIError(f"Aoi checkout {head} does not match resolved {resolved.sha}")
    return dest


def child_pytest_env(cwd: Path) -> dict:
    env = git_env()
    plugin_root = cwd if (cwd / "nagoyaction.py").is_file() else cwd / "nagoyaction"
    env["PYTHONPATH"] = str(plugin_root) + os.pathsep + env.get("PYTHONPATH", "")
    return env


class PytestBatch(dict[str, Outcome]):
    """Keep session errors separate from observed node outcomes."""
    batch_error: str = ""

    @classmethod
    def unobserved(cls, checks, error):
        batch = cls((check.id, Outcome("not_run", "not run", [])) for check in checks)
        batch.batch_error = error
        return batch


def _batch_outcomes(checks, returncode, detail, inputs, receipt, *, timed_out=False):
    by_node = {}
    receipt_error = ""
    try:
        for lineno, line in enumerate(receipt.read_text(encoding="utf-8").splitlines(), 1):
            node, phase, status, reason = json.loads(line)
            if not isinstance(node, str) or not isinstance(reason, str):
                raise ValueError("invalid pytest evidence")
            phases = by_node.setdefault(node, {})
            if phase == "subtest" and status in ("failed", "skipped"):
                # Multiple subtests share one parent node; only the strongest
                # non-pass outcome is relevant to the parent receipt.
                if phases.get(phase, ("", ""))[0] != "failed":
                    phases[phase] = (status, reason)
                continue
            if phase in phases:
                raise ValueError(f"duplicate pytest phase at receipt line {lineno}")
            if phase not in ("setup", "call", "teardown") or status not in ("passed", "failed", "skipped"):
                raise ValueError(f"invalid pytest phase at receipt line {lineno}")
            phases[phase] = (status, reason)
    except FileNotFoundError:
        receipt_error = "receipt not created"
    except OSError:
        receipt_error = "receipt unreadable"
    except (TypeError, ValueError) as exc:
        receipt_error = f"malformed receipt ({exc})"
        by_node.clear()

    results = PytestBatch()
    for check in checks:
        phases = by_node.get(check.target, {})
        setup, call, teardown = (phases.get(key, ("", ""))[0] for key in ("setup", "call", "teardown"))
        subtest, subreason = phases.get("subtest", ("", ""))
        if "failed" in (setup, call, teardown, subtest):
            outcome = Outcome("fail", f"failed {check.target}", [])
        elif (setup, call, teardown) == ("passed", "passed", "passed"):
            # Pytest treats non-strict XPASS as successful, strict XPASS as failed.
            outcome = (Outcome("skip", f"pytest subtest skipped {check.target}" +
                               (f": {subreason}" if subreason else ""), [])
                       if subtest == "skipped" else Outcome("pass", "", []))
        elif teardown in ("passed", "skipped") and (
            (setup == "skipped" and not call) or
            (setup == "passed" and call in ("passed", "skipped") and "skipped" in (call, teardown))
        ):
            reason = next(phases[key][1] for key in ("setup", "call", "teardown") if phases.get(key, ("", ""))[0] == "skipped")
            outcome = Outcome("skip", f"pytest skipped {check.target}" + (f": {reason}" if reason else ""), [])
        else:
            outcome = Outcome("not_run", "not run", [])
        results[check.id] = outcome
    failed = next((key for key, out in results.items() if out.status == "fail"), None)
    missing = next((key for key, out in results.items() if out.status == "not_run"), None)
    if timed_out and checks:
        interrupted = next((check.id for check in checks
                            if results[check.id].status == "not_run" and check.target in by_node), None)
        if interrupted:
            failed = interrupted
            results[failed] = Outcome("fail", "pytest batch timed out", [])
        else:
            results.batch_error = "pytest batch timed out"
    if checks and not failed and not results.batch_error:
        if missing:
            results.batch_error = "pytest batch failed or has missing per-test evidence"
            if receipt_error:
                results.batch_error += f": {receipt_error}"
        elif returncode:
            results.batch_error = f"pytest session exited {returncode}"
    if results.batch_error and detail:
        results.batch_error += "\n" + detail
    if failed:
        results[failed].detail += "\n" + detail if detail else ""
        results[failed].inputs.extend(inputs)
    elif checks:
        results[checks[0].id].inputs.extend(inputs)
    return results


def run_pytest_batch(checks: list[Check], round_seed: int, *, cwd: Path, prefix: list[str],
                     keep_going: bool, runner=subprocess.run) -> dict[str, Outcome]:
    """Run one shard in a single pytest process and observe each node."""
    handle = tempfile.NamedTemporaryFile(prefix="localci-inputs-", suffix=".log", delete=False)
    log = Path(handle.name)
    handle.close()
    cmd = [*prefix, "-q", "--tb=line", "-p", "nagoyaction", "--localci-round-seed", str(round_seed)]
    if not keep_going:
        cmd.append("-x")
    try:
        with tempfile.TemporaryDirectory(prefix="localci-pytest-") as temp:
            receipt = Path(temp) / "outcomes.jsonl"
            # Pass the destination only to this pytest invocation; a nested
            # pytest must never write to the enclosing session's receipt.
            cmd.extend(["--localci-receipt", str(receipt), *(check.target for check in checks)])
            env = child_pytest_env(cwd)
            try:
                out = runner(cmd, cwd=cwd, capture_output=True, text=True, check=False, timeout=900, env=env)
            except subprocess.TimeoutExpired as exc:
                return _batch_outcomes(checks, 1, str(exc), _read_input_log(log), receipt, timed_out=True)
            detail = "\n".join(x for x in (out.stdout, out.stderr) if x).strip()
            return _batch_outcomes(checks, out.returncode, detail, _read_input_log(log), receipt)
    except (OSError, subprocess.SubprocessError) as exc:
        return PytestBatch.unobserved(checks, f"pytest launch failed: {exc}")
    finally:
        log.unlink(missing_ok=True)


def collect_aoi_tests(aoi: Path, runner=subprocess.run) -> list[str]:
    if shutil.which("uv") is None:
        raise LocalCIError(
            "uv が PATH に無いので Aoi の tests/ を実行できない。"
            "--self-tests で tests/test_localci.py だけ実行できる"
        )
    cmd = [*AOI_PYTEST_PREFIX, "--collect-only", "-q", "nagoyaction/tests"]
    try:
        out = runner(cmd, cwd=aoi, capture_output=True, text=True, check=False, timeout=300, env=child_pytest_env(aoi))
    except (OSError, subprocess.SubprocessError) as exc:
        raise LocalCIError(f"Aoi のテスト収集に失敗した: {exc}") from exc
    detail = "\n".join(part for part in ((out.stdout or ""), (out.stderr or "")) if part).strip()
    if out.returncode != 0:
        raise LocalCIError(f"Aoi のテスト収集に失敗した: {detail}")
    nodeids = parse_collect_only(out.stdout or "")
    if not nodeids:
        raise LocalCIError(f"Aoi のテスト収集が空だった: {detail}")
    return nodeids


def workflow_checks(root: Path) -> tuple[list[Check], list[str]]:
    limits: list[str] = []
    checks: list[Check] = []
    for source in sources_for(root):
        checks.append(Check(f"resolve:{source.repo}", "resolve", source.repo, repo=source.repo, source=source))
    files = workflow_files(root)
    if not files:
        limits.append("workflow ファイルがない")
    pins = []
    for path in files:
        rel = str(path.relative_to(root))
        checks.append(Check(f"actionlint:{rel}", "actionlint", rel, file=rel))
        for item in parse_uses(path.read_text(encoding="utf-8")):
            ident = f"pin:{rel}:{item['line']}:{item['raw']}"
            pins.append(Check(ident, "pin", item["raw"], file=rel, ref=item["ref"], repo=item["repo"]))
    return checks + pins, limits


def full_suite(pytest_paths: list[str] | None, skip_pytest: bool, self_tests: bool) -> bool:
    return not skip_pytest and not self_tests and not pytest_paths


def prepare_pytest(root: Path, *, pytest_paths: list[str] | None, skip_pytest: bool, self_tests: bool,
                   aoi_ref: str, runner, emit, strict: bool = False) -> tuple[list[Check], list[str], Path, list[str], Resolved | None]:
    """検査一覧、pytest の cwd、コマンド前置、checkout 済みの Aoi 解決結果を返す。"""
    if not full_suite(pytest_paths, skip_pytest, self_tests):
        paths = pytest_paths
        if self_tests and not paths:
            paths = ["tests/test_localci.py"]
        checks, limits = build_checks(root, pytest_paths=paths, skip_pytest=skip_pytest, runner=runner, strict=strict)
        return checks, limits, root, [sys.executable, "-m", "pytest"], None
    source = next(item for item in SOURCES if item.key == "aoi")
    ref = aoi_ref or os.environ.get("AOI_REF_INPUT", "")
    resolved = resolve_source(source, ref)
    emit(f"Aoi {resolved.sha} from {resolved.how} (repository id {resolved.repository_id})")
    aoi = checkout_aoi(root, resolved, runner=runner)
    ghi = _link_provider("gh_identity")
    if ghi is None:
        raise LocalCIError("canonical gh_identity.py is not present")
    try:
        ghi.overlay_checkout(root, aoi, "nagoyaction", write=True)
    except (ghi.GitInspectionError, OSError, ValueError, tarfile.TarError) as exc:
        raise LocalCIError(f"nagoyaction overlay failed: {exc}") from exc
    emit(f"Aoi checkout {aoi} HEAD {resolved.sha}")
    nodeids = collect_aoi_tests(aoi, runner)
    checks, limits = workflow_checks(root)
    checks.extend(Check(f"pytest:{nodeid}", "pytest", nodeid) for nodeid in nodeids)
    return checks, limits, aoi, list(AOI_PYTEST_PREFIX), resolved


def build_checks(root: Path, *, pytest_paths: list[str] | None, skip_pytest: bool,
                 runner=subprocess.run, strict: bool = False) -> tuple[list[Check], list[str]]:
    checks, limits = workflow_checks(root)
    if not skip_pytest:
        paths = pytest_paths or ["tests"]
        existing = []
        pytest_limits = []
        for path in paths:
            candidate = Path(path)
            if not candidate.is_absolute():
                candidate = root / path
            if candidate.exists():
                existing.append(str(path))
            else:
                pytest_limits.append(f"pytest path がない: {path}")
        if existing:
            nodeids, extra = collect_pytest(existing, root, runner)
            pytest_limits.extend(extra)
            for nodeid in nodeids:
                checks.append(Check(f"pytest:{nodeid}", "pytest", nodeid))
        if strict and pytest_limits:
            raise LocalCIError("pytest selection incomplete: " + "; ".join(pytest_limits))
        limits.extend(pytest_limits)
    return checks, limits


class Session:
    def __init__(self, root: Path, *, token: str = "", strict: bool = False,
                 runner=subprocess.run, opener=urllib.request.urlopen,
                 actionlint: Path | None | str = "auto",
                 aoi_resolved: Resolved | None = None, aoi_ref: str = "", cache: Path | None = None,
                 best_effort: bool = False):
        self.root = root
        # best effort: できない検査は fail でなく skip にする。GitHub Actions では常に無効。
        self.best_effort = best_effort and not running_in_github_actions()
        self.offline = ""  # GitHub が応答しなかった理由。入ったら、以降は問い合わせない
        self.unasked: dict[str, str] = {}  # repo → 最新リリースを聞けなかった理由
        self.cache = cache or root / ".localci"  # actionlint binary + record
        self.token = token
        self.strict = strict
        self.runner = runner
        self.opener = opener
        self.actionlint = actionlint
        self.aoi_resolved = aoi_resolved
        self.aoi_ref = aoi_ref
        self.resolved: dict[str, Resolved] = {}
        self.releases: dict[str, tuple[str, str] | None] = {}
        self.shellcheck = shellcheck_path()
        self.actionlint_record: ActionlintRecord | None = None

    def prepare_actionlint(self) -> ActionlintRecord | None:
        if self.actionlint_record is not None:
            return self.actionlint_record
        if self.actionlint is None:
            return None
        if isinstance(self.actionlint, Path):
            self.actionlint_record = ActionlintRecord("", "", "", self.actionlint, "path")
            return self.actionlint_record
        try:
            record = ensure_actionlint(self.cache, token=self.token, opener=self.opener)
            if record.via == "go":
                if not record.tag:
                    raise LocalCIError("actionlint tag was not resolved")
                if shutil.which("go") is None:
                    raise LocalCIError(f"actionlint {record.tag} の取得に失敗し、go も PATH に無い")
        except LocalCIError as exc:
            if not self.best_effort:
                raise
            if isinstance(exc, Unreachable):
                self.offline = str(exc)
            record = local_actionlint(self.cache, str(exc))
        self.actionlint_record = record
        return record

    def execute(self, check: Check) -> Outcome:
        if check.kind == "resolve":
            return self._resolve(check)
        if check.kind == "pin":
            return self._pin(check)
        if check.kind == "actionlint":
            return self._actionlint(check)
        raise LocalCIError(f"unknown check {check.kind}")

    def _resolve(self, check: Check) -> Outcome:
        source = check.source
        if source is None or source.repo != check.repo:
            raise LocalCIError("resolve check has no matching planned source")
        if source.key == "aoi" and self.aoi_resolved is not None:
            if self.aoi_resolved.source != source:
                raise LocalCIError("checked-out Aoi source does not match the plan")
            item = self.aoi_resolved
        else:
            ref = ""
            if source.key == "aoi":
                ref = self.aoi_ref or os.environ.get("AOI_REF_INPUT", "")
            item = resolve_source(source, ref)
        self.resolved[source.repo] = item
        return Outcome("pass", f"{item.sha} from {item.how} (repository id {item.repository_id})", [])

    def _release(self, repo: str) -> tuple[str, str] | None:
        if repo not in self.releases:
            self.releases[repo] = latest_release(repo)
        return self.releases[repo]

    def _latest(self, repo: str) -> tuple[tuple[str, str] | None, str]:
        """（最新リリース, 聞けなかった理由）。best effort でなければ、聞けないときは例外のまま。"""
        if not self.best_effort:
            return self._release(repo), ""
        if self.offline:  # 理由は最初の 1 回に出した
            return None, "GitHub に届かない"
        if why := self.unasked.get(repo, ""):
            return None, why
        try:
            return self._release(repo), ""
        except LocalCIError as exc:
            if isinstance(exc, Unreachable):
                self.offline = str(exc)
            self.unasked[repo] = str(exc)
            return None, str(exc)

    def _pin(self, check: Check) -> Outcome:
        latest, why = self._latest(check.repo)
        if why:  # 手元で分かるのは SHA ピンかどうかまで
            kind = {"major": "動くメジャータグ", "unpinned": "SHA ピンではない", "main": "🔁 main を追う"}.get(classify_pin(check.ref, None, check.repo), "SHA ピン")
            return Outcome("skip", f"{check.repo}@{check.ref or '(none)'}: {kind}。最新版と比べていない（{why}）", [])
        status = classify_pin(check.ref, latest, check.repo)
        probe = substitute("sha_probe", "0" * 40, lambda rng: f"{rng.getrandbits(160):040x}")
        latest_sha = latest[1] if latest else ""
        if latest_sha and probe == latest_sha:
            probe = substitute("sha_probe_retry", "f" * 40, lambda rng: f"{rng.getrandbits(160):040x}")
        if latest_sha and classify_pin(probe, latest, check.repo) == "match":
            raise LocalCIError("random sha probe matched the latest release")
        if status == "main":
            detail = f"{check.repo}@main follows main (own repository)"
        elif latest is None and status == "major":
            detail = f"{check.repo}@{check.ref} is a moving major tag; no release to compare"
        elif latest is None:
            detail = f"{check.repo}@{check.ref or '(none)'} has no release tag; not compared"
        elif status == "match":
            detail = f"{check.repo}@{check.ref} matches {latest[0]}"
        elif status == "outdated":
            detail = f"{check.repo}@{check.ref} is outdated; latest {latest[0]} is {latest[1]}"
        elif status == "major":
            detail = f"{check.repo}@{check.ref} is a moving major tag; latest {latest[0]} is {latest[1]}"
        else:
            detail = f"{check.repo}@{check.ref or '(none)'} is not a SHA pin; latest {latest[0]} is {latest[1]}"
        failed = pin_fails(status, self.strict)
        return Outcome("fail" if failed else "pass", detail, [])

    def _actionlint(self, check: Check) -> Outcome:
        record = self.prepare_actionlint()
        if record is not None and record.via == "none":
            return Outcome("skip", f"actionlint を使えないので検査していない（{record.note}）", [])
        binary = None if record is None else record.binary
        go_ref = record.tag if record is not None and record.via == "go" else None
        argv = actionlint_argv(binary, [str(self.root / check.target)], self.shellcheck, go_ref=go_ref)
        try:
            out = self.runner(argv, cwd=self.root, capture_output=True, text=True, check=False, timeout=180)
        except (OSError, subprocess.SubprocessError) as exc:
            return Outcome("fail", str(exc), [])
        detail = "\n".join(part for part in ((out.stdout or ""), (out.stderr or "")) if part).strip()
        tool = "shellcheck on" if self.shellcheck else "shellcheck off"
        if out.returncode == 0:
            return Outcome("pass", f"actionlint ok ({tool})", [])
        return Outcome("fail", detail or f"actionlint exit {out.returncode} ({tool})", [])


def iter_work(shard: list[Check], coalesce_pytest: bool):
    """非 pytest は 1 件ずつ。pytest はシャード内を 1 プロセスにまとめる。"""
    if not coalesce_pytest:
        for check in shard:
            yield [check]
        return
    pytest_checks = [check for check in shard if check.kind == "pytest"]
    emitted = False
    for check in shard:
        if check.kind == "pytest":
            if not emitted:
                yield pytest_checks
                emitted = True
            continue
        yield [check]


def run_plan(*, shards: list[list[Check]], master_seed: int, execute, keep_going: bool, emit,
             execute_pytest=None) -> PlanReport:
    reports: list[RoundReport] = []
    stopped = False
    total = len(shards)
    for number, shard in enumerate(shards, 1):
        rseed = mix_seed(master_seed, "round", number)
        ids = [c.id for c in shard]
        emit(f"=== round {number}/{total} seed={rseed} master={master_seed} checks={len(shard)} ===")
        for ident in ids:
            emit(f"  - {ident}")
        if not ids:
            emit("  (empty shard)")
        failed_check = None
        batch_error = ""
        lines: list[str] = []
        skipped = pytest_skipped = 0
        not_run = len(ids)

        def note(check: Check, outcome: Outcome) -> str | None:
            nonlocal skipped, not_run, pytest_skipped
            skipped += outcome.status == "skip"
            pytest_skipped += check.kind == "pytest" and outcome.status == "skip"
            not_run -= outcome.status != "not_run"
            for item in outcome.inputs:
                text = f"    inputs: {item['name']} {item['fixed']} -> {item['value']}"
                lines.append(text)
                emit(text)
            mark = "pass" if outcome.ok else outcome.status
            line = f"    [{mark}] {outcome.detail.splitlines()[0] if outcome.detail else check.kind}"
            lines.append(line)
            emit(line)
            if outcome.ok or outcome.status in ("skip", "not_run"):  # skip: 検査できなかった。失敗ではない
                return None
            if outcome.detail and "\n" in outcome.detail:
                emit(outcome.detail)
            return check.id

        for group in iter_work(shard, execute_pytest is not None):
            if (failed_check is not None or batch_error) and not keep_going:
                break
            if execute_pytest is not None and group and group[0].kind == "pytest":
                for check in group:
                    emit(f"  > {check.id}")
                try:
                    outcomes = execute_pytest(group, rseed, keep_going)
                except (LocalCIError, OSError, urllib.error.URLError, subprocess.SubprocessError) as exc:
                    outcomes = PytestBatch.unobserved(group, f"pytest batch failed: {exc}")
                for check in group:
                    outcome = outcomes.get(check.id) or Outcome("not_run", "not run", [])
                    found = note(check, outcome)
                    if found is not None and failed_check is None:
                        failed_check = found
                error = getattr(outcomes, "batch_error", "")
                if not error and any(check.id not in outcomes for check in group):
                    error = "pytest batch has missing per-test evidence"
                if error:
                    batch_error = error
                    line = f"    [fail] {error.splitlines()[0]}"
                    lines.append(line)
                    emit(line)
                    if "\n" in error:
                        emit(error)
                # -x stops pytest execution; account for every observed result in this batch.
                continue
            check = group[0]
            emit(f"  > {check.id}")
            cseed = mix_seed(rseed, check.id)
            try:
                with use_seed(cseed):
                    outcome = execute(check, cseed)
                    inputs = take_substitutions()
                    inputs.extend(outcome.inputs)
                    outcome = Outcome(outcome.status, outcome.detail, inputs)
            except (LocalCIError, OSError, urllib.error.URLError, subprocess.SubprocessError) as exc:
                outcome = Outcome("fail", str(exc), take_substitutions())
            found = note(check, outcome)
            if found is not None and failed_check is None:
                failed_check = found
        passed = failed_check is None and not batch_error
        reports.append(RoundReport(number, rseed, ids, passed, failed_check, lines, skipped, not_run, pytest_skipped, batch_error))
        if passed:
            label = "empty" if not ids else "skip" if skipped == len(ids) else "partial" if skipped or not_run else "pass"
            emit(f"[{label}] round {number}/{total}" + (f"（{skipped}/{len(ids)} 件は skip）" if skipped else ""))
        else:
            emit(f"[fail] round {number}/{total} seed={rseed}")
            emit("shard:")
            for ident in ids:
                emit(f"  - {ident}")
        completed = len(reports)
        passed_n = sum(1 for r in reports if r.confirmed_pass)
        emit(confidence_line(passed_n, total, completed, stopped=not passed and not keep_going))
        if not passed and not keep_going:
            stopped = True
            break
    return PlanReport(master_seed, reports, stopped)


def _emit_print(text: str) -> None:
    print(text, flush=True)


LINT_KINDS = ("actionlint", "pin")  # `lint`: workflow checks only — no SHA resolution, no pytest, no Aoi checkout


def lint_cache() -> Path:
    """Where `lint` keeps actionlint and its record, so linting another repository writes nothing into it."""
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "nagoyaction" / "localci"


def run_local(root: Path, *, repeat: int, seed: int | None, keep_going: bool, strict: bool,
              pytest_paths: list[str] | None, skip_pytest: bool, env_file: Path | None,
              self_tests: bool = False, aoi_ref: str = "", kinds: tuple[str, ...] | None = None, cache: Path | None = None,
              best_effort: bool = False,
              token: str | None = None, runner=subprocess.run, opener=urllib.request.urlopen,
              emit=_emit_print) -> int:
    master = seed if seed is not None else random.SystemRandom().randrange(1, 2**31)
    token = github_token() if token is None else token
    emit(f"localci seed={master}")
    checks, limits, pytest_cwd, pytest_prefix, aoi_resolved = prepare_pytest(
        root, pytest_paths=pytest_paths, skip_pytest=skip_pytest, self_tests=self_tests,
        aoi_ref=aoi_ref, runner=runner, emit=emit, strict=strict,
    )
    if kinds is not None:
        checks = [check for check in checks if check.kind in kinds]
    shards = split_shards(checks, repeat, master)
    shellcheck = shellcheck_path()
    emit(f"localci seed={master} checks={len(checks)} rounds={repeat}")
    emit("shellcheck: " + (f"actionlint が {shellcheck} を使う" if shellcheck else "PATH に無いので使わない"))
    if limits:
        emit("limits:")
        for item in limits:
            emit(f"  - {item}")
    session = Session(
        root, token=token, strict=strict, runner=runner, opener=opener,
        aoi_resolved=aoi_resolved, aoi_ref=aoi_ref, cache=cache, best_effort=best_effort,
    )
    actionlint_record = None
    if any(check.kind == "actionlint" for check in checks):
        actionlint_record = session.prepare_actionlint()
        if actionlint_record is not None and actionlint_record.tag:
            emit(format_actionlint_line(actionlint_record))
        if actionlint_record is not None and actionlint_record.note:
            emit(format_best_effort_line(actionlint_record))

    def execute(check: Check, cseed: int) -> Outcome:
        del cseed
        return session.execute(check)

    def execute_pytest(group: list[Check], rseed: int, going: bool) -> dict[str, Outcome]:
        return run_pytest_batch(group, rseed, cwd=pytest_cwd, prefix=pytest_prefix, keep_going=going, runner=runner)

    report = run_plan(
        shards=shards, master_seed=master, execute=execute, keep_going=keep_going, emit=emit,
        execute_pytest=None if skip_pytest else execute_pytest,
    )
    recorded = list(session.resolved.values())
    path = env_file or (root / ".localci" / "refs.env")
    updates: list[tuple[str, str]] = []
    header = None
    drop: tuple[str, ...] = ()
    if recorded:
        updates.extend(env_pairs(recorded))
        header = _ENV_HEADER
        emit(f"refs: {path}")
        emit(format_env(recorded).rstrip())
    if actionlint_record is not None and actionlint_record.tag:
        updates.extend(actionlint_pairs(actionlint_record))
        if not actionlint_record.sha256:
            drop = ("ACTIONLINT_SHA256",)
        emit(format_actionlint_line(actionlint_record))
    if updates:
        rewrite_env_file(path, updates, header=header, drop=drop)
    summary = os.environ.get("GITHUB_STEP_SUMMARY", "")
    if summary and (recorded or (actionlint_record is not None and actionlint_record.tag)):
        append_text(Path(summary), format_run_summary(recorded, actionlint_record))
    passed = report.passed_rounds
    emit("=== summary ===")
    emit(f"seed: {master}")
    emit(confidence_line(passed, repeat, len(report.rounds), report.stopped))
    pytest_skipped = sum(r.pytest_skipped for r in report.rounds)
    if pytest_skipped:
        emit(f"pytest: {pytest_skipped} 件は [skip]（成功数に含めない）")
    not_run = sum(r.not_run for r in report.rounds) + sum(len(shard) for shard in shards[len(report.rounds):])
    if not_run:
        emit(f"未実行 [not_run]: {not_run}/{len(checks)} 件")
    if skipped := sum(r.skipped for r in report.rounds) - pytest_skipped:
        nothing = skipped == len(checks)
        emit(f"⚠️ best effort: {skipped} 件は検査できず [skip]" + ("。何も確かめていない" if nothing else "") + "。失敗にするなら --strict")
    if report.stopped or any(not r.passed for r in report.rounds):
        return 1
    return 0


def run_resolve(root: Path, *, aoi_ref: str, env_file: Path | None, github_output: bool,
                emit=_emit_print) -> int:
    if not aoi_ref:
        aoi_ref = os.environ.get("AOI_REF_INPUT", "")
    resolved = resolve_sources(root, aoi_ref)
    path = env_file or (root / ".localci" / "refs.env")
    write_env_file(path, resolved)
    text = format_env(resolved).rstrip()
    emit(text)
    if github_output:
        output = os.environ.get("GITHUB_OUTPUT", "")
        if not output:
            raise LocalCIError("GITHUB_OUTPUT is not set")
        with open(output, "a", encoding="utf-8") as fh:
            fh.write(format_github_output(resolved))
        summary = os.environ.get("GITHUB_STEP_SUMMARY", "")
        if summary:
            mode = provenance_mode(os.environ.get("EVENT_NAME", ""), os.environ.get("GITHUB_REF", ""))
            with open(summary, "a", encoding="utf-8") as fh:
                fh.write(format_step_summary(resolved, mode))
    return 0


def lane_targets(root, config, run_all, selected, lane):
    """Map change detection to files. Unknown selections run every test on the sole runner."""
    heavy = config.get("heavy", [])
    if lane not in ("main", "heavy") or (lane == "heavy" and (not heavy or run_all == "false")):
        raise LocalCIError("invalid pytest lane")
    if "pattern" in config:
        from nagoyalib import load_cli_args

        pattern = config["pattern"]
        if "suites" in config or not isinstance(pattern, str) or not re.fullmatch(
                r"tests/[a-zA-Z0-9_]*\{\}[a-zA-Z0-9_]*\.py", pattern):
            raise LocalCIError("expected one test filename pattern or explicit suites")
    if run_all != "false":
        if len(set(heavy)) != len(heavy):
            raise LocalCIError("duplicate heavy test")
        paths = heavy
    elif "pattern" in config:
        paths = load_cli_args().suite_paths(root, run_all, selected, pattern)
    else:
        try:
            names = json.loads(selected)
        except ValueError:
            return []
        suites = config["suites"]
        if not isinstance(names, list) or not names or not all(
                isinstance(name, str) and name in suites for name in names):
            return []
        paths = list(dict.fromkeys(path for name, files in suites.items() if name in names for path in files))
    for path in paths:
        if (not path.startswith("tests/") or not path.endswith(".py")
                or not (root / path).resolve().is_relative_to(root / "tests") or not (root / path).is_file()):
            raise LocalCIError(f"invalid pytest file: {path}")
    if run_all != "false" and lane == "main":
        return [f"--ignore={path}" for path in paths]
    return paths


def run_pytest_lane(root, lane, junitxml):
    from nagoyalib import load_cli_args

    config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["nagoyaction"]["pytest"]
    print("pytest interpreter:", sys.executable, sys.version, flush=True)
    if os.environ.get("UV_PYTHON") != f"{sys.version_info.major}.{sys.version_info.minor}":
        raise LocalCIError("UV_PYTHON does not match the running interpreter")
    targets = lane_targets(root, config, os.environ.get("RUN_ALL"), os.environ.get("SELECTED_SUITES", ""), lane)
    report = root / junitxml
    report.parent.mkdir(parents=True, exist_ok=True)
    cli = load_cli_args()
    marker = config.get("marker")
    selection = ["-m", marker] if marker else []
    command = cli.pytest_command(quiet=True, tb=config.get("tb"), summary=config.get("summary", False),
                                 extra=[*selection, *targets, f"--junitxml={report}"])
    status = cli.run_command(command, cwd=root, capture=False).returncode
    if status is None:
        raise LocalCIError("pytest has no observed exit status")
    return status


def _localci_parser(prog: str | None = None) -> argparse.ArgumentParser:
    """Explicit localci commands; actionlint uses the lint parser."""
    parser = argparse.ArgumentParser(prog=prog, description="ワークフローとテストを手元で検査する（GitHub Actions と同じ解決）")
    sub = parser.add_subparsers(dest="cmd", required=True)
    tests = sub.add_parser("pytest", help="Run a declared pytest lane from [tool.nagoyaction.pytest]")
    tests.add_argument("--root", type=Path, default=Path.cwd())
    tests.add_argument("--lane", choices=("main", "heavy"), required=True)
    tests.add_argument("--junitxml", type=Path, required=True)
    lint = sub.add_parser("lint", prog=prog, help="🔍 actionlint と uses: のピン検査だけ（SHA 解決・pytest・Aoi checkout なし）")
    lint.add_argument("--strict", action="store_true",
                      help="古い SHA ピンと、検査できなかったもの（actionlint を取得できない、GitHub に届かない）を失敗にする。setup 以外の actions/* の vN は許す")
    lint.add_argument("--rfp", action="store_true", help="offline declarative CI policy inspection only")
    lint.add_argument("--xprobe-source", type=Path, default=None, help="reviewed xprobe.py for YAML loading")
    lint.add_argument("--paths-file", type=Path, default=None, help="newline-separated workflow paths for --rfp")
    lint.add_argument("--rfp-report", type=Path, default=None, help="save exact RFP JSON evidence to a new file (never overwrite)")
    _add_json_flag(lint, "--rfp findings (stdout and --rfp-report)", dest="fmt", default="json", formats=("json", "toon"))
    lint.add_argument("--seed", type=int, default=None, help="入力の差し替えを再現する")
    lint.add_argument("--root", type=Path, default=None, help="検査するリポジトリ。既定は今いるディレクトリ")
    lint.add_argument("--env-file", type=Path, default=None, help="actionlint の記録の書き先。既定は ~/.cache/nagoyaction/localci/refs.env")
    run = sub.add_parser("run", help="actionlint、ピン検査、SHA 解決、pytest をシャードして実行する")
    run.add_argument("--repeat", type=_positive, default=1, help="シャード数。各検査は全ラウンドで一度だけ走る")
    run.add_argument("--seed", type=int, default=None, help="シャッフルと入力の差し替えを再現する")
    run.add_argument("--keep-going", action="store_true", help="失敗したあとも残りのラウンドを実行する")
    run.add_argument("--strict", action="store_true", help="古い SHA ピンと pytest 対象の欠落・収集失敗を失敗にする。setup 以外の actions/* の vN は許す")
    run.add_argument("--root", type=Path, default=None, help="検査するリポジトリ。既定は nagoyaction.py のあるディレクトリ")
    run.add_argument("--pytest", dest="pytest_paths", action="append", default=None,
                     help="このリポジトリ内の pytest パス。指定すると Aoi は checkout しない")
    run.add_argument("--self-tests", action="store_true",
                     help="Aoi を checkout せず tests/test_localci.py だけ実行する")
    run.add_argument("--skip-pytest", action="store_true", help="pytest を実行しない（Aoi も checkout しない）")
    run.add_argument("--aoi-ref", default="", help="Aoi の ref。空なら AOI_REF_INPUT、それも空なら main")
    run.add_argument("--env-file", type=Path, default=None, help="解決した SHA と actionlint の記録の書き先。既定は <root>/.localci/refs.env")
    resolve = sub.add_parser("resolve", help="参照先リポジトリの main SHA を解決する")
    resolve.add_argument("--root", type=Path, default=None, help="参照を読むリポジトリ。既定は nagoyaction.py のあるディレクトリ")
    resolve.add_argument("--env-file", type=Path, default=None, help="解決した SHA の書き先。既定は <root>/.localci/refs.env")
    resolve.add_argument("--github-output", action="store_true", help="$GITHUB_OUTPUT にも <key>_sha=… を書く（Aoi は sha=… も）")
    resolve.add_argument("--aoi-ref", default="", help="Aoi の ref。空なら AOI_REF_INPUT、それも空なら main")
    return parser


def _positive(text: str) -> int:
    try:
        value = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("--repeat は 1 以上の整数") from exc
    if value < 1:
        raise argparse.ArgumentTypeError("--repeat は 1 以上の整数")
    return value


def localci_main(argv: list[str] | None = None, prog: str | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    args = _localci_parser(prog).parse_args(argv)
    root = (args.root or (Path.cwd() if args.cmd == "lint" else Path(__file__).resolve().parent)).resolve()
    try:
        if args.cmd == "pytest":
            return run_pytest_lane(root, args.lane, args.junitxml)
        if args.cmd == "resolve":
            return run_resolve(root, aoi_ref=args.aoi_ref, env_file=args.env_file, github_output=args.github_output)
        if args.cmd == "lint":
            if args.rfp:
                return _rfp_cli(root, args)
            if args.xprobe_source is not None or args.paths_file is not None or args.rfp_report is not None or args.fmt != "json":
                raise LocalCIError("--xprobe-source/--paths-file/--rfp-report/--format require --rfp")
            cache = lint_cache()
            return run_local(root, repeat=1, seed=args.seed, keep_going=True, strict=args.strict, pytest_paths=None,
                             skip_pytest=True, env_file=args.env_file or cache / "refs.env", kinds=LINT_KINDS, cache=cache,
                             best_effort=not args.strict)
        return run_local(
            root, repeat=args.repeat, seed=args.seed, keep_going=args.keep_going, strict=args.strict,
            pytest_paths=args.pytest_paths, skip_pytest=args.skip_pytest, env_file=args.env_file,
            self_tests=args.self_tests, aoi_ref=args.aoi_ref,
        )
    except LocalCIError as exc:
        print(f"localci: {exc}", file=sys.stderr)
        return 1


# ====================================================================================================
# 🎲 pytest プラグイン: 1 ラウンドのシャードと seed つきの差し替え（pytest -p nagoyaction）
# pytest plugin: shard one round, and seeded input substitution.
#
#   pytest -p nagoyaction --localci-repeat 10 --localci-round 3 --localci-seed 7
#
# `--localci-round` を省略すると絞らない。`--localci-seed` があるときは
# `substitute` が固定値ではなく seed からの値を返す。
# `--localci-round-seed` は各テストの直前に `mix_seed(round, "pytest:" + nodeid)`
# で乱数を置き直す。同じシャードの複数ノードを 1 プロセスで実行するときに使う。
# ====================================================================================================

def pytest_addoption(parser):
    parser.addoption("--localci-repeat", type=int, default=None)
    parser.addoption("--localci-round", type=int, default=None)
    parser.addoption("--localci-seed", default=None)
    parser.addoption("--localci-preserve-order", action="store_true",
                     help="keep collection order within the seeded shard; requires repeat, round and seed")
    parser.addoption("--localci-round-seed", default=None)
    parser.addoption("--localci-receipt", default=None, help=argparse.SUPPRESS)
    parser.addoption("--localci-activate", action="store_true")


def pytest_cmdline_main(config):
    # A non-None return short-circuits pytest's normal command-line main.
    # Exit code 4 is pytest's documented usage error; no pytest import is needed.
    if config.getoption("localci_preserve_order"):
        repeat = config.getoption("localci_repeat")
        round_no = config.getoption("localci_round")
        raw = config.getoption("localci_seed")
        try:
            int(raw)
            valid = repeat is not None and repeat >= 1 and round_no is not None and 1 <= round_no <= repeat
        except (TypeError, ValueError):
            valid = False
        if not valid:
            print("ERROR: --localci-preserve-order requires --localci-repeat >= 1, "
                  "--localci-round within 1..repeat and an integer --localci-seed", file=sys.stderr)
            return 4
    return None


def pytest_configure(config):
    global _active_rng
    raw = config.getoption("localci_seed")
    if path := config.getoption("localci_receipt"):
        config.pluginmanager.register(_PytestReceiptWriter(path), name="localci-receipt-writer")
    if raw is None or raw == "":
        return
    config._localci_previous_rng = _active_rng  # pytest を import せずに、終わりに元へ戻す
    _active_rng = random.Random(int(raw))


def pytest_unconfigure(config):
    global _active_rng
    if hasattr(config, "_localci_previous_rng"):
        _active_rng = config._localci_previous_rng


def pytest_runtest_setup(item):
    global _active_rng
    raw = item.config.getoption("localci_round_seed")
    if raw is None or raw == "":
        return
    seed = mix_seed(int(raw), "pytest:" + item.nodeid)
    _substitutions.clear()
    _active_rng = random.Random(seed)


def pytest_collection_modifyitems(config, items):
    repeat = config.getoption("localci_repeat")
    round_no = config.getoption("localci_round")
    raw_seed = config.getoption("localci_seed")
    if not repeat or round_no is None or raw_seed is None or raw_seed == "":
        return
    ids = [item.nodeid for item in items]
    chosen = shard_for_round(ids, int(repeat), int(round_no), int(raw_seed))
    order = {node: index for index, node in enumerate(chosen)}
    selected = [item for item in items if item.nodeid in order]
    if not config.getoption("localci_preserve_order"):
        selected.sort(key=lambda item: order[item.nodeid])
    deselected = [item for item in items if item.nodeid not in order]
    items[:] = selected
    if deselected:
        config.hook.pytest_deselected(items=deselected)


class _PytestReceiptWriter:
    def __init__(self, path):
        self.path = path
        self.pid = os.getpid()

    def pytest_runtest_logreport(self, report):
        if os.getpid() != self.pid:
            return
        # Native and legacy pytest subtest reports have their own type and
        # context, but reuse the parent's nodeid and normal call phase.
        subtest = hasattr(report, "context") and any(
            cls.__name__.lower() == "subtestreport" for cls in type(report).__mro__
        )
        if subtest and report.passed:
            return
        reason = ""
        if report.skipped:
            if xfail := getattr(report, "wasxfail", None):
                reason = f"xfail: {xfail}"
            elif isinstance(report.longrepr, tuple):
                reason = str(report.longrepr[-1])
        with open(self.path, "a", encoding="utf-8") as receipt:
            receipt.write(json.dumps([report.nodeid, "subtest" if subtest else report.when, report.outcome, reason[:240]]) + "\n")


def pytest_runtest_teardown(item, nextitem):
    del item, nextitem
    log = os.environ.get("LOCALCI_INPUT_LOG", "")
    notes = take_substitutions()
    if not log or not notes:
        return
    with open(log, "a", encoding="utf-8") as fh:
        for note in notes:
            fixed = str(note["fixed"]).replace("\t", " ").replace("\n", " ")
            value = str(note["value"]).replace("\t", " ").replace("\n", " ")
            fh.write(f"{note['name']}\t{fixed}\t{value}\n")


# ====================================================================================================
# 🚦 publication-gate: 公開前の証拠の検査と記録（オフライン）
# Offline publication gate and same-execution evidence recorder (stdlib only).
#
# Identity observation belongs to the GHI adapter; research rules belong to the
# caller. A saved gate report is evidence, never a bearer token authorizing writes.
# ====================================================================================================

def _pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def _constant(value):
    raise ValueError(f"non-finite JSON: {value}")


def loads(text):
    value = json.loads(text, object_pairs_hook=_pairs, parse_constant=_constant)
    # This also rejects overflow literals such as 1e999, including nested ones.
    json.dumps(value, allow_nan=False)
    return value


def read_json(path):
    return loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(text, encoding="utf-8")
    temp.replace(path)


def safe_path(root, name):
    root = Path(root).resolve()
    rel = Path(name)
    if rel.is_absolute() or not rel.parts or any(p in {"..", "."} for p in rel.parts):
        raise ValueError(f"unsafe evidence path: {name}")
    path = root
    for part in rel.parts:
        path /= part
        if path.is_symlink():
            raise ValueError(f"symlink evidence: {name}")
    if not path.resolve().is_relative_to(root):
        raise ValueError(f"escaped evidence: {name}")
    return path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _actions_scope(env):
    provider = _link_provider("gh_identity")
    if provider is None:
        raise ValueError("missing gh_identity provider")
    scope = provider.actions_environment_identity(env=env)
    if not all(scope[key] for key in ("repository", "run_id", "run_attempt", "event_sha", "job")):
        raise ValueError("invalid Actions execution scope")
    return {"repository": scope["repository"], "run_id": int(scope["run_id"]),
            "run_attempt": int(scope["run_attempt"]), "head_sha": scope["event_sha"], "job": scope["job"]}


def _identity_snapshot(root, env):
    """Bind validation and hash to one read. Always resample after a child runs."""
    raw = safe_path(root, "execution-identity.json").read_bytes()
    value = loads(raw.decode("utf-8"))
    if not isinstance(value, dict) or value.get("schema") != "nagoyaction-execution/1":
        raise ValueError("missing execution identity schema")
    if value.get("mode") != "github_actions" or value.get("observer") != "gh_identity":
        raise ValueError("unobserved execution identity")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", value.get("repository", "")):
        raise ValueError("invalid repository identity")
    for name in ("run_id", "run_attempt", "workflow_id"):
        if type(value.get(name)) is not int or value[name] < 1:
            raise ValueError(f"invalid identity {name}")
    for name in ("head_sha", "harness_sha", "research_sha", "ghi_sha"):
        if not re.fullmatch(r"[a-f0-9]{40}", value.get(name, "")):
            raise ValueError(f"invalid identity {name}")
    if value["head_sha"] != value["harness_sha"]:
        raise ValueError("run head does not match harness checkout")
    if not isinstance(value.get("workflow_path"), str) or not value["workflow_path"]:
        raise ValueError("missing workflow path")
    env = os.environ if env is None else env
    if env.get("GITHUB_ACTIONS") == "true":
        expected = _actions_scope(env)
        if any(value.get(key) != val for key, val in expected.items()):
            raise ValueError("stale execution identity: repository/run/attempt/SHA/job")
    return value, hashlib.sha256(raw).hexdigest()


def identity(root, env=None):
    return _identity_snapshot(root, env)[0]


def seal(root, stage, names, returncode, env=None, *, expected_hash=None):
    """Called by record_command after the child, including on nonzero exit."""
    root = Path(root).resolve()
    _, ident_hash = _identity_snapshot(root, env)
    if expected_hash is not None and ident_hash != expected_hash:
        raise ValueError("execution identity changed during stage")
    if not re.fullmatch(r"[a-z][a-z0-9_-]*", stage) or type(returncode) is not int:
        raise ValueError("invalid stage receipt")
    files = {}
    for name in names:
        path = safe_path(root, name)
        files[name] = digest(path) if path.is_file() else None
    payload = {"schema": "nagoyaction-stage/1", "stage": stage,
               "identity_sha256": ident_hash,
               "returncode": returncode, "files": files}
    dest = safe_path(root, f"stage-evidence/{stage}.json")
    if dest.exists():
        raise ValueError(f"stage evidence already exists: {stage}")
    write_json(dest, payload)
    return payload


def record_command(root, stage, names, command, runner=subprocess.run):
    _, before = _identity_snapshot(root, None)
    if safe_path(root, f"stage-evidence/{stage}.json").exists():
        raise ValueError("cannot overwrite a previous stage receipt")
    try:
        code = runner(command, check=False).returncode
    except OSError:
        seal(root, stage, names, 64, expected_hash=before)
        raise
    seal(root, stage, names, code, expected_hash=before)
    return code


def inspect(root, required_files, env=None):
    """Authenticate mandatory stage coverage, bytes and the execution binding."""
    root = Path(root).resolve()
    observed, ident_hash = _identity_snapshot(root, env)
    hashes, stages = {}, {}
    for stage, names in required_files.items():
        path = safe_path(root, f"stage-evidence/{stage}.json")
        receipt = read_json(path)
        if (not isinstance(receipt, dict) or receipt.get("schema") != "nagoyaction-stage/1" or receipt.get("stage") != stage
                or receipt.get("identity_sha256") != ident_hash):
            raise ValueError(f"stage identity mismatch: {stage}")
        if type(receipt.get("returncode")) is not int:
            raise ValueError(f"invalid return code: {stage}")
        files = receipt.get("files")
        if not isinstance(files, dict) or not set(names) <= files.keys():
            raise ValueError(f"incomplete evidence coverage: {stage}")
        for name, expected in files.items():
            path = safe_path(root, name)
            if not isinstance(expected, str) or not path.is_file() or digest(path) != expected:
                raise ValueError(f"evidence hash mismatch or missing file: {stage}/{name}")
            hashes[name] = expected
        stages[stage] = receipt["returncode"]
    return {"identity": observed, "identity_sha256": ident_hash,
            "stage_returncodes": stages, "evidence_sha256": hashes}


def decide(evidence, checks):
    """Generic fail-closed gate. All named checks must explicitly pass."""
    if not checks or any(type(v) is not bool for v in checks.values()):
        raise ValueError("gate checks must be explicit nonempty booleans")
    failed = [key for key, ok in checks.items() if not ok]
    return {"schema": "nagoyaction-publication-gate/1", "allowed": not failed,
            "status": "allowed" if not failed else "blocked",
            "failed_checks": failed, "checks": checks, **evidence}


def publication_gate_main(argv=None):
    parser = argparse.ArgumentParser(prog="nagoyaction publication-gate", description="Offline publication gate and same-execution evidence recorder (stdlib only).")
    parser.add_argument("command", choices=["record"], help="record: run the child command after -- and seal its stage receipt")
    parser.add_argument("--audit", type=Path, required=True, help="audit directory holding execution-identity.json")
    parser.add_argument("--stage", required=True, help="stage name; its receipt cannot be overwritten")
    parser.add_argument("--evidence", nargs="+", required=True, help="files under --audit that this stage produces")
    args, command = parser.parse_known_args(argv)
    if command[:1] == ["--"]:
        command = command[1:]
    if not command:
        parser.error("child command required after --")
    try:
        return record_command(args.audit, args.stage, args.evidence, command)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(EX_USAGE, f"Invalid stage evidence: {exc}\n")


# ====================================================================================================
# 🪪 ghi-execution: GHI で Actions の実行と checkout を結びつける（読むだけ）
# Read-only GHI adapter: bind this Actions attempt and both actual checkouts.
#
# GHI is loaded from a pinned separate checkout, not copied or reimplemented.
# This observer runs in setup; replay, evidence checking and publication are offline.
# ====================================================================================================

GHI_COMMIT = "fc2c527257b12eb99c00637bbae74f8988fd6bf4"
GHI_BLOB = "57f96181fecaef0a6f19bf5052b93d9bdcab69c5"


def load_ghi(directory):
    path = Path(directory).resolve() / "gh_identity.py"
    if path.is_symlink():
        raise ValueError("GHI source must be a regular file")
    raw = path.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if blob != GHI_BLOB:
        raise ValueError("GHI source blob differs from reviewed pin")
    spec = importlib.util.spec_from_file_location("_aoi_pinned_ghi", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if module.local_identity(cwd=str(path.parent), env={})["sha"] != GHI_COMMIT:
        raise ValueError("GHI checkout differs from reviewed pin")
    return module


def observe(ghi, harness, research, env):
    scope = _actions_scope(env)
    repository = ghi.repo(scope["repository"])
    run, attempt = scope["run_id"], scope["run_attempt"]
    # Do not let GITHUB_SHA mask the separate research checkout's actual SHA.
    h = ghi.local_identity(cwd=str(harness), env={})
    r = ghi.local_identity(cwd=str(research), env={})
    endpoint = f"repos/{repository}/actions/runs/{run}/attempts/{attempt}"
    data = ghi.request("GET", endpoint, transport="auto", timeout=30)
    if (type(data.get("id")) is not int or type(data.get("run_attempt")) is not int
            or data["id"] != run or data["run_attempt"] != attempt
            or data.get("repository", {}).get("full_name") != repository
            or data.get("head_sha") != h["sha"] or h["sha"] != scope["head_sha"]):
        raise ValueError("GHI observation does not match this run/attempt/checkout")
    return {"schema": "nagoyaction-execution/1", "mode": "github_actions",
            "observer": "gh_identity", "ghi_sha": GHI_COMMIT, "ghi_blob": GHI_BLOB,
            "repository": repository, "run_id": run, "run_attempt": attempt,
            "workflow_id": data.get("workflow_id"), "workflow_path": data.get("path"),
            "event": data.get("event"), "head_sha": data["head_sha"], "job": scope["job"],
            "harness_sha": h["sha"], "research_sha": r["sha"],
            "observation_scope": "identity_only_not_final_workflow_success"}


def ghi_execution_main(argv=None):
    parser = argparse.ArgumentParser(prog="nagoyaction ghi-execution", description="Read-only GHI adapter: bind this Actions attempt and both actual checkouts.")
    parser.add_argument("--ghi", type=Path, required=True, help="checkout holding the pinned gh_identity.py")
    parser.add_argument("--harness", type=Path, default=Path.cwd(), help="harness checkout (default: current directory)")
    parser.add_argument("--research", type=Path, required=True, help="research checkout")
    parser.add_argument("--audit", type=Path, required=True, help="new audit directory to create")
    args = parser.parse_args(argv)
    try:
        if args.audit.exists():
            raise ValueError("audit directory must be new for each execution")
        ghi = load_ghi(args.ghi)
        result = observe(ghi, args.harness.resolve(), args.research.resolve(), os.environ)
        args.audit.mkdir(parents=True)
        write_json(args.audit / "execution-identity.json", result)
        identity(args.audit)
    except Exception as exc:
        parser.exit(EX_USAGE, f"Execution identity unavailable: {exc}\n")
    print("GHI execution identity captured; no research source was fetched")
    return 0

# ====================================================================================================
# 🧷 uses: の書き方
#
#   nagoyaction uses [--root DIR] [--nested] [--check-hashes] [--warn]
#
# - 外部の action（actions/*、astral-sh/setup-uv、サードパーティを含むすべて）は 40 桁 commit SHA と行末の `# vX.Y.Z`。
# - 同じリポジトリの action / reusable workflow は ./、docker:// はそのまま。
# - 親 myon-bioinformatics/myon-bioinformatics の reusable workflow は .github/workflows/*.yml@40桁SHA か @main。
# - 🔁 自作の myon-bioinformatics/* は @main で最新を追ってよい（2026-11-28）。
# - --check-hashes: コメントのタグが指す commit（gh_identity.tag_commit）と SHA が一致するか。--warn は不一致を警告にする。
#   タグを解決できないときは --warn でも終了 2。
# 標準ライブラリの行走査で、uses は block mapping（キーの単純な引用を含む）に限る。flow mapping は拒否、
# run 等の block scalar の中身は action として扱わない。対象は .github/workflows/*.yml|yaml と templates/*.workflow.yml、
# --nested のときは一段下（subtree の子）の同じ場所も見る。
# ====================================================================================================

_UP_HEX40 = re.compile(r"^[0-9a-fA-F]{40}$")
_UP_PATCH = re.compile(r"^v[0-9]+\.[0-9]+\.[0-9]+$")
_UP_KEY = r"(?:uses|'uses'|\"uses\")"
_UP_LINE = re.compile(r"^[ \t]*(?:-[ \t]*)?" + _UP_KEY + r"[ \t]*:[ \t]*(?P<value>.*?)\s*$")
_UP_FLOW = re.compile(r"[,{][ \t]*" + _UP_KEY + r"[ \t]*:")
_UP_BLOCK_SCALAR = re.compile(r":[ \t]*[>|][0-9+-]*[ \t]*(?:#.*)?$")
_UP_UNSUPPORTED_FLOW = "<unsupported flow mapping uses>"
_UP_PARENT = "myon-bioinformatics/myon-bioinformatics/"


class UsesHashError(RuntimeError):
    """コメントのタグを commit に解決できなかった。"""


def _uses_split(value: str) -> tuple[str, str]:
    text = value.strip()
    if text[:1] in {"'", '"'}:
        end = text.find(text[0], 1)
        if end == -1:
            return text, ""
        raw, rest = text[1:end].strip(), text[end + 1:].strip()
        return (raw, rest[1:].strip()) if rest.startswith("#") else (raw, "")
    if " #" in text:
        raw, comment = text.split(" #", 1)
        return raw.strip(), comment.strip()
    return text, ""


def _uses_has_flow(line: str) -> bool:
    """Find flow-mapping uses keys, ignoring quoted scalar contents and YAML comments."""
    start = line.lstrip().removeprefix("-").lstrip()
    if not start.startswith(("{", "[")):
        _, separator, value = start.partition(":")
        if not separator or not value.lstrip().startswith(("{", "[")):
            return False
    masked, index = [], 0
    while index < len(line):
        char = line[index]
        if char == "#" and (index == 0 or line[index - 1].isspace()):
            break
        if char not in {"'", '"'}:
            masked.append(char)
            index += 1
            continue
        begin = index
        index += 1
        while index < len(line):
            if char == '"' and line[index] == "\\":
                index += 2
                continue
            if line[index] == char:
                if char == "'" and line[index:index + 2] == "''":
                    index += 2
                    continue
                index += 1
                break
            index += 1
        quoted = line[begin:index]
        is_key = quoted in {"'uses'", '"uses"'} and line[index:].lstrip().startswith(":")
        masked.append(quoted if is_key else " " * len(quoted))
    return _UP_FLOW.search("".join(masked)) is not None


def uses_files(root: Path, *, nested: bool = False) -> list[Path]:
    """📂 検査する workflow と子に配るテンプレート。nested は一段下の子（subtree）も含める。"""
    bases = [root] + (sorted(p for p in root.iterdir() if p.is_dir() and (p / ".github" / "workflows").is_dir()) if nested else [])
    paths: list[Path] = []
    for base in bases:
        workflows = base / ".github" / "workflows"
        paths += sorted(workflows.glob("*.yml")) + sorted(workflows.glob("*.yaml")) + sorted((base / "templates").glob("*.workflow.yml"))
    return paths


def uses_lines(root: Path, *, nested: bool = False):
    """(path, lineno, raw, comment) for every block-mapping uses; flow mappings yield a sentinel raw."""
    for path in uses_files(root, nested=nested):
        scalar_indent = None
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            indent = len(line) - len(line.lstrip())
            if scalar_indent is not None:
                if not line.strip() or indent > scalar_indent:
                    continue
                scalar_indent = None
            if line.lstrip().startswith("#"):
                continue
            if _UP_BLOCK_SCALAR.search(line) and _UP_LINE.match(line) is None:
                # Sibling keys of a sequence item align with the key after '- ', not with the dash.
                scalar_indent = re.match(r"^[ \t]*(?:-[ \t]+)?", line).end()
                continue
            if _uses_has_flow(line):
                yield path, lineno, _UP_UNSUPPORTED_FLOW, ""
                continue
            match = _UP_LINE.match(line)
            if match is not None:
                yield (path, lineno, *_uses_split(match.group("value")))


def _uses_needs_sha(action: str) -> bool:
    return not action.startswith(("./", "docker://", _UP_PARENT))


def uses_style_problem(raw: str, comment: str) -> str | None:
    """One uses value against the pin policy; None when it conforms."""
    if raw == _UP_UNSUPPORTED_FLOW:
        return "uses の flow mapping は未対応。block mapping で記述してください"
    if raw.startswith(("./", "docker://")):
        return None
    if "@" not in raw:
        return "ref が無い"
    action, rev = raw.rsplit("@", 1)
    following = rev == "main" and action.startswith("myon-bioinformatics/")
    if action.startswith(_UP_PARENT):
        entry = action[len(_UP_PARENT):]
        if following and re.fullmatch(r"\.github/actions/[A-Za-z0-9_-]+", entry):
            return None
        if entry.startswith(".github/workflows/") and entry.endswith((".yml", ".yaml")) and (_UP_HEX40.fullmatch(rev) or following):
            return None
        return "親の reusable workflow は .github/workflows/*.yml@40桁SHA か @main"
    if following or not _uses_needs_sha(action):
        return None
    if not _UP_HEX40.fullmatch(rev) or not _UP_PATCH.fullmatch(comment):
        return "action は 40 桁 SHA と # vX.Y.Z"
    return None


def uses_problems(root: Path, *, nested: bool = False) -> list[str]:
    """🧷 `path:line: problem (raw)` for every uses that breaks the pin policy."""
    return _uses_style_problems(root, uses_lines(root, nested=nested))


def _uses_style_problems(root, rows):
    return [f"{path.relative_to(root).as_posix()}:{lineno}: {problem} ({raw})"
            for path, lineno, raw, comment in rows
            if (problem := uses_style_problem(raw, comment))]


def _uses_tag_commit(repository: str, tag: str) -> str:
    ghi = _link_provider("gh_identity")
    if ghi is None:
        raise UsesHashError("canonical gh_identity.py is not present")
    try:
        return ghi.tag_commit(repository, tag, timeout=60)
    except (ghi.Error, ValueError) as exc:
        raise UsesHashError(f"{repository}@{tag}: {getattr(exc, 'code', exc)}") from exc


def uses_hash_problems(root: Path, *, nested: bool = False, resolve=_uses_tag_commit) -> list[str]:
    """🔐 SHA pins whose `# vX.Y.Z` tag names another commit (sub-actions share their repository's tag)."""
    return _uses_hash_problems(root, uses_lines(root, nested=nested), resolve)


def _uses_hash_problems(root, rows, resolve):
    found: list[str] = []
    resolved: dict[tuple[str, str], str] = {}
    for path, lineno, raw, comment in rows:
        if "@" not in raw:
            continue
        action, rev = raw.rsplit("@", 1)
        if not _uses_needs_sha(action) or not _UP_HEX40.fullmatch(rev) or not _UP_PATCH.fullmatch(comment):
            continue
        key = ("/".join(action.split("/")[:2]), comment)
        if key not in resolved:
            resolved[key] = resolve(*key).lower()
        if resolved[key] != rev.lower():
            found.append(f"{path.relative_to(root).as_posix()}:{lineno}: {action}@{rev} は {comment} の commit {resolved[key]} と違う")
    return found


def uses(*argv: str, resolve=_uses_tag_commit) -> int:
    """🧷 Pin-policy check of `uses:`. Same as `nagoyaction uses ...`: uses("--root", ".", "--check-hashes")."""
    parser = argparse.ArgumentParser(prog="nagoyaction uses", description="🧷 uses: を 40 桁 SHA と # vX.Y.Z（自作は @main）の方針と照合する")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="📁 検査するリポジトリ（既定: 今いるディレクトリ）")
    parser.add_argument("--nested", action="store_true", help="🪆 一段下の子（subtree）の workflow も見る")
    parser.add_argument("--check-hashes", action="store_true", help="🔐 SHA がコメントのタグの commit と一致するか照合する")
    parser.add_argument("--warn", action="store_true", help="⚠️ 不一致を警告にして終了 0（タグを解決できないときは 2）")
    args = parser.parse_args(list(argv))
    root = args.root.resolve()
    rows = uses_lines(root, nested=args.nested)
    if args.check_hashes:
        rows = list(rows)  # Both checks use the same parsed snapshot.
    found = _uses_style_problems(root, rows)
    error = None
    if args.check_hashes:
        try:
            found += _uses_hash_problems(root, rows, resolve)
        except UsesHashError as exc:
            error = exc
    for item in found:
        print(f"::warning::{item}" if args.warn else item, file=sys.stderr)
    if error is not None:
        print(f"::error::{error}", file=sys.stderr)
        return 2
    if not found:
        print("✅ action uses ok")
        return 0
    if args.warn:
        print("⚠️ action uses の不一致は警告", file=sys.stderr)
        return 0
    return 1


# ====================================================================================================
# 🧭 入口（サブコマンドを各節の *_main に渡す）
# ====================================================================================================


def actionlint(*argv: str) -> int:
    """Check workflow syntax and uses: pins; full execution is localci run."""
    return localci_main(["lint", *argv], prog="nagoyaction actionlint")


def hub(*argv: str) -> int:
    """Local forge (Gitea / Forgejo): hub("status"), hub("dial", "mirror"). Same as `nagoyaction hub ...` and `olnm hub ...`."""
    return local_forge_main(list(argv), prog="nagoyaction hub")


linkcheck = SimpleNamespace(links_in=links_in, classify=_link_classify, resolve=_link_resolve, tracked_files=tracked_files, check_local=check_local, check_remote=check_remote, remote_tree_cache=remote_tree_cache, check_external=check_external, summarize=_link_summarize, unverified_count=_link_unverified_count, exit_code=_link_exit_code, LinkcheckError=LinkcheckError, main=_linkcheck_main)  # Python: nagoyaction.linkcheck.check_local(...)

def relocation_check(root, manifest, *, probe, command, run_bytes, build_env):
    """Run a declared Python entry before and after a layout or deletion mutation."""
    allowed = {"files", "entry", "args", "stdin", "cwd", "timeout", "python_renames",
               "delete_files", "python_deletions", "python_import_deletions",
               "python_rename_scopes", "compare_stderr",
               "candidate_cwd", "environment", "candidate_environment"}
    if not isinstance(manifest, dict) or set(manifest) - allowed:
        raise ValueError("unknown relocation manifest keys")
    files, entry = manifest.get("files"), manifest.get("entry")
    if not isinstance(files, dict) or not isinstance(entry, str) or entry not in files:
        raise ValueError("entry must name a declared source file")
    args = manifest.get("args", [])
    if not isinstance(args, list) or not all(isinstance(arg, str) for arg in args):
        raise ValueError("args must be a string array")
    if any(arg.startswith("@file:") and arg[6:] not in files for arg in args):
        raise ValueError("undeclared @file argument")
    deleted = manifest.get("delete_files", [])
    if not isinstance(deleted, list):
        raise ValueError("delete_files must be an array")
    if entry in deleted or any(arg.startswith("@file:") and arg[6:] in deleted for arg in args):
        raise ValueError("deletion must retain the entry and explicitly bound argument files")
    stdin = manifest.get("stdin", "")
    cwd_mode = manifest.get("cwd", "empty")
    candidate_cwd = manifest.get("candidate_cwd", cwd_mode)
    # Only synthetic application variables may be supplied by the manifest.
    # The private HOME/TMP and interpreter/OS settings remain controlled here.
    def declared_environment(key, default):
        values = manifest.get(key, default)
        if (not isinstance(values, dict) or len(values) > 64
                or any(not isinstance(name, str)
                       or re.fullmatch(r"RFP_PROBE_[A-Z0-9_]{1,64}", name) is None
                       or not isinstance(value, str) or "\x00" in value
                       for name, value in values.items())):
            raise ValueError("invalid declared probe environment")
        if sum(len(name) + len(value.encode("utf-8")) + 2
               for name, value in values.items()) > 16384:
            raise ValueError("declared probe environment exceeds byte limit")
        return dict(values)

    environment = declared_environment("environment", {})
    candidate_environment = declared_environment("candidate_environment", environment)
    timeout = manifest.get("timeout", 30)
    if (not isinstance(stdin, str) or cwd_mode not in ("empty", "workspace", "entry")
            or candidate_cwd not in ("empty", "workspace", "entry")):
        raise ValueError("invalid stdin or cwd")
    deletion = any(key in manifest for key in ("delete_files", "python_deletions",
                                               "python_import_deletions"))
    if candidate_cwd != cwd_mode and deletion:
        raise ValueError("deletion requires an unchanged cwd mode")
    if candidate_environment != environment and deletion:
        raise ValueError("deletion requires an unchanged declared environment")
    if type(timeout) is not int or not 1 <= timeout <= 600:
        raise ValueError("timeout must be an integer from 1 to 600")
    compare_stderr = manifest.get("compare_stderr", False)
    if type(compare_stderr) is not bool:
        raise ValueError("compare_stderr must be boolean")
    observations = []
    cwd_locations = []
    # xprobe calls the observer once for the baseline, then once for the
    # candidate (unless the baseline fails). Do not infer phase from paths.
    conditions = iter(((cwd_mode, environment), (candidate_cwd, candidate_environment)))

    def observe(workspace, placements):
        mode, declared = next(conditions)
        argv = [sys.executable, "-E", "-s", "-S", str(placements[entry])]
        argv.extend(str(placements[arg[6:]]) if arg.startswith("@file:") else arg for arg in args)
        with tempfile.TemporaryDirectory(prefix="run-", dir=workspace) as directory:
            private = Path(directory)
            cwd = {"empty": private, "workspace": workspace,
                   "entry": placements[entry].parent}[mode]
            # Compare logical locations, not the distinct temporary root names.
            # The private empty directory is a separate role, irrespective of its random name.
            cwd_locations.append(("private",) if mode == "empty" else
                                 ("declared", cwd.relative_to(workspace).as_posix()))
            env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
            env.update({key: str(private) for key in
                        ("HOME", "USERPROFILE", "TMP", "TEMP", "TMPDIR")})
            env.update(declared)
            try:
                result = run_bytes(command(tuple(argv)), cwd=cwd, env=build_env(env, inherit=False),
                                   stdin=stdin.encode("utf-8"), timeout=timeout,
                                   max_output_bytes=1024 * 1024)
            except (OSError, subprocess.SubprocessError) as exc:
                observations.append({"cwd": mode, "error_type": type(exc).__name__,
                                     "returncode": getattr(exc, "returncode", None)})
                raise
            stdout_sha256 = hashlib.sha256(result.stdout).hexdigest()
            compared = result.stdout
            if compare_stderr:
                # Frame the two streams to distinguish e.g. (ab, c) from (a, bc).
                compared = len(result.stdout).to_bytes(8, "big") + result.stdout + result.stderr
            observations.append({"cwd": mode, "returncode": result.returncode,
                                 "stdout_sha256": stdout_sha256,
                                 "stderr_sha256": hashlib.sha256(result.stderr).hexdigest(),
                                 "comparison_sha256": (hashlib.sha256(compared).hexdigest()
                                                       if compare_stderr else stdout_sha256)})
            return compared

    options = {key: manifest[key] for key in ("python_renames", "delete_files", "python_deletions",
                                            "python_import_deletions", "python_rename_scopes")
               if key in manifest}
    report = probe(root, files, observe=observe, **options)
    cwd_location_changed = (cwd_locations[0] != cwd_locations[1]
                            if len(cwd_locations) == 2 else None)
    status = report["status"]
    # Bind the provider receipt to the actual observer calls, not just their
    # number or claimed verdict. No process is rerun; xprobe still owns the
    # mutation and comparison, and the orchestrator verifies its witness.
    candidate_key = "candidate_sha256" if deletion else "relocated_sha256"
    expected_schema = "xprobe-deletion/1" if deletion else "xprobe-relocation/1"

    def success(row):
        return type(row.get("returncode")) is int and row["returncode"] == 0 and "error_type" not in row

    # xprobe owns prepared snapshot identity; require its explicit receipt.
    # This checks representation and suite consistency, not external state.
    valid = (report.get("schema") == expected_schema
             and all(isinstance(report.get(key), str)
                     and re.fullmatch(r"[0-9a-f]{64}", report[key]) is not None
                     for key in ("baseline_snapshot_sha256", "candidate_snapshot_sha256")))
    if status == "baseline_failed":
        valid = (valid and len(observations) == 1
                 and bool(observations[0].get("error_type"))
                 and report.get("error_type") == observations[0]["error_type"]
                 and report.get("candidate_attempted") is False
                 and "baseline_sha256" in report and report["baseline_sha256"] is None
                 and candidate_key in report and report[candidate_key] is None)
    else:
        valid = (valid and len(observations) == 2 and success(observations[0])
                 and report.get("candidate_attempted") is True
                 and report.get("baseline_sha256") == observations[0]["comparison_sha256"])
        if valid and status in ("pass", "output_changed"):
            valid = (success(observations[1]) and "error_type" in report
                     and report["error_type"] is None
                     and report.get(candidate_key) == observations[1]["comparison_sha256"]
                     and (report["baseline_sha256"] == report[candidate_key]) == (status == "pass"))
        elif valid and status == ("deletion_failed" if deletion else "relocated_failed"):
            valid = (bool(observations[1].get("error_type"))
                     and report.get("error_type") == observations[1]["error_type"]
                     and candidate_key in report and report[candidate_key] is None)
        else:
            valid = False
    if not valid:
        status = "invalid_evidence"
    # All entry points (single trial, CLI and suite) must bind mutation
    # cardinality and removal identities to the declaration, not just the
    # comparison digests. Root-only relocation is still a valid root trial.
    if status in ("pass", "output_changed", "relocated_failed", "deletion_failed"):
        statement_keys = ("python_deletions", "python_import_deletions")
        observed = report.get("mutation_plan")
        expected_paths = sum(name != target for name, target in files.items())
        expected_contents = len(set(options.get("python_renames", {})).union(
            *(options.get(key, {}).keys() for key in statement_keys)))
        if deletion and (
                report.get("deleted_files") != sorted(deleted)
                or report.get("deleted_definitions", {}) != {
                    path: sorted(names) for path, names in options.get("python_deletions", {}).items()}
                or report.get("deleted_imports", {}) != {
                    path: sorted(names) for path, names in options.get("python_import_deletions", {}).items()}):
            status = "invalid_evidence"
        elif (not isinstance(observed, dict)
                or type(observed.get("relative_paths_changed")) is not int
                or observed["relative_paths_changed"] != expected_paths
                or type(observed.get("contents_changed")) is not int
                or observed["contents_changed"] != expected_contents
                or (deletion and (type(observed.get("files_removed")) is not int
                                  or observed["files_removed"] != len(deleted)))):
            status = "insufficient_mutation"
    # Root-level entry and workspace modes can be physical aliases.
    if (status in ("pass", "output_changed", "relocated_failed", "deletion_failed")
            and cwd_mode != candidate_cwd and cwd_location_changed is not True):
        status = "insufficient_mutation"
    return {**report, "status": status, "provider_status": report["status"],
            "observation_contract": "stdout+stderr" if compare_stderr else "stdout",
            "cwd_contract": {"baseline": cwd_mode, "candidate": candidate_cwd},
            "environment_contract": {"baseline": sorted(environment),
                                     "candidate": sorted(candidate_environment)},
            "execution_condition_plan": {
                "cwd_mode_changed": cwd_mode != candidate_cwd,
                "cwd_location_changed": cwd_location_changed,
                "environment_keys_changed": sum(
                    environment.get(key) != candidate_environment.get(key)
                    for key in environment.keys() | candidate_environment.keys()),
            },
            "observations": observations}


def reconcile_evidence_ids(expected_ids, observed_ids):
    """Match independently declared trial IDs to received IDs, ignoring order.

    A declaration must be unique; an observed duplicate, missing or unexpected
    ID makes coverage incomplete. An empty declaration is not coverage.
    This checks inventory only, not execution authenticity or verdicts.
    """
    def validate(ids):
        if not isinstance(ids, (list, tuple)):
            raise ValueError("evidence IDs must be an explicit sequence")
        if any(not isinstance(ident, str) or not ident.strip() for ident in ids):
            raise ValueError("invalid evidence ID")

    validate(expected_ids)
    validate(observed_ids)
    expected = set(expected_ids)
    if len(expected) != len(expected_ids):
        raise ValueError("duplicate planned evidence ID")
    seen, duplicates = set(), set()
    for ident in observed_ids:
        if ident in seen:
            duplicates.add(ident)
        seen.add(ident)
    missing = sorted(expected - seen)
    unexpected = sorted(seen - expected)
    return {"expected_count": len(expected), "observed_count": len(observed_ids),
            "missing": missing, "unexpected": unexpected, "duplicates": sorted(duplicates),
            "complete": bool(expected and not missing and not unexpected and not duplicates)}


def relocation_suite(root, manifest, *, planner, count_candidates, probe, command, run_bytes, build_env):
    """Delegate candidate cardinality, planning and observations to explicit providers.

    Removal suites use an identity layout and only file/statement removal
    factors. Do not mix them with relocation or execution-condition changes.
    """
    base_keys = {"files", "entry", "args", "stdin", "cwd", "timeout",
                 "compare_stderr", "environment"}
    suite_keys = {"factors", "seed", "max_order", "combination_count"}
    if not isinstance(manifest, dict) or set(manifest) - base_keys - suite_keys:
        raise ValueError("unknown relocation suite keys")
    base = {k: v for k, v in manifest.items() if k in base_keys}
    files, factors = base.get("files"), manifest.get("factors")
    if (not isinstance(files, dict) or not files
            or any(name != target for name, target in files.items())):
        raise ValueError("suite requires a declared identity layout")
    if not isinstance(factors, dict) or not factors:
        raise ValueError("suite requires nonempty declared factors")
    count = manifest.get("combination_count", 32)
    max_order = manifest.get("max_order", 2)
    seed = manifest.get("seed", 0)
    if type(seed) is not int or not -(2**63) <= seed < 2**63:
        raise ValueError("invalid relocation plan inventory: seed")
    if type(count) is not int or not 0 <= count <= 64:
        raise ValueError("suite combination_count must be in 0..64")
    if type(max_order) is not int or not 1 <= max_order <= 12 or len(factors) > 12:
        raise ValueError("invalid relocation plan inventory: factor count or order")
    # The independent mathematical provider receives only the declaration.
    # The xprobe planner remains the source of the actual enumerated inventory.
    expected_total = count_candidates(len(factors), min_order=1, max_order=max_order)
    if type(expected_total) is not int or expected_total < len(factors):
        raise ValueError("invalid relocation plan inventory: candidate count provider")
    expected_selected = min(expected_total, len(factors) + count)
    statement_keys = ("python_deletions", "python_import_deletions")
    removal_keys = {"delete_files", *statement_keys}
    keys = {"files", "python_renames", "python_rename_scopes",
            "candidate_cwd", "candidate_environment"} | removal_keys
    removal_suite = any(isinstance(patch, dict) and removal_keys & patch.keys()
                        for patch in factors.values())
    args = base.get("args", [])
    entry = base.get("entry")
    if removal_suite and (not isinstance(entry, str) or entry not in files
                          or not isinstance(args, list) or
                          not all(isinstance(arg, str) for arg in args)):
        raise ValueError("invalid removal suite entry or args")
    retained = ({entry} | {arg[6:] for arg in args if arg.startswith("@file:")}
                if removal_suite else set())
    for patch in factors.values():
        if not isinstance(patch, dict) or not patch or set(patch) - keys:
            raise ValueError("invalid factor declaration")
        if removal_suite:
            if set(patch) - removal_keys:
                raise ValueError("removal suites require only removal factors")
            if "delete_files" in patch:
                removed = patch["delete_files"]
                if (not isinstance(removed, list) or not removed
                        or any(not isinstance(name, str) or name not in files
                               or name in retained for name in removed)
                        or len(removed) != len(set(removed))):
                    raise ValueError("removal factors must name unique declared non-bound files")
            for key in statement_keys:
                if key not in patch:
                    continue
                rules = patch[key]
                if (not isinstance(rules, dict) or not rules
                        or any(path not in files or not path.endswith(".py")
                               or not isinstance(names, list) or not names
                               or any(not isinstance(name, str) or not name.isascii()
                                      or not name.isidentifier() for name in names)
                               or len(names) != len(set(names))
                               for path, names in rules.items())):
                    raise ValueError("statement removal factors require unique declared Python bindings")
            continue
        moves, renames, scopes = (patch.get(key, {}) for key in
                                  ("files", "python_renames", "python_rename_scopes"))
        if not all(isinstance(v, dict) for v in (moves, renames, scopes)):
            raise ValueError("expected mapping for file and name changes")
        if any(k not in files or k == v for k, v in moves.items()):
            raise ValueError("factor moves must change declared files")
        if any(k not in files or not isinstance(v, dict) or not v
               for k, v in renames.items()):
            raise ValueError("factor renames must name declared files and bindings")
        if not scopes.keys() <= renames.keys():
            raise ValueError("factor scopes must select its own rename files")
        if "candidate_cwd" in patch and patch["candidate_cwd"] == base.get("cwd", "empty"):
            raise ValueError("factor cwd is unchanged")
        if ("candidate_environment" in patch
                and patch["candidate_environment"] == base.get("environment", {})):
            raise ValueError("factor environment is unchanged")
        if not (moves or renames or "candidate_cwd" in patch or "candidate_environment" in patch):
            raise ValueError("factor makes no change")

    plan = planner(list(factors), seed=seed,
                   max_order=max_order, combination_count=count)
    if not isinstance(plan, dict) or not isinstance(plan.get("cases"), list):
        raise ValueError("invalid relocation plan inventory: cases")
    # Compose every selected plan before any observer runs. A factor owns an
    # explicit edit; overlapping assignments are errors, not last-write-wins.
    prepared = []
    singleton_ids = []
    for case in plan["cases"]:
        group = case.get("factors") if isinstance(case, dict) else None
        if (not isinstance(group, list) or not group or len(group) > max_order
                or any(not isinstance(name, str) or name not in factors for name in group)
                or group != sorted(set(group))
                or case.get("id") != "+".join(group)):
            raise ValueError("invalid relocation plan inventory: factor identity")
        if len(group) == 1:
            if len(singleton_ids) != len(prepared):
                raise ValueError("invalid relocation plan inventory: singles must precede combinations")
            singleton_ids.append(group[0])
        candidate = {**base, "files": dict(files)}
        moves, renames, scopes, settings = {}, {}, {}, {}
        removed = set()
        statements = {key: {} for key in statement_keys}
        for name in case["factors"]:
            patch = factors[name]
            if removal_suite:
                names = set(patch.get("delete_files", []))
                if removed & names:
                    raise ValueError("overlapping factor file removals")
                removed.update(names)
                for key in statement_keys:
                    for path, bindings in patch.get(key, {}).items():
                        row = statements[key].setdefault(path, set())
                        if row.intersection(bindings):
                            raise ValueError("overlapping factor statement removals")
                        row.update(bindings)
                continue
            for path, target in patch.get("files", {}).items():
                if path in moves:
                    raise ValueError("overlapping factor file moves")
                moves[path] = target
            for path, bindings in patch.get("python_renames", {}).items():
                scope = patch.get("python_rename_scopes", {}).get(path)
                if path in renames and scopes.get(path) != scope:
                    raise ValueError("incompatible factor rename scopes")
                row = renames.setdefault(path, {})
                if row.keys() & bindings.keys():
                    raise ValueError("overlapping factor name changes")
                row.update(bindings)
                scopes[path] = scope
            for key in ("candidate_cwd", "candidate_environment"):
                if key in patch:
                    if key in settings:
                        raise ValueError("overlapping factor execution conditions")
                    settings[key] = patch[key]
        candidate["files"].update(moves)
        candidate.update(settings)
        if removal_suite:
            edited = set().union(*(rules.keys() for rules in statements.values()))
            if removed & edited:
                raise ValueError("file removal conflicts with statement removal")
            if removed:
                candidate["delete_files"] = sorted(removed)
            for key, rules in statements.items():
                if rules:
                    candidate[key] = {path: sorted(bindings)
                                      for path, bindings in sorted(rules.items())}
        if renames:
            candidate["python_renames"] = renames
        explicit_scopes = {k: v for k, v in scopes.items() if v is not None}
        if explicit_scopes:
            candidate["python_rename_scopes"] = explicit_scopes
        prepared.append((case, candidate))

    expected_ids = [case["id"] for case, _ in prepared]
    # Reject invalid/duplicate plan identities before running any observer.
    reconcile_evidence_ids(expected_ids, [])
    # A self-consistent selection count is not an independent declaration.
    # Every declared factor must appear as a single trial before combinations.
    if not reconcile_evidence_ids(list(factors), singleton_ids)["complete"]:
        raise ValueError("invalid relocation plan inventory: missing single-factor trials")
    if (type(plan.get("candidate_total")) is not int
            or plan["candidate_total"] != expected_total
            or type(plan.get("selected_count")) is not int
            or plan["selected_count"] != len(expected_ids)
            or len(expected_ids) != expected_selected
            or plan.get("all_candidates_selected") is not (expected_selected == expected_total)):
        raise ValueError("invalid selected relocation plan inventory")
    # The reported selection must be bound to the independently declared
    # conditions, not just to a self-consistent set of trial IDs. xprobe
    # owns the actual seeded selection; no second planner is used here.
    if (plan.get("schema") != "xprobe-relocation-factors/1"
            or any(type(plan.get(key)) is not int or plan[key] != value
                   for key, value in (("seed", seed), ("max_order", max_order),
                                      ("combination_count", count)))):
        raise ValueError("invalid relocation plan inventory: selection conditions")

    results = []
    baseline = None
    baseline_drift = None
    for case, candidate in prepared:
        report = relocation_check(root, candidate, probe=probe, command=command,
                                  run_bytes=run_bytes, build_env=build_env)
        status = report["status"]
        results.append({"id": case["id"], "factors": case["factors"],
                        "status": status, "report": report})
        if status == "baseline_failed":
            break
        if status == "invalid_evidence":
            continue
        # All trials share the same declared baseline. Pairwise equality is
        # not a suite-wide reference if successive baseline observations drift.
        # The single-trial receipt has already bound this digest to the actual
        # observer and the declared stdout[/stderr] comparison contract.
        observed = {"id": case["id"], "sha256": report["observations"][0]["comparison_sha256"],
                    "snapshot_sha256": report["baseline_snapshot_sha256"]}
        if baseline is None:
            baseline = observed
        elif any(observed[key] != baseline[key] for key in ("sha256", "snapshot_sha256")):
            baseline_drift = {"reference": baseline, "different": observed}
            break
    inventory = reconcile_evidence_ids(expected_ids, [row["id"] for row in results])
    complete = (baseline_drift is None and plan["all_candidates_selected"] is True
                and inventory["complete"]
                and all(row["status"] not in ("baseline_failed", "insufficient_mutation", "invalid_evidence")
                        for row in results))
    status = ("baseline_failed" if any(r["status"] == "baseline_failed" for r in results)
              else "invalid_evidence" if any(r["status"] == "invalid_evidence" for r in results)
              else "baseline_changed" if baseline_drift is not None
              else "failed" if any(r["status"] not in ("pass", "insufficient_mutation") for r in results)
              else "incomplete" if not complete else "pass")
    return {"schema": "nagoyaction-relocation-suite/1", "status": status,
            "passed": status == "pass", "complete": complete, "plan": plan,
            "executed_count": len(results), "evidence_inventory": inventory,
            "baseline_drift": baseline_drift, "results": results}


def relocation_main(argv=None):
    """Read one explicit manifest; no auto-discovery or implicit vendor fallback."""
    import runpy

    parser = argparse.ArgumentParser(prog="nagoyaction relocation")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--xprobe-source", type=Path, required=True)
    parser.add_argument("--cli-args-source", type=Path, required=True)
    parser.add_argument("--saka-source", type=Path,
                        help="reviewed SakAnalytics source; required for factor suites")
    _add_json_flag(parser, "relocation report on stdout", dest="fmt", default="json", formats=("json", "toon"))
    args = parser.parse_args(argv)
    try:
        with args.manifest.open("rb") as stream:
            manifest = tomllib.load(stream)
        xp = runpy.run_path(str(args.xprobe_source.resolve(strict=True)))
        cli = runpy.run_path(str(args.cli_args_source.resolve(strict=True)))
        providers = {"probe": xp["relocation_probe"], "command": cli["Command"],
                     "run_bytes": cli["run_command_bytes"], "build_env": cli["build_env"]}
        if "factors" in manifest:
            if args.saka_source is None:
                raise ValueError("factor suites require --saka-source")
            statistics = cli["load_vendored"]("_nagoyaction_relocation_statistics", args.saka_source)
            report = relocation_suite(args.root, manifest,
                                      planner=xp["relocation_factor_cases"],
                                      count_candidates=statistics.combination_space_size, **providers)
        else:
            report = relocation_check(args.root, manifest, **providers)
        text = _doc_text(report, args.fmt, indent=2)
    except (OSError, ValueError, TypeError, KeyError, ImportError, RuntimeError) as exc:
        print(json.dumps({"schema": "nagoyaction-relocation-error/1",
                          "error_type": type(exc).__name__}), file=sys.stderr)
        return 2
    print(text)
    return 0 if report["status"] == "pass" else 1


def role_report_main(argv=None):
    """Evaluate received observation documents against one declared role-test plan.

    Every input is explicit: the plan, one document per observed test and the
    reviewed ONTO, PythDRagoras and SakAnalytics sources. No discovery, no fallback.
    The plan and each document come from a file, from stdin (``-``, read once and
    shared) or inline as JSON text, so a producer can hand them over without a file.
    A document that is not a plan but carries a ``plan`` member supplies that plan:
    one observation can bring its own declaration (``role-report - --observation run=-``).
    With ``--report PATH`` the report goes to that file and stdout carries one 🎭 line a log reader can
    judge without opening it: the gate, the observed statuses and each condition (✅ true, ❌ false, ❔ unknown).
    """
    parser = argparse.ArgumentParser(prog="nagoyaction role-report")
    parser.add_argument("plan", help="📋 nagoyaction-role-tests/1 declaration: a JSON or 📜 TOON file, - for stdin, or inline JSON; "
                                     "a document carrying a `plan` member supplies that plan")
    parser.add_argument("--scope", required=True, help="🪪 the one attempt these observations belong to")
    parser.add_argument("--observation", action="append", default=[], metavar="TEST=SOURCE",
                        help="📇 a document with status and facts for a declared test (repeatable): "
                             "a JSON or 📜 TOON file, - for the same stdin document, or inline JSON")
    for name, owner, part in (("onto", "ONTO", "graph and conformance"),
                              ("pyth", "PythDRagoras", "conditions"), ("saka", "SakAnalytics", "proportions")):
        parser.add_argument(f"--{name}-source", type=Path, required=True, help=f"🔗 reviewed {owner} source ({part})")
    parser.add_argument("--report", type=Path, metavar="PATH",
                        help="📄 write the report to this file; stdout then carries one 🎭 line: the gate, the observed "
                             "statuses and each condition (✅ true, ❌ false, ❔ unknown)")
    _add_json_flag(parser, "the report (stdout, or --report)", dest="fmt", default="json", formats=("json", "toon"))
    parser.suggest_on_error = True
    args = parser.parse_args(argv)
    try:
        from nagoyalib import load_cli_args
        from nagoyalib.role_tests import role_test_evidence, role_test_report

        onto, pyth, saka = (load_cli_args().load_vendored(f"_nagoyaction_role_report_{name}", source.resolve(strict=True))
                            for name, source in (("onto", args.onto_source), ("pyth", args.pyth_source),
                                                 ("saka", args.saka_source)))
        pairs = [item.partition("=") for item in args.observation]
        if any(not name or not path for name, _, path in pairs) or len({name for name, _, _ in pairs}) != len(pairs):
            raise ValueError("each --observation is one TEST=SOURCE per test")
        piped = []

        def received(source):
            if source == "-":
                piped.append(_doc_value(sys.stdin.read())) if not piped else None
                return piped[0]
            return _doc_value(source if source.lstrip().startswith("{") else Path(source).read_text(encoding="utf-8"))

        plan = received(args.plan)
        if (isinstance(plan, dict) and plan.get("schema") != "nagoyaction-role-tests/1"
                and isinstance(plan.get("plan"), dict)):
            plan = plan["plan"]  # an observation that brings its own declaration
        evidence = role_test_evidence(
            plan, {name: received(path) for name, _, path in pairs},
            scope=args.scope, graph_factory=onto.Graph)
        report = role_test_report(
            plan, evidence, expected_scope=args.scope, graph_factory=onto.Graph,
            execution_conformance=onto.execution_conformance, compare_condition=pyth.compare_condition,
            weighted_proportion=saka.weighted_observed_proportion, density=saka.observed_density)
        text = _doc_text(report, args.fmt, indent=2, sort_keys=True)
        if args.report is not None:  # the file holds the report; the log keeps one line
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(text + "\n", encoding="utf-8")
            icons, several = {True: "✅", False: "❌", None: "❔"}, len({row["test"] for row in report["evaluations"]}) > 1
            text = " · ".join([
                f"🎭 {icons[{'passed': True, 'failed': False}.get(report['gate'])]} {report['gate']}",
                "🏁 " + (", ".join(f"{status} {count}" for status, count in sorted(report["status_counts"].items()))
                         or "nothing observed"),
                *(f"{row['test'] + '/' if several else ''}{row['proposition']} {icons[row['condition_result']]}"
                  for row in report["evaluations"])])
    except (OSError, ValueError, TypeError, KeyError, ImportError, AttributeError, RuntimeError) as exc:
        print(json.dumps({"schema": "nagoyaction-role-report-error/1",
                          "error_type": type(exc).__name__}), file=sys.stderr)
        return 2
    print(text)
    return 0 if report["gate"] == "passed" else 1


DELEGATES = {"ledger": lambda *argv: _ledger_main(list(argv)), "actionlint": actionlint, "uses": uses, "hub": hub, "linkcheck": lambda *argv: _linkcheck_main(list(argv)),
             "localci": lambda *argv: localci_main(list(argv), prog="nagoyaction localci"),
             "publication-gate": lambda *argv: publication_gate_main(list(argv)),
             "ghi-execution": lambda *argv: ghi_execution_main(list(argv)),
             "relocation": lambda *argv: relocation_main(list(argv)),
             "role-report": lambda *argv: role_report_main(list(argv))}
DELEGATES_HELP = {
    "ledger": "Compact, verify, restore history, or estimate the energy of archived history in a single JSONL retry ledger",
    "relocation": "Check a declared Python entry after relocation or deletion (explicit xprobe and cli_args sources)",
    "role-report": "🎭 Evaluate received observation documents (status + facts) against a declared role-test plan; exit 0 only when the gate passed",
    "actionlint": "🔍 actionlint と uses: のピン検査（--strict / --rfp）",
    "uses": "🧷 uses: の書き方（40 桁 SHA と # vX.Y.Z、自作は @main）と --check-hashes でタグの commit 照合",
    "hub": "🏠 ローカル GitHub（Gitea / Forgejo）の操作（例: hub status / hub dial mirror）",
    "linkcheck": "🔗 Markdown のリンク・画像の参照先を確かめる（このファイルの中。--remote / --external / --json）",
    "localci": "🧪 ワークフローとテストを手元で検査する（pytest / lint / run / resolve。CI の resolve・local-ci ジョブも使う）",
    "publication-gate": "🚦 公開前の証拠の検査と記録（record --audit DIR --stage NAME --evidence … -- コマンド）",
    "ghi-execution": "🪪 GHI で Actions の実行と両方の checkout を結びつける（--ghi --research --audit）",
}


def main(argv=None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if argv[:1] and argv[0] in DELEGATES:  # hand everything (incl. --help) to the module before this parser sees it
        return DELEGATES[argv[0]](*argv[1:])
    ap = _parser()
    _arm_json(ap, _json_asked(argv))
    args = ap.parse_args(argv)
    if args.cmd in DELEGATES:  # e.g. `--json hub status`
        return DELEGATES[args.cmd](*args.rest)
    json_mode = _json_mode(args, argv)

    try:
        p = load(args.pipeline)
        var_overrides = _parse_override_vars(getattr(args, "var", None))
        p, ledger_retry = _retry_projection(p, args, var_overrides)
        if args.cmd == "show":
            print(show(p, var_overrides=var_overrides, json_output=json_mode))
            return 0
        checks = doctor(p, offline=args.offline)
        failed = any(c["level"] == "fail" for c in checks)
        doctor_doc = {
            "schema": "nagoyaction-doctor/1",
            "ok": not failed,
            "exit": 1 if failed else 0,
            "pipeline": p.get("name", ""),
            "root": str(p["_root"]),
            "offline": bool(args.offline),
            "checks": checks,
        }
        # run --json は doctor の結果を run の文書に含め、stdout は JSON 1つにする。
        # doctor が止めたときも、その理由は doctor の文書1つだけを出す。
        if json_mode and (args.cmd == "doctor" or failed):
            print(_doc_text(doctor_doc, json_mode, indent=2))
        elif not json_mode:
            _print_checks(checks)
        if failed:
            _report(json_mode, 1, "doctor", "足りないものがある。実行しない",
                    human="doctor: 足りないものがある。実行しない")
            return 1
        if args.cmd == "doctor":
            return 0
        records: list = []
        rc = run(p, offline=args.offline, only=args.only, start=args.start, until=args.until,
                 var_overrides=var_overrides, dry_run=args.dry_run, receipt=args.receipt,
                 quiet=json_mode, records=records if json_mode else None,
                 ledger=args.retry_ledger or args.ledger, ledger_retry=ledger_retry)
        if json_mode:
            print(_doc_text({
                "schema": "nagoyaction-run/1",
                "ok": rc == 0,
                "exit": rc,
                "pipeline": p.get("name", ""),
                "offline": bool(args.offline),
                "dry_run": bool(args.dry_run),
                "checks": checks,
                "steps": records,
            }, json_mode, indent=2))
            if rc != 0:
                failed_step = next(s for s in reversed(records) if s.get("returncode") not in (None, 0))
                emit_error("nagoyaction", rc, "step",
                           f"手順 {failed_step['step']} が終了コード {rc}")
        return rc
    except PipelineError as e:
        _report(json_mode, 2, "pipeline", str(e), human=f"pipeline error: {e}")
        return 2
    except tomllib.TOMLDecodeError as e:
        _report(json_mode, 2, "toml", str(e), human=f"pipeline error: {e}")
        return 2
    except OSError as e:
        _report(json_mode, 2, "io", str(e), human=f"pipeline error: {e}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
