# CLAUDE.md

Guidance for Claude Code sessions in this repo. Read `docs/PLAN.md` first; it is the source of truth for what comes next.

## What this repo is
A portfolio project: a small live AWS system built with idiomatic ("legacy") Pulumi, then migrated wave by wave to Terraform
with zero downtime, proven with evidence (k6, ALB CloudWatch metrics, a lost-writes check, unchanged resource IDs and
creation timestamps). Small, sharp, well documented, believable as a few days of one engineer's work. Company-neutral.

## Non-negotiable rules
1. **Follow `docs/PLAN.md`.** One step = one commit, ticked in that commit. Wave steps = one PR on `migrate/<wave>` with an
   `adopt` commit and a `release` commit (pilot adds a rollback-rehearsal commit). Conventional Commits, small diffs.
2. **Cloud commands.**
   - Read-only commands may run without asking: `pulumi preview`, `terraform plan`, `aws ... describe/list/get`,
     `gh run view`. Local-only is always fine: fmt, `init -backend=false` + validate, lint, tests, pre-commit, compose.
   - Anything that changes AWS (`pulumi up`, `terraform apply`, `aws create/put/modify/update/...`): show the user the
     exact commands, what they will change, and the preview/plan output, then wait for an explicit "yes". After that,
     run them, capture the output, redact it, save it as evidence.
   - Ask **separately, per command**, before anything destructive or state-altering: destroy, delete,
     `pulumi state delete/import`, `pulumi import`, `terraform state ...`, `removed` blocks, any `--force` flag.
   - If actual output differs from the approved preview (any unexpected replace or delete), **stop immediately**. Never
     retry something that may have partly applied without asking first.
3. **Live steps (`[live]`).** Write code and run local checks, run the read-only preview/plan, then ask for approval as
   above. Save results under `docs/evidence/<step>/`, redacted (account IDs, ARNs, IPs, secrets, emails). Then update
   docs and commit. The commit must contain the code that was actually applied.
4. **Never fabricate evidence.** No invented plan output, metrics, timings, counts, screenshots, retro content. Use
   `<!-- TODO(evidence): ... -->` placeholders. Never commit raw Pulumi/Terraform state; fixtures must be sanitized.
5. **Terraform applies go through CI** from step 9 onward: Claude opens the PR, the user merges and approves the `prod`
   environment. Before CI exists (bootstrap, step 8), applies follow rule 2.
6. **Git.** Claude may branch, commit, push and open PRs with `gh`. The user merges. Never merge.
7. **Pin every version** (CLIs, Terraform, providers, Pulumi packages, Python deps, GitHub Actions, Docker images). Look up
   current stable versions; record them in `docs/versions.md`. Terraform >= 1.11; all HCL must stay OpenTofu-compatible.
8. **No secrets in git, no long-lived AWS keys** (CI uses OIDC). gitleaks runs in pre-commit and CI.
9. **After each step**, give an "Understand this" section in chat (not in the repo): 2–4 key decisions, rejected
   alternatives and why, 2–3 likely interview questions.
10. **If the plan is wrong or impractical**, stop, explain, propose a fix, record it in an ADR. No silent deviation.
11. **Keep it small.** Simplest thing that makes the point. No extra layers, environments or tools beyond the plan.

## Defaults
- AWS `eu-north-1` (the account's only allowed region, ADR-0002), profile `p2tf` (`aws login`, short-lived), both set in
  `mise.toml`. One environment, stack/workspace name `prod`.
- Pulumi (legacy, removed in step 15; the code is at tag `v0-legacy`): Python 3.12 + uv, self-managed S3 backend,
  AWS KMS secrets provider.
- Cost: 2 AZs, 1 NAT, 2 small on-demand Graviton instances in an ASG, smallest single-AZ RDS PostgreSQL (gp3), AWS Budget.
- AMI ID pinned explicitly (no "latest" lookups). No custom domain: HTTP via the ALB DNS name.

## Repo conventions
- Layout: `app/` service, `pulumi/{network,data,compute}` (until step 15), `terraform/{bootstrap,network,data,compute}` (one state per
  layer; `modules/` only if genuinely reused), `scripts/`, `verify/`, `docs/{adr,evidence}`, `.github/workflows/`.
  Directories are created by the step that first needs them.
- Python: 3.12, uv, one `pyproject.toml` + `uv.lock` per component, exact pins (`==`). Lint/format with ruff (root
  `ruff.toml`). Tests with pytest.
- ADRs: MADR format, `docs/adr/NNNN-kebab-title.md`, numbered sequentially, never rewritten once accepted (supersede).
- Evidence: `docs/evidence/<step>/`, redacted with `scripts/redact.py`, with a short README saying what was run and
  when. Raw output goes to `docs/evidence/<step>/raw/` (gitignored).
- CLIs are pinned in `mise.toml`. Claude's shell doesn't activate mise: run tools as `mise exec -- <cmd>` (including
  `mise exec -- make ...`). `grep` may be shadowed by a broken shell function; use `command grep`.
- `make help` lists the entry points. Run `make check` (pre-commit on all files + tests) before committing.
- Commit attribution trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
