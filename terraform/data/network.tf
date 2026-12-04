# The network layer's outputs (terraform/network), read from its state.
data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = "p2tf-tfstate-1b265f-eun1"
    key    = "network/terraform.tfstate"
    region = "eu-north-1"
  }
}
