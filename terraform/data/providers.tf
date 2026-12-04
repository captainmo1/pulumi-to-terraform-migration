provider "aws" {
  region = "eu-north-1"

  # Must equal the Pulumi tag transform (pulumi/*/tagging.py, tag v0-legacy) exactly, or adopting a resource
  # shows a tag diff. Same block in every layer.
  default_tags {
    tags = {
      Project     = "write-counter"
      Environment = "prod"
      Repository  = "pulumi-to-terraform-migration"
    }
  }
}
