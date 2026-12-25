# Step 18 evidence: teardown

Everything the project created was deleted, except the account-wide AWS Budget ([ADR-0007](../../adr/0007-teardown.md)).
Account verified before any command (the `p2tf` login first landed in a different account; nothing ran until it
matched). Redacted with `scripts/redact.py`. Times are UTC on 2026-12-25; where a log has no timestamp, the time comes
from AWS (deletion dates, CI run times), and where neither exists, none is given.

## What ran

| When | Step | Result | Evidence |
|---|---|---|---|
| — | local plans of the guard-lift | data **0 to add, 2 to change, 0 to destroy**; bootstrap **0 to add, 4 to change, 0 to destroy** | `plan-guards-*.txt` |
| 21:53:57 (run start) | PR [#27](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/27) merged; CI applied data | `0 added, 2 changed, 0 destroyed`: RDS `deletion_protection` off (checked: `available`, `False`), artifact bucket `force_destroy` on; CI plans matched the local ones | run 51853540195 |
| — | bootstrap guard-lift, local, saved plan | `0 added, 2 changed, 0 destroyed` (KMS window 30 → 7 days, state bucket `force_destroy`); the two policies planned as "known after apply" were identical and not rewritten | `apply-guards-bootstrap.log` |
| — | **compute** destroy from saved plan | **12 destroyed** = the 12 planned; ASG 1 min 34 s (terminated both instances) | `plan-destroy-compute.txt`, `destroy-compute.log` |
| ends 22:09 (secret `DeletedDate` 22:09:24) | **data** destroy from saved plan | **10 destroyed** = the 10 planned; RDS 6 min 50 s, no final snapshot | `plan-destroy-data.txt`, `destroy-data.log` |
| — | **network** destroy from saved plan | **20 destroyed** = the 20 planned | `plan-destroy-network.txt`, `destroy-network.log` |
| — | bootstrap state moved to a local file (`init -migrate-state`, temporary `backend_override.tf`) | 19 addresses | `migrate-state-bootstrap.log` |
| 22:11:50 (KMS key scheduled) | **bootstrap** destroy from saved plan | **14 destroyed** = the 14 planned: OIDC provider, both CI roles, state bucket (all versions), KMS key and alias | `plan-destroy-bootstrap.txt`, `destroy-bootstrap.log` |
| — | Pulumi state bucket (runbook commands; 0 KMS grants checked first) | 946 versions and delete markers deleted, 0 errors; bucket deleted (`head-bucket`: 404) | `delete-pulumi-backend.log` |
| 22:13:17 | `alias/pulumi-secrets` key | `PendingDeletion` until 2027-01-01 | `delete-pulumi-backend.log` |
| after | GitHub `drift` and `probe` workflows disabled (their OIDC roles are gone) | `disabled_manually` | — |

Every destroy matched its saved plan exactly: 56 resources in all (12 + 10 + 20 + 14).

## What's left (`sweep-after.txt`)

- **The AWS Budget** `pulumi-to-terraform-migration` ($50/month alerts), kept on purpose.
- **Pending deletion, nothing to do:** both customer KMS keys (2027-01-01) and the connection secret (7-day recovery
  window). Both can still be cancelled until then.
- Only the account's default VPC and default security group. 0 instances, NAT gateways, EIPs, volumes, load
  balancers, ASGs, launch templates, RDS instances, snapshots or retained backups, S3 buckets, OIDC providers or
  instance profiles.
- The tagging API still listed 9 ARNs (NAT gateway, instances, volumes, the cross-stack rule, keys, secret): stale
  index entries; each was checked directly and is deleted, terminated or pending deletion.
