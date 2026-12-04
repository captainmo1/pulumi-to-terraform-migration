# Measurement harness

How each wave proves zero downtime (ADR-0003, definition of done #4-#6). Everything here is read-only towards AWS:
load goes through the public ALB like any client, and the rest are describe/list/get calls.

| Tool | Answers | Source of truth |
|---|---|---|
| `run-load.sh` + `k6/write-counter.js` | Did clients see errors? Which writes were acknowledged? | k6 (client side) |
| `alb-metrics.sh` | Did the ALB or the targets return any 5xx? | CloudWatch `AWS/ApplicationELB` (server side) |
| `lost-writes.sh` | Is every acknowledged write in the database? | the database, via `POST /api/runs/<run>/missing` |
| `snapshot.py take/diff` | Was anything recreated? Did existing data change? | AWS describe calls, CloudTrail (VPC), the app's checksum |
| `.github/workflows/probe.yml` | Did a second observer on another network see the same? | GitHub-hosted runner, `/healthz` and `/` every second |
| `load_chart.py fetch/render` | What did the load look like across all waves? (the README graph) | CloudWatch per-minute ALB metrics |

## A wave, in order

```sh
export BASE_URL=http://<alb-dns-name>
make metrics-up                                            # optional: local Grafana at http://localhost:3000
verify/snapshot.py take verify/out/<wave>-before.json --base-url "$BASE_URL"
METRICS=1 verify/run-load.sh <wave> 60m                    # leave running for the whole wave
gh workflow run probe.yml -f url="$BASE_URL" -f minutes=90 # second observer, from GitHub's network
#   ... adopt PR, merge, apply, release, pulumi up ...      (k6 keeps writing; stop it when done, or let it end)
verify/lost-writes.sh verify/out/<run_id>                  # exit 0 = no lost writes
verify/alb-metrics.sh verify/out/<run_id>                  # exit 0 = no ELB/target 5xx (wait ~5 min first)
verify/snapshot.py take verify/out/<wave>-after.json --base-url "$BASE_URL" --exclude-run <run_id>
verify/snapshot.py diff verify/out/<wave>-before.json verify/out/<wave>-after.json   # exit 0 = identical
```

## Details that matter

- **seq is gap-free across all VUs** (`exec.scenario.iterationInTest`), and writes are idempotent on
  `(run_id, seq)`, so "acknowledged but missing" can only mean a lost write.
- **No client retries.** A failed request is reported, never hidden. "Stored but not acknowledged" can happen (the
  response was lost after the write committed) and isn't data loss.
- **The ALB metrics decide**, not k6: the laptop's network is not part of the system under test.
- **The snapshot compares identities**, not configuration: IDs, creation timestamps, and the IDs AWS assigns once per
  creation (RDS `DbiResourceId`, IAM `RoleId`, instance profile ID). Any recreation changes them. The VPC's creation
  time comes from CloudTrail (90-day lookup window).
- **Data:** the "after" checksum excludes the wave's own k6 run (`?exclude_run=`), so it must equal the "before"
  checksum exactly.
- Output lands in `verify/out/` (gitignored); redacted copies go to `docs/evidence/<wave>/`.
