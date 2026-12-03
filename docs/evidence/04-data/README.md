# Step 4 evidence: data stack

Redacted with `scripts/redact.py` (account ID, RDS endpoint ID, public IPs). The DB password appears in none of
the raw or redacted logs (checked by searching every raw file for the actual value: 0 matches).

| When (UTC) | Command | File | Result |
|---|---|---|---|
| before up | `pulumi stack init prod --secrets-provider awskms://alias/pulumi-secrets?region=eu-north-1` | `stack-init.log` | stack created |
| before up | `openssl rand -hex 24 \| pulumi config set --secret dbPassword` | (no output) | stored KMS-encrypted in `Pulumi.prod.yaml` |
| before up | `pulumi preview --diff` | `preview.log` | 11 to create, nothing else (approved) |
| 2026-12-03 15:33:31 → 15:43:20 | `pulumi up --yes --diff` | `up.log` | **11 created**, matches the approved preview; 9m40s |
| after up | `pulumi preview --diff` | `preview-after.log` | **11 unchanged** |
| after up | `pulumi stack output --json` | `outputs.json` | stack outputs |
| after up | read-only `rds describe-*`, `ec2 describe-security-group-rules`, `secretsmanager describe-secret`/`get-secret-value` (keys only), `s3api get-*` | `verify.txt` | see below |

## What exists now

| Resource | Name / ID | Checked |
|---|---|---|
| RDS instance | `dbafe69c3` (created 2026-12-03T15:38:00Z) | available, postgres 17.12, db.t4g.micro, gp3 20 GB, encrypted, single-AZ, not public, auto minor upgrade off |
| Parameter group | `db-173e4b7` | attached, `in-sync` |
| DB security group | `sg-026a9138e23f35167` | 0 rules (ingress comes from the compute stack) |
| Secret | `db-connection-5b0962e` (created 15:33:51Z) | keys `dbname, engine, host, password, port, username`; host = RDS address; 48-char password |
| Artifact bucket | `artifacts-c44cadd` (created 15:34:03Z) | versioning on, SSE-S3, public access block 4/4 |

## Observations

- **Auto-names are generated again on every operation.** The preview showed `db1ded3cf` / `artifacts-b6931ee`; the
  up created `dbafe69c3` / `artifacts-c44cadd`. Names in a preview aren't reserved, so the Terraform code must take
  physical names from the real stack state (what `gen_imports.py` reads in step 7), never from a preview or the code.
- **Settings Terraform can't read back from AWS:** `skipFinalSnapshot`, `forceDestroy` and `recoveryWindowInDays`
  exist only in the tool's state. Terraform can't learn them from AWS when importing, so they'll show up as diffs
  during adoption (steps 11 and 13).
- **The DB master password lives in Pulumi state** (encrypted as a Pulumi secret) and in the Secrets Manager secret.
  Keeping it out of Terraform state is part of step 13.
