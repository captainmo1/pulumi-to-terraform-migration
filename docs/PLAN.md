# Plan

ADR-0002 (AWS account type: home region eu-north-1, `aws login` credentials) was added before step 3, so the migration
plan is ADR-0003.

Each step is one commit (wave steps: one PR with `adopt` + `release` commits). Tick the box in the step's own commit.
`[live]` = touches AWS; the user runs the cloud commands and pastes results back.

## Phase 1: legacy setup (idiomatic Pulumi, deliberately not Terraform-shaped)
Patterns that make real migrations hard: awsx components, auto-naming with random suffixes, StackReferences, secrets in
stack config, a stack-wide tag transform, and one cross-stack resource (an SG rule owned by one stack, attached to
another stack's group).

- [x] **1. chore: scaffold repository.** Layout, .gitignore, pre-commit (terraform fmt, tflint, ruff, gitleaks),
      Makefile, ADR-0001 (MADR), CLAUDE.md, docs/PLAN.md, README skeleton, docs/versions.md, CLI inventory.
- [x] **2. feat(app): write-counter service.** FastAPI + Postgres, nginx config, systemd unit, tests, local docker
      compose, tarball packaging (`make app-dist`) and `make publish-app`.
- [x] **3. feat(pulumi): network stack [live].** `scripts/bootstrap-pulumi-backend.sh` (idempotent: S3 state bucket with
      versioning/encryption/public access block, KMS key, AWS Budget). awsx `ec2.Vpc`, 2 AZs, single NAT, auto-naming,
      stack-wide tag transform. Export outputs.
- [x] **4. feat(pulumi): data stack [live].** RDS PostgreSQL (master password via `pulumi config --secret`), subnet group,
      parameter group, DB SG with no ingress of its own, Secrets Manager secret with connection details, auto-named
      artifact bucket (versioning, encryption, public access block). StackReference to network.
- [x] **5. feat(pulumi): compute stack [live].** ALB, target group, listener, ALB + app SGs; ingress rule on the data
      stack's DB SG (cross-stack resource); IAM role + instance profile (secret + bucket read); launch template whose user
      data installs nginx, pulls the tarball, starts the service; ASG of 2 across both AZs with ELB health checks.
      StackReferences to network and data. User smoke-tests and tags `v0-legacy`.

## Phase 2: prepare
- [x] **6. chore(migration): plan and safety rails [live].** ADR-0003 (target and why, inventory from a redacted stack
      export, dependency graph, waves pilot → network → data → compute, coexistence via RemoteStateReference, release
      method, owner of the cross-stack SG rule, per-wave definition of done, rollback, non-goals). Runbook skeleton.
      Pulumi: protect transform on stateful resources, RDS deletion protection on.
- [x] **7. feat(scripts): gen_imports.py.** Pulumi stack export + YAML mapping → import blocks + markdown report
      (mapped, skipped, unmapped = fail loudly, real physical names). Stack filter. pytest on sanitized fixtures.
- [x] **8. feat(terraform): bootstrap [live].** State bucket (versioned, KMS, PAB, TLS-only, `use_lockfile`), one key per
      layer, GitHub OIDC provider, read-only plan role (PRs), apply role (main + `prod` environment). Local state, then
      migrated into the bucket. AWS provider pinned to the upstream version our pulumi-aws is built on. `default_tags`
      match the Pulumi transform exactly. Commit `.terraform.lock.hcl`.
- [x] **9. ci: terraform workflow.** fmt/validate/tflint + tofu validate per layer, pytest + ruff, gitleaks; PR plan per
      changed layer via OIDC as an in-place PR comment; apply on merge behind `prod` approval; migration gate on
      `migrate/*` (plan JSON: only no-op/import); nightly drift plan opening/updating an issue.
- [x] **10. feat(verify): measurement harness [live].** k6 (constant-arrival-rate writes with run_id + seq, reads of `/`
      and `/healthz`, records acknowledged writes), `lost-writes.sh`, `alb-metrics.sh` (CloudWatch: requests, ELB 5xx,
      target 5xx), `snapshot.sh` (IDs, creation timestamps, checksum; diff mode). Optional VictoriaMetrics + Grafana.
      Capture a baseline.

## Phase 3: waves (adopt = Terraform imports with zero infra change; release = Pulumi lets go)
Per wave: snapshot + start k6 → adopt PR (plan shows only imports/no-ops) → merge + apply → release PR → `pulumi up` →
stop k6 → lost-writes, ALB metrics, snapshot diff → save evidence (plan summary, k6 summary, ALB metrics, lost-writes,
snapshot diff, no-change `pulumi preview` of remaining stacks) → update runbook + README results. Import blocks are
removed in the release commit.

- [x] **11. migrate(pilot): S3 bucket [live].** Adopt into the data layer with gen_imports.py output and the real
      auto-generated name. Release: unprotect + retainOnDelete → up → remove code → up. Rollback-rehearsal commit:
      `removed { lifecycle { destroy = false } }` + `pulumi import`, timed, then forward again; documented in runbook.
- [x] **12. migrate(network) [live].** awsx VPC broken into VPC, subnets, route tables, routes, associations, IGW, NAT,
      EIP; non-obvious import IDs in the mapping. On release, data and compute switch to RemoteStateReference; their
      previews show no changes.
- [x] **13. migrate(data) [live].** RDS instance, subnet group, parameter group, DB SG, secret. Temporary
      `ignore_changes = [password]`; secret value kept out of state (documented). On release, compute switches to
      RemoteStateReference for data outputs.
- [x] **14. migrate(compute) [live].** ALB, TG, listener, SGs + cross-stack rule, IAM role/policies/instance profile,
      launch template (user data byte-identical), ASG (`ignore_changes` on desired_capacity if needed). Instance IDs
      unchanged.

## Phase 4: finish
- [x] **15. chore: decommission pulumi [live].** Stacks contain only stack + providers → `pulumi stack rm`, remove
      `pulumi/`, document deleting the Pulumi state bucket and KMS key.
- [x] **16. refactor(terraform): hardening [live].** Remove temporary `ignore_changes`; RDS password and secret value as
      write-only arguments fed from an ephemeral read (provider upgrade first in its own commit if needed). Plan shows
      only intended in-place updates.
- [x] **17. docs: retro + final README.** Headline + results from evidence; `docs/retro.md` (to plan, surprises
      template, larger-scale differences, cost actually spent). User tags `v1-terraform`.

## Phase 5: teardown (added after the project, ADR-0007)
- [x] **18. chore: teardown [live].** Guards lifted in a PR through CI; then `terraform destroy` per layer, locally,
      compute → data → network → bootstrap, each approved; Pulumi backend deleted per the runbook; Budget kept.
