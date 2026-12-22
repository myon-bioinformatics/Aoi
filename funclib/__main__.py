"""Sample a TOON function plot and hand the points to DRAgoWing.

  python -m funclib request.toon
  python -m funclib request.toon --format markdown
  python -m funclib request.toon --format html
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from funclib.plot import plot_html, plot_markdown, sample_plot


def main(argv=None):
    parser = argparse.ArgumentParser(description="Sample a function-plot TOON request.")
    parser.add_argument("request", help="TOON file with a function-plot request")
    parser.add_argument("--format", choices=("json", "markdown", "html"), default="json")
    args = parser.parse_args(argv)
    path = Path(args.request)
    try:
        text = path.read_text(encoding="utf-8")
        if args.format == "json":
            sampled = sample_plot(text)
            json.dump(
                {key: sampled[key] for key in ("schema", "owner", "trace", "steps", "x", "y")},
                sys.stdout,
                ensure_ascii=False,
                allow_nan=False,
            )
            sys.stdout.write("\n")
        elif args.format == "markdown":
            sys.stdout.write(plot_markdown(text))
        else:
            sys.stdout.write(plot_html(text))
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
