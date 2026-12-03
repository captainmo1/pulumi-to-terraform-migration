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

<!-- TODO: before/after Mermaid diagram (step 6). -->

## Load test across all waves

<!-- TODO(evidence): graph from verify/ (step 10 onwards). -->

## Start here

- ADR-0003: migration plan and safety rails <!-- TODO: link (step 6) -->
- Runbook <!-- TODO: link (step 6) -->
- Best wave PR <!-- TODO: link (steps 11–14) -->
- `scripts/gen_imports.py` <!-- TODO: link (step 7) -->
- Retro <!-- TODO: link (step 17) -->

## How it works

<!-- TODO: adopt (Terraform import blocks, no-op plan) → release (Pulumi retains and forgets) → verify. -->

## Results per wave

<!-- TODO(evidence): one row per wave: plan summary, k6 requests, ALB 5xx, lost writes, snapshot diff. -->

## How to reproduce

Prerequisites: [mise](https://mise.jdx.dev) (`mise install` gives you the pinned terraform, pulumi, k6, tflint and
uv from `mise.toml`), Docker, and the AWS CLI v2 for the live parts.

In a fresh AWS account, the first ASG can fail to launch while AWS creates its service-linked role on the fly. Re-run
`pulumi up`, or create the role first: `aws iam create-service-linked-role --aws-service-name autoscaling.amazonaws.com`
(see `docs/evidence/05-compute/`).

Local development needs no AWS account; see [`app/`](app/). The full plan is in [`docs/PLAN.md`](docs/PLAN.md) and
pinned versions in [`docs/versions.md`](docs/versions.md).

```sh
make help
```

## Cost

<!-- TODO(evidence): actual spend (step 17). Target: a few dollars a day, each layer destroyable with one command. -->

## What I deliberately didn't do

<!-- TODO (step 6, ADR-0003): multiple environments, custom domain/TLS, EKS, ... -->

## Repository layout

```
app/          write-counter service, nginx config, systemd unit, tests, local docker compose
pulumi/       legacy stacks: network/, data/, compute/ (Python)
terraform/    bootstrap/, network/, data/, compute/ (one state per layer)
scripts/      bootstrap-pulumi-backend.sh, gen_imports.py (+ tests)
verify/       k6 script, verification scripts, optional local metrics stack
docs/         adr/, runbook.md, evidence/, retro.md, versions.md, PLAN.md
```
