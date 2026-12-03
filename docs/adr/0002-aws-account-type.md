# ADR-0002: AWS account type, home region and credentials

- Status: accepted
- Date: 2026-12-03 (credentials section amended the same day, before anything was deployed: `aws login`
  instead of IAM Identity Center)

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

1. **`aws login --profile p2tf`**: the CLI's console sign-in, which issues short-lived credentials and rotates them
   automatically.
2. IAM Identity Center user with an `AdministratorAccess` permission set.
3. Keep the IAM user's access keys.

## Decision outcome

**Region: eu-north-1.** Nothing in the design depends on `us-east-1`. The plan's "us-east-1" was a default, not a
requirement. Option 2 weakens a guardrail the organization put there on purpose. Option 3 throws away a working,
governed account to avoid a config change.

**Credentials: `aws login`, profile `p2tf`.** Short-lived credentials with nothing long-lived stored on disk, and no
extra service to set up in the management account, which Identity Center (option 2) would need for one person and one
account. Option 3 is exactly what the rule forbids. CI uses GitHub OIDC (step 8), so after this no long-lived key
exists anywhere.

Every tool must read these credentials, and newer credential types aren't always supported by older SDKs. Checked
2026-12-03 with one read-only call each, all authenticated as the `p2tf` role:

| Tool | Call | Result |
|---|---|---|
| AWS CLI 2.34 | `sts get-caller-identity` | OK |
| Terraform 1.17.3 + hashicorp/aws 6.74.0 | `data "aws_caller_identity"` in a plan | OK |
| Pulumi 3.279.0 + pulumi-aws 7.55.0 (provider) | `aws:getCallerIdentity` in a preview | OK |
| Pulumi CLI (S3 backend, KMS secrets provider) | `pulumi login s3://...`, `stack init --secrets-provider awskms://...` | Authenticated (`NoSuchBucket` / alias `NotFound`, as nothing existed yet) |

So no `credential_process` fallback profile is needed. The Terraform AWS provider gets pinned to an older version in
step 8, so that step re-runs the check with the pinned version and adds the fallback if it fails:

```ini
[profile p2tf-tools]
credential_process = aws configure export-credentials --profile p2tf --format process
region = eu-north-1
```

Where it is set: `AWS_REGION=eu-north-1` and `AWS_PROFILE=p2tf` in `mise.toml` (repeated as defaults in the
`Makefile`), the Pulumi stack config (`aws:region`, AZs `eu-north-1a`/`eu-north-1b`), the backend bootstrap
default, and the Pulumi backend URL (`s3://...?region=eu-north-1&awssdk=v2&profile=p2tf`).

### Consequences

- Good: workloads, state and keys are in one region, and the org guardrail stays intact.
- Good: no long-lived keys. The old IAM user's access keys are deleted.
- Neutral: AZ names map to different physical AZs in each account (here `eu-north-1a` = `eun1-az1`,
  `eu-north-1b` = `eun1-az2`). That doesn't matter within one account.
- Neutral: global services (IAM, Budgets) are still called through their `us-east-1` endpoints, which the SCP allows.
- Bad: AMI IDs are per region, so the pinned AMI was looked up for eu-north-1 (`docs/versions.md`).
- Bad: the `aws login` session eventually expires and needs a fresh sign-in. k6 needs no AWS credentials, so an
  expired session can't break the load test, only the `pulumi`/`aws` commands around it. Sign in again before
  starting a wave.
- Bad: higher latency from the k6 laptop to Stockholm than to some other regions. The ALB's server-side metrics stay
  the source of truth for failures, so this affects latency numbers, not correctness.
