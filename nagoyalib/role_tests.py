"""Declared role/proposition test priorities and single-attempt evidence.

The caller supplies verified ONTO, PythDRagoras and SakAnalytics providers.
No imports of siblings, file discovery, execution, scheduling or gate bypass.
Function locators are declared bindings, never proof of an actual call.
"""
from collections import Counter
import hashlib
import json
import math
import re

from nagoyaction import SHA_RE, reconcile_evidence_ids
from nagoyalib.parallel import dependency_batches


def _identifier(value):
    if not isinstance(value, str) or not value or value.strip() != value:
        raise ValueError("expected a nonempty, trimmed identity")
    return value


def _ids(values):
    if not isinstance(values, list):
        raise ValueError("identities must be an explicit list")
    for value in values:
        _identifier(value)
    if len(set(values)) != len(values):
        raise ValueError("duplicate declared identity")
    return values


def _rows(rows, keys):
    if not isinstance(rows, list) or not rows:
        raise ValueError("declarations must be a nonempty list")
    if any(not isinstance(row, dict) or set(row) != keys for row in rows):
        raise ValueError("invalid declaration fields")
    _ids([row["id"] for row in rows])
    return {row["id"]: row for row in rows}


def _number(value, *, unit=False):
    try:
        valid = type(value) in (int, float) and math.isfinite(value) and value >= 0
    except OverflowError:
        valid = False
    if not valid or unit and value > 1:
        raise ValueError("expected a finite nonnegative number" + (" in [0, 1]" if unit else ""))
    return value


