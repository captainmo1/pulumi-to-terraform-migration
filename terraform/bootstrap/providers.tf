provider "aws" {
  region = var.region

  # Must equal the Pulumi tag transform (pulumi/*/tagging.py, tag v0-legacy) exactly, or adopting a resource
  # shows a tag diff. No "ManagedBy" tag on purpose: it would change during the migration.
  default_tags {
    tags = {
      Project     = "write-counter"
      Environment = "prod"
      Repository  = "pulumi-to-terraform-migration"
    }
  }
}
