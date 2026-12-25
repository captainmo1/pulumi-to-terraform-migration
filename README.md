# Zero-downtime Pulumi → Terraform migration on AWS

A small but real AWS system (ALB → 2 Graviton instances in an ASG → RDS PostgreSQL) built with idiomatic Pulumi, then
migrated to Terraform one wave at a time **while serving traffic**, with nothing recreated.

**Status: torn down on 2026-12-25** after the project ([ADR-0007](docs/adr/0007-teardown.md),
[evidence](docs/evidence/18-teardown/README.md)). The evidence below is the record of the live system; the code at tag
`v1-terraform` is what ran.

## Result

| Metric | Value |
|---|---|
| Resources migrated | **41 of 42** adopted by Terraform; the 42nd (the secret's value) deliberately never imported, then rewritten write-only with identical content |
| Waves | 4 (pilot → network → data → compute), under constant load |
| Failed requests (ALB 5xx, server-side) | **0** ELB and **0** target 5xx in 146,992 requests |
| Lost writes | **0** of 97,309 acknowledged |
| Resource IDs and creation timestamps | **unchanged**: 27/27 snapshot entries identical after every wave, including both instance IDs |
| Cost | $1.38 of AWS usage over the project ([retro](docs/retro.md#cost-actually-spent)) |

## Architecture

```mermaid
flowchart LR
  user((k6 / browser)) -->|HTTP| ALB
  subgraph eu-north-1 VPC
    ALB[ALB<br/>public subnets 1a/1b] --> ASG[ASG: 2 × t4g.small<br/>nginx + write-counter<br/>private subnets]
    ASG -->|5432, TLS| RDS[(RDS PostgreSQL 17)]
    ASG -->|via NAT| SM[Secrets Manager<br/>DB connection]
    ASG -->|via NAT| S3[S3 artifact bucket<br/>app tarball]
  end
```

| | Before | After |
|---|---|---|
| Tool | Pulumi (Python), 3 stacks: network, data, compute | Terraform (OpenTofu-compatible), 3 layers + bootstrap |
| State | Pulumi self-managed S3 backend, KMS secrets provider | S3 backend with native locking, one state per layer |
| Cross-layer reads | `StackReference` | `terraform_remote_state` |
| Applies | `pulumi up` from a laptop | PR → plan comment → merge → environment approval → apply (GitHub OIDC) |
| AWS resources | 42 | 41 adopted with the same IDs and creation timestamps; the secret's value written anew by Terraform (same content, write-only) |

## Load test across all waves

![ALB requests per minute during each wave: steady at about 910 per minute with 0 ELB or target 5xx in every run; dips are the load-testing laptop going offline](docs/assets/load.svg)

Rendered by [`verify/load_chart.py`](verify/load_chart.py) from CloudWatch's per-minute data
([CSV](docs/evidence/17-retro/alb-per-minute.csv)).

## Start here

- [ADR-0003: migration plan and safety rails](docs/adr/0003-migration-plan.md)
- [Runbook](docs/runbook.md) and the [measurement harness](verify/README.md)
- Best wave: compute, adopt [#19](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/19) and release [#20](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/20) ([evidence](docs/evidence/14-compute/README.md))
- [`scripts/gen_imports.py`](scripts/gen_imports.py): Pulumi stack export → Terraform import blocks + report ([mapping](scripts/import-mapping.yaml))
- [Retro](docs/retro.md): what went to plan, surprises, what would differ at scale, cost

## How it works

Each wave moves one group of resources, in two PRs ([ADR-0005](docs/adr/0005-wave-mechanics.md)):

1. **Adopt.** HCL written to match what exists, plus `import` blocks generated from the Pulumi stack export. CI's
   migration gate fails the PR unless the plan contains only imports and no-ops. Merge, approve, CI applies: both
   tools now track the same resources, and Terraform must show no changes.
2. **Release.** Pulumi sets `retain_on_delete` on the adopted resources (no AWS calls), consumers switch to reading
   Terraform state, then the code is removed: Pulumi forgets the resources (`delete[retain]`) and never touches
   AWS. The release PR deletes the import blocks; its plan must be empty.
3. **Verify.** Throughout, k6 writes and reads through the ALB and a probe on a GitHub runner watches from another
   network. The verdict is server side: ALB 5xx from CloudWatch, every acknowledged write found in the database,
   and a snapshot diff of IDs and creation timestamps.

Order: pilot (one S3 bucket, with a rehearsed rollback) → network → data → compute, then Pulumi is decommissioned
and the temporary migration settings are removed ([hardening](docs/evidence/16-hardening/README.md)).

## Results per wave

| Run | Duration | Writes acknowledged | Lost writes | ALB requests | ELB / target 5xx | Snapshot diff | Evidence |
|---|---|---|---|---|---|---|---|
| Baseline (no change) | 10 min | 6,001 | 0 | 8,770 | 0 / 0 | 27/27 identical, data unchanged | [10-verify](docs/evidence/10-verify/README.md) |
| Rolling app deploy (instance refresh) | 15 min | 8,998 | 0 | 12,604 | 0 / 0 | n/a (instances replaced on purpose) | [10-verify](docs/evidence/10-verify/README.md) |
| **Wave 1: pilot** (artifact bucket, 4 resources) | 55 min | 24,168 | 0 | 34,090 | 0 / 0 | 27/27 identical, data unchanged | [11-pilot](docs/evidence/11-pilot/README.md) |
| **Wave 2: network** (awsx VPC, 20 resources) | 42 min | 14,388 | 0 | 20,169 | 0 / 0 | 27/27 identical, data unchanged | [12-network](docs/evidence/12-network/README.md) |
| **Wave 3: data** (RDS + 4, password never in Terraform) | 34 min | 20,300 | 0 | 31,041 | 0 / 0 | 27/27 identical, data unchanged | [13-data](docs/evidence/13-data/README.md) |
| **Wave 4: compute** (ALB, ASG, IAM, 12 resources; instance IDs unchanged) | 83 min | 30,467 | 0 | 49,515 | 0 / 0 | 27/27 identical, data unchanged | [14-compute](docs/evidence/14-compute/README.md) |
| Hardening (write-only DB password, `ignore_changes` removed) | 14 min | 7,986 | 0 | 12,177 | 0 / 0 | 27/27 identical, data unchanged | [16-hardening](docs/evidence/16-hardening/README.md) |

Rollback rehearsed in the pilot: Terraform → Pulumi and back, about 2 and 3.5 min of tool time ([details](docs/evidence/11-pilot/README.md#rollback-rehearsal-not-under-load)).

## How to reproduce

Prerequisites: [mise](https://mise.jdx.dev) (`mise install` gives you the pinned terraform, k6, tflint and uv from
`mise.toml`), Docker, and the AWS CLI v2 for the live parts.

The legacy Pulumi system is at tag `v0-legacy` (`pulumi/` was removed after the migration, step 15). In a fresh AWS
account, its first ASG can fail to launch while AWS creates its service-linked role on the fly. Re-run `pulumi up`, or
create the role first: `aws iam create-service-linked-role --aws-service-name autoscaling.amazonaws.com`
(see `docs/evidence/05-compute/`).

Local development needs no AWS account; see [`app/`](app/). The full plan is in [`docs/PLAN.md`](docs/PLAN.md) and
pinned versions in [`docs/versions.md`](docs/versions.md).

```sh
make help
```

## Cost

**$1.38** of AWS usage from 2026-12-02 to 2026-12-04 per Cost Explorer (estimated, offset by credits): mostly the NAT
gateway, the ALB and RDS. Breakdown in the [retro](docs/retro.md#cost-actually-spent). The system ran until the
teardown on 2026-12-25; only the (free) AWS Budget remains.

## What I deliberately didn't do

No improvements during the migration (hardening comes after every wave), no extra environments, no HTTPS or custom
domain, no module library or wrapper tools (Terragrunt, Atlantis, HCP Terraform), no state-file conversion, no
platform changes. Details in [ADR-0003](docs/adr/0003-migration-plan.md#what-we-deliberately-dont-do).

## Repository layout

```
app/          write-counter service, nginx config, systemd unit, tests, local docker compose
terraform/    bootstrap/, network/, data/, compute/ (one state per layer)
scripts/      gen_imports.py (+ tests), check_migration_plan.py, redact.py
verify/       k6 script, verification scripts, load chart, optional local metrics stack
docs/         adr/, runbook.md, evidence/, retro.md, versions.md, PLAN.md
```
