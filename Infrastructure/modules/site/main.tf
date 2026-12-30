# One Sun Barons site: housekeeping with its table and timers, the game's plugin for the engine, and the address they are reached at. It is made
# twice: "live", and "test", where a release is tried out before it goes live. The two share the sign-in and the bucket, and no data.
terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}

data "aws_caller_identity" "me" {}
data "aws_region" "here" {}

locals {
  account   = data.aws_caller_identity.me.account_id
  region    = data.aws_region.here.region
  functions = "arn:aws:lambda:${local.region}:${local.account}:function"
}

# The game engine has its own repository and Terraform. It leaves its address and our key here.
data "aws_ssm_parameter" "engine_url" {
  name = "/kng-engine/${var.stage}/url"
}
data "aws_ssm_parameter" "engine_key" {
  name = "/kng-engine/${var.stage}/key/starfall"
}
