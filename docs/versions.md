# Pinned versions

Every tool, package, image and action is pinned. Versions were looked up from the upstream release feeds
(GitHub releases, PyPI, Docker Hub) on the date shown, not guessed. Bump them deliberately, in their own commit.

## CLIs

| Tool | Pinned | Where it is enforced | Looked up |
|---|---|---|---|
| Terraform | 1.17.3 | CI (step 9); `required_version` in each layer (step 8) | 2026-12-02 |
| OpenTofu | 1.13.11 | CI `tofu validate` (step 9) | 2026-12-02 |
| Pulumi CLI | 3.279.0 | local only (the user runs Pulumi) | 2026-12-02 |
| AWS CLI | v2 (2.34.x) | local only | installed |
| uv | 0.13.12 | `app/Dockerfile`, `[tool.uv] required-version` | 2026-12-02 |
| Python | 3.12 (image `3.12.16-slim`) | `requires-python`, Dockerfile | 2026-12-02 |
| k6 | 2.4.0 | step 10 | 2026-12-02 |
| tflint | 0.66.0 | CI (step 9), local install | 2026-12-02 |
| tflint-ruleset-aws | 0.50.0 | `.tflint.hcl` | 2026-12-02 |
| pre-commit | 4.7.0 | `Makefile` (`uvx pre-commit@4.7.0`) | 2026-12-02 |
| gh | 2.x | local only | installed |

## pre-commit hooks (`.pre-commit-config.yaml`)

| Repo | Rev |
|---|---|
| pre-commit/pre-commit-hooks | v6.0.0 |
| antonbabenko/pre-commit-terraform | v1.109.5 |
| astral-sh/ruff-pre-commit | v0.17.6 (ruff 0.17.6, also used by `make fmt`) |
| gitleaks/gitleaks | v8.30.1 |

## Python packages

| Package | Pinned | Component |
|---|---|---|
| fastapi | 0.165.0 | app |
| uvicorn | 0.55.0 | app |
| psycopg[binary] | 3.3.9 | app |
| psycopg-pool | 3.3.3 | app |
| boto3 | 1.44.18 | app |
| pytest | 9.2.0 | app (dev) |
| uv_build | 0.13.12 | app (build backend) |
| httpx2 | 2.17.0 | app (dev, Starlette TestClient; plain httpx is deprecated there) |

Transitive dependencies are pinned by each component's `uv.lock`.

## Container images (local development only)

| Image | Tag | Why this tag |
|---|---|---|
| postgres | 17.12-alpine | Same major as the RDS instance (step 4 confirms the exact RDS minor) |
| nginx | 1.30.8-alpine | Current stable branch |
| python | 3.12.16-slim | Matches the instance runtime major.minor |
| ghcr.io/astral-sh/uv | 0.13.12 | Same uv as local |

## Runtime on the instances

Amazon Linux 2023 packages `nginx` and `python3.12`, installed by `app/deploy/install.sh` from the AL2023 repos (locked
to the AMI's release version). Their availability and versions are confirmed at the first boot in step 5.

## To be filled in by later steps

- Terraform AWS provider: the upstream terraform-provider-aws version that our pulumi-aws release is built on (step 8).
- Pulumi packages: pulumi, pulumi-aws, pulumi-awsx, pulumi-terraform (steps 3–5, 12).
- GitHub Actions: pinned to commit SHAs with the tag in a comment (step 9).
- Amazon Linux 2023 AMI ID (step 5).

## Local machine at scaffold time

terraform 1.12.1, tofu 1.12.5, aws-cli 2.34.32, gh 2.66.1, python 3.12.11, uv 0.12.3, docker 27.3.1 (compose v2.30.3).
Missing: pulumi, k6, tflint, gitleaks (pre-commit provides it), pre-commit (run through `uvx`).
