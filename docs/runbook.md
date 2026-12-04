# Runbook: migrating a wave from Pulumi to Terraform

The procedure behind [ADR-0003](adr/0003-migration-plan.md). Filled in as the harness (step 10) and the pilot
(step 11) turn it into tested commands; until then, sections marked TODO are deliberately empty.

## One-time CI setup (GitHub settings, not in code)

1. Repository **secrets** `AWS_PLAN_ROLE_ARN` and `AWS_APPLY_ROLE_ARN`: the `plan_role_arn` and `apply_role_arn`
   outputs of `terraform/bootstrap`. Secrets, not variables: the repo and its Actions logs are public, and GitHub
   masks secrets in logs but prints variables.
2. Environment `prod`: a required reviewer, and deployment branches limited to `main`. The apply role trusts only jobs
   in this environment (ADR-0004).
3. Branch protection on `main`: pull requests required, with the `ci` checks and the `terraform` plan as required
   status checks.

## Before any wave

- [ ] `aws login --profile p2tf` is fresh (k6 doesn't need it, but every `aws`/`pulumi` command does).
- [ ] All three Pulumi stacks preview as **no changes**; every existing Terraform layer plans as **no changes**.
- [ ] CI is green on `main`.
- [ ] The previous wave's evidence is committed.

## Wave procedure

Branch `migrate/<wave>`, one PR, two commits (adopt, release).

| # | Step | Command | Pass criteria |
|---|---|---|---|
| 1 | Snapshot before | `verify/snapshot.py take verify/out/<wave>-before.json --base-url "$BASE_URL"` | 27 resources recorded; no k6 running |
| 2 | Start load + second observer | `METRICS=1 verify/run-load.sh <wave> 60m` (separate terminal; longer than the wave) and `gh workflow run probe.yml -f url="$BASE_URL" -f minutes=<n>` | k6 running, 0 failed writes; probe run in progress |
| 3 | Generate imports | `make gen-imports STACK=<project> WAVE=<wave> OUT=terraform/<layer>` (read-only export; the raw export stays in gitignored `build/`; target removed with the stacks in step 15, see tag `v0.5-coexistence`) | exit 0: no unmapped resources, no errors; HCL uses the physical names from `build/imports/*-report.md` |
| 4 | Adopt PR | commit 1: HCL + import blocks; branch `migrate/<wave>` | CI plan comment: imports + no-ops only; the `migration gate` step (`scripts/check_migration_plan.py`) passes |
| 5 | Apply | merge → review the main-branch plan in the run summary → approve the `prod` environment | apply log: N imported, 0 added/changed/destroyed |
| 6 | Verify adoption | `terraform plan` on the layer | no changes |
| 7 | Release, part 1 | `protect=False`, `retain_on_delete=True` → `pulumi up` | preview: no AWS changes |
| 8 | Release, part 2 | remove the code → `pulumi up` | preview: only `[retain]` deletes |
| 9 | Remaining stacks | `pulumi preview` on each | no changes |
| 10 | Stop load | let k6 finish (or Ctrl-C once; it still writes its summary) | `verify/out/<run_id>/` complete |
| 11 | Verify | `verify/lost-writes.sh <out>`; after 5 min `verify/alb-metrics.sh <out>`; `verify/snapshot.py take ...-after.json --exclude-run <run_id>` and `verify/snapshot.py diff` | all three exit 0: 0 lost writes, 0 ELB/target 5xx, "RESULT: identical" |
| 12 | Evidence + docs | `docs/evidence/<wave>/`, README results, this runbook | committed |

## Stop criteria (any one stops the wave)

- A plan action other than `import` or `no-op`, or a preview that would change AWS.
- Any ELB or target 5xx, or any k6 write failure that isn't explained by the client side.
- Any lost write, or a changed ID or creation timestamp.
- An apply or `up` that fails or differs from what was approved. Don't retry until the cause is understood.

## Rollback

### Before release (Terraform adopted, Pulumi still owns)

Terraform forgets the resources; nothing changes in AWS or in Pulumi. One PR on a non-`migrate/*` branch replacing the
resource blocks with `removed { from = <address>  lifecycle { destroy = false } }` (and removing outputs nobody reads
yet). CI plan: "will no longer be managed by Terraform, but will not be destroyed", 0 to destroy. Merge, approve.
Measured in the pilot: about 1.5 min from merge to finished apply.

### After release (only Terraform owns)

Rehearsed in the pilot ([evidence](evidence/11-pilot/README.md#rollback-rehearsal-not-under-load)): **41 min wall
clock, about 2 min of tool time**. Order matters: Pulumi takes over before Terraform lets go.

1. Pulumi: put the resources back in code with explicit physical names, `opts=ResourceOptions(import_=<id>)`, and no
   state-only arguments (they make the import fail as a mismatch); take them out of `release.py`. `pulumi preview`:
   only `= import`. Approve (state-altering), `pulumi up`.
2. Consumers: switch from `terraform_outputs(...)` back to the StackReference. Preview: no changes. `pulumi up`.
3. Terraform: the `removed` PR from the section above. Merge, approve.
4. Check: Terraform state for the layer empty and no changes; every Pulumi stack no changes; IDs and creation dates
   unchanged.

Going forward again is a normal wave (adopt PR with regenerated import blocks, then the release): measured 40 min
wall clock, about 3.5 min of tool time.

## Decommissioning Pulumi (step 15)

After the last wave every stack holds only its root `pulumi:pulumi:Stack` resource. Per stack, each step approved:

```sh
pulumi destroy --stack prod --yes   # preview first: exactly "1 to delete", the Stack resource; no AWS calls
pulumi stack rm prod --yes          # no --force needed once the stack is empty
```

Then remove `pulumi/` from the repo; the legacy code stays reachable at tag `v0-legacy`.

**Deleting the Pulumi backend (optional, after the stacks are gone).** `scripts/bootstrap-pulumi-backend.sh` (at
`v0-legacy`) created three things outside any IaC: the state bucket `pulumi-state-<account>-eu-north-1`, the KMS key
`alias/pulumi-secrets`, and the AWS Budget. **Keep the budget**: it guards the whole account. Before deleting, check
that nothing else uses the key (step 15 found only the state bucket: RDS uses `aws/rds`, the Terraform state bucket
its own key, and the key had no grants).

```sh
B=pulumi-state-<account>-eu-north-1
# The bucket is versioned: delete every version and delete marker (at most 1,000 per call; repeat if more).
aws s3api list-object-versions --bucket "$B" --output json \
  --query '{Objects: (Versions || `[]`)[].{Key: Key, VersionId: VersionId}}' > versions.json
aws s3api delete-objects --bucket "$B" --delete file://versions.json
aws s3api list-object-versions --bucket "$B" --output json \
  --query '{Objects: (DeleteMarkers || `[]`)[].{Key: Key, VersionId: VersionId}}' > markers.json
aws s3api delete-objects --bucket "$B" --delete file://markers.json
aws s3api delete-bucket --bucket "$B"
# KMS keys are never deleted immediately: 7-30 days pending, cancellable with `aws kms cancel-key-deletion`.
aws kms schedule-key-deletion --key-id alias/pulumi-secrets --pending-window-in-days 7
```

Consequence: once the key is gone, the encrypted values in `v0-legacy`'s `Pulumi.prod.yaml` files can't be decrypted.
Rebuilding the legacy system from that tag means re-running its bootstrap script and setting new secrets.

## Known traps

See "Known traps" in [ADR-0003](adr/0003-migration-plan.md). Each wave adds what it actually ran into here.

**Pilot:**
- Verify the import in Terraform state yourself after the apply. A green job once applied nothing (fixed: pipefail,
  named plan files, missing plan fails the job).
- Refresh `aws login` before each step of a wave; an expired session fails at the first state read.
- Keep the load generator awake (`run-load.sh` uses `caffeinate -i`) and expect home-network blips: judge by the ALB.
- Don't edit `verify/run-load.sh` while a run is using it.
- Pulumi reads Terraform state with `get_s3_reference_output` and the `p2tf-tools` profile (ADR-0005).

**Network:**
- A whole-stack release can use a type-prefix transform (`aws:*`); it reaches the children of packaged components.
- Removing an awsx component deletes it from state (no AWS resource behind it); its providers go too.
- Two client-side outages (one with DNS failures, ALB 0 requests, targets healthy). A single home-network load
  generator can't prove where an outage was: add a second observer for the remaining waves.

**Data:**
- Keep Pulumi's default descriptions ("Managed by Pulumi"): Terraform's default would replace subnet and parameter
  groups.
- Parameters equal to the engine default are invisible to the import: leave them out of the HCL.
- Some importers leave state-only arguments empty: use a temporary `ignore_changes`, not just the defaults.
- A public ALB sees unsolicited traffic: ELB 4xx that neither observer received aren't migration failures.

**Compute:**
- Derive launch template user data from the exact bytes in Pulumi's state; any difference creates a new template
  version, which the ASG would roll out to new instances.
- Write the listener's forward action the way AWS reports it (`target_group_arn` plus a `forward` block); the
  shorthand alone plans a real `ModifyListener`.
- When the laptop drops out, the probe is the tie-breaker: an ALB request rate that equals the probe's rate, all 200,
  means AWS was up.

**Hardening:**
- Ephemeral resources are opened during plan too: the plan role needs read access to whatever they read (ADR-0006).
- A job-level `defaults.run` replaces the workflow-level one: repeat `shell: bash` there, or the job loses pipefail.
- Don't merge a PR whose CI plan differs from the local plan, even when the check is green.
