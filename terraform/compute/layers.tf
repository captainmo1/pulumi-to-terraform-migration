# The layers below this one, read from their state.

data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = "p2tf-tfstate-1b265f-eun1"
    key    = "network/terraform.tfstate"
    region = "eu-north-1"
  }
}

data "terraform_remote_state" "data" {
  backend = "s3"
  config = {
    bucket = "p2tf-tfstate-1b265f-eun1"
    key    = "data/terraform.tfstate"
    region = "eu-north-1"
  }
}

locals {
  network = data.terraform_remote_state.network.outputs
  data    = data.terraform_remote_state.data.outputs
}
