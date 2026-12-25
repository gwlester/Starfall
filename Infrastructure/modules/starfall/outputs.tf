output "certificate_dns" {
  description = "Stage 1: add these CNAME records at GoDaddy (name -> value), then set certificate_ready = true."
  value       = { for o in aws_acm_certificate.site.domain_validation_options : o.resource_record_name => o.resource_record_value }
}

output "site_dns" {
  description = "Stage 2: at GoDaddy, a CNAME from <domain> to this; then set site_dns_ready = true."
  value       = module.site["live"].address
}

output "auth_dns" {
  description = "Stage 3: at GoDaddy, a CNAME from auth.<domain> to this."
  value       = var.site_dns_ready ? aws_cognito_user_pool_domain.custom[0].cloudfront_distribution : "(stage 3)"
}

output "site_bucket" {
  description = "Where scripts/release.py puts the built client."
  value       = aws_s3_bucket.site.bucket
}

output "distribution_id" {
  value = module.site["live"].distribution_id
}

output "login_domain" {
  value = local.login_domain
}

output "function_url" {
  description = "Refuses anything without CloudFront's header (a quick check that it is not open)."
  value       = module.site["live"].function_url
}

output "table" {
  value = module.site["live"].table
}

output "user_pool_id" {
  value = aws_cognito_user_pool.main.id
}

output "google_redirect_uri" {
  description = "For the Google and Facebook app registrations: the sign-in pages' redirect address."
  value       = "https://${local.login_domain}/oauth2/idpresponse"
}

output "test_site" {
  description = "Where a release is tried out. Give this address to var.test_address, and <this>/api/engine to the test engine for its news."
  value       = "https://${module.site["test"].address}"
}

output "test_distribution_id" {
  value = module.site["test"].distribution_id
}

output "test_table" {
  value = module.site["test"].table
}
