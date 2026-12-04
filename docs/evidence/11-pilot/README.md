# Step 11 evidence: pilot wave (artifact bucket) and rollback rehearsal

The artifact bucket and its public access block, versioning and encryption moved from the Pulumi data stack to
`terraform/data`, under load; then they were moved back to Pulumi and forward again to rehearse the rollback.
Redacted with `scripts/redact.py`. Times are UTC on 2026-12-04, from recorded timestamps, CI job times and log lines.

## Result

| Definition of done (ADR-0003) | Result |
|---|---|
| 1. Adopt plan only imports/no-ops | CI plan **4 to import, 0 to add, 0 to change, 0 to destroy**; migration gate passed ([#5](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/5), [#6](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/6)) |
| 2. No changes after apply | `terraform plan` on `data`: no changes |
| 3. Remaining stacks unchanged after release | Pulumi network 22, data 7, compute 13 unchanged; release PR plan no changes, gate passed ([#7](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/7)) |
| 4. Zero ELB and target 5xx | **34,090 requests, 0 ELB 5xx, 0 target 5xx**, 0 connection errors, 0 rejected (`load/alb-metrics.json`, 08:08:26 → 09:05:17) |
| 5. Zero lost writes | **24,168 acknowledged, all stored, 0 lost** (`load/lost-writes.json`) |
| 6. IDs and timestamps unchanged | **27/27 resources identical; the 15,010 pre-existing rows hash the same** (`load/snapshot-diff.txt`) |

## Timeline

| Time | Step | Evidence |
|---|---|---|
| 08:08:52 | snapshot before (27 resources, 15,010 rows) | `load/snapshot-before.json` |
| 08:09:26 | k6 starts (10 writes/s + 4 reads/s) | `load/` |
| — | adopt PR #5: CI plan 4 imports, gate passed; merged, `prod` approved | PR #5 |
| 08:12:52 | **apply job green but applied nothing** (see "What went wrong", 1) | run 47295390483 |
| — | fix PR #6 (`migrate/pilot-ci-fix`): plan again 4 imports, gate passed; merged, approved | PR #6 |
| 08:18:52 | **CI apply: 4 imported, 0 added, 0 changed, 0 destroyed** | run 47296211162 |
| 08:26:31 → 08:26:50 | release part 1 (approved): `release.py` sets protect=false, retain_on_delete=true → **11 unchanged** | `release1-*.log` |
| 08:37:30 → 08:48:05 | **laptop asleep**: k6 paused (see 3) | `load/k6-failures-per-minute.txt` |
| 08:48:56 | first try of release part 2: expired `aws login` session, nothing ran (see 2) | `release2-up-compute-expired-session.log` |
| 08:52:10 → 08:52:52 | release part 2 (approved): compute reads the bucket from Terraform state → **13 unchanged**; data drops the S3 code → **4 deleted [retain], 7 unchanged** | `release2-*.log`, `release-verify.txt` |
| 08:57 → 09:02 | **home network outage**: k6 timeouts and DNS failures (see 4) | `load/k6-failures-per-minute.txt` |
| 08:57:21 | release PR #7 merged and approved: empty apply | PR #7 |
| 09:04:17 | k6 stopped (SIGINT); wrapper post-processing done by hand (see 5) | `load/NOTE` |
| 09:10:52 | snapshot after + diff: identical | `load/snapshot-diff.txt` |

## Rollback rehearsal (not under load)

| Direction | Steps (each approved) | Wall clock | Tool time |
|---|---|---|---|
| **Rollback** Terraform → Pulumi | Pulumi `import` option on the 4 resources (**4 imported**, 39 s) → compute back to the data StackReference (13 unchanged, 7 s) → PR [#8](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/8): `removed { lifecycle { destroy = false } }` (CI: 4 "no longer managed … not destroyed", 0 to destroy; merge → apply 1 min 23 s) | 09:12:15 → 09:53:18 = **41 min 03 s** | **2 min 09 s** |
| **Forward** Pulumi → Terraform | PR [#9](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/9): imports regenerated from Pulumi state (4 imported; merge → apply 1 min 28 s) → release flags (11 unchanged, 7 s) → compute to Terraform state (13 unchanged, 8 s) → S3 code removed (4 deleted [retain], 12 s) → PR [#10](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/10) (no changes; merge → apply 1 min 41 s) | 09:55:13 → 10:35:38 = **40 min 25 s** | **3 min 36 s** |

Wall clock includes PR review, merge and approval waits and preparation between steps; tool time is the sum of the
Pulumi runs and the CI merge-to-apply times (which include the approval click). After each direction both tools
showed no changes, and the bucket kept its creation date (2026-12-03T15:34:03Z) and all 5 objects
(`forward-verify.txt`). The rehearsal ran without k6: it was timed, not load-tested.

## What went wrong, and what changed because of it

1. **A green apply job that applied nothing.** download-artifact unpacked the single plan artifact into `plans/`
   instead of `plans/tfplan-data/`, `terraform apply` couldn't load the plan, and the error vanished behind `| tee`
   because `run` steps without an explicit shell don't use `pipefail`. Caught by checking Terraform state
   independently after the "successful" apply. Fixed in PR #6: `shell: bash` (pipefail) in every workflow, plans
   named `<layer>.tfplan`, and the apply job fails if a plan is missing.
2. **Expired `aws login` session** mid-wave: the first `pulumi up` of release part 2 failed while reading its state
   backend, before doing anything. Re-login, re-preview (unchanged), then the approved run.
3. **The laptop slept for 637 s** (macOS power log: `Entering Sleep state … 08:37:28`, `Wake … 08:48:05`). k6 sent
   nothing in that window (ALB: 0 requests), and its 20 open connections were reset on wake: 20 "failed" writes that
   never reached AWS. No migration step fell in the gap. `run-load.sh` now wraps k6 in `caffeinate -i` on macOS.
4. **The home network dropped out** from about 08:57 to 09:02: 2,087 k6 timeouts, 104 DNS lookup failures, 110 TCP
   dial timeouts. The ALB received fewer requests in those minutes and served every one: 0 5xx, 0 unhealthy targets;
   its 58 ELB 4xx exactly equal the requests minus 2xx in those minutes, i.e. clients that gave up mid-request. The
   only AWS action in the window was an empty apply.
5. **The k6 wrapper died after k6 finished** because I edited `run-load.sh` (the `caffeinate` change) while it was
   running: bash reads scripts while executing them. `finished`, `k6-exit-code` and `acked-seqs.txt` were recreated by
   hand with the script's own commands from k6's complete log (`load/NOTE`).

k6 therefore counts 2,322 failed writes and 117 dropped iterations; none reached a server that returned an error and
none were lost (lost-writes: 0). The server-side numbers are the verdict, as the plan intends.

## Also in this wave

- ADR-0005: two PRs per wave (CI applies on merge), and reading Terraform state from Pulumi with pulumi-terraform
  6.x's `get_s3_reference_output` plus an explicit `credential_process` profile (`p2tf-tools`).
- `force_destroy` on the bucket is still absent from the HCL (state-only, ADR-0003); restoring it is a later,
  separate PR whose plan will show exactly that one state-only update.

<!-- TODO(evidence): Grafana screenshot of the pilot window (http://localhost:3000, run pilot-20261204T080926Z). -->
