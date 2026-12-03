# Step 6 evidence: migration plan and safety rails

Redacted with `scripts/redact.py`. The raw `pulumi stack export` files stay in the gitignored `raw/` folder; only the
sanitized inventory derived from them is committed.

| When (UTC, 2026-12-03) | Command | File | Result |
|---|---|---|---|
| before | `pulumi stack export` × 3 (read-only) | `inventory.md` (derived) | 42 AWS resources: network 20, data 10, compute 12 |
| before | `pulumi preview --diff` (data) | `preview-data.log` | 1 to update (RDS `deletionProtection: false => true`), 10 unchanged; 4 resources gain 🔒 (approved) |
| 18:46:35 → 18:48:19 | `pulumi up --yes --diff` (data) | `up-data.log` | **1 updated, 10 unchanged**, 0 replaced/deleted; 1m31s |
| after | `pulumi preview --diff` (data) | `preview-data-after.log` | **11 unchanged** |
| after | `rds describe-db-instances`, `pulumi stack export` (read-only) | `verify.txt` | `DeletionProtection=True`, no pending modifications, same `DbiResourceId` and creation time; protect set on RDS, secret, secret version, bucket |
| after | `app/smoke.sh` through the ALB | `smoke.txt` | passed |
