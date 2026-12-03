# Added after the first apply: this layer creates the bucket its own state lives in, so it started
# with local state and was moved here with `terraform init -migrate-state` (ADR-0004).
terraform {
  backend "s3" {
    bucket       = "p2tf-tfstate-1b265f-eun1"
    key          = "bootstrap/terraform.tfstate"
    region       = "eu-north-1"
    encrypt      = true
    kms_key_id   = "alias/terraform-state"
    use_lockfile = true
  }
}
