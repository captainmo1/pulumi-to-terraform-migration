terraform {
  backend "s3" {
    bucket       = "p2tf-tfstate-1b265f-eun1"
    key          = "compute/terraform.tfstate"
    region       = "eu-north-1"
    encrypt      = true
    kms_key_id   = "alias/terraform-state"
    use_lockfile = true
  }
}
