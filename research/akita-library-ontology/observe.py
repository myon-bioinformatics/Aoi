"""Akita library's source-specific observation projection (not ontology inference)."""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import blueprobe
import queryu

URL = "https://www.city.akita.lg.jp/kurashi/shakai-shogai/1008469/1008569.html"
KEY = "akita-library-work"
GROUP = "akita-library"
SECTIONS = {
    "よく見えるしごと（直接サービス）": "direct",
    "部分的に見えるしごと": "partly_visible",
    "見えないしごと（間接サービス）": "indirect",
    "業務分担の一例（明徳館）": "assignment",
}
WORK_SECTIONS = {"direct", "partly_visible", "indirect"}
MISSION = "図書館の仕事は、"
EXCLUDED = ("よりよいウェブサイトにするために", "このページに関するお問い合わせ")


def project(report):
    """Label observed records; retain every record, including unknowns and UI."""
    if not report["complete"]:
        raise ValueError("incomplete BlueProbe observation: " + report["status"])
    records = report["records"]
    # QueRyu selects the text rows; positions survive even with identical text.
    table = [[str(i), row["kind"]] for i, row in enumerate(records)]
    selected = {int(row[0]) for row in queryu.filter_table(
        table, column=1, conditions=[{"op": "equals", "value": "text"}], header=False
    )}
    section, heading, subsection = "outside", None, None
    seen = set()
    rows = []
    for i, row in enumerate(records):
        state = "non_text"
        if i in selected:
            if row["tag"] == "h2":
                heading = row["text"]
                subsection = None
                if heading in SECTIONS:
                    section = SECTIONS[heading]
                    seen.add(section)
                elif heading.startswith(MISSION):
                    section = "mission"
                    seen.add(section)
                elif heading.startswith(EXCLUDED):
                    section = "site_ui"
                else:
                    section = "unknown"
            elif row["tag"] == "h3":
                subsection = row["text"]
            state = section
        rows.append({
            **row, "ordinal": i, "section": state,
            "heading": heading, "subsection": subsection,
        })
    # Parentheses are intentional: all four source sections plus mission are required.
    missing = sorted((set(SECTIONS.values()) | {"mission"}) - seen)
    if missing:
        raise ValueError("missing expected source headings: " + ", ".join(missing))
    return rows


def observe(cache, *, refresh=False, expected_sha256=None):
    if not refresh and expected_sha256 is not None:
        # share.query returns manifest order. Last matching receipt wins (not
        # latest timestamp), and its body must pass snapshot verification.
        matches = queryu.share.query(cache, key=KEY, url=URL, group=GROUP,
                                     status=200, history=True)
        entry = next((row for row in reversed(matches)
                      if row["key"] == KEY and row["url"] == URL and row["group"] == GROUP
                      and row["sha256"] == expected_sha256), None)
        if entry is None:
            raise ValueError("source SHA-256 has no matching HTTP 200 cache receipt")
    else:
        prior = cache.latest().get(KEY)
        if prior and (prior["url"] != URL or prior["group"] != GROUP):
            raise ValueError("cache key has a different source URL or group")
        if refresh:
            html = queryu.PoliteFetcher(cache).get(KEY, URL, GROUP, live=True)
            # Include non-body receipts so a 304 cannot be mistaken for a
            # newly acquired 200. Never search history for the requested SHA.
            receipts = queryu.share.query(cache, key=KEY, url=URL, group=GROUP,
                                          history=True, with_body=False)
            entry = receipts[-1]
        else:
            if prior is None:
                raise queryu.OfflineMiss("Akita source is not cached")
            entry = prior
    if entry["status"] != 200:
        raise ValueError("source did not return HTTP 200")
    digest = entry["sha256"]
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("source SHA-256 differs from expected observation")
    if not refresh:
        html = cache.snapshot(entry)["html"]
    report = blueprobe.content.observe(html, url=URL)
    if report["source_sha256"] != digest:
        raise ValueError("BlueProbe observed a different input")
    rows = project(report)
    return {
        "source": entry,
        "observation": {k: v for k, v in report.items() if k != "records"},
        "section_counts": dict(Counter(row["section"] for row in rows)),
        "records": rows,
    }


def dataset_rows(result):
    """Preserve every observation and annotate lexical candidates, not identity."""
    source = result["source"]
    records = result["records"]
    rows = []
    for row in records:
        ordinal = row["ordinal"]
        work = row["section"] in WORK_SECTIONS and row["tag"] == "li" and row["kind"] == "text"
        label = None
        basis = None
        status = "not_applicable"
        if work:
            pieces = re.split(r"[:：]", row["text"], maxsplit=1)
            if len(pieces) == 2 and pieces[0].strip():
                label = pieces[0]
                basis = "explicit_prefix"
                status = "unreviewed"
            else:
                # A whole sentence is a lexical candidate, not a declared name.
                label = row["text"]
                basis = "whole_item"
                status = "unknown"
        normalized = blueprobe.normalize(label) if label is not None else None
        rows.append({
            **row,
            "key": f'{source["sha256"]}:{ordinal:06d}',
            "source_sha256": source["sha256"],
            "source_url": source["url"],
            "label_raw": label,
            "label_normalized": normalized or None,
            "label_basis": basis,
            "mapping_status": status,
        })
    if len({row["key"] for row in rows}) != len(rows):
        raise ValueError("duplicate observation key")
    # QueRyu post removes empty label cells and gives a stable lexical view.
    table = [[row["label_normalized"] or "", row["key"]] for row in rows]
    lexical = queryu.post.process(
        {"tables": [table]},
        column=0, header=False, sort="alphabetical",
        conditions=[{"op": "regex", "value": r"\S"}],
    )["tables"][0]
    counts = Counter(label for label, _ in lexical)
    for row in rows:
        label = row["label_normalized"]
        row["duplicate_candidate_count"] = counts[label] if label is not None else None
    return rows


def write_observation_dataset(result, directory):
    """Use the canonical QueRyu JSONL writer, one output scope per raw SHA."""
    rows = dataset_rows(result)
    source = result["source"]
    path = Path(directory) / (source["sha256"] + ".jsonl")
    # A path is scoped to a single observation; rebuilding removes stale rows.
    # The original fetch manifest remains in QueRyu's cache, not duplicated raw HTML.
    meta = {
        "schema": "akita-library-observation/1",
        "source": source,
        "section_counts": result["section_counts"],
        "observation": result["observation"],
        "mapping_status_counts": dict(Counter(row["mapping_status"] for row in rows)),
        "duplicate_candidate_groups": len({
            row["label_normalized"] for row in rows
            if (row["duplicate_candidate_count"] or 0) > 1
        }),
        "code_sha256": {
            name: hashlib.sha256(Path(file).read_bytes()).hexdigest()
            for name, file in (
                ("adapter", __file__), ("blueprobe", blueprobe.__file__),
                ("queryu", queryu.__file__),
            )
        },
    }
    queryu.write_dataset(path, rows, meta, rebuilt=lambda row: True)
    return path

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--refresh", action="store_true", help="allow source HTTP acquisition")
    parser.add_argument("--sha256", help="select this cached original SHA-256, or require it on refresh")
    parser.add_argument("--dataset-dir", type=Path, help="write SHA-scoped JSONL and manifest instead of JSON")
    args = parser.parse_args()
    result = observe(queryu.Cache(args.cache), refresh=args.refresh, expected_sha256=args.sha256)
    if args.dataset_dir is not None:
        print(write_observation_dataset(result, args.dataset_dir))
    else:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
