# Step 3 evidence: Pulumi backend + network stack

All output was redacted with `scripts/redact.py` (account ID, email, public IPs/DNS, local host/user).
Resource IDs are kept on purpose: later waves prove they are unchanged.

| When (UTC) | Command | File | Result |
|---|---|---|---|
| 2026-12-03 15:08:55 | `BUDGET_EMAIL=… scripts/bootstrap-pulumi-backend.sh` (profile `p2tf`, eu-north-1) | `bootstrap.log` | KMS key, state bucket, budget created |
| after bootstrap | read-only `s3api get-*`, `kms get-key-rotation-status`, `budgets describe-*` | `bootstrap-verify.txt` | versioning on, SSE-KMS + bucket key, PAB 4/4, BucketOwnerEnforced, TLS-only policy, tags, rotation on, $50/month budget with 4 alerts |
| before up | `pulumi login s3://…?region=eu-north-1&awssdk=v2&profile=p2tf` | `login.log` | logged in |
| before up | `pulumi stack init prod --secrets-provider awskms://alias/pulumi-secrets?region=eu-north-1` | `stack-init.log` | stack created |
| before up | `pulumi preview --diff` | `preview.log` | 22 to create, nothing else (approved) |
| 2026-12-03 15:13:45 → 15:16:32 | `pulumi up --yes --diff` | `up.log` | **22 created**, matches the approved preview; 2m36s |
| after up | `pulumi preview --diff` | `preview-after.log` | **22 unchanged** |
| after up | `ec2 describe-subnets` (read-only) | `verify-subnets.txt` | 4 subnets, expected AZs/CIDRs, public ones map public IPs |

## What exists now

| Resource | ID |
|---|---|
| VPC `10.0.0.0/16` | `vpc-059ec81c1ea352544` |
| Public subnets (1a, 1b) | `subnet-0819b0b19eb5400a1`, `subnet-09e933e16070d2833` |
| Private subnets (1a, 1b) | `subnet-09d05b1559e7c7ef8`, `subnet-0de0aeea5d004df6b` |
| Internet gateway | `igw-0a6f2345926a019ff` |
| NAT gateway (in public 1a) + EIP | `nat-05bfa37913f3a3238`, `eipalloc-04b8b310938847b98` (created 2026-12-03T15:14:34Z) |

## Observations

- awsx creates its child resources with **its own default AWS provider, 7.53.0** (`default_7_53_0` in the URNs), not
  the pulumi-aws 7.55.0 in `pyproject.toml`. From step 4 every project pins `pulumi-aws==7.53.0`, so the legacy setup
  runs on a single provider version and step 8 has one upstream terraform-provider-aws version to match.
- awsx's "Auto" subnet strategy splits the /16 by AZ: AZ 1 gets `10.0.0.0/17`, AZ 2 `10.0.128.0/17`, and each subnet
  is a /24 inside its AZ's half. Terraform has to reproduce these exact CIDRs when it adopts them (step 12).
- EC2 doesn't return a creation time for VPCs, subnets or route tables (NAT gateways do). The snapshot script
  (step 10) has to source creation times differently for those types.
