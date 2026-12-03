variable "region" {
  description = "The account's only allowed region (ADR-0002)."
  type        = string
  default     = "eu-north-1"
}

variable "github_repository" {
  description = "owner/name of the repository whose workflows may assume the CI roles."
  type        = string
  default     = "captainmo1/pulumi-to-terraform-migration"
}

variable "state_bucket_name" {
  description = "Globally unique; a random suffix instead of the account ID keeps the account out of every backend block."
  type        = string
  default     = "p2tf-tfstate-1b265f-eun1"
}

variable "layers" {
  description = "One state key per layer: <layer>/terraform.tfstate."
  type        = list(string)
  default     = ["bootstrap", "network", "data", "compute"]
}
