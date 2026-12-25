# ADR-0007: Tear the system down after the project

- Status: accepted
- Date: 2026-12-18

## Context and problem statement

The migration is finished and documented (steps 1–17, `v1-terraform`). The plan never covered a teardown; the retro
says the system keeps costing money while it runs, mostly the NAT gateway, the ALB and RDS. The owner wants every
resource the project created deleted.

The code guards against exactly that: `prevent_destroy` on the database, the connection secret, the artifact bucket
and the Terraform state bucket, and RDS `deletion_protection`. CI has no destroy path, and the bootstrap layer has
always been applied locally (ADR-0004).

## Decision

1. **Scope:** all four Terraform layers, including bootstrap (state bucket and its KMS key, GitHub OIDC provider, the
   two CI roles), plus the Pulumi backend (state bucket and `alias/pulumi-secrets`). **The AWS Budget stays:** it
   costs nothing and guards the whole account.
2. **Lift the guards in a PR, through CI** (the usual path for Terraform changes, ADR-0004): `prevent_destroy`
   removed, RDS `deletion_protection = false`, `force_destroy = true` on the artifact bucket. The plan must show only
   in-place updates and nothing to destroy. Bootstrap's part (state bucket `force_destroy`, KMS deletion window 7 days)
   is applied locally, as bootstrap always was.
3. **Destroy locally, one layer at a time, each approved separately:** compute → data → network → bootstrap, the
   reverse of the dependency order (compute attaches a rule to data's security group; data and compute read
   network's outputs). Each destroy runs from a saved `terraform plan -destroy` that was shown first, and a destroy
   that deletes anything other than its layer's resources stops the teardown.
4. **Bootstrap last:** its state lives in the bucket it manages, so it moves back to local state
   (`init -migrate-state`) before its destroy.
5. **The Pulumi backend** is deleted with the runbook's commands ("Decommissioning Pulumi").
6. **Afterwards:** the `drift` and `probe` workflows are disabled (their roles are gone), the README says the system
   is torn down, and the evidence goes in `docs/evidence/18-teardown/`.

## Consequences

- KMS keys and the connection secret aren't deleted at once: 7 days pending, cancellable until then.
- The legacy system can't be rebuilt from `v0-legacy` with its old secrets once `alias/pulumi-secrets` is gone; its
  bootstrap script would create a new key, and secrets would be set again.
- Recreating the Terraform system means running bootstrap again, then the layers: new resource IDs, so the evidence
  stays a record of the system as it was, not something that can be re-checked live.
