# Step 8 evidence: Terraform bootstrap

Redacted with `scripts/redact.py`. Times UTC, 2026-12-03, from recorded timestamps.

| When | Command | File | Result |
|---|---|---|---|
| before | lookup: pulumi-aws v7.53.0 release notes ("Upgrade terraform-provider-aws to v6.71.0"), its `upstream` submodule at commit `d5f4cd8a`, which is exactly tag `v6.71.0` of hashicorp/terraform-provider-aws; registry lists 6.71.0 | — | provider pinned `= 6.71.0` |
| before | read-only `aws_caller_identity` plan with provider 6.71.0 and the `aws login` profile | — | authenticated: no `credential_process` fallback needed (ADR-0002) |
| before | read-only: no GitHub OIDC provider, no `github-*` roles, no `alias/terraform-state`, bucket name free | — | |
| before | `terraform plan -out` (local state) | `plan.log` | 14 to add, 0 to change, 0 to destroy (approved) |
| 19:46:21 → 19:46:38 | `terraform apply bootstrap.tfplan` | `apply.log` | **14 added, 0 changed, 0 destroyed** |
| after | read-only `s3api get-*`, `kms get-key-rotation-status`, `iam get-role` | `verify.txt` | bucket settings and tags as intended; plan role trusts PRs + main only; apply role trusts `environment:prod` only |
| after | `terraform plan -detailed-exitcode` | `plan-after-apply.log` | No changes (exit 0) |
| after | `terraform init -migrate-state -force-copy` (approved separately) | `migrate-state.log` | state copied to `s3://p2tf-tfstate-1b265f-eun1/bootstrap/terraform.tfstate`, SSE-KMS (state key, bucket key) |
| after | `terraform plan -detailed-exitcode` | `plan-after-migrate.log` | **No changes** (exit 0) |
| after | `terraform state list` vs. the local backup | `state-list-remote.txt` | same 18 addresses (14 resources, 4 data sources) |

Note: the migrated state got a new lineage (remote `79625743…` serial 1; local backup `a7a1fdbf…` serial 19). Resources
and plan are unaffected; a stale local copy can no longer be pushed over the remote one.
