#!/usr/bin/env python3
"""The README's load graph: ALB requests per minute during each wave, from CloudWatch.

    verify/load_chart.py fetch <runs.json> <out.csv> --load-balancer app/<name>/<id>
    verify/load_chart.py render <runs.json> <in.csv> <out.svg>

`runs.json` lists each run's window and its import/release moments (from the evidence READMEs).
`fetch` is read-only (cloudwatch get-metric-statistics); CloudWatch keeps 1-minute data for 15
days. `render` writes a static SVG with light and dark colors and no scripts (GitHub strips them);
the CSV is the table view. Standard library only.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta

METRICS = {
    "requests": "RequestCount",
    "elb_5xx": "HTTPCode_ELB_5XX_Count",
    "target_5xx": "HTTPCode_Target_5XX_Count",
}


def ts(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def fetch(args: argparse.Namespace) -> int:
    runs = json.load(open(args.runs))["runs"]  # noqa: SIM115
    rows = []
    for run in runs:
        start = ts(run["start"]).replace(second=0)
        end = ts(run["end"])
        series: dict[str, dict[str, float]] = {}
        for col, metric in METRICS.items():
            # A fixed `aws` command with arguments built here: no untrusted input.
            out = subprocess.run(  # noqa: S603
                [  # noqa: S607 (the AWS CLI from PATH, like the other verify scripts)
                    "aws", "cloudwatch", "get-metric-statistics",
                    "--namespace", "AWS/ApplicationELB", "--metric-name", metric,
                    "--dimensions", f"Name=LoadBalancer,Value={args.load_balancer}",
                    "--start-time", start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "--end-time", end.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "--period", "60", "--statistics", "Sum", "--output", "json",
                ],
                check=True, capture_output=True, text=True,
            )  # fmt: skip
            for p in json.loads(out.stdout)["Datapoints"]:
                series.setdefault(p["Timestamp"][:16], {})[col] = p["Sum"]
        minute = start
        while minute < end:
            key = minute.strftime("%Y-%m-%dT%H:%M")
            v = series.get(key, {})
            rows.append([run["id"], key, *(int(v.get(c, 0)) for c in METRICS)])
            minute += timedelta(minutes=1)
    with open(args.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["run", "minute_utc", *METRICS])
        w.writerows(rows)
    print(f"{args.out}: {len(rows)} minutes")
    return 0


# Reference palette (dataviz skill): categorical slot 1, text tokens, surfaces; dark mode stepped.
STYLE = """
.surface { fill: #fcfcfb; } .line { stroke: #2a78d6; }
.t1 { fill: #0b0b0b; } .t2 { fill: #52514e; } .grid { stroke: #e4e3df; } .event { stroke: #8a8984; }
@media (prefers-color-scheme: dark) {
  .surface { fill: #1a1a19; } .line { stroke: #3987e5; }
  .t1 { fill: #f0efec; } .t2 { fill: #c3c2b7; }
  .grid { stroke: #3a3a37; } .event { stroke: #8f8e88; }
}
text { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }
"""


def text(cls: str, x: float, y: float, size: int, body: str, extra: str = "") -> str:
    return f'<text class="{cls}" x="{x:.1f}" y="{y:.1f}" font-size="{size}"{extra}>{body}</text>'


def rule(cls: str, x1: float, x2: float, y1: float, y2: float, extra: str = "") -> str:
    return (
        f'<line class="{cls}" x1="{x1:.1f}" x2="{x2:.1f}" y1="{y1:.1f}" y2="{y2:.1f}" '
        f'stroke-width="1"{extra}/>'
    )


def render(args: argparse.Namespace) -> int:
    cfg = json.load(open(args.runs))  # noqa: SIM115
    runs = cfg["runs"]
    data: dict[str, list[tuple[datetime, dict[str, int]]]] = {r["id"]: [] for r in runs}
    for row in csv.DictReader(open(args.csv)):  # noqa: SIM115
        t = datetime.strptime(row["minute_utc"], "%Y-%m-%dT%H:%M").replace(tzinfo=UTC)
        data[row["run"]].append((t, {c: int(row[c]) for c in METRICS}))

    subtitle = cfg["subtitle"] if isinstance(cfg["subtitle"], list) else [cfg["subtitle"]]
    left, right, panel_h, gap = 230, 24, 92, 26
    top = 44 + 16 * len(subtitle)
    px_per_min = 640 / max(len(v) for v in data.values())
    width = left + 640 + right
    height = top + len(runs) * (panel_h + gap) + 28
    y_max = cfg.get("y_max", 1200)
    bold = ' font-weight="600"'
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f"<title id='title'>{cfg['title']}</title>",
        f"<desc id='desc'>{cfg['description']}</desc>",
        f"<style>{STYLE}</style>",
        f'<rect class="surface" width="{width}" height="{height}" rx="6"/>',
        text("t1", 16, 26, 15, cfg["title"], bold),
        *(text("t2", 16, 44 + 16 * n, 12, line) for n, line in enumerate(subtitle)),
    ]
    for i, run in enumerate(runs):
        pts = data[run["id"]]
        y0 = top + i * (panel_h + gap) + 10
        base = y0 + panel_h
        t0 = pts[0][0]
        req = sum(p[1]["requests"] for p in pts)
        e5 = sum(p[1]["elb_5xx"] + p[1]["target_5xx"] for p in pts)
        out.append(text("t1", 16, y0 + 30, 13, run["label"], bold))
        out.append(text("t2", 16, y0 + 48, 12, f"{req:,} requests · {e5} 5xx"))
        out.append(text("t2", 16, y0 + 64, 12, run["note"]))
        for v in (0, y_max // 2, y_max):
            y = base - v / y_max * panel_h
            out.append(rule("grid", left, left + len(pts) * px_per_min, y, y))
            out.append(text("t2", left - 6, y + 4, 10, str(v), ' text-anchor="end"'))
        for ev in run.get("events", []):
            x = left + (ts(ev["at"]) - t0).total_seconds() / 60 * px_per_min
            out.append(rule("event", x, x, y0 - 4, base, ' stroke-dasharray="3 3"'))
            out.append(text("t2", x + 4, y0 + 4, 10, ev["label"]))
        path = " ".join(
            f"{'M' if j == 0 else 'L'}{left + (j + 0.5) * px_per_min:.1f},"
            f"{base - min(p[1]['requests'], y_max) / y_max * panel_h:.1f}"
            for j, p in enumerate(pts)
        )
        out.append(
            f'<path class="line" d="{path}" fill="none" stroke-width="2" '
            'stroke-linejoin="round" stroke-linecap="round"/>'
        )
    out.append(text("t2", left, height - 12, 11, cfg["x_label"]))
    out.append("</svg>")
    with open(args.out, "w") as f:
        f.write("\n".join(out) + "\n")
    print(f"{args.out}: {len(runs)} panels")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("runs")
    f.add_argument("out")
    f.add_argument("--load-balancer", required=True)
    r = sub.add_parser("render")
    r.add_argument("runs")
    r.add_argument("csv")
    r.add_argument("out")
    args = p.parse_args(argv)
    return fetch(args) if args.cmd == "fetch" else render(args)


if __name__ == "__main__":
    sys.exit(main())
