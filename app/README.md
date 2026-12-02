# write-counter

A deliberately tiny service whose only job is to make **lost writes detectable** during the migration.
k6 writes `(run_id, seq)` pairs through the ALB; afterwards we ask the database which acknowledged seqs are missing.

```
ALB ──► nginx :80 ──► uvicorn :8000 (FastAPI) ──► PostgreSQL
         │ /            static page: instance ID + AZ
         │ /api/*, /healthz, /livez  proxied to the app
```

| Endpoint | Purpose |
|---|---|
| `POST /api/write` `{run_id, seq}` | Insert a row. Idempotent (`ON CONFLICT DO NOTHING` on the `(run_id, seq)` key), so a client retry can't double-count. Returns `inserted` and the serving `instance_id`. |
| `GET /api/runs/{run_id}/count` | Rows stored for a run. |
| `POST /api/runs/{run_id}/missing` `{seqs: [...]}` | Which of the given seqs are **not** stored. Used by `verify/lost-writes.sh` with the seqs k6 saw acknowledged (≤ 100k per call). |
| `GET /api/checksum` | `md5` over every `run_id:seq` in key order, plus the row count. Deterministic: only row identity is hashed. |
| `GET /healthz` | App + DB (`SELECT 1`). What k6 reads. 503 if the DB is unreachable. |
| `GET /livez` | App only, no DB. Meant for ALB/ASG health checks, so a DB blip can't make the ASG replace instances. |

Any database error becomes a 503 (not a 500), so DB unavailability is easy to tell apart from bugs in the ALB metrics.

## Configuration

| Variable | Where | Meaning |
|---|---|---|
| `DATABASE_URL` | local | libpq URL. Wins if set. |
| `DB_SECRET_ID` | EC2 | Secrets Manager secret (`host`, `port`, `username`, `password`, `dbname`), read through the instance role at startup. |
| `DB_SSLMODE` | EC2 | Defaults to `require` when using the secret. |
| `INSTANCE_ID`, `AZ` | both | Written by `deploy/install.sh` from IMDSv2; set by compose locally. |

## Local development (no AWS)

From the repo root:

```sh
make app-test              # unit tests, in-memory store
make app-up                # nginx + app + postgres on http://localhost:8080
make app-smoke             # end-to-end through nginx
make app-test-integration  # store tests against the compose Postgres
make app-down
```

Compose uses the **same** `nginx.conf`, site template and page renderer as the instances.

## Deployment artifact

Artifacts are deployments, not infrastructure: IaC owns the bucket, never the object.

- `make app-dist` builds `dist/write-counter.tar.gz`: the app and every dependency pre-installed for
  aarch64 / CPython 3.12 (`uv pip install --target --python-platform aarch64-manylinux_2_28`), hash-checked against
  `uv.lock`, plus `nginx/` and `deploy/`. Instances need no PyPI access at boot.
- `make publish-app ARTIFACT_BUCKET=...` uploads it as `app/write-counter.tar.gz` (what new instances pull) and
  `app/releases/write-counter-<sha>.tar.gz` (history). **Touches AWS.**
- On boot, user data writes `/etc/write-counter.env` (`DB_SECRET_ID`, `AWS_REGION`), downloads and extracts the
  tarball, and runs `deploy/install.sh`. The script installs `nginx` and `python3.12` from the AL2023 repos, renders
  the page from IMDSv2, and starts the systemd unit. User data stays tiny and stable, which matters later: the
  launch template must be adopted byte for byte.
