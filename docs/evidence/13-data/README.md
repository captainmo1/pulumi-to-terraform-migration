# Step 13 evidence: data wave (RDS, subnet and parameter groups, DB security group, secret)

The database moved from the Pulumi data stack to `terraform/data` under load, observed from two networks: k6 on the
laptop and the probe workflow on a GitHub-hosted runner. Redacted with `scripts/redact.py`. Times are UTC on
2026-12-04, from recorded timestamps, CI job times and logs.

## Result

| Definition of done (ADR-0003) | Result |
|---|---|
| 1. Adopt plan only imports/no-ops | CI plan **5 to import, 0 to add, 0 to change, 0 to destroy**; migration gate passed ([#16](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/16)) |
| 2. No changes after apply | apply `5 imported, 0 added, 0 changed, 0 destroyed` (12:00:38, run 47330062517); `terraform plan` on `data`: no changes |
| 3. Remaining stacks unchanged after release | Pulumi network 1 / data 1 (just the stacks) / compute 13 unchanged; Terraform bootstrap / network / data no changes; release PR plan no changes, gate passed ([#17](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/17)) |
| 4. Zero ELB and target 5xx | **31,041 requests, 0 ELB 5xx, 0 target 5xx**, 0 connection errors, 0 rejected (`load/alb-metrics.json`, 11:56:21 → 12:32:11); 2 ELB 4xx, see below |
| 5. Zero lost writes | **20,300 acknowledged, all stored (20,302), 0 lost** (`load/lost-writes.json`) |
| 6. IDs and timestamps unchanged | **27/27 identical**, incl. RDS `DbiResourceId` and creation time; **53,744 pre-existing rows hash the same** (`load/snapshot-diff.txt`) |
| Second observer | probe from a GitHub-hosted runner: **2,612 requests, all 200**, p50 276 ms, p99 330 ms (`load/probe.csv`, 11:57:29 → 12:31:50) |

k6: 0 failed writes, 0% failed requests, 1 dropped iteration. The first wave with no client-side outage.

## Timeline

| Time | Step |
|---|---|
| 11:56:45 | snapshot before |
| 11:57:21 / 11:57:24 | k6 starts (kept awake); probe workflow dispatched (run 47329803301) |
| 12:00:38 | CI apply of #16: **5 imported**, 0 added/changed/destroyed |
| 12:05:41 → 12:07:57 | release part 1 (approved): data `release.py` on the 5 resources + secret version (7 unchanged, 6/6 retain); compute reads `db_security_group_id`, `db_secret_arn` from `terraform/data` state (13 unchanged) |
| 12:22:16 → 12:23:26 | release part 2 (approved): database code removed → **6 deleted [retain]**, 1 unchanged |
| 12:30:24 | CI apply of #17: empty plan |
| 12:31:11 / 12:31:52 | k6 stopped (SIGINT) / probe cancelled (its summary and CSV still saved) |
| 12:31:26 | snapshot after + diff: identical |

## Adopting it as a no-op took four adjustments (found in the local plan, before any PR)

| First plan showed | Cause | Change |
|---|---|---|
| subnet and parameter group descriptions | Pulumi's default description is "Managed by Pulumi"; Terraform's default would **replace** both groups (and the database with them) | `description = "Managed by Pulumi"` kept literally |
| `+ parameter rds.force_ssl = 1` | 1 is the postgres17 default, so AWS reports it as an engine default and the import can't see it | parameter left out (TLS is still enforced by default) |
| RDS `skip_final_snapshot: true -> false` | the import reads the real value, which Pulumi had set | `skip_final_snapshot = true` |
| RDS `+ apply_immediately`, secret `+ recovery_window_in_days`, `+ force_overwrite_replica_secret` | state-only arguments the import leaves empty; their schema defaults show as updates | temporary `ignore_changes`, removed in step 16 |

The last row refines ADR-0003's "state-only arguments": some importers leave them empty, so using the defaults isn't
enough and a temporary `ignore_changes` is needed.

## The 2 ELB 4xx at 12:08

ELB-generated (not from the app), in the minute after release part 1. Neither observer received a non-2xx response
(k6: 0 failed requests; probe: 2,612 × 200), and CloudTrail has **no write events** between 12:06 and 12:10 (release
part 1 changed only Pulumi state flags), so the ALB wasn't modified. They came from a third client; a public ALB
receives unsolicited internet traffic, which the ALB itself rejects with 4xx. Identifying it would need ALB access
logs, deliberately not enabled (new infrastructure). They don't affect definition of done #4 (5xx).

## Also in this wave

- **The password never entered Terraform:** no `password` argument (`ignore_changes`), and the secret's value (the
  secret version) was released from Pulumi but not adopted. It stays in AWS, unmanaged, until step 16.
- The DB security group has no `ingress` blocks; compute's cross-stack rule stayed in place throughout.
- Compute now reads every input from Terraform state; the network and data stacks hold only the stacks themselves.
