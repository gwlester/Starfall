variable "stage" {
  description = "live or test."
  type        = string
}
variable "name" {
  description = "Prefix for every resource's name."
  type        = string
}
variable "domain" {
  description = "Its address, if it has one of its own (with `certificate`); else CloudFront's."
  type        = string
  default     = ""
}
variable "redirect_former" {
  description = "Send people from the former addresses to <domain> for good (301). Only when <domain> works: until then all of them show the site."
  type        = bool
  default     = false
}
variable "former_domains" {
  description = "Addresses it had before: they send people on to `domain`."
  type        = list(string)
  default     = []
}
variable "certificate" {
  type    = string
  default = null
}
variable "site_url" {
  description = "For the links in emails."
  type        = string
  default     = ""
}
variable "mail_from" {
  description = "Empty: it sends no email."
  type        = string
  default     = ""
}
variable "cognito" { type = object({ pool_id = string, pool_arn = string, client_id = string, domain = string }) }
variable "bucket" { type = object({ address = string, access = string }) }
variable "origin_secret" {
  type      = string
  sensitive = true
}
variable "packages" {
  description = "Only for the first time: later, scripts/release.py puts in the code."
  type        = object({ housekeeping = string, plugin = string })
}
variable "billing_mode" { type = string }
variable "table_capacity" { type = number }
variable "lambda_memory" { type = number }
variable "log_days" { type = number }
variable "subscriptions" { type = string }
variable "billing" { type = object({ url = string, store = string, product = string, price = string }) }
