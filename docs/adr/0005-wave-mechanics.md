# ADR-0005: Wave mechanics: two PRs per wave, reading Terraform state from Pulumi

- Status: accepted
- Date: 2026-12-04
- Amends: [ADR-0003](0003-migration-plan.md) (how a wave is delivered, not what it does)

## Context and problem statement

The plan said each wave is **one PR** with an adopt commit and a release commit, and ADR-0003 named pulumi-terraform's
`RemoteStateReference` as the way remaining Pulumi stacks read migrated layers. Running the pilot showed both need
adjusting:

1. CI applies Terraform **on merge to `main`** (ADR-0004), and the release (Pulumi letting go) may only run **after**
   Terraform's import is applied. A PR is merged once, so one PR can't carry both steps.
2. pulumi-terraform 6.x replaced `RemoteStateReference` with the invoke `terraform.state.get_s3_reference_output`.
   It reads S3 through Terraform's older S3 backend code (AWS SDK for Go v1), which doesn't understand the `aws login`
   session (ADR-0002) and ignores `AWS_PROFILE`: it only accepts a profile passed as an argument.

## Decision outcome

**Two PRs per wave, both on `migrate/*` branches, so the migration gate checks both plans:**

| PR | Branch | Contains | Applied by | Gate expects |
|---|---|---|---|---|
| Adopt | `migrate/<wave>` | HCL + generated `imports.tf` | CI on merge + `prod` approval | only imports and no-ops |
| Release | `migrate/<wave>-release` | Pulumi changes (`release.py` flags, then code removal and consumers switched to Terraform state) + deletion of `imports.tf` | approved local `pulumi up`s, in order: consumers, then the released stack | no changes |

The pilot's rollback rehearsal uses `rehearsal/pilot-*` branches: its `removed` blocks are "forget" actions that the
gate must (and does) reject on `migrate/*`.

**Reading Terraform state from Pulumi:** `terraform.state.get_s3_reference_output(bucket, key, region, profile)`,
wrapped in one helper per program. The profile is a local `credential_process` profile (`p2tf-tools`, the fallback
ADR-0002 anticipated), set in stack config, never hard-coded. Only Pulumi runs on the laptop need it; CI never runs
Pulumi. Terraform layers keep exporting the Pulumi output names, so a consumer's switch is a change of source only
and its preview must show no changes.

### Consequences

- Good: every Terraform change in a wave still goes PR → plan comment → gate → merge → approval → apply.
- Good: the release PR's Terraform plan is checked too (it must be empty), not just reviewed.
- Bad: two PRs and two approvals per wave instead of one.
- Bad: one more local AWS profile. It wraps the same short-lived session, so no long-lived credentials are added.
