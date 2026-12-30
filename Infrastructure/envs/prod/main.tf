# Sun Barons on AWS. Steps: Docs/aws-setup.md.
terraform {
  required_version = ">= 1.10"
  backend "s3" {
    key          = "starfall/prod.tfstate"
    use_lockfile = true # S3's own locking: no lock table
    encrypt      = true
    # bucket, region and profile come from backend.hcl (gitignored): terraform init -backend-config=backend.hcl
  }
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 6.0" }
    random = { source = "hashicorp/random", version = "~> 3.6" }
  }
}

variable "profile" {
  type    = string
  default = "default"
}
variable "region" {
  type    = string
  default = "us-east-1"
}
variable "domain" { type = string }
variable "former_domains" {
  type    = list(string)
  default = []
}
variable "redirect_former" {
  type    = bool
  default = false
}
variable "owner_email" {
  type      = string
  sensitive = true
}
variable "owner_username" { type = string }
variable "certificate_ready" {
  type    = bool
  default = false
}
variable "site_dns_ready" {
  type    = bool
  default = false
}
variable "google_client_id" {
  type    = string
  default = ""
}
variable "google_client_secret" {
  type      = string
  default   = ""
  sensitive = true
}
variable "facebook_app_id" {
  type    = string
  default = ""
}
variable "facebook_app_secret" {
  type      = string
  default   = ""
  sensitive = true
}
variable "billing_mode" {
  type    = string
  default = "PROVISIONED"
}
variable "subscriptions" {
  type    = string
  default = "soon"
}
variable "billing" {
  type    = object({ url = string, store = string, product = string, price = string })
  default = null
}
variable "test_address" {
  type    = string
  default = ""
}
variable "budget_usd" {
  type    = number
  default = 10
}

provider "aws" {
  region  = var.region
  profile = var.profile
  default_tags { tags = { app = "starfall" } }
}

provider "aws" {
  alias   = "us_east_1"
  region  = "us-east-1"
  profile = var.profile
  default_tags { tags = { app = "starfall" } }
}

module "starfall" {
  source    = "../../modules/starfall"
  providers = { aws = aws, aws.us_east_1 = aws.us_east_1 }

  domain               = var.domain
  former_domains       = var.former_domains
  redirect_former      = var.redirect_former
  owner_email          = var.owner_email
  owner_username       = var.owner_username
  test_address         = var.test_address
  packages             = { housekeeping = "${path.root}/../../build/housekeeping.zip", plugin = "${path.root}/../../build/plugin.zip" }
  certificate_ready    = var.certificate_ready
  site_dns_ready       = var.site_dns_ready
  google_client_id     = var.google_client_id
  google_client_secret = var.google_client_secret
  facebook_app_id      = var.facebook_app_id
  facebook_app_secret  = var.facebook_app_secret
  budget_usd           = var.budget_usd
  billing_mode         = var.billing_mode
  subscriptions        = var.subscriptions
  billing              = var.billing
}

output "certificate_dns" { value = module.starfall.certificate_dns }
output "site_dns" { value = module.starfall.site_dns }
output "auth_dns" { value = module.starfall.auth_dns }
output "site_bucket" { value = module.starfall.site_bucket }
output "distribution_id" { value = module.starfall.distribution_id }
output "login_domain" { value = module.starfall.login_domain }
output "function_url" { value = module.starfall.function_url }
output "table" { value = module.starfall.table }
output "user_pool_id" { value = module.starfall.user_pool_id }
output "google_redirect_uri" { value = module.starfall.google_redirect_uri }
output "test_site" { value = module.starfall.test_site }
output "test_distribution_id" { value = module.starfall.test_distribution_id }
output "test_table" { value = module.starfall.test_table }
