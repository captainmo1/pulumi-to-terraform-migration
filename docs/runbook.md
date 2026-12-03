# Runbook: migrating a wave from Pulumi to Terraform

The procedure behind [ADR-0003](adr/0003-migration-plan.md). Filled in as the harness (step 10) and the pilot
(step 11) turn it into tested commands; until then, sections marked TODO are deliberately empty.

## Before any wave

- [ ] `aws login --profile p2tf` is fresh (k6 doesn't need it, but every `aws`/`pulumi` command does).
- [ ] All three Pulumi stacks preview as **no changes**; every existing Terraform layer plans as **no changes**.
- [ ] CI is green on `main`.
- [ ] The previous wave's evidence is committed.

## Wave procedure

Branch `migrate/<wave>`, one PR, two commits (adopt, release).

| # | Step | Command | Pass criteria |
|---|---|---|---|
| 1 | Snapshot before | <!-- TODO(step 10): verify/snapshot.sh --> | file saved |
| 2 | Start load | <!-- TODO(step 10): k6 run ... --> | k6 running, 0 errors |
| 3 | Generate imports | `make gen-imports STACK=<project> WAVE=<wave> OUT=terraform/<layer>` (read-only export; the raw export stays in gitignored `build/`) | exit 0: no unmapped resources, no errors; HCL uses the physical names from `build/imports/*-report.md` |
| 4 | Adopt PR | commit 1: HCL + import blocks | CI plan comment: imports + no-ops only (migration gate green) |
| 5 | Apply | merge → approve `prod` environment | apply log: N imported, 0 added/changed/destroyed |
| 6 | Verify adoption | `terraform plan` on the layer | no changes |
| 7 | Release, part 1 | `protect=False`, `retain_on_delete=True` → `pulumi up` | preview: no AWS changes |
| 8 | Release, part 2 | remove the code → `pulumi up` | preview: only `[retain]` deletes |
| 9 | Remaining stacks | `pulumi preview` on each | no changes |
| 10 | Stop load | <!-- TODO(step 10) --> | k6 summary saved |
| 11 | Verify | <!-- TODO(step 10): lost-writes.sh, alb-metrics.sh, snapshot.sh --diff --> | 0 lost writes, 0 ELB/target 5xx, IDs and timestamps unchanged |
| 12 | Evidence + docs | `docs/evidence/<wave>/`, README results, this runbook | committed |

## Stop criteria (any one stops the wave)

- A plan action other than `import` or `no-op`, or a preview that would change AWS.
- Any ELB or target 5xx, or any k6 write failure that isn't explained by the client side.
- Any lost write, or a changed ID or creation timestamp.
- An apply or `up` that fails or differs from what was approved. Don't retry until the cause is understood.

## Rollback

### Before release (Terraform adopted, Pulumi still owns)

Terraform forgets the resources; nothing changes in AWS or in Pulumi.

<!-- TODO(step 11): exact removed-block commit and measured timing. -->

### After release (only Terraform owns)

Terraform forgets the resources, then Pulumi imports them back.

<!-- TODO(evidence, step 11): exact commands and measured timings from the pilot's rollback rehearsal. -->

## Known traps

See "Known traps" in [ADR-0003](adr/0003-migration-plan.md). Each wave adds what it actually ran into here.

<!-- TODO(evidence): per-wave notes. -->
