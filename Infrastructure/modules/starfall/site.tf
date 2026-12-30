# What both sites share: the certificate and the bucket with the built client (scripts/release.py: live/, test/ and before/, and the
# files that never change in _app/immutable/). The certificate (for <domain> and auth.<domain>) is checked by DNS records added at GoDaddy.

resource "aws_acm_certificate" "site" {
  provider                  = aws.us_east_1 # CloudFront and Cognito's custom domain need it there
  domain_name               = var.domain
  subject_alternative_names = concat([local.auth_domain], var.former_domains)
  validation_method         = "DNS"
  lifecycle { create_before_destroy = true }
}

resource "aws_acm_certificate_validation" "site" {
  count                   = var.certificate_ready ? 1 : 0
  provider                = aws.us_east_1
  certificate_arn         = aws_acm_certificate.site.arn
  validation_record_fqdns = [for o in aws_acm_certificate.site.domain_validation_options : o.resource_record_name]
}

resource "aws_s3_bucket" "site" {
  bucket_prefix = "${local.name}-site-"
  force_destroy = true # only the built client: scripts/release.py puts it back
}

resource "aws_s3_bucket_public_access_block" "site" {
  bucket                  = aws_s3_bucket.site.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_cloudfront_origin_access_control" "site" {
  name                              = "${local.name}-site"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_s3_bucket_policy" "site" {
  bucket = aws_s3_bucket.site.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow", Principal = { Service = "cloudfront.amazonaws.com" }, Action = "s3:GetObject"
      Resource  = "${aws_s3_bucket.site.arn}/*"
      Condition = { StringEquals = { "AWS:SourceArn" = [for s in module.site : s.distribution_arn] } }
    }]
  })
}

resource "random_password" "origin" {
  length  = 40
  special = false
}

resource "aws_ssm_parameter" "origin_secret" {
  name  = "/${local.name}/origin-secret"
  type  = "SecureString"
  value = random_password.origin.result
}
