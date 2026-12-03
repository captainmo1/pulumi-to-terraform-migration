# Step 5 evidence: compute stack

Redacted with `scripts/redact.py` (account ID, public IPs, RDS endpoint ID). Times are UTC on 2026-12-03 and come
from recorded timestamps, AWS activity history or log lines, never from memory. Where no time was recorded, none
is given.

This step didn't go through on the first try. All of it is kept, because what went wrong is the useful part.

## Timeline

| Time | What | Evidence |
|---|---|---|
| — | `pulumi stack init prod` (compute) | `stack-init.log` |
| — | `make publish-app` attempt 1: S3 `RequestTimeout` after ~17 of 24 MiB. Nothing left behind (no object, version or incomplete multipart upload) | `publish-app-attempt1.log` |
| 17:48:43 → 17:49:32 | `make publish-app` attempt 2 (now upload once + server-side copy, adaptive retries): tarball `8b19e76` | `publish-app.log`, `artifacts-list.txt` |
| — | `pulumi preview`: 13 to create (approved) | `preview.log` |
| 17:51:20 → 17:54:49 | **`pulumi up` #1 failed**: 11 created, ASG errored, listener never attempted | `up-1-failed.log` |
| 17:52:06 / 17:52:07 | AWS creates the `AWSServiceRoleForAutoScaling` service-linked role, then the ASG (the account's first ASG) | IAM role CreateDate, ASG CreatedTime |
| 17:52:09 | Both launches fail: "Access denied when attempting to assume role ... AWSServiceRoleForAutoScaling" (the new role hasn't propagated yet) | scaling activity history |
| 17:53:13 | AWS retries on its own; both launches succeed. The provider had already given up | scaling activity history |
| — | `pulumi preview` #2: `+` listener, `~` ASG with no property changes (re-running a resource that failed to initialize) (approved) | `preview-2.log` |
| 17:58:05 → 17:58:24 | **`pulumi up` #2**: 1 created, 1 updated, 0 replaced/deleted | `up-2.log` |
| after up #2 | `pulumi preview`: 13 unchanged. But every proxied request returns **502 from nginx**, and targets are unhealthy | `preview-after.log`, `verify.txt` |
| 18:00:23 | ASG starts replacing unhealthy instances (ELB health checks) | scaling activity history |
| — | `HealthCheck` + `ReplaceUnhealthy` suspended (approved) to keep instances for diagnosis | |
| ~18:04 | SSM journal read: **`botocore NoRegionError`**. botocore reads `AWS_DEFAULT_REGION`, user data writes `AWS_REGION` | `ssm-diagnose-1.txt` |
| — | Fix 1, commit `288ef93`: pass the region explicitly, plus a regression test that fails on the old code; verified in an AL2023 arm64 container with a real `GetSecretValue`. Published (approved) | `publish-app-fix.log`, `artifacts-list-fix.txt` |
| 18:08:22 | Processes resumed (approved); ASG replaces both instances with ones booting `288ef93` | |
| 18:18–18:19 | SSM journal read on a new instance: secret read works now, but libpq fails: **`could not open certificate file "/home/write-counter/.postgresql/postgresql.crt"`** | `ssm-diagnose-2.txt` |
| — | Fix 2, commit `7d4da14`: `ProtectHome=tmpfs` instead of `true`. Reproduced locally first (AL2023 arm64, non-root user, TLS-only Postgres): fails with an unreadable `/home`, connects with an empty one | commit message |
| 18:22:37 | Published `7d4da14` (approved) | `publish-app-fix2.log` |
| 18:23:52 / 18:25:58 | Replacement instances first seen healthy: `i-0a127d61a7c079911` (1a), then `i-07962d3c3b3cf8eb3` (1b) | target health polling |
| after | `app/smoke.sh` through the ALB: all 6 checks pass; traffic split 4/4 across both instances | `smoke.txt`, `lb-spread.txt` |
| after | Previews: network 22, data 11, compute 13 unchanged; ASG has 0 suspended processes | `preview-final-*.txt`, `preview-final-compute.log`, `asg-final.txt` |

## What exists now

Stack outputs are in `outputs.json`. Instances: `i-0a127d61a7c079911` (eu-north-1a), `i-07962d3c3b3cf8eb3` (eu-north-1b),
both from launch template version 1, running tarball `7d4da14`. The cross-stack rule (tcp/5432 from the app SG)
sits on the data stack's DB SG `sg-026a9138e23f35167`.

## Lessons (input for the retro)

- **First ASG in an account:** the service-linked role is created on demand and races the first launches. A
  reproducer in a fresh account can pre-create it (`aws iam create-service-linked-role --aws-service-name
  autoscaling.amazonaws.com`) or simply re-run `pulumi up`.
- **A failed `pulumi up` stops scheduling new resources.** Independent resources (here the listener) are silently
  left out; only the next preview shows them.
- **Local tests passed while both bugs were real.** Each needed a condition the local setup didn't recreate: the AWS
  path for the secret, and a non-root user with systemd sandboxing against a TLS-only database. Both now have a
  reproduction (a regression test; a container recipe in the fix commit).
- **ELB health checks + an app that never starts = constant instance churn.** Suspending `ReplaceUnhealthy` while
  diagnosing kept the evidence on the box.
