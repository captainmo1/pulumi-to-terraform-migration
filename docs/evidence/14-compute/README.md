# Step 14 evidence: compute wave (ALB, ASG, launch template, IAM, security groups), the last wave

The ALB, target group, listener, both security groups, the cross-stack app-to-db rule, the instance role, its policy,
SSM attachment and instance profile, the launch template and the ASG moved from the Pulumi compute stack to
`terraform/compute` under load, observed from two networks: k6 on the laptop and the probe workflow on a
GitHub-hosted runner. Afterwards Pulumi manages nothing. Redacted with `scripts/redact.py`. Times are UTC on
2026-12-04, from recorded timestamps, CI job times and logs.

## Result

| Definition of done (ADR-0003) | Result |
|---|---|
| 1. Adopt plan only imports/no-ops | CI plan **12 to import, 0 to add, 0 to change, 0 to destroy**; migration gate passed ([#19](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/19)) |
| 2. No changes after apply | apply `12 imported, 0 added, 0 changed, 0 destroyed` (13:01:58, run 47339549218); `terraform plan` on `compute`: no changes (`plan-after-adopt.txt`) |
| 3. Remaining stacks unchanged after release | Pulumi network / data / compute: 1 unchanged each (just the stacks); Terraform bootstrap / network / data / compute no changes; release PR plan no changes, gate passed ([#20](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/20)) (`release-verify.txt`) |
| 4. Zero ELB and target 5xx | **49,515 requests, 0 ELB 5xx, 0 target 5xx**, 0 connection errors, 0 rejected; healthy targets never below 2, unhealthy 0 every minute (`load/alb-metrics.json`, `load/alb-per-minute.txt`, 12:51:40 → 14:17:01); 56 ELB 4xx, see below |
| 5. Zero lost writes | **30,467 acknowledged, all stored (30,961), 0 lost** (`load/lost-writes.json`) |
| 6. IDs and timestamps unchanged | **27/27 identical**, incl. both instance IDs and launch times, ALB, ASG and launch template creation times, IAM RoleId and instance profile ID; **74,046 pre-existing rows hash the same** (`load/snapshot-diff.txt`) |
| Second observer | probe from a GitHub-hosted runner: **6,166 requests, all 200**, 72–74 per minute in every full minute, p50 311 ms, p99 323 ms (`load/probe.csv`, 12:52:51 → 14:17:08) |

## Timeline

| Time | Step |
|---|---|
| 12:52:03 | snapshot before (27 resources, 74,046 rows) |
| 12:52:40 / 12:52:43 | k6 starts (kept awake); probe workflow dispatched (run 47338341587) |
| 13:01:58 | CI apply of #19: **12 imported**, 0 added/changed/destroyed |
| 13:03 → 13:59 | client-side outages on the laptop (below) |
| 14:04:42 → 14:05:13 | release part 1 (approved): compute `release.py` → **13 unchanged**; state check: 12/12 retain, 0 protected |
| 14:09:00 → 14:09:38 | release part 2 (approved): compute code removed → **12 deleted [retain]**, 1 unchanged |
| 14:14:28 | CI apply of #20: empty plan, 0 added/changed/destroyed (run 47351575778) |
| 14:16:01 | k6 stopped (SIGINT) |
| 14:16:12 | lost-writes check; snapshot after + diff: identical |
| 14:16:51 | probe cancelled (its summary and CSV still saved) |

Both release steps ran while k6 was succeeding: it has no failures after 14:00.

## The laptop's outages, and what the second observer showed

k6 counts 19,457 failed writes between 13:03 and 13:59: 13,254 DNS lookup failures, 6,133 request timeouts and 70
other errors (`load/k6-failures-per-minute.txt`). None reached a server that answered with an error, and none were
lost.

This time there was a second witness on another network, and it settles the question the network wave could only
infer:

- **13:22 → 13:37**, 16 minutes in which the laptop couldn't resolve the ALB's name at all: the ALB received **1,172
  requests**; the probe sent **1,170** of them, **all 200**. The ALB served everything that reached it.
- The probe's rate never dropped: 72–74 requests in every full minute of the window, all 200.
- Both targets were healthy every minute; CloudTrail shows no write events from 12:55 to the check at 14:00 other
  than SSM agent heartbeats (`server-side-check.txt`). The import itself makes no AWS writes.

The outages began about a minute after the adopt apply, as in the network wave, but an apply that changes nothing in
AWS can't stop a laptop resolving DNS, and a client on another network saw no gap. The laptop did not sleep
(`caffeinate` held, macOS power log); macOS kept no network log lines for the window.

## The 56 ELB 4xx

ELB-generated (not from the app). 55 fall in minutes in which k6 had request timeouts (13:09–13:19, 13:39): clients
that gave up mid-request, as in the pilot. The remaining one (13:30) falls in a minute in which k6 couldn't resolve
DNS and the probe received only 200s, so it came from a third client: a public ALB receives unsolicited traffic. They
don't affect definition of done #4 (5xx).

## Adopting it as a no-op (found in the local plan, before any PR)

| First plan showed | Cause | Change |
|---|---|---|
| new launch template version | user data must match byte for byte, or Terraform writes a new version and the ASG would eventually roll the instances | template derived from the exact 520 bytes in Pulumi's state, rendered with `templatefile` |
| listener `default_action` update | AWS reports a single-target forward with a full `forward` block; the shorthand alone plans a real `ModifyListener` | both `target_group_arn` and the `forward` block, as AWS reports them |
| ASG `force_delete`, `force_delete_warm_pool`, `ignore_failed_scaling_activities`, `wait_for_capacity_timeout`; launch template `update_default_version` | state-only arguments the import leaves empty | temporary `ignore_changes`, removed in step 16 |

## Also in this wave

- **The cross-stack rule got its Terraform owner:** `aws_vpc_security_group_ingress_rule.app_to_db` in
  `terraform/compute`, attached to `terraform/data`'s security group via remote state (ADR-0003).
- **No consumer to switch:** compute was the last layer, so the release was only release flags, then code removal.
- All three Pulumi stacks now hold only the stack itself. Step 15 removes them.

<!-- TODO(evidence): Grafana screenshot of the compute window (http://localhost:3000, run compute-20261204T125240Z). -->
