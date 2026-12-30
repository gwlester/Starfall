variable "name" {
  description = "Prefix for every resource's name."
  type        = string
  default     = "starfall"
}

variable "domain" {
  description = "The site's address, e.g. starfall.example.com. Sign-in pages go at auth.<domain>."
  type        = string
}

variable "redirect_former" {
  description = "Send people from the former addresses to <domain> for good (301). Only when <domain> works: until then all of them show the site."
  type        = bool
  default     = false
}
variable "former_domains" {
  description = "Addresses the site had before; each goes on pointing at CloudFront. See redirect_former."
  type        = list(string)
  default     = []
}

variable "owner_email" {
  description = "The owner's email: the first admin's Cognito account and the budget alarm. Set it in the gitignored terraform.tfvars only."
  type        = string
  sensitive   = true
}

variable "owner_username" {
  description = "The owner's Sun Barons user name (3-24 letters, digits . _ -)."
  type        = string
}

variable "mail_from" {
  description = "Sender of the daily feedback email; empty: starfall@ the domain above var.domain. Its domain must be verified in SES."
  type        = string
  default     = ""
}

variable "packages" {
  description = "The Lambda packages from scripts/release.py, for the first time only."
  type        = object({ housekeeping = string, plugin = string })
}

variable "test_address" {
  description = "The test site's address (output test_site), once it is known: people may sign in there."
  type        = string
  default     = ""
}

# The three stages of the first deploy (Docs/aws-setup.md): each waits for DNS records you add at GoDaddy.
variable "certificate_ready" {
  description = "Stage 2: true once the certificate check records are at GoDaddy (output certificate_dns)."
  type        = bool
  default     = false
}

variable "site_dns_ready" {
  description = "Stage 3: true once <domain> points at CloudFront at GoDaddy (output site_dns). Makes the auth.<domain> sign-in address and passkeys."
  type        = bool
  default     = false
}

variable "google_client_id" {
  description = "Google sign-in (OAuth client id); empty: off."
  type        = string
  default     = ""
}

variable "google_client_secret" {
  type      = string
  default   = ""
  sensitive = true
}

variable "facebook_app_id" {
  description = "Facebook sign-in (app id); empty: off."
  type        = string
  default     = ""
}

variable "facebook_app_secret" {
  type      = string
  default   = ""
  sensitive = true
}

variable "billing_mode" {
  description = "PROVISIONED (the always-free allowance; can throttle when busy) or PAY_PER_REQUEST (never throttles; a few cents a month at small use). Docs/dynamodb.md, Capacity."
  type        = string
  default     = "PROVISIONED"
  validation {
    condition     = contains(["PROVISIONED", "PAY_PER_REQUEST"], var.billing_mode)
    error_message = "PROVISIONED or PAY_PER_REQUEST."
  }
}

variable "table_capacity" {
  description = "DynamoDB provisioned read and write units, for the table and for its index each. The always-free allowance is 25 of each per account, shared with any other tables."
  type        = number
  default     = 5
}

variable "lambda_memory" {
  description = "Lambda memory in MB (more memory is also more CPU)."
  type        = number
  default     = 1024
}

variable "subscriptions" {
  description = "\"soon\": not on sale. \"test\": FastSpring's test store, only admins see the sale. \"live\": on sale."
  type        = string
  default     = "soon"
  validation {
    condition     = contains(["soon", "test", "live"], var.subscriptions)
    error_message = "subscriptions: soon, test or live."
  }
}

variable "billing" {
  description = "The sale (ToDo 7a), all public: the billing Lambda's claim URL, FastSpring's storefront, the product's path and its price in words."
  type        = object({ url = string, store = string, product = string, price = string })
  default     = null
}

variable "budget_usd" {
  description = "Monthly cost alarm, in US dollars (for the whole account)."
  type        = number
  default     = 10
}

variable "log_days" {
  description = "How long the Lambda's logs are kept (the privacy page says 30)."
  type        = number
  default     = 30
}
