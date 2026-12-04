# Retro: Pulumi → Terraform, four waves under load

2026-12-02 22:04 (first commit) to 2026-12-04, one engineer working with an AI pair. 25 PRs before this one, all
merged by the owner. Every number below is from `docs/evidence/`; where something is an opinion, it says so.

## What went to plan

- **41 of 42 AWS resources adopted with nothing recreated.** After every wave, all 27 snapshot entries were
  identical: IDs, creation timestamps, RDS `DbiResourceId`, IAM `RoleId`, and the two instance IDs. The 42nd, the
  secret version, was released but never imported, because an import would have copied the password into state
  (ADR-0003). In step 16 Terraform wrote a new version with identical content.
- **0 ELB 5xx and 0 target 5xx in every run**, 146,992 ALB requests across the four waves and hardening.
- **0 lost writes:** every one of 97,309 acknowledged writes was in the database.
- **Every adopt plan was imports only**, checked by the migration gate in CI. Every release plan was empty.
- **The rollback was rehearsed in the pilot:** Terraform → Pulumi in 2 min 09 s of tool time (41 min wall clock),
  and forward again in 3 min 36 s (40 min).
- **Pulumi was decommissioned with previews all the way down:** the last destroy of each stack deleted exactly
  one resource, the stack itself.

## What changed from the plan (each recorded in an ADR)

| Change | Why | ADR |
|---|---|---|
| Region `eu-north-1`, `aws login` instead of IAM Identity Center, plus a `credential_process` profile | the account's SCP allows one region; pulumi-terraform's older AWS SDK can't read `aws login` sessions | 0002, 0005 |
| Two PRs per wave (adopt, release) instead of one | CI applies on merge, and the release may only run after the import is applied | 0005 |
| `get_s3_reference_output` instead of `RemoteStateReference` | pulumi-terraform 6.x replaced the API | 0005 |
| A second load observer (probe workflow on a GitHub runner) from wave 3 | a laptop on a home network can't tell its own outage from AWS's | runbook |
| The CI plan role may read one secret | ephemeral resources are opened during plan too | 0006 |

## Surprises

Each one is written as a template: what happened, how it was caught, what fixed it, how to catch it earlier.

| What happened | Caught by | Fix | Catch it earlier |
|---|---|---|---|
| **A green apply job that applied nothing** (pilot): the plan artifact unpacked to the wrong path, and the error was hidden behind `\| tee` | reading Terraform state independently after the "successful" apply | `shell: bash` (pipefail), named plan files, a missing plan fails the job | verify state yourself after every apply, never trust the job colour |
| **A green plan job that had failed** (hardening): a job-level `defaults.run` replaced the workflow-level `shell: bash`, so the earlier fix never reached that job | the CI plan didn't match the local plan | `shell: bash` in the job's own defaults | compare CI plan to local plan; Terraform refusing an errored plan was the last line of defence |
| Pulumi's default description "Managed by Pulumi" | first local plan of the data wave | keep it literally; Terraform's default would **replace** the subnet and parameter groups, and the database with them | grep the provider schema for force-new arguments with defaults |
| Parameters equal to the engine default are invisible to the import | first data plan wanted to add `rds.force_ssl = 1` | leave them out | compare against `describe-db-parameters --source user` |
| State-only arguments come back empty from the import | the migration gate | temporary `ignore_changes`, all removed in step 16 | list them per resource type before the wave |
| Launch template user data must match byte for byte | design, before the plan | a template derived from the exact 520 bytes in Pulumi's state | hash both renderings |
| A single-target listener is reported with a full `forward` block | first compute plan | write it the way AWS reports it | read the imported state, not the docs |
| The load generator went to sleep, then lost its home network, more than once | k6 failures with the ALB healthy and 0 5xx | `caffeinate`, then the probe as a second observer | two observers on two networks from day one |
| A script edited while it was running died (bash reads scripts as it runs) | the k6 wrapper didn't finish | outputs recreated by hand from k6's log, noted in the evidence | don't edit running scripts |

## What would differ at larger scale (opinion)

- **Mapping becomes the product.** `gen_imports.py` + `import-mapping.yaml` handled 29 Pulumi resource types. Hundreds of
  stacks need the mapping maintained like code, with a report of everything unmapped per stack.
- **Waves follow ownership, not layers.** Here one engineer owned all three stacks. In an organisation the unit
  is a team's stacks, and coexistence (Pulumi reading Terraform state) lasts weeks, not hours.
- **Rehearse in a non-production environment first.** One environment was a deliberate constraint here. With
  staging, each wave's plan would be proven there, and production would only repeat it.
- **Change freezes and drift.** A wave assumes nobody else applies during it. At scale that needs a freeze per stack
  and a drift check right before the adopt plan.
- **Real traffic beats synthetic.** k6 at 10 writes/s proved the method. A real system would judge by its SLOs and
  error budgets, with the synthetic load as a canary.
- **Least privilege for CI.** The apply role is an administrator (ADR-0004), acceptable for one repo. At scale:
  per-layer roles, and policy checks on the plan.

## Cost actually spent

AWS Cost Explorer, usage from 2026-12-02 to 2026-12-04 (still marked estimated; Cost Explorer lags about a day):
**$1.38**, all offset by credits (net $0.00).

| Service | Usage (USD) |
|---|---|
| EC2 - Other: NAT gateway hours and bytes 0.65, EBS 0.02 | 0.68 |
| Elastic Load Balancing | 0.26 |
| RDS | 0.24 |
| VPC: public IPv4 addresses | 0.16 |
| KMS | 0.03 |
| Secrets Manager | 0.01 |

By day: $0.95 on 2026-12-03 (resources up from about 15:30) and $0.43 recorded so far for 2026-12-04. EC2 instance
hours don't appear as a charge in this period. The system keeps costing money while it runs. Tearing it down isn't
part of the plan; the Pulumi backend's deletion is documented in the [runbook](runbook.md).

## What I'd do differently

- **Start with two observers.** Three of the four waves had client-side outages to explain, and only the
  compute wave's could be settled from the data alone, because the probe was running.
- **Test CI failure paths on purpose.** Both CI bugs were "red shows green". A deliberately broken plan and apply
  in CI's first PR would have caught both before any wave.
- **Make the app re-read its secret on authentication failure.** Then the password could be rotated freely, and
  RDS-managed passwords (ADR-0006, option 4) become possible.
