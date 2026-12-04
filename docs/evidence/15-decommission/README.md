# Step 15 evidence: decommissioning Pulumi

After the four waves, every Pulumi stack held only its root `pulumi:pulumi:Stack` resource. This step removed the stacks
and the legacy code. No AWS resource was touched. Redacted with `scripts/redact.py`. Times are UTC on 2026-12-04.

## What ran (each command approved separately)

| Time | Command | Result | Evidence |
|---|---|---|---|
| before | `pulumi destroy --preview-only` on network, data, compute | each: `1 to delete` (the Stack resource) | `destroy-preview-*.log` |
| 14:40:22 / 14:40:31 / 14:40:41 | `pulumi destroy --stack prod --yes` on network / data / compute | each: **1 deleted**, 2 s | `destroy-*.log` |
| 14:40:58 / 14:41:13 / 14:41:27 | `pulumi stack rm prod --yes` on network / data / compute | removed (no `--force` needed) | `stack-rm-*.log` |
| 14:41:39 | `pulumi stack rm organization/tfstate-probe/probe --yes` | removed: an empty stack left from testing pulumi-terraform in the pilot | `stack-rm-tfstate-probe.log` |
| after | `pulumi stack ls --all` | no stacks | `stack-ls-after.txt` |
| after | `terraform plan` on bootstrap, network, data, compute | all four: **no changes**; `/healthz` ok | `terraform-after.txt` |

## Where the Pulumi code lives now

| Tag | Commit | What it holds |
|---|---|---|
| `v0-legacy` | `5129458` | the legacy system before any migration work: the three Pulumi projects and the backend bootstrap script |
| `v0.5-coexistence` | `68e69d8` | the last commit with Pulumi code: `release.py` per stack, Pulumi reading Terraform state, `make gen-imports` |

## Removed from the repo

`pulumi/`, `scripts/bootstrap-pulumi-backend.sh`, the `pulumi-check` and `gen-imports` Make targets, the Pulumi CLI pin
and the Pulumi-specific ruff and `.gitignore` entries. `scripts/gen_imports.py` and its sanitized fixtures stay: they are
the migration tooling, not part of the legacy system. The gitleaks allowlist for KMS-encrypted Pulumi config stays,
because CI scans the whole history, where those files remain.

## Not deleted: the Pulumi backend

Per the plan, deleting the state bucket and its KMS key is documented, not done: see "Decommissioning Pulumi" in the
[runbook](../../runbook.md). Read-only checks before writing it down:

- KMS key `alias/pulumi-secrets`: used only by the Pulumi state bucket (RDS uses `aws/rds`, the Terraform state bucket
  its own key, the artifact bucket SSE-S3), no grants.
- State bucket: 827 object versions and 26 delete markers (stack files, history, backups of the three stacks and the
  probe stack). Versioned, so it needs every version deleted before `delete-bucket`.
- The AWS Budget the same script created stays: it covers the whole account.
