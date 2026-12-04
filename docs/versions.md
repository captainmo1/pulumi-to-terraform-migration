# Pinned versions

Every tool, package, image and action is pinned. Versions were looked up from the upstream release feeds
(GitHub releases, PyPI, Docker Hub) on the date shown, not guessed. Bump them deliberately, in their own commit.

## CLIs

`mise.toml` pins the CLIs for local work (`mise install`); CI installs the same versions (step 9).

| Tool | Pinned | Where it is enforced | Looked up |
|---|---|---|---|
| Terraform | 1.17.3 | `mise.toml`; CI (step 9); `required_version` in each layer (step 8) | 2026-12-02 |
| OpenTofu | 1.13.11 | CI `tofu validate` (step 9) | 2026-12-02 |
| Pulumi CLI | 3.279.0 (removed in step 15) | `mise.toml` until step 15 | 2026-12-02 |
| uv | 0.13.12 | `mise.toml`, `app/Dockerfile`, `[tool.uv] required-version` | 2026-12-02 |
| k6 | 2.4.0 | `mise.toml` | 2026-12-02 |
| tflint | 0.66.0 | `mise.toml`; CI (step 9) | 2026-12-02 |
| tflint-ruleset-aws | 0.50.0 | `.tflint.hcl` | 2026-12-02 |
| pre-commit | 4.7.0 | `Makefile` (`uvx pre-commit@4.7.0`) | 2026-12-02 |
| ruff | 0.17.6 | `Makefile` (`uvx ruff@0.17.6`), pre-commit rev | 2026-12-02 |
| Python | 3.12 (image `3.12.16-slim`) | `requires-python`, Dockerfile | 2026-12-02 |
| AWS CLI | v2 (2.34.x) | local only, not pinned by mise | installed |
| gh | 2.x | local only, not pinned by mise | installed |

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
| pyyaml | 6.0.4 | scripts |
| httpx | 0.29.0 | app (dev, Starlette TestClient). Not `httpx2`: see below |

Transitive dependencies are pinned by each component's `uv.lock`.

**httpx, not httpx2.** Starlette's TestClient warns that plain `httpx` is deprecated and suggests `httpx2`. Checked
2026-12-03: `httpx2` (github.com/pydantic/httpx2, created 2026-05) is maintained by Pydantic Services Inc. and is not
a fork of or linked from encode/httpx (its README, docs site and PyPI page do not mention it). A successor that the
original project doesn't endorse doesn't meet our bar for adding a dependency, so we stay on `httpx` and filter that one
warning in `app/pyproject.toml`. Revisit if encode/httpx points to it.

## Terraform providers

| Provider | Pinned | Why this version | Looked up |
|---|---|---|---|
| hashicorp/aws | = 6.71.0 | pulumi-aws 7.53.0 (the version every legacy resource runs on) is built on it: its release notes say "Upgrade terraform-provider-aws to v6.71.0", and its `upstream` submodule points at commit `d5f4cd8a`, which is tag `v6.71.0` | 2026-12-03 |

Each layer commits `.terraform.lock.hcl` with hashes for `darwin_arm64` (local) and `linux_amd64` (CI).

## Pulumi packages (legacy stacks, removed in step 15; see tag `v0-legacy`)

| Package | Pinned | Notes |
|---|---|---|
| pulumi | 3.279.0 | same as the CLI |
| pulumi-awsx | 3.15.0 | its children use its own default AWS provider, **7.53.0** |
| pulumi-aws | 7.53.0 (data, compute); network keeps 7.55.0 in its lockfile but creates nothing with it | aligned with awsx: every legacy resource runs on AWS provider 7.53.0 |
| pulumi-terraform | 6.2.0 (data, compute) | reads Terraform state during coexistence (ADR-0005) |

## GitHub Actions (pinned to commit SHAs, tag in a comment)

| Action | Tag | Commit |
|---|---|---|
| actions/checkout | v7.0.1 | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| aws-actions/configure-aws-credentials | v6.3.2 | `dc15517bef6b1d2dbba9c6871a971c61ecfbc08e` |
| hashicorp/setup-terraform | v4.0.1 | `dfe3c3f87815947d99a8997f908cb6525fc44e9e` |
| opentofu/setup-opentofu | v2.0.2 | `a1320f892987e89d278cc92dc5adc984fb93aca4` |
| terraform-linters/setup-tflint | v6.3.2 | `6ffdbaa3be476b3431f7275c26966ef32ff60337` |
| astral-sh/setup-uv | v10.4.2 | `36300bab3f61b84e19f32b6bd26b7897f3c7e951` |
| actions/github-script | v9.0.0 | `3a2844b7e9c422d3c10d287c895573f7108da1b3` |
| actions/upload-artifact | v7.0.2 | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |
| actions/download-artifact | v8.0.2 | `9000827ccba6bdab643e8b6fd33ac0654aef8333` |

The gitleaks image in CI is pinned by digest: `ghcr.io/gitleaks/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f`.
Workflows were checked with actionlint 1.7.12 (local, Docker) before the first push. Looked up 2026-12-03.

## Container images (local development only)

| Image | Tag | Why this tag |
|---|---|---|
| postgres | 17.12-alpine | Same version as the RDS instance |
| nginx | 1.30.8-alpine | Current stable branch |
| python | 3.12.16-slim | Matches the instance runtime major.minor |
| ghcr.io/astral-sh/uv | 0.13.12 | Same uv as local |
| victoriametrics/victoria-metrics | v1.157.0 | load graph (verify/metrics), receives k6 remote-write |
| grafana/grafana | 13.3.2 | load graph dashboard (verify/metrics) |

## AMI

| Image | ID (eu-north-1) | Name | Looked up |
|---|---|---|---|
| Amazon Linux 2023, arm64 | `ami-0f806607306c019ac` | `al2023-ami-2023.12.20261127.0-kernel-6.18-arm64` (owner: Amazon) | 2026-12-03 |

Found through the public SSM parameter `/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-arm64`, then
pinned literally (step 5). AMI IDs are per region: moving regions means looking it up again. AL2023 also locks its
package repositories to the AMI's release, so `dnf install` on boot is reproducible too.

## Managed services

| Service | Version | Looked up |
|---|---|---|
| RDS PostgreSQL | 17.12 on `db.t4g.micro`, gp3 (eu-north-1) | 2026-12-03 |

## Runtime on the instances

Amazon Linux 2023 packages `nginx` and `python3.12`, installed by `app/deploy/install.sh` from the AL2023 repos (locked
to the AMI's release version). Confirmed at first boot (step 5): `python3.12-3.12.16-2.amzn2023.0.1.aarch64`, and nginx
installs and passes `nginx -t`.

## Local machine

mise 2026.12.0 provides terraform, k6, tflint and uv (and pulumi until step 15) at the versions above. Also installed: tofu 1.12.5 (CI
pins 1.13.11), aws-cli 2.34.32, gh 2.66.1, docker 27.3.1 (compose v2.30.3). pre-commit and its gitleaks run through
`uvx`.
