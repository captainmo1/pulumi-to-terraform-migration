# Step 16 evidence: hardening

Every temporary `ignore_changes` from the migration is gone. Terraform now sets the database password and the
connection secret's value through **write-only** arguments fed from an **ephemeral** read, so the password is in
neither state nor plan. Applied under load, observed by k6 and the probe. Redacted with `scripts/redact.py`. Times
are UTC on 2026-12-04.

## Result

| Check | Result |
|---|---|
| Plan shows only intended in-place updates | data **1 to add, 2 to change, 0 to destroy**; compute **0 to add, 2 to change, 0 to destroy**; the same locally (`plan-local-*.txt`) and in CI ([#24](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/24)) |
| Apply | run 47365399820, 15:30:31 → 15:33:03: data `1 added, 2 changed, 0 destroyed` (RDS modify 1 min 32 s), compute `0 added, 2 changed, 0 destroyed`, network 0 (`ci-apply-run-47365399820.log`) |
| No changes afterwards | bootstrap, network, data, compute: no changes (`verify-after-apply.txt`) |
| Password never in Terraform files | absent from the saved plan (unzipped), its JSON, and the state snapshot inside it (`password-not-in-plan.txt`); absent from `terraform/data` state after apply (`verify-after-apply.txt`) |
| Same password, same content | the new AWSCURRENT secret version (15:32:38) equals Pulumi's version (now AWSPREVIOUS) in every key; RDS `available`, same `DbiResourceId` and creation time, nothing pending |
| Zero ELB and target 5xx | **12,177 requests, 0 ELB 5xx, 0 target 5xx**, 0 connection errors; 2 healthy targets every minute (`load/alb-metrics.json`, `load/alb-per-minute.txt`, 15:28:47 → 15:44:06); 1 ELB 4xx at 15:37, see below |
| Zero lost writes | **7,986 acknowledged, all stored (7,987), 0 lost**; k6 **0 failed writes**, 0% failed requests (`load/lost-writes.json`, `load/k6-metrics.json`) |
| IDs unchanged | **27/27 identical**; 105,007 pre-existing rows hash the same (`load/snapshot-diff.txt`) |
| Second observer | probe: **989 requests, all 200**, 72–74 per minute, p50 313 ms, p99 351 ms (`load/probe.csv`) |

## What changed

| Resource | Before (migration) | After |
|---|---|---|
| `aws_db_instance.main` | `ignore_changes = [password, apply_immediately]` | `password_wo` (from the ephemeral read) + `password_wo_version = 1`; `apply_immediately = false` |
| `aws_secretsmanager_secret.db_connection` | `ignore_changes = [recovery_window_in_days, force_overwrite_replica_secret]` | explicit values; recovery window **7 days** (Pulumi had 0: immediate deletion) |
| `aws_secretsmanager_secret_version.db_connection` | not managed (Pulumi's version was never imported: that would have copied the password into state) | **new**, `secret_string_wo` + version 1: same JSON, connection details from the database resource |
| `aws_s3_bucket.artifacts` | `force_destroy` absent | `force_destroy = false` (no diff: the import had already stored false) |
| `aws_autoscaling_group.web` | `ignore_changes` on 4 state-only arguments | schema defaults, explicit in state |
| `aws_launch_template.app` | `ignore_changes = [update_default_version]` | applied; default version still 1 = latest |

Not a rotation: the app reads the secret only at startup. Rotating means a new value, bumping both `*_wo_version`s,
and an instance refresh (ADR-0006).

## What went wrong first

| Time | Event |
|---|---|
| 15:04 | CI plan on PR #23: the ephemeral read failed (`AccessDeniedException` on `secretsmanager:GetSecretValue`: the plan role is read-only). Terraform printed a partial plan, `0 to add, 1 to change`, then the error. **The check was green** (`ci-plan-failed-pr23-data.log`) |
| 15:06:18 | #23 merged. The plan on `main` failed the same way, again green; the apply job refused it: `Error: Cannot apply incomplete plan`, exit 1, before compute (`ci-apply-failed-run-47361099811.log`). **Nothing applied**: both plans unchanged afterwards, secret still 1 version, RDS nothing pending, no CloudTrail writes except an SSM heartbeat |
| 15:27:08 | Fix, approved: the plan role may read that one secret (ADR-0006); bootstrap applied locally, `0 added, 1 changed` (`bootstrap-apply.log`) |
| 15:28 | PR #24 adds `shell: bash` to the plan job: its job-level `defaults.run` (working-directory) had **replaced** the workflow-level `shell: bash`, so the plan job ran without `pipefail` and `terraform plan \| tee` returned tee's success. All four plans now run with pipefail and match the local plans |
| 15:29:28 → 15:33:03 | #24 merged; it changes `terraform.yml`, so CI planned and applied every layer, including the hardening pending since #23 |

The green-on-error plan job had been there since PR #6. It never affected an apply (Terraform refuses errored plans,
and every wave's CI plan matched the local plan run first), but a broken plan could look fine in review.

## Load timeline

| Time | Step |
|---|---|
| 15:29:15 | snapshot before |
| 15:29:41 / 15:29:47 | probe dispatched (run 47365427905) / k6 starts |
| 15:30:31 → 15:33:03 | CI apply (above) |
| 15:43:06 / 15:43:12 | k6 stopped (SIGINT) / probe cancelled |
| 15:43:30 | snapshot after + diff: identical |

**The ELB 4xx at 15:37** is ELB-generated, in a minute in which k6 had no failures and the probe received only 200s, so
it came from a third client. It doesn't affect the 5xx criterion.