def _compile(plan, graph_factory):
    if (not isinstance(plan, dict) or set(plan) != {
            "schema", "roles", "propositions", "tests", "priority_weights"}
            or plan["schema"] != "nagoyaction-role-tests/1"):
        raise ValueError("expected nagoyaction-role-tests/1")
    roles = _rows(plan["roles"], {"id", "functions"})
    propositions = _rows(plan["propositions"], {"id", "roles", "required", "weight"})
    tests = _rows(plan["tests"], {"id", "checks", "needs", "factors"})
    weights = plan["priority_weights"]
    if not isinstance(weights, dict):
        raise ValueError("priority_weights must be a mapping")
    for name, weight in weights.items():
        _identifier(name)
        _number(weight)
    graph = graph_factory()
    for name, role in roles.items():
        if not _ids(role["functions"]):
            raise ValueError("a role needs explicit function bindings")
        graph.add("role/" + name, "Role", label=name)
        for symbol in role["functions"]:
            graph.add("function/" + symbol, "Implementation", label=symbol)
            graph.link("role/" + name, "implemented_by", "function/" + symbol)
    for name, proposition in propositions.items():
        links = _ids(proposition["roles"])
        if not links or not set(links) <= roles.keys():
            raise ValueError("proposition needs declared roles")
        if type(proposition["required"]) is not bool:
            raise ValueError("required must be Boolean")
        _number(proposition["weight"])
        graph.add("proposition/" + name, "Proposition", label=name)
        for role in links:
            graph.link("proposition/" + name, "constrains", "role/" + role)
    dependencies, priorities, required = {}, {}, set()
    for name, test in tests.items():
        graph.add("test/" + name, "TestCase", label=name)
        needs = _ids(test["needs"])
        if not set(needs) <= tests.keys():
            raise ValueError("unknown prerequisite")
        dependencies[name] = needs
        for prerequisite in needs:
            graph.link("test/" + name, "needs", "test/" + prerequisite)
        checks = test["checks"]
        if (not isinstance(checks, list) or any(not isinstance(check, dict)
                or set(check) != {"proposition", "condition"} for check in checks)):
            raise ValueError("checks must declare proposition and condition")
        checked = _ids([check["proposition"] for check in checks])
        if not set(checked) <= propositions.keys():
            raise ValueError("unknown proposition")
        for proposition in checked:
            graph.link("test/" + name, "checks", "proposition/" + proposition)
            if propositions[proposition]["required"]:
                required.add(name)
        factors = test["factors"]
        if not isinstance(factors, dict) or not set(factors) <= weights.keys():
            raise ValueError("unknown priority factor")
        known, unknown = [], []
        for factor, weight in weights.items():
            value = factors.get(factor)
            if value is None:
                unknown.append(factor)
            else:
                known.append(weight * _number(value, unit=True))
        try:
            lower = math.fsum(known)
            upper = math.fsum([*known, *(weights[factor] for factor in unknown)])
        except OverflowError as error:
            raise ValueError("priority weight sum overflow") from error
        if not math.isfinite(lower) or not math.isfinite(upper):
            raise ValueError("priority weight sum overflow")
        priorities[name] = {"lower": lower, "upper": upper,
                            "unknown_factors": sorted(unknown),
                            "factors": {factor: factors.get(factor) for factor in sorted(weights)}}
    graph.validate()
    # Only needs edges are execution dependencies. Semantic edges can cycle.
    batches = dependency_batches(dependencies)
    for name in tuple(required):
        required.update(node.removeprefix("test/") for node in
                        graph.traverse("test/" + name, ["needs"]))
    for batch in batches:
        batch.sort(key=lambda name: (name not in required, -priorities[name]["upper"],
                                     -priorities[name]["lower"], name))
    try:
        encoded = json.dumps(plan, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (ValueError, TypeError) as error:
        raise ValueError("plan must contain finite JSON values") from error
    projection = {"schema": "nagoyaction-role-test-plan/1",
                  "definition_sha256": hashlib.sha256(encoded).hexdigest(),
                  "basis": "declared_bindings_and_priority_factors",
                  "required_tests": sorted(required), "ready_layers": batches,
                  "priorities": priorities,
                  "priority_policy": "required_then_upper_then_lower_then_id_within_ready_layer",
                  "graph": {"nodes": list(graph.nodes.values()),
                            "edges": [list(edge) for edge in graph.edges]}}
    return roles, propositions, tests, graph, projection


def role_test_plan(plan, *, graph_factory):
    """Plan all tests by explicit roles, obligations and bounded priority factors.

    Factors are caller-normalized [0, 1] observations or None, not inferred
    from filenames. Unknown factors retain a score interval, not a zero score.
    Sort only within ready layers; no test is dropped and no runtime critical
    path or safe concurrency is inferred. Required prerequisite closure uses
    ONTO's needs-filtered traversal. Definition identity includes the weights.
    """
    return _compile(plan, graph_factory)[-1]


def checkout_scope_report(declared, observed, *, expected_scope, observed_scope):
    """Reconcile independently resolved checkout identities for one attempt.

    Each row has id, repository, commit_sha and root_tree_sha. The ID denotes
    a declared checkout role, not a repository name; separate roles may require
    different commits of the same repository. Observations may have None for
    unavailable identity fields. The caller uses gh_identity and independent
    provenance/attempt checks to establish both sides. This checks equality,
    not authenticity, working-tree cleanliness or native test success.
    """
    _identifier(expected_scope)
    if _identifier(observed_scope) != expected_scope:
        raise ValueError("checkout attempt scope mismatch")
    keys = {"id", "repository", "commit_sha", "root_tree_sha"}
    expected = _rows(declared, keys)
    if not isinstance(observed, list):
        raise ValueError("checkout observations must be an explicit list")

    def validate(row, *, nullable):
        if not isinstance(row, dict) or set(row) != keys:
            raise ValueError("invalid checkout identity fields")
        _identifier(row["id"])
        repository = row["repository"]
        if repository is not None or not nullable:
            if (not isinstance(repository, str)
                    or re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repository) is None
                    or repository.split("/")[1] in (".", "..")):
                raise ValueError("checkout repository must be owner/name")
        for key in ("commit_sha", "root_tree_sha"):
            value = row[key]
            if value is None and nullable:
                continue
            if not isinstance(value, str) or not SHA_RE.fullmatch(value) or value == "0" * 40:
                raise ValueError("checkout identity requires a non-null full lowercase GitHub SHA")

    for row in expected.values():
        validate(row, nullable=False)
    by_id = {}
    for row in observed:
        validate(row, nullable=True)
        by_id.setdefault(row["id"], []).append(dict(row))
    inventory = reconcile_evidence_ids(list(expected), [row["id"] for row in observed])
    checks, verdicts = [], {}
    for name in sorted(expected):
        planned = expected[name]
        received = by_id.get(name, [])
        fields = {key: None for key in ("repository", "commit_sha", "root_tree_sha")}
        if len(received) == 1:
            for key in fields:
                value = received[0][key]
                if value is not None:
                    fields[key] = value == planned[key]
        if any(value is False for value in fields.values()):
            verdict, state = False, "mismatch"
        elif all(value is True for value in fields.values()):
            verdict, state = True, "matched"
        else:
            verdict = None
            state = "ambiguous" if len(received) > 1 else "unobserved"
        verdicts[name] = verdict
        checks.append({"id": name, "state": state, "expected": dict(planned),
                       "observed": received, "fields": fields, "verdict": verdict})
    if any(value is False for value in verdicts.values()):
        all_matched, gate = False, "failed"
    elif inventory["complete"] and all(value is True for value in verdicts.values()):
        all_matched, gate = True, "passed"
    else:
        all_matched, gate = None, "incomplete"
    return {"schema": "nagoyaction-checkout-scope-report/1", "scope": expected_scope,
            "inventory": inventory, "checks": checks, "verdicts": verdicts,
            "unexpected_observations": [row for name in inventory["unexpected"]
                                        for row in by_id[name]],
            "all_matched": all_matched, "gate": gate}


