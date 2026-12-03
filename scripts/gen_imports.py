#!/usr/bin/env python3
"""Generate Terraform `import` blocks from a Pulumi stack export.

    uv run --project scripts scripts/gen_imports.py \\
        --export data.json --mapping scripts/import-mapping.yaml \\
        [--stack data] [--wave pilot] \\
        [--account-expr data.aws_caller_identity.current.account_id] \\
        --imports-out terraform/data/imports.tf --report-out report.md

Reads `pulumi stack export` output (format version 3) and a YAML mapping, and writes:

- import blocks, one per AWS resource in scope;
- a Markdown report: mapped resources with their real physical names (the auto-generated names the
  HCL must use literally), skipped objects (stacks, providers, components, explicit skips), and
  resources in other waves.

Fails (exit 1) on anything it can't account for: a resource with no mapping rule, a template field
that doesn't exist, a template that would put a Pulumi secret into an import ID, or two resources
mapped to the same Terraform address.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

# Pulumi marks secret values in exports with this signature key/value pair (public constants of
# Pulumi's state format, not credentials).
SECRET_SIG_KEY = "4dabf18193072939515e22adb298388d"  # noqa: S105  gitleaks:allow
SECRET_SIG_VALUE = "1b47061264138c4ac30d75fd1eb44270"  # noqa: S105  gitleaks:allow
SUPPORTED_EXPORT_VERSION = 3
TEMPLATE_FIELD = re.compile(r"\{([A-Za-z0-9_.]+)\}")
ACCOUNT_ID = re.compile(r"(?<=:)\d{12}(?=:)")


class MappingError(Exception):
    """A problem in the export or mapping that must stop generation."""


@dataclass
class Resource:
    urn: str
    type: str
    name: str
    project: str
    stack: str
    custom: bool
    id: str | None
    inputs: dict
    outputs: dict

    @classmethod
    def from_export(cls, raw: dict) -> Resource:
        # urn:pulumi:<stack>::<project>::<parent$...$type>::<name>
        parts = raw["urn"].split("::")
        if len(parts) < 4 or not parts[0].startswith("urn:pulumi:"):
            raise MappingError(f"unexpected URN format: {raw['urn']}")
        return cls(
            urn=raw["urn"],
            type=raw["type"],
            name=parts[-1],
            project=parts[1],
            stack=parts[0].removeprefix("urn:pulumi:"),
            custom=bool(raw.get("custom")),
            id=raw.get("id"),
            inputs=raw.get("inputs") or {},
            outputs=raw.get("outputs") or {},
        )


@dataclass
class Rule:
    pulumi_type: str
    name: str = "*"
    terraform_type: str | None = None
    address: str | None = None
    import_id: str = "{id}"
    wave: str | None = None
    report: list[str] = field(default_factory=list)
    skip: str | None = None  # reason; the resource is deliberately not imported

    def matches(self, res: Resource) -> re.Match | None:
        if res.type != self.pulumi_type:
            return None
        if self.name.startswith("re:"):
            return re.fullmatch(self.name[3:], res.name)
        return re.fullmatch(fnmatch.translate(self.name), res.name)


@dataclass
class Result:
    mapped: list[dict] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)
    other_wave: list[dict] = field(default_factory=list)
    unmapped: list[Resource] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def is_secret(value: object) -> bool:
    return isinstance(value, dict) and value.get(SECRET_SIG_KEY) == SECRET_SIG_VALUE


def lookup(res: Resource, path: str) -> str:
    """Resolve `id`, `name`, `outputs.x.y` or `inputs.x` against a resource."""
    if path == "id":
        value: object = res.id
    elif path == "name":
        value = res.name
    else:
        head, _, rest = path.partition(".")
        if head not in ("outputs", "inputs") or not rest:
            raise MappingError(f"{res.urn}: unknown template field {{{path}}}")
        value = getattr(res, head)
        for key in rest.split("."):
            if is_secret(value):
                break
            if not isinstance(value, dict) or key not in value:
                raise MappingError(f"{res.urn}: template field {{{path}}} not found")
            value = value[key]
    if is_secret(value):
        raise MappingError(f"{res.urn}: {{{path}}} is a Pulumi secret; refusing to put it in code")
    if value is None or value == "" or isinstance(value, dict | list):
        raise MappingError(f"{res.urn}: template field {{{path}}} is empty or not a scalar")
    return str(value)


def render(template: str, res: Resource, groups: dict[str, str]) -> str:
    def sub(m: re.Match) -> str:
        key = m.group(1)
        return groups[key] if key in groups else lookup(res, key)

    return TEMPLATE_FIELD.sub(sub, template)


def load_export(path: Path) -> list[Resource]:
    data = json.loads(path.read_text())
    version = data.get("version")
    if version != SUPPORTED_EXPORT_VERSION:
        raise MappingError(
            f"{path}: export format version {version}, expected {SUPPORTED_EXPORT_VERSION}"
        )
    return [Resource.from_export(r) for r in data["deployment"].get("resources") or []]


def load_mapping(path: Path) -> tuple[list[str], list[Rule]]:
    data = yaml.safe_load(path.read_text())
    if data.get("version") != 1:
        raise MappingError(f"{path}: mapping version must be 1")
    skip_types = data.get("skip_types", [])
    rules = []
    for i, raw in enumerate(data.get("resources", [])):
        rule = Rule(**raw)
        if not rule.skip and not (rule.terraform_type and rule.address):
            raise MappingError(f"{path}: rule {i} needs terraform_type and address, or skip")
        if (
            rule.address
            and rule.terraform_type
            and not rule.address.startswith(rule.terraform_type + ".")
        ):
            raise MappingError(f"{path}: rule {i} address must start with {rule.terraform_type}.")
        rules.append(rule)
    return skip_types, rules


def plan(
    resources: list[Resource],
    skip_types: list[str],
    rules: list[Rule],
    stack: str | None = None,
    wave: str | None = None,
    account_expr: str | None = None,
) -> Result:
    result = Result()
    seen: dict[str, str] = {}
    for res in resources:
        if stack and stack not in (res.project, f"{res.stack}/{res.project}"):
            continue
        if not res.custom:
            result.skipped.append({"res": res, "reason": "component (not an AWS resource)"})
            continue
        if any(fnmatch.fnmatchcase(res.type, pat) for pat in skip_types):
            result.skipped.append({"res": res, "reason": "Pulumi-internal object"})
            continue
        matching = [(r, m) for r in rules if (m := r.matches(res))]
        if not matching:
            result.unmapped.append(res)
            continue
        if len(matching) > 1:
            result.errors.append(f"{res.urn}: matched by {len(matching)} rules")
            continue
        rule, match = matching[0]
        if wave and rule.wave != wave:
            result.other_wave.append({"res": res, "wave": rule.wave})
            continue
        if rule.skip:
            result.skipped.append({"res": res, "reason": rule.skip})
            continue
        groups = {k: v for k, v in match.groupdict().items() if v is not None}
        try:
            address = render(rule.address, res, groups)
            import_id = render(rule.import_id, res, groups)
            names = {f: lookup(res, f) for f in rule.report}
        except MappingError as e:
            result.errors.append(str(e))
            continue
        if address in seen:
            result.errors.append(f"{res.urn}: address {address} already used by {seen[address]}")
            continue
        seen[address] = res.urn
        if account_expr:
            import_id = ACCOUNT_ID.sub("${" + account_expr + "}", import_id)
        result.mapped.append(
            {"res": res, "address": address, "import_id": import_id, "names": names}
        )
    return result


def render_imports(result: Result, source: str) -> str:
    out = [
        f"# Generated by scripts/gen_imports.py from {source}. Do not edit by hand.",
        "# Removed again in the release commit of the wave (ADR-0003).",
        "",
    ]
    for m in result.mapped:
        out += [
            f"# {m['res'].urn}",
            "import {",
            f"  to = {m['address']}",
            f'  id = "{m["import_id"]}"',
            "}",
            "",
        ]
    return "\n".join(out)


def render_report(result: Result, source: str, stack: str | None, wave: str | None) -> str:
    scope = ", ".join(
        x for x in (f"stack `{stack}`" if stack else "", f"wave `{wave}`" if wave else "") if x
    )
    lines = [
        "# Import report",
        "",
        f"Source: `{source}`" + (f" ({scope})" if scope else ""),
        "",
        "| | Count |",
        "|---|---|",
        f"| Mapped (import blocks written) | {len(result.mapped)} |",
        f"| Skipped | {len(result.skipped)} |",
        f"| Other waves | {len(result.other_wave)} |",
        f"| **Unmapped** | **{len(result.unmapped)}** |",
        f"| **Errors** | **{len(result.errors)}** |",
        "",
        "## Mapped",
        "",
        "Physical names are the real, auto-generated ones from the export. The HCL must use them",
        "literally (a `name_prefix` would force a replacement).",
        "",
        "| Pulumi resource | Terraform address | Import ID | Physical names |",
        "|---|---|---|---|",
    ]
    for m in result.mapped:
        names = ", ".join(f"`{k}` = `{v}`" for k, v in m["names"].items()) or "—"
        res = m["res"]
        lines.append(
            f"| `{res.type}` `{res.name}` | `{m['address']}` | `{m['import_id']}` | {names} |"
        )
    lines += ["", "## Skipped", "", "| Pulumi resource | Reason |", "|---|---|"]
    lines += [f"| `{s['res'].type}` `{s['res'].name}` | {s['reason']} |" for s in result.skipped]
    if result.other_wave:
        lines += ["", "## Other waves", "", "| Pulumi resource | Wave |", "|---|---|"]
        lines += [
            f"| `{o['res'].type}` `{o['res'].name}` | {o['wave']} |" for o in result.other_wave
        ]
    if result.unmapped:
        lines += ["", "## Unmapped (add a rule to the mapping)", ""]
        lines += [f"- `{r.type}` `{r.name}` (`{r.urn}`)" for r in result.unmapped]
    if result.errors:
        lines += ["", "## Errors", ""] + [f"- {e}" for e in result.errors]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--export", required=True, type=Path, help="pulumi stack export JSON")
    p.add_argument("--mapping", required=True, type=Path, help="YAML mapping")
    p.add_argument("--stack", help="only this Pulumi project (or stack/project)")
    p.add_argument("--wave", help="only resources whose rule belongs to this wave")
    p.add_argument(
        "--account-expr",
        help="replace the account ID inside ARNs with this HCL expression, "
        "e.g. data.aws_caller_identity.current.account_id",
    )
    p.add_argument("--imports-out", type=Path, help="write import blocks here (default: stdout)")
    p.add_argument("--report-out", type=Path, help="write the Markdown report here")
    args = p.parse_args(argv)

    try:
        resources = load_export(args.export)
        skip_types, rules = load_mapping(args.mapping)
    except (MappingError, OSError, ValueError, KeyError, TypeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    result = plan(resources, skip_types, rules, args.stack, args.wave, args.account_expr)
    source = args.export.name
    report = render_report(result, source, args.stack, args.wave)
    if args.report_out:
        args.report_out.write_text(report)

    failed = bool(result.unmapped or result.errors)
    if failed:
        for r in result.unmapped:
            print(f"unmapped: {r.type} {r.name} ({r.urn})", file=sys.stderr)
        for e in result.errors:
            print(f"error: {e}", file=sys.stderr)
        print("no import blocks written", file=sys.stderr)
        return 1

    imports = render_imports(result, source)
    if args.imports_out:
        args.imports_out.write_text(imports)
    else:
        sys.stdout.write(imports)
    print(
        f"{len(result.mapped)} mapped, {len(result.skipped)} skipped, "
        f"{len(result.other_wave)} in other waves",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
