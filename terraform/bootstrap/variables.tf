variable "region" {
  description = "The account's only allowed region (ADR-0002)."
  type        = string
  default     = "eu-north-1"
}

variable "github_oidc_subject_prefix" {
  description = <<-EOT
    Start of the `sub` claim in this repository's GitHub OIDC tokens. The repository uses GitHub's
    immutable subject format, repo:<owner>@<owner-id>/<repo>@<repo-id>, so a renamed or re-created
    owner/repository can never match. Read it with:
    gh api repos/<owner>/<repo>/actions/oidc/customization/sub --jq .sub_claim_prefix
  EOT
  type        = string
  default     = "repo:captainmo1@96528303/pulumi-to-terraform-migration@1481345529"

  validation {
    condition     = can(regex("^repo:[^@/]+@[0-9]+/[^@/]+@[0-9]+$", var.github_oidc_subject_prefix))
    error_message = "Expected the immutable form repo:<owner>@<owner-id>/<repo>@<repo-id>."
  }
}

variable "state_bucket_name" {
  description = "Globally unique; a random suffix instead of the account ID keeps the account out of every backend block."
  type        = string
  default     = "p2tf-tfstate-1b265f-eun1"
}

variable "db_secret_name" {
  description = "The database connection secret the plan role may read (ADR-0006). Secrets Manager appends a random suffix to the ARN."
  type        = string
  default     = "db-connection-5b0962e"
}

variable "layers" {
  description = "One state key per layer: <layer>/terraform.tfstate."
  type        = list(string)
  default     = ["bootstrap", "network", "data", "compute"]
}
