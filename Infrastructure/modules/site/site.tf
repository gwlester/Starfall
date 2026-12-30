# One address: the pages from the bucket, housekeeping at /api/ and the game engine at /engine/.

# Which file each address gets: spa.js.
locals {
  addresses = jsondecode(file("${path.module}/../../../Client/src/lib/addresses.json"))
}
resource "aws_cloudfront_function" "spa" {
  name    = "${var.name}-spa"
  runtime = "cloudfront-js-2.0"
  publish = true
  code = templatefile("${path.module}/spa.js", {
    folder = var.stage
    app    = jsonencode(local.addresses.app)
    guides = jsonencode(local.addresses.guides)
    former = jsonencode(var.redirect_former ? var.former_domains : [])
    domain = var.domain
  })
}

data "aws_cloudfront_cache_policy" "optimized" { name = "Managed-CachingOptimized" }
data "aws_cloudfront_cache_policy" "disabled" { name = "Managed-CachingDisabled" }
data "aws_cloudfront_response_headers_policy" "security" { name = "Managed-SecurityHeadersPolicy" }

# The test site has the live site's very pages, so its answers say that search engines must leave them out. The rest is as in the managed policy.
resource "aws_cloudfront_response_headers_policy" "hidden" {
  count = var.stage == "live" ? 0 : 1
  name  = "${var.name}-hidden"
  custom_headers_config {
    items {
      header   = "X-Robots-Tag"
      value    = "noindex"
      override = true
    }
  }
  security_headers_config {
    content_type_options { override = true }
    frame_options {
      frame_option = "SAMEORIGIN"
      override     = false
    }
    referrer_policy {
      referrer_policy = "strict-origin-when-cross-origin"
      override        = false
    }
    strict_transport_security {
      access_control_max_age_sec = 31536000
      override                   = false
    }
    xss_protection {
      protection = true
      mode_block = true
      override   = false
    }
  }
}

# The API gets the browser's headers (Authorization, X-Background...) but not its Host, and CloudFront's own
# (CloudFront-Viewer-Address: the guest limit's address).
data "aws_cloudfront_origin_request_policy" "api" { name = "Managed-AllViewerExceptHostHeader" }

resource "aws_cloudfront_distribution" "site" {
  enabled         = true
  is_ipv6_enabled = true
  http_version    = "http2and3"
  price_class     = "PriceClass_100"
  aliases         = var.certificate == null ? [] : concat([var.domain], var.former_domains)
  comment         = var.stage == "live" ? "Sun Barons" : "Sun Barons, ${var.stage}"

  origin {
    origin_id                = "site"
    domain_name              = var.bucket.address
    origin_access_control_id = var.bucket.access
  }

  origin {
    origin_id   = "api"
    domain_name = replace(replace(aws_lambda_function_url.api.function_url, "https://", ""), "/", "")
    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "https-only"
      origin_ssl_protocols   = ["TLSv1.2"]
      origin_read_timeout    = 30
    }
    custom_header {
      name  = "X-Origin-Verify"
      value = var.origin_secret
    }
  }

  # The game engine: the page plays with it directly. Every call needs a pass signed by housekeeping.
  origin {
    origin_id   = "engine"
    domain_name = nonsensitive(replace(data.aws_ssm_parameter.engine_url.value, "https://", ""))
    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "https-only"
      origin_ssl_protocols   = ["TLSv1.2"]
      origin_read_timeout    = 60
    }
  }

  default_cache_behavior {
    target_origin_id           = "site"
    viewer_protocol_policy     = "redirect-to-https"
    allowed_methods            = ["GET", "HEAD"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = data.aws_cloudfront_cache_policy.optimized.id
    response_headers_policy_id = var.stage == "live" ? data.aws_cloudfront_response_headers_policy.security.id : aws_cloudfront_response_headers_policy.hidden[0].id
    function_association {
      event_type   = "viewer-request"
      function_arn = aws_cloudfront_function.spa.arn
    }
  }

  ordered_cache_behavior {
    path_pattern               = "/api/*"
    target_origin_id           = "api"
    viewer_protocol_policy     = "https-only"
    allowed_methods            = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = data.aws_cloudfront_cache_policy.disabled.id
    origin_request_policy_id   = data.aws_cloudfront_origin_request_policy.api.id
    response_headers_policy_id = data.aws_cloudfront_response_headers_policy.security.id
  }

  ordered_cache_behavior {
    path_pattern               = "/engine/*"
    target_origin_id           = "engine"
    viewer_protocol_policy     = "https-only"
    allowed_methods            = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = data.aws_cloudfront_cache_policy.disabled.id
    origin_request_policy_id   = data.aws_cloudfront_origin_request_policy.api.id
    response_headers_policy_id = data.aws_cloudfront_response_headers_policy.security.id
  }

  restrictions {
    geo_restriction { restriction_type = "none" }
  }

  viewer_certificate {
    cloudfront_default_certificate = var.certificate == null
    acm_certificate_arn            = var.certificate
    ssl_support_method             = var.certificate == null ? null : "sni-only"
    minimum_protocol_version       = var.certificate == null ? null : "TLSv1.2_2021"
  }

  depends_on = [aws_lambda_permission.url, aws_lambda_permission.url_invoke] # (a new address must answer before it is used)
}