def role_test_evidence(plan, observations, *, scope, graph_factory):
    """Bind received observation documents to one plan and attempt scope.

    observations maps a declared test ID to a document its producer wrote with
    a ``status`` and flat ``facts`` (for example Err-o-RoadRunner's
    sentinel-facts/v1); other fields of the document stay with the producer.
    A test without a document has no observation. Undeclared IDs, an unknown
    status and non-object facts are rejected, not repaired. This only binds
    what was handed over: it reads no file, runs nothing and evaluates nothing,
    and the caller still establishes where each document came from.
    """
    projected = _compile(plan, graph_factory)[-1]
    if not isinstance(observations, dict) or not set(observations) <= {
            test["id"] for test in plan["tests"]}:
        raise ValueError("observations must map declared test IDs to documents")
    rows = []
    for name, document in observations.items():
        if (not isinstance(document, dict) or not isinstance(document.get("status"), str)
                or not isinstance(document.get("facts"), dict)):
            raise ValueError("an observation document needs a status and facts")
        rows.append({"id": name, "status": document["status"], "facts": document["facts"]})
    return {"schema": "nagoyaction-role-evidence/1", "scope": _identifier(scope),
            "plan_sha256": projected["definition_sha256"], "observations": rows}


def role_test_report(plan, evidence, *, expected_scope, graph_factory,
                     execution_conformance, compare_condition, conjunction,
                     weighted_proportion, density, verified_restorations=()):
    """Evaluate one independently identified attempt, preserving every deficit.

    expected_scope and verified_restorations come from the caller's existing
    provenance checks. Matching strings/hashes do not authenticate a source.
    All declared checks of a proposition must pass on satisfied test steps;
    repeated checks or one proposition shared by roles do not inflate counts.
    A required zero-weight proposition still gates. Optional failed work stays
    visible but does not negate satisfied required obligations.
    """
    roles, propositions, tests, graph, projected = _compile(plan, graph_factory)
    _identifier(expected_scope)
    if (not isinstance(evidence, dict) or set(evidence) != {
            "schema", "scope", "plan_sha256", "observations"}
            or evidence["schema"] != "nagoyaction-role-evidence/1"
            or evidence["scope"] != expected_scope
            or evidence["plan_sha256"] != projected["definition_sha256"]
            or not isinstance(evidence["observations"], list)):
        raise ValueError("evidence scope or plan identity mismatch")
    statuses = {"passed": "completed", "restored": "restored", "failed": "failed",
                "timed_out": "failed", "blocked": "skipped", "skipped": "skipped",
                "cancelled": "skipped", "not_run": "skipped"}
    observed, completion, by_id = [], [], {}
    for row in evidence["observations"]:
        if (not isinstance(row, dict) or set(row) != {"id", "status", "facts"}
                or not isinstance(row["status"], str) or row["status"] not in statuses
                or not isinstance(row["facts"], dict)):
            raise ValueError("invalid test observation")
        name = _identifier(row["id"])
        observed.append(name)
        by_id.setdefault(name, row)
        completion.append({"id": "test/" + name, "status": statuses[row["status"]]})
    inventory = reconcile_evidence_ids(list(tests), observed)
    if not isinstance(verified_restorations, (list, tuple)):
        raise ValueError("verified_restorations must be an explicit ID sequence")
    restorations = _ids(list(verified_restorations))
    conformance = execution_conformance(
        graph, completion, step_type="TestCase", dependency_predicate="needs",
        verified_restorations=["test/" + name for name in restorations])
    satisfied = {node.removeprefix("test/") for node in conformance["satisfied_ids"]}
    satisfied.difference_update(inventory["duplicates"])
    # A duplicate prerequisite makes every dependent claim ambiguous, even
    # when ONTO's first-occurrence traversal had provisionally satisfied it.
    for name in inventory["duplicates"]:
        satisfied.difference_update(node.removeprefix("test/") for node in
                                    graph.traverse("test/" + name, ["needs"], direction="in"))
    evaluations, values = [], {name: [] for name in propositions}
    for name, test in tests.items():
        record = by_id.get(name)
        facts = record["facts"] if record is not None else {}
        for check in test["checks"]:
            raw = compare_condition(facts, check["condition"])
            if raw is not None and type(raw) is not bool:
                raise ValueError("condition provider must return Boolean or None")
            verdict = raw if name in satisfied else None
            values[check["proposition"]].append(verdict)
            evaluations.append({"test": name, "proposition": check["proposition"],
                                "condition_result": raw, "verdict": verdict})

    def together(items):
        # A proposition nothing evaluated is unknown, not vacuously true; the rest is the provider's Kleene AND.
        return conjunction(items) if items else None

    verdicts = {name: together(items) for name, items in values.items()}
    required = {name: prop["weight"] for name, prop in propositions.items() if prop["required"]}
    metrics = weighted_proportion({name: prop["weight"] for name, prop in propositions.items()}, verdicts)
    required_metrics = weighted_proportion(required, {name: verdicts[name] for name in required})
    role_verdicts = {role: together([verdicts[name] for name, prop in propositions.items()
                                     if role in prop["roles"]]) for role in roles}
    required_tests = set(projected["required_tests"])
    required_failure = any(row["id"] in required_tests and row["status"] in ("failed", "timed_out")
                           for row in evidence["observations"])
    invalid_ids = bool(inventory["duplicates"] or inventory["unexpected"])
    if required_failure or any(verdicts[name] is False for name in required):
        gate = "failed"
    elif invalid_ids or not required or not all(verdicts[name] is True for name in required):
        gate = "incomplete"
    else:
        gate = "passed"
    return {"schema": "nagoyaction-role-test-report/1", "scope": expected_scope,
            "plan": projected, "inventory": inventory, "conformance": conformance,
            "accepted_test_ids": sorted(satisfied),
            "status_counts": dict(sorted(Counter(row["status"] for row in evidence["observations"]).items())),
            "status_count_unit": "observed_rows_before_id_reconciliation",
            "evaluations": evaluations, "propositions": verdicts, "roles": role_verdicts,
            "uncovered_propositions": [name for name, items in values.items() if not items],
            "metrics": metrics, "required_metrics": required_metrics,
            "density": {"planned_propositions_per_role": density(len(propositions), len(roles)),
                        "satisfied_propositions_per_role": density(
                            sum(value is True for value in verdicts.values()), len(roles)),
                        "unit": "unique_propositions/declared_role"},
            "gate": gate}
