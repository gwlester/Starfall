# Once per AWS account: the S3 bucket that keeps Terraform's state for envs/prod (Docs/aws-setup.md, step 4).
# Its own state stays on your computer (bootstrap/terraform.tfstate, gitignored): it is only this bucket.
terraform {
  required_version = ">= 1.10"
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 6.0" }
    random = { source = "hashicorp/random", version = "~> 3.6" }
  }
}

variable "region" {
  type    = string
  default = "us-east-1"
}
variable "profile" {
  description = "The AWS CLI profile to use (aws login --profile <name>; default for plain aws login)."
  type        = string
}

provider "aws" {
  region  = var.region
  profile = var.profile
  default_tags { tags = { app = "starfall" } }
}

resource "random_id" "suffix" { byte_length = 4 }

resource "aws_s3_bucket" "state" {
  bucket = "starfall-tfstate-${random_id.suffix.hex}"
  lifecycle { prevent_destroy = true }
}

resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "state" {
  bucket = aws_s3_bucket.state.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}

resource "aws_s3_bucket_public_access_block" "state" {
  bucket                  = aws_s3_bucket.state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "state" {
  bucket = aws_s3_bucket.state.id
  rule {
    id     = "old-versions"
    status = "Enabled"
    filter {}
    noncurrent_version_expiration { noncurrent_days = 90 }
  }
}

output "state_bucket" {
  description = "Put this in envs/prod/backend.hcl as bucket."
  value       = aws_s3_bucket.state.bucket
}
