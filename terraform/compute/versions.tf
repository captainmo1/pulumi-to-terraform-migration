terraform {
  # A range, not an exact pin: OpenTofu checks this against its own version (1.13.x) and must pass
  # too. The exact CLI versions are pinned in mise.toml and CI (docs/versions.md).
  required_version = ">= 1.11.0"

  required_providers {
    aws = {
      source = "hashicorp/aws"
      # The upstream release pulumi-aws 7.53.0 is built on (docs/versions.md): imports compare
      # like with like.
      version = "= 6.71.0"
    }
  }
}
