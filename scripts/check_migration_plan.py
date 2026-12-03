#!/usr/bin/env python3
"""Migration gate: fail unless a Terraform plan only imports or leaves resources unchanged.

    terraform show -json tfplan > plan.json
    python3 scripts/check_migration_plan.py plan.json [--markdown gate.md]

Every adopt PR on a migrate/* branch must pass this (ADR-0003, definition of done #1). Allowed per
resource: `no-op` (including `no-op` while importing) and `read` (data sources). Anything else -
create, update, delete, replace, forget - fails the gate, including an import that would also
update the resource. Standard library only, so CI needs nothing installed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ALLOWED = {("no-op",), ("read",)}


def check(plan: dict) -> tuple[dict[str, int], list[str]]:
    counts = {"import": 0, "no-op": 0, "read": 0}
    offenders = []
    for rc in plan.get("resource_changes") or []:
        change = rc.get("change") or {}
        actions = tuple(change.get("actions") or [])
        importing = "importing" in change
        if actions not in ALLOWED:
            suffix = " (while importing)" if importing else ""
            offenders.append(f"{rc.get('address', '?')}: {'+'.join(actions) or 'none'}{suffix}")
        elif actions == ("read",):
            counts["read"] += 1
        else:
            counts["import" if importing else "no-op"] += 1
    return counts, offenders


def markdown(counts: dict[str, int], offenders: list[str]) -> str:
    verdict = "passed" if not offenders else "**failed**"
    lines = [
        f"**Migration gate {verdict}:** {counts['import']} to import, {counts['no-op']} unchanged, "
        f"{counts['read']} data sources read, {len(offenders)} other changes.",
    ]
    if offenders:
        lines += [
            "",
            "Only imports and no-ops are allowed on `migrate/*` branches. Offending changes:",
            "",
        ]
        lines += [f"- `{o}`" for o in offenders]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("plan_json", type=Path)
    p.add_argument("--markdown", type=Path, help="also write the verdict as Markdown")
    args = p.parse_args(argv)
    try:
        plan = json.loads(args.plan_json.read_text())
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    counts, offenders = check(plan)
    text = markdown(counts, offenders)
    if args.markdown:
        args.markdown.write_text(text)
    print(text, end="")
    return 1 if offenders else 0


if __name__ == "__main__":
    sys.exit(main())
