# ADR-0006: Write-only database password, and letting the plan role read one secret

- Status: accepted
- Date: 2026-12-04
- Amends: [ADR-0004](0004-ci-identity-and-state.md) (the plan role's permissions)

## Context and problem statement

Step 16 makes Terraform own the database password without storing it: `password_wo` on the RDS instance and
`secret_string_wo` on the connection secret's value, both fed from an `ephemeral "aws_secretsmanager_secret_version"`
read of the existing secret. Write-only arguments and ephemeral values never reach state or plan files.

The first CI plan failed: Terraform opens ephemeral resources during **plan** as well as apply, and the plan role
(`ReadOnlyAccess` + state access, ADR-0004) is not allowed `secretsmanager:GetSecretValue`. `ReadOnlyAccess`
deliberately excludes secret values.

The app reads the secret only at startup, so the password must not change in this step.

## Considered options

1. **Allow the plan role `GetSecretValue` on this one secret.**
2. Plan `terraform/data` with the apply role. Every PR plan would wait for an environment approval, and the role
   that plans PRs would be an administrator.
3. Generate a new password (ephemeral `random_password`), so nothing needs to be read. That is a rotation: the app
   would fail to open new connections until every instance restarts. It needs an instance refresh in the same
   change, which is more risk than hardening should carry.
4. Let RDS manage the master password (`manage_master_user_password`). The cleanest long-term answer, but it moves the
   password to an RDS-owned secret with a different shape and rotates it. That's an app change, out of scope
   (ADR-0003: no improvements beyond the plan).

## Decision outcome

Option 1. The plan role gets `secretsmanager:GetSecretValue` on `db-connection-5b0962e-*` only.

- Who can use it: the plan role is assumable only by workflows of this repository, on its pull requests and on
  `main`. Pull requests from forks get no OIDC token. Anyone who can push a branch here can already run any
  code with that role, so the new risk is reading the database password: a collaborator-level risk.
- Where the value goes: nowhere persistent. It's marked sensitive, isn't stored in the plan or state, and isn't
  printed. Step 16's evidence searches the plan files for it.

### Consequences

- Good: the PR-plan-then-approve flow stays as it is, and the password stays out of state.
- Bad: the read-only role can now read one secret. Revisit with option 4 when the app can re-read its secret.

## Found on the way

The failing plan showed as a **green** CI check with a partial plan in the PR comment. A job-level
`defaults.run` (the plan job's `working-directory`) replaces the workflow-level one, so `shell: bash` (pipefail) never
applied to the plan job. `terraform plan | tee` returned tee's success. The plan job now sets `shell: bash` itself.
No apply was at risk: Terraform saves an errored plan but refuses to apply it, and every earlier CI plan matched the
local plan run before it.
