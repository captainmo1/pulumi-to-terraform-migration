# Zero-downtime Pulumi → Terraform migration on AWS

A small but real AWS system (ALB → 2 Graviton instances in an ASG → RDS PostgreSQL) built with idiomatic Pulumi, then
migrated to Terraform one wave at a time **while serving traffic**, with nothing recreated.

## Result

<!-- TODO(evidence): fill from docs/evidence once the waves have run (step 17). -->

| Metric | Value |
|---|---|
| Resources migrated | <!-- TODO(evidence) --> |
| Waves | 4 (pilot → network → data → compute) |
| Failed requests (ALB 5xx, server-side) | <!-- TODO(evidence) --> |
| Lost writes | <!-- TODO(evidence) --> |
| Resource IDs and creation timestamps | <!-- TODO(evidence): unchanged? --> |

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
| AWS resources | 42 | the same 42: same IDs, same creation timestamps |

## Load test across all waves

<!-- TODO(evidence): graph from verify/ (step 10 onwards). -->

## Start here

- [ADR-0003: migration plan and safety rails](docs/adr/0003-migration-plan.md)
- [Runbook](docs/runbook.md) and the [measurement harness](verify/README.md)
- Best wave PR <!-- TODO: link (steps 11–14) -->
- [`scripts/gen_imports.py`](scripts/gen_imports.py): Pulumi stack export → Terraform import blocks + report ([mapping](scripts/import-mapping.yaml))
- Retro <!-- TODO: link (step 17) -->

## How it works

<!-- TODO: adopt (Terraform import blocks, no-op plan) → release (Pulumi retains and forgets) → verify. -->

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

<!-- TODO(evidence): actual spend (step 17). Target: a few dollars a day, each layer destroyable with one command. -->

## What I deliberately didn't do

No improvements during the migration (hardening comes after every wave), no extra environments, no HTTPS or custom
domain, no module library or wrapper tools (Terragrunt, Atlantis, HCP Terraform), no state-file conversion, no
platform changes. Details in [ADR-0003](docs/adr/0003-migration-plan.md#what-we-deliberately-dont-do).

## Repository layout

```
app/          write-counter service, nginx config, systemd unit, tests, local docker compose
terraform/    bootstrap/, network/, data/, compute/ (one state per layer)
scripts/      gen_imports.py (+ tests), check_migration_plan.py, redact.py
verify/       k6 script, verification scripts, optional local metrics stack
docs/         adr/, runbook.md, evidence/, retro.md, versions.md, PLAN.md
```
