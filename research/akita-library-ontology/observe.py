"""Akita library's source-specific observation projection (not ontology inference)."""
import argparse
import json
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
    prior = cache.latest().get(KEY)
    if prior and (prior["url"] != URL or prior["group"] != GROUP):
        raise ValueError("cache key has a different source URL or group")
    if refresh:
        html = queryu.PoliteFetcher(cache).get(KEY, URL, GROUP, live=True)
        entry = cache.latest()[KEY]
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--refresh", action="store_true", help="allow source HTTP acquisition")
    parser.add_argument("--sha256", help="require this original-body SHA-256")
    args = parser.parse_args()
    result = observe(queryu.Cache(args.cache), refresh=args.refresh, expected_sha256=args.sha256)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
