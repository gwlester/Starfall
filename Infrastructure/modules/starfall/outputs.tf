output "certificate_dns" {
  description = "Stage 1: add these CNAME records at GoDaddy (name -> value), then set certificate_ready = true."
  value       = { for o in aws_acm_certificate.site.domain_validation_options : o.resource_record_name => o.resource_record_value }
}

output "site_dns" {
  description = "Stage 2: at GoDaddy, a CNAME from <domain> to this; then set site_dns_ready = true."
  value       = aws_cloudfront_distribution.site.domain_name
}

output "auth_dns" {
  description = "Stage 3: at GoDaddy, a CNAME from auth.<domain> to this."
  value       = var.site_dns_ready ? aws_cognito_user_pool_domain.custom[0].cloudfront_distribution : "(stage 3)"
}

output "site_bucket" {
  description = "Where scripts/upload_client.sh puts the built client."
  value       = aws_s3_bucket.site.bucket
}

output "distribution_id" {
  value = aws_cloudfront_distribution.site.id
}

output "login_domain" {
  value = local.login_domain
}

output "function_url" {
  description = "Refuses anything without CloudFront's header (a quick check that it is not open)."
  value       = aws_lambda_function_url.api.function_url
}

output "table" {
  value = aws_dynamodb_table.main.name
}

output "user_pool_id" {
  value = aws_cognito_user_pool.main.id
}

output "google_redirect_uri" {
  description = "For the Google and Facebook app registrations: the sign-in pages' redirect address."
  value       = "https://${local.login_domain}/oauth2/idpresponse"
}
