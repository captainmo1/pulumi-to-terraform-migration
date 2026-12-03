# ADR-0004: CI identity, permissions and Terraform state layout

- Status: accepted
- Date: 2026-12-03

## Context and problem statement

From step 9, Terraform applies run in GitHub Actions: plan on every PR, apply after merge behind an environment
approval. CI needs AWS access without stored keys (rule: no long-lived AWS keys anywhere), and every layer needs remote
state. How much may each CI identity do, and where does state live?

## Decision drivers

- No long-lived credentials; least privilege where it actually reduces risk.
- A PR from a branch must never be able to change AWS.
- One person, one environment: no machinery beyond what that needs.
- HCL stays OpenTofu-compatible.

## Decision outcome

**Identity: GitHub OIDC with two roles, separated by the token's `sub` claim.**

| Role | Trusted `sub` | Permissions |
|---|---|---|
| `github-terraform-plan` | `<prefix>:pull_request`, `<prefix>:ref:refs/heads/main` | `ReadOnlyAccess`, plus read access to the state objects, write/delete only on the `.tflock` lock files, and the state KMS key |
| `github-terraform-apply` | `<prefix>:environment:prod` only | `AdministratorAccess` |

`<prefix>` is the repository's immutable OIDC subject, `repo:<owner>@<owner-id>/<repo>@<repo-id>` (GitHub's
`sub_claim_prefix` for this repository). It contains numeric IDs, so a renamed account or a re-created repository
with the same name can't match. That matters here: the owning account was renamed once already. (The first PR run
failed because the trust policy expected the name-only form; see `docs/evidence/09-ci/`.)

- The apply role can only be assumed by a job running in the `prod` GitHub environment. That environment allows only
  `main` and requires a reviewer's approval (configured in step 9). So "restricted to main" is enforced by GitHub's
  environment branch policy, and the role trusts nothing but that environment.
- **Apply = administrator, accepted.** These layers create VPCs, databases and IAM roles. A scoped policy that can
  still create IAM roles is administrator in all but name, unless it's paired with permission boundaries on every
  role it creates. That is worth it with many teams and environments, not here. The controls are the trust policy,
  the environment approval and the reviewed plan.
- The plan role needs write access to the lock files only: with `use_lockfile`, even a plan takes a lock.

**State: one S3 bucket, one key per layer, native S3 locking.**

- `bootstrap/`, `network/`, `data/`, `compute/` keys, so each layer can be planned, applied, locked and destroyed
  on its own (the plan's "one state per layer").
- `use_lockfile = true` (S3 conditional writes) instead of a DynamoDB lock table: one resource fewer, and supported
  by both Terraform ≥ 1.10 and OpenTofu ≥ 1.10.
- Versioning and SSE-KMS with a dedicated key, public access block, TLS-only bucket policy, `prevent_destroy`.
- **Bucket name with a random suffix** (`p2tf-tfstate-1b265f-eun1`), not the account ID: the name appears literally
  in every layer's `backend` block (backend configuration can't use expressions), and this keeps the account ID out of
  the repository.
- The bootstrap layer creates the bucket it later stores its own state in, so it starts with local state and
  migrates into the bucket after the first apply.

### Considered and rejected

- **Long-lived access keys in GitHub secrets:** exactly what the rule forbids.
- **One CI role for plan and apply:** any PR could then change AWS by editing the workflow.
- **DynamoDB lock table:** no longer needed with native S3 locking.
- **A state bucket per layer:** more resources and IAM, no isolation gain for one person and one account.

### Consequences

- Good: no AWS keys exist anywhere; a PR can read but never write.
- Bad: the apply role is powerful. Mitigated by environment approval; a larger setup would add permission
  boundaries and per-layer apply roles.
- Bad: one bucket is a shared dependency for all layers. Versioning and `prevent_destroy` cover the realistic failure
  modes (bad write, accidental delete).
