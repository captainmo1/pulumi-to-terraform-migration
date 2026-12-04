# Step 12 evidence: network wave (20 awsx children)

The VPC, 4 subnets, 4 route tables, 4 routes, 4 route table associations, the internet gateway, the NAT gateway and
its EIP, all created by one `awsx.ec2.Vpc`, moved from the Pulumi network stack to `terraform/network` under load.
Redacted with `scripts/redact.py`. Times are UTC on 2026-12-04, from recorded timestamps, CI job times and logs.

## Result

| Definition of done (ADR-0003) | Result |
|---|---|
| 1. Adopt plan only imports/no-ops | CI plan **20 to import, 0 to add, 0 to change, 0 to destroy**, migration gate passed ([#12](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/12)); first local plan was already a pure no-op |
| 2. No changes after apply | apply `20 imported, 0 added, 0 changed, 0 destroyed`; `terraform plan` on `network`: no changes |
| 3. Remaining stacks unchanged after release | Pulumi network 1 (stack only) / data 7 / compute 13 unchanged; Terraform bootstrap / network / data no changes; release PR plan no changes, gate passed ([#13](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/13)) |
| 4. Zero ELB and target 5xx | **20,169 requests, 0 ELB 5xx, 0 target 5xx**, 0 ELB 4xx, 0 connection errors, 0 rejected (`load/alb-metrics.json`, 10:44:45 → 11:28:27) |
| 5. Zero lost writes | **14,388 acknowledged, all stored (14,402), 0 lost** (`load/lost-writes.json`) |
| 6. IDs and timestamps unchanged | **27/27 resources identical** (VPC incl. CloudTrail creation time, subnets, route tables, IGW, NAT incl. creation time); **39,342 pre-existing rows hash the same** (`load/snapshot-diff.txt`) |

## Timeline

| Time | Step | Evidence |
|---|---|---|
| 10:45:08 | snapshot before | `load/snapshot-before.json` |
| 10:45:45 | k6 starts, kept awake by `caffeinate -i` | `load/` |
| 10:47 → 10:49 | client-side outage 1 (below) | `load/k6-failures-per-minute.txt`, `load/alb-per-minute.txt` |
| 10:51:21 | CI apply of #12: **20 imported**, 0 added/changed/destroyed | run 47319540886 |
| — | release part 1 (approved): network `release.py` (22 unchanged; 20/20 retain), data and compute read the network from `terraform/network` state (7 and 13 unchanged) | `release1-*.log` |
| — | release part 2 (approved): awsx code removed → **21 deleted** (20 AWS resources `[retain]` + the awsx component), 1 unchanged, in 46 s | `release2-*.log`, `release-verify.txt` |
| 11:10:23 | CI apply of #13 (release PR): empty plan, 0 added/changed/destroyed | run 47321996763 |
| 11:11 → 11:25 | client-side outage 2 (below) | `load/k6-failures-per-minute.txt`, `load/alb-per-minute.txt` |
| 11:27:27 | k6 stopped (SIGINT); wrapper completed normally | `load/` |
| 11:27:43 | snapshot after + diff: identical | `load/snapshot-diff.txt` |

## The two outages on the load-generator side

k6 counts 10,546 failed writes. None reached a server that answered with an error, and none were lost.

1. **10:47 → 10:49:** 1,237 TCP dial timeouts and 81 request timeouts. The ALB received fewer requests in those
   minutes (0 in 10:48) and answered every one 2xx; targets stayed healthy; CloudTrail shows only SSM agent
   heartbeats in the window. Before the adopt apply.
2. **11:11 → 11:25:** 3,790 DNS lookup failures and 5,519 request timeouts: this laptop could not even resolve the
   ALB's name. The ALB received **0 requests** in those 15 minutes, while both targets were healthy and 0 unhealthy
   every minute and CloudTrail recorded no write events (`load/alb-per-minute.txt`). It began 40 seconds after CI's
   apply of the release PR, which applied an **empty** plan (no API writes).

The server-side data is unambiguous that the system was up and served everything that reached it. That the cause was
the home network is a conclusion from that data, not something the laptop's logs prove: macOS kept no network or
resolver log lines for the window. **Lesson:** one load generator on a home network is a weak witness. The data and
compute waves add a second, independent observer.

## Also new in this wave

- The release removed a **component** for the first time: `awsx:ec2:Vpc` is deleted from state like any resource,
  but it has no AWS resource behind it; its 20 children were released by a transform that reaches resources inside
  packaged components. Afterwards the network stack holds only the stack itself, ready for step 15.
- Both consumers (data and compute) now read Terraform state; data gained pulumi-terraform and the same
  `terraform_outputs` helper as compute (ADR-0005).

<!-- TODO(evidence): Grafana screenshot of the network window (http://localhost:3000, run network-20261204T104545Z). -->
