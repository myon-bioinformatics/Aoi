"""Per-(rule, edition) source-edition tracking and fail-closed re-verification.

Builds directly on ``queryu.Cache`` provenance and ``queryu.read_json_or_toon`` /
``queryu.dump_json_or_toon`` without duplicating HTTP fetching, gzip/SHA-256
verification, HTML content extraction, graph modeling, or domain calculations.

Callers supply:
- an extractor ``extract(raw_bytes, source)`` to separate substantive content
  digests from revision labels or unrelated page chrome (for example, calling
  Aoi's ``application_source_watch`` outside QueRyu), and
- official calculation examples plus a ``verifier(example)`` callable to confirm
  that a changed edition still matches expected results before re-enabling
  estimates.

Unverified, missing, non-200, or corrupted sources always fail closed
(``estimate_allowed = False``). Updating one ``(rule_id, edition)`` never
rewrites or deletes other verified editions.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

import queryu

SCHEMA = "source-edition/1"
CHECK_SCHEMA = "source-edition-check/1"
CATALOG_SCHEMA = "source-edition-catalog/1"
CATALOG_CHECK_SCHEMA = "source-edition-catalog-check/1"
SOURCE_STATES = ("verified", "changed", "unavailable")

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_MAX_RULE_ID_LEN = 160

__all__ = [
    "SCHEMA",
    "CHECK_SCHEMA",
    "CATALOG_SCHEMA",
    "CATALOG_CHECK_SCHEMA",
    "SOURCE_STATES",
    "validate_edition_record",
    "record_edition",
    "observe_source",
    "reverify_edition",
    "reverify_catalog",
    "save_edition_catalog",
    "load_edition_catalog",
]


def _validate_nonempty_str(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return value


def _validate_optional_str(value: Any, label: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a string or None")
    return value


def _validate_rule_id(rule_id: Any) -> str:
    if not isinstance(rule_id, str):
        raise ValueError("rule_id must be a non-empty string")
    stripped = rule_id.strip()
    if not stripped or len(stripped) > _MAX_RULE_ID_LEN:
        raise ValueError(f"rule_id must be 1..{_MAX_RULE_ID_LEN} non-whitespace characters")
    return stripped


def _validate_edition(edition: Any) -> int | str:
    if isinstance(edition, bool):
        raise ValueError("edition must be an int (not bool) or non-empty string")
    if isinstance(edition, int):
        return edition
    if isinstance(edition, str):
        stripped = edition.strip()
        if stripped:
            return stripped
    raise ValueError("edition must be an int (not bool) or non-empty string")


def _validate_hex64(value: Any, label: str) -> str:
    if not isinstance(value, str) or _HEX64_RE.fullmatch(value) is None:
        raise ValueError(f"{label} must be 64 lowercase hexadecimal characters")
    return value


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def _canonical_equal(left: Any, right: Any) -> bool:
    """Exact JSON value equality (so True != 1, and NaN/Infinity fail closed)."""
    try:
        return _canonical_json(left) == _canonical_json(right)
    except (TypeError, ValueError):
        return False


def _validate_source_record(source: Any, index: int) -> str:
    if not isinstance(source, dict):
        raise ValueError(f"sources[{index}] must be a dict")
    source_id = _validate_nonempty_str(source.get("id"), f"sources[{index}].id")
    _validate_hex64(source.get("content_sha256"), f"sources[{index}].content_sha256")
    raw_sha256 = source.get("raw_sha256")
    if raw_sha256 is not None:
        _validate_hex64(raw_sha256, f"sources[{index}].raw_sha256")
    _validate_optional_str(source.get("revision"), f"sources[{index}].revision")
    _validate_optional_str(source.get("url"), f"sources[{index}].url")
    cache_key = source.get("cache_key")
    if cache_key is not None:
        _validate_nonempty_str(cache_key, f"sources[{index}].cache_key")
    _validate_optional_str(source.get("fetched_at"), f"sources[{index}].fetched_at")
    if "region" in source:
        _validate_optional_str(source.get("region"), f"sources[{index}].region")
    return source_id


def _normalize_extracted(extracted: Any, default_revision: str | None) -> tuple[str, str | None]:
    if isinstance(extracted, str):
        return _validate_hex64(extracted, "extracted content_sha256"), default_revision
    if isinstance(extracted, dict):
        if "content_sha256" not in extracted:
            raise ValueError("extractor dict must include 'content_sha256'")
        digest = _validate_hex64(extracted["content_sha256"], "extracted content_sha256")
        if "revision" in extracted:
            revision = _validate_optional_str(extracted["revision"], "extracted revision")
        else:
            revision = default_revision
        return digest, revision
    raise ValueError("extractor must return a 64-hex string or dict with 'content_sha256'")


def _validate_examples(examples: Iterable[Any]) -> list[dict[str, Any]]:
    rows = list(examples)
    seen: set[str] = set()
    for index, example in enumerate(rows):
        if not isinstance(example, dict):
            raise ValueError(f"examples[{index}] must be a dict")
        ex_id = _validate_nonempty_str(example.get("id"), f"examples[{index}].id")
        if ex_id in seen:
            raise ValueError(f"duplicate example id: {ex_id!r}")
        seen.add(ex_id)
        if "expected" not in example:
            raise ValueError(f"examples[{index}] must include 'expected'")
    return rows


def _edition_key(record: Mapping[str, Any]) -> tuple[str, int | str]:
    return (record["rule_id"], record["edition"])


def _validate_unique_records(records: Iterable[Any]) -> list[dict[str, Any]]:
    validated: list[dict[str, Any]] = []
    seen: set[tuple[str, int | str]] = set()
    for index, record in enumerate(records):
        copy_rec = validate_edition_record(record)
        key = _edition_key(copy_rec)
        if key in seen:
            raise ValueError(f"duplicate (rule_id, edition) record at index {index}: {key!r}")
        seen.add(key)
        validated.append(copy_rec)
    return validated


def validate_edition_record(record: Any) -> dict[str, Any]:
    """Validate one ``source-edition/1`` record and return a deep copy.

    Fails closed if ``estimate_allowed`` disagrees with ``source_state == "verified"``
    or if any source digest or identity field is malformed or duplicated.
    """
    if not isinstance(record, dict):
        raise ValueError("edition record must be a dict")
    if record.get("schema") != SCHEMA:
        raise ValueError(f"record schema must be {SCHEMA!r}")
    _validate_rule_id(record.get("rule_id"))
    _validate_edition(record.get("edition"))
    _validate_nonempty_str(record.get("verified_at"), "verified_at")
    source_state = record.get("source_state")
    if source_state not in SOURCE_STATES:
        raise ValueError(f"source_state must be one of {SOURCE_STATES}")
    estimate_allowed = record.get("estimate_allowed")
    if type(estimate_allowed) is not bool:
        raise ValueError("estimate_allowed must be a bool")
    if estimate_allowed != (source_state == "verified"):
        raise ValueError("estimate_allowed must match source_state == 'verified'")
    sources = record.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError("sources must be a non-empty list")
    seen_ids: set[str] = set()
    for index, source in enumerate(sources):
        source_id = _validate_source_record(source, index)
        if source_id in seen_ids:
            raise ValueError(f"duplicate source id: {source_id!r}")
        seen_ids.add(source_id)
    return copy.deepcopy(record)


def record_edition(
    cache: queryu.Cache,
    *,
    rule_id: str,
    edition: int | str,
    sources: Iterable[Mapping[str, Any]],
    verified_at: str,
    entries: Mapping[str, dict[str, Any]] | None = None,
    extract: Callable[[bytes, Mapping[str, Any]], Any] | None = None,
) -> dict[str, Any]:
    """Record a verified ``source-edition/1`` snapshot from ``queryu.Cache``.

    Raises ``ValueError`` or ``queryu.CacheIntegrityError`` if any source is
    missing, non-200, fails integrity checks, or fails extraction.
    """
    norm_rule_id = _validate_rule_id(rule_id)
    norm_edition = _validate_edition(edition)
    norm_verified_at = _validate_nonempty_str(verified_at, "verified_at")
    source_specs = list(sources)
    if not source_specs:
        raise ValueError("sources must be a non-empty sequence")

    latest = cache.latest() if entries is None else None
    recorded_sources: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for index, spec in enumerate(source_specs):
        if not isinstance(spec, Mapping):
            raise ValueError(f"sources[{index}] must be a mapping")
        source_id = _validate_nonempty_str(spec.get("id"), f"sources[{index}].id")
        if source_id in seen_ids:
            raise ValueError(f"duplicate source id: {source_id!r}")
        seen_ids.add(source_id)
        cache_key = spec.get("cache_key")
        if cache_key is None:
            cache_key = source_id
        else:
            cache_key = _validate_nonempty_str(cache_key, f"sources[{index}].cache_key")
        entry = entries.get(source_id) if entries is not None else latest.get(cache_key)
        if entry is None:
            raise ValueError(f"missing cache entry for source {source_id!r} (key {cache_key!r})")
        if entry.get("status") != 200:
            raise ValueError(f"source {source_id!r} has non-200 cache status: {entry.get('status')!r}")
        raw_bytes = cache.body_bytes(entry)
        raw_sha256 = _validate_hex64(entry.get("sha256"), f"sources[{index}].raw_sha256")
        default_revision = _validate_optional_str(spec.get("revision"), f"sources[{index}].revision")
        if extract is None:
            content_sha256, revision = raw_sha256, default_revision
        else:
            extracted = extract(raw_bytes, spec)
            content_sha256, revision = _normalize_extracted(extracted, default_revision)
        url = _validate_optional_str(spec.get("url") or entry.get("url"), f"sources[{index}].url")
        fetched_at = _validate_optional_str(entry.get("fetched_at"), f"sources[{index}].fetched_at")
        row: dict[str, Any] = {
            "id": source_id,
            "cache_key": cache_key,
            "url": url,
            "revision": revision,
            "content_sha256": content_sha256,
            "raw_sha256": raw_sha256,
            "fetched_at": fetched_at,
        }
        if "region" in spec:
            row["region"] = _validate_optional_str(spec.get("region"), f"sources[{index}].region")
        recorded_sources.append(row)

    record = {
        "schema": SCHEMA,
        "rule_id": norm_rule_id,
        "edition": norm_edition,
        "verified_at": norm_verified_at,
        "source_state": "verified",
        "estimate_allowed": True,
        "sources": recorded_sources,
    }
    return validate_edition_record(record)


def observe_source(
    cache: queryu.Cache,
    source: Mapping[str, Any],
    *,
    entry: Mapping[str, Any] | None = None,
    extract: Callable[[bytes, Mapping[str, Any]], Any] | None = None,
) -> dict[str, Any]:
    """Compare one recorded source against ``queryu.Cache`` without raising on bad cache/extract.

    Classifies the source as ``unchanged``, ``revision_only``, ``content_changed``,
    or ``unavailable`` (missing, non-200, corrupt cache, or extractor failure).
    """
    source_id = source["id"]
    cache_key = source.get("cache_key") or source_id
    recorded_content = source["content_sha256"]
    recorded_revision = source.get("revision")

    def _unavailable(reason: str, fetched_at: str | None = None) -> dict[str, Any]:
        return {
            "id": source_id,
            "cache_key": cache_key,
            "status": "unavailable",
            "reason": reason,
            "recorded_content_sha256": recorded_content,
            "content_sha256": None,
            "recorded_revision": recorded_revision,
            "revision": None,
            "raw_sha256": None,
            "fetched_at": fetched_at,
        }

    resolved_entry = entry if entry is not None else cache.latest().get(cache_key)
    if resolved_entry is None:
        return _unavailable("missing-cache-entry")
    fetched_at = resolved_entry.get("fetched_at") if isinstance(resolved_entry.get("fetched_at"), str) else None
    if resolved_entry.get("status") != 200:
        return _unavailable(f"http-status-{resolved_entry.get('status')}", fetched_at=fetched_at)
    try:
        raw_bytes = cache.body_bytes(resolved_entry)
        raw_sha256 = _validate_hex64(resolved_entry.get("sha256"), "raw_sha256")
    except (queryu.CacheIntegrityError, OSError, ValueError):
        return _unavailable("cache-integrity-error", fetched_at=fetched_at)

    if extract is None:
        content_sha256 = raw_sha256
        revision = None
    else:
        try:
            content_sha256, revision = _normalize_extracted(extract(raw_bytes, source), None)
        except Exception:
            return _unavailable("extract-failed", fetched_at=fetched_at)

    if content_sha256 != recorded_content:
        status, reason = "content_changed", "content-digest-changed"
    elif extract is not None and revision != recorded_revision:
        status, reason = "revision_only", "revision-label-changed"
    else:
        status, reason = "unchanged", "matched"

    return {
        "id": source_id,
        "cache_key": cache_key,
        "status": status,
        "reason": reason,
        "recorded_content_sha256": recorded_content,
        "content_sha256": content_sha256,
        "recorded_revision": recorded_revision,
        "revision": revision,
        "raw_sha256": raw_sha256,
        "fetched_at": fetched_at,
    }


def reverify_edition(
    record: dict[str, Any],
    cache: queryu.Cache,
    *,
    examples: Iterable[Mapping[str, Any]] = (),
    verifier: Callable[[dict[str, Any]], Any] | None = None,
    entries: Mapping[str, Mapping[str, Any]] | None = None,
    extract: Callable[[bytes, Mapping[str, Any]], Any] | None = None,
    checked_at: str | None = None,
    require_same_content: bool = False,
) -> dict[str, Any]:
    """Check one ``(rule_id, edition)`` record against ``cache`` and re-verify on change.

    Returns a ``source-edition-check/1`` receipt containing the updated record.
    On unavailable sources, missing/failed verification examples, or unreviewed
    content changes (when ``require_same_content=True``), ``estimate_allowed`` is
    forced to ``False`` while previously verified source digests are preserved.
    """
    validated = validate_edition_record(record)
    if checked_at is not None:
        _validate_nonempty_str(checked_at, "checked_at")
    example_list = _validate_examples(examples)

    observations = [
        observe_source(
            cache,
            source,
            entry=(entries.get(source["id"]) if entries is not None else None),
            extract=extract,
        )
        for source in validated["sources"]
    ]
    obs_statuses = {obs["status"] for obs in observations}
    if "unavailable" in obs_statuses:
        change_kind = "unavailable"
    elif "content_changed" in obs_statuses:
        change_kind = "content_changed"
    elif "revision_only" in obs_statuses:
        change_kind = "revision_only"
    else:
        change_kind = "unchanged"

    updated_record = copy.deepcopy(validated)
    if change_kind == "unavailable":
        status = "unverified"
        updated_record["source_state"] = "unavailable"
        updated_record["estimate_allowed"] = False
        reverification: dict[str, Any] = {
            "ran": False,
            "passed": 0,
            "total": len(example_list),
            "failures": [],
            "reason": "source-unavailable",
        }
    elif change_kind == "unchanged":
        if validated["source_state"] == "verified":
            status = "unchanged"
        else:
            # Never auto-promote an already unverified/unavailable record.
            status = "unverified"
        reverification = {
            "ran": False,
            "passed": 0,
            "total": len(example_list),
            "failures": [],
            "reason": "sources-unchanged",
        }
    else:
        if not example_list or verifier is None:
            status = "unverified"
            updated_record["source_state"] = "changed"
            updated_record["estimate_allowed"] = False
            reverification = {
                "ran": False,
                "passed": 0,
                "total": len(example_list),
                "failures": [],
                "reason": "no-verification-examples",
            }
        else:
            passed = 0
            failures: list[dict[str, Any]] = []
            for example in example_list:
                try:
                    actual = verifier(example)
                except Exception as exc:
                    failures.append({"id": example["id"], "error": f"{type(exc).__name__}: {exc}"})
                    continue
                if _canonical_equal(actual, example["expected"]):
                    passed += 1
                else:
                    failures.append(
                        {"id": example["id"], "expected": example["expected"], "actual": actual}
                    )
            if not failures and passed == len(example_list) > 0:
                if require_same_content and change_kind == "content_changed":
                    status = "needs-review"
                    updated_record["source_state"] = "changed"
                    updated_record["estimate_allowed"] = False
                    reason = "content-changed-requires-review"
                else:
                    status = "reverified"
                    obs_by_id = {obs["id"]: obs for obs in observations}
                    for src in updated_record["sources"]:
                        obs = obs_by_id[src["id"]]
                        src["content_sha256"] = obs["content_sha256"]
                        if extract is not None:
                            src["revision"] = obs["revision"]
                        src["raw_sha256"] = obs["raw_sha256"]
                        src["fetched_at"] = obs["fetched_at"]
                    updated_record["verified_at"] = checked_at or validated["verified_at"]
                    updated_record["source_state"] = "verified"
                    updated_record["estimate_allowed"] = True
                    reason = "examples-passed"
            else:
                status = "unverified"
                updated_record["source_state"] = "changed"
                updated_record["estimate_allowed"] = False
                reason = "examples-failed"
            reverification = {
                "ran": True,
                "passed": passed,
                "total": len(example_list),
                "failures": failures,
                "reason": reason,
            }

    updated_record = validate_edition_record(updated_record)
    return {
        "schema": CHECK_SCHEMA,
        "rule_id": updated_record["rule_id"],
        "edition": updated_record["edition"],
        "checked_at": checked_at,
        "change_kind": change_kind,
        "status": status,
        "source_state": updated_record["source_state"],
        "estimate_allowed": updated_record["estimate_allowed"],
        "sources": observations,
        "reverification": reverification,
        "record": updated_record,
    }


def reverify_catalog(
    records: Iterable[dict[str, Any]],
    cache: queryu.Cache,
    *,
    examples_by_edition: Mapping[tuple[str, int | str], Iterable[Mapping[str, Any]]] | None = None,
    verifiers: Callable[[dict[str, Any]], Any]
    | Mapping[tuple[str, int | str], Callable[[dict[str, Any]], Any]]
    | None = None,
    entries: Mapping[str, Mapping[str, Any]] | None = None,
    extract: Callable[[bytes, Mapping[str, Any]], Any] | None = None,
    checked_at: str | None = None,
    require_same_content: bool = False,
) -> dict[str, Any]:
    """Re-verify each ``(rule_id, edition)`` independently without cross-year contamination."""
    validated_records = _validate_unique_records(records)
    results: list[dict[str, Any]] = []
    updated_records: list[dict[str, Any]] = []
    summary = {
        "total": len(validated_records),
        "verified": 0,
        "unverified": 0,
        "unavailable": 0,
        "reverified": 0,
        "unchanged": 0,
        "needs_review": 0,
    }

    for record in validated_records:
        key = _edition_key(record)
        examples = examples_by_edition.get(key, ()) if examples_by_edition is not None else ()
        if callable(verifiers):
            verifier = verifiers
        elif verifiers is not None:
            verifier = verifiers.get(key)
        else:
            verifier = None
        receipt = reverify_edition(
            record,
            cache,
            examples=examples,
            verifier=verifier,
            entries=entries,
            extract=extract,
            checked_at=checked_at,
            require_same_content=require_same_content,
        )
        results.append(receipt)
        updated_records.append(receipt["record"])
        if receipt["source_state"] == "verified":
            summary["verified"] += 1
        elif receipt["source_state"] == "unavailable":
            summary["unavailable"] += 1
        else:
            summary["unverified"] += 1
        if receipt["status"] == "reverified":
            summary["reverified"] += 1
        elif receipt["status"] == "unchanged":
            summary["unchanged"] += 1
        elif receipt["status"] == "needs-review":
            summary["needs_review"] += 1

    return {
        "schema": CATALOG_CHECK_SCHEMA,
        "checked_at": checked_at,
        "results": results,
        "records": updated_records,
        "summary": summary,
    }


def save_edition_catalog(
    path: str | Path,
    records: Iterable[dict[str, Any]],
    *,
    fmt: str = "json",
) -> Path:
    """Validate and write a ``source-edition-catalog/1`` file via ``queryu.dump_json_or_toon``."""
    validated_records = _validate_unique_records(records)
    payload = {"schema": CATALOG_SCHEMA, "records": validated_records}
    text = queryu.dump_json_or_toon(payload, fmt=fmt, indent=2)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text + ("\n" if not text.endswith("\n") else ""), encoding="utf-8")
    return target


def load_edition_catalog(path: str | Path) -> list[dict[str, Any]]:
    """Read and validate a ``source-edition-catalog/1`` file via ``queryu.read_json_or_toon``."""
    text = Path(path).read_text(encoding="utf-8")
    payload = queryu.read_json_or_toon(text)
    if not isinstance(payload, dict) or payload.get("schema") != CATALOG_SCHEMA:
        raise ValueError(f"catalog schema must be {CATALOG_SCHEMA!r}")
    records = payload.get("records")
    if not isinstance(records, list):
        raise ValueError("catalog 'records' must be a list")
    return _validate_unique_records(records)
