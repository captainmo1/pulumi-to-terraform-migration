# ADR-0002: AWS account type, home region and credentials

- Status: accepted
- Date: 2026-12-03

## Context and problem statement

The plan assumed a standalone account in `us-east-1` with whatever credentials were configured locally. The actual
account is a **member of an AWS Organization with all features enabled**. Read-only checks before the first deploy
(step 3) found:

- With all features on, the organization has a **region-restriction SCP**. In `us-east-1` it allows only global
  services (IAM, STS, Budgets, ...). Regional services (EC2, RDS, ELB, Auto Scaling, Secrets Manager) work in exactly
  one region: probing `ec2 describe-availability-zones` in all 17 enabled regions succeeded only in **eu-north-1**.
- Local credentials were **long-lived access keys** for an IAM user. That breaks the rule of no long-lived AWS keys
  anywhere.

Which region should the project run in, and how should humans authenticate?

## Decision drivers

- No editing of AWS-managed guardrails just to suit a demo. The org's controls are part of the environment, the way
  they would be at a real company.
- Everything (state bucket, KMS key, workloads) in one region: no cross-region dependencies to explain or pay for.
- No long-lived credentials, for humans as well as CI.

## Considered options

Region:

1. **Move the project to the home region, eu-north-1.**
2. Edit or detach the region-restriction SCP so `us-east-1` works.
3. Use a separate standalone account outside the organization.

Human credentials:

1. **IAM Identity Center user with an `AdministratorAccess` permission set, CLI profile `p2tf`.**
2. Keep the IAM user's access keys.

## Decision outcome

**Region: eu-north-1.** Nothing in the design depends on `us-east-1`. The plan's "us-east-1" was a default, not a
requirement. Option 2 weakens a guardrail the organization put there on purpose. Option 3 throws away a working,
governed account to avoid a config change.

**Credentials: IAM Identity Center, profile `p2tf`.** Short-lived, auto-expiring sessions. Option 2 is exactly what the
rule forbids. CI uses GitHub OIDC (step 8), so after this no long-lived key exists anywhere.

Where it is set: `AWS_REGION=eu-north-1` and `AWS_PROFILE=p2tf` in `mise.toml` (repeated as defaults in the
`Makefile`), the Pulumi stack config (`aws:region`, AZs `eu-north-1a`/`eu-north-1b`), the backend bootstrap
default, and the Pulumi backend URL (`s3://...?region=eu-north-1&awssdk=v2&profile=p2tf`).

### Consequences

- Good: workloads, state and keys are in one region, and the org guardrail stays intact.
- Good: no long-lived keys. Once SSO works, the IAM user's access keys are deleted.
- Neutral: AZ names map to different physical AZs in each account (here `eu-north-1a` = `eun1-az1`,
  `eu-north-1b` = `eun1-az2`). That doesn't matter within one account.
- Neutral: global services (IAM, Budgets) are still called through their `us-east-1` endpoints, which the SCP allows.
- Bad: AMI IDs are per region, so the pinned AMI was looked up for eu-north-1 (`docs/versions.md`).
- Bad: Identity Center sessions expire. The permission set's session length must be longer than the longest
  operation (a wave). k6 itself needs no AWS credentials, so an expired session can't break the load test, only the
  `pulumi`/`aws` commands around it.
- Bad: higher latency from the k6 laptop to Stockholm than to some other regions. The ALB's server-side metrics stay
  the source of truth for failures, so this affects latency numbers, not correctness.
