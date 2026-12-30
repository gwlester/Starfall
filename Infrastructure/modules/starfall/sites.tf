# The two sites (../site). "live" is what everybody uses; "test" gets every release first, at CloudFront's own address, with its own data. It
# sends no email, sells nothing, and changes no accounts.
locals {
  sites = {
    live = { name = local.name, domain = var.domain, former = var.former_domains, certificate = one(aws_acm_certificate_validation.site[*].certificate_arn), site_url = local.site_url, mail_from = local.mail_from,
    billing_mode = var.billing_mode, subscriptions = var.subscriptions, billing = var.billing }
    test = { name = "${local.name}-test", domain = "", former = [], certificate = null, site_url = "", mail_from = "",
    billing_mode = "PAY_PER_REQUEST", subscriptions = "soon", billing = null }
  }
}

module "site" {
  source          = "../site"
  for_each        = local.sites
  stage           = each.key
  name            = each.value.name
  domain          = each.value.domain
  former_domains  = each.value.former
  redirect_former = var.redirect_former
  certificate     = each.value.certificate
  site_url        = each.value.site_url
  mail_from       = each.value.mail_from
  billing_mode    = each.value.billing_mode
  subscriptions   = each.value.subscriptions
  billing         = each.value.billing
  table_capacity  = var.table_capacity
  lambda_memory   = var.lambda_memory
  log_days        = var.log_days
  packages        = var.packages
  origin_secret   = random_password.origin.result
  bucket          = { address = aws_s3_bucket.site.bucket_regional_domain_name, access = aws_cloudfront_origin_access_control.site.id }
  cognito         = { pool_id = aws_cognito_user_pool.main.id, pool_arn = aws_cognito_user_pool.main.arn, client_id = aws_cognito_user_pool_client.web.id, domain = local.login_domain }
}

# There was one site once; it is the live one.
moved {
  from = aws_cloudwatch_log_group.api
  to   = module.site["live"].aws_cloudwatch_log_group.api
}
moved {
  from = aws_iam_role.lambda
  to   = module.site["live"].aws_iam_role.lambda
}
moved {
  from = aws_iam_role_policy.lambda
  to   = module.site["live"].aws_iam_role_policy.lambda
}
moved {
  from = aws_lambda_function.api
  to   = module.site["live"].aws_lambda_function.api
}
moved {
  from = aws_lambda_function_url.api
  to   = module.site["live"].aws_lambda_function_url.api
}
moved {
  from = aws_lambda_permission.url
  to   = module.site["live"].aws_lambda_permission.url
}
moved {
  from = aws_lambda_permission.url_invoke
  to   = module.site["live"].aws_lambda_permission.url_invoke
}
moved {
  from = aws_lambda_event_source_mapping.ttl
  to   = module.site["live"].aws_lambda_event_source_mapping.ttl
}
moved {
  from = aws_scheduler_schedule_group.deadlines
  to   = module.site["live"].aws_scheduler_schedule_group.deadlines
}
moved {
  from = aws_iam_role.scheduler
  to   = module.site["live"].aws_iam_role.scheduler
}
moved {
  from = aws_iam_role_policy.scheduler
  to   = module.site["live"].aws_iam_role_policy.scheduler
}
moved {
  from = aws_dynamodb_table.main
  to   = module.site["live"].aws_dynamodb_table.main
}
moved {
  from = aws_scheduler_schedule.subscription_reminders
  to   = module.site["live"].aws_scheduler_schedule.subscription_reminders
}
moved {
  from = aws_cloudfront_function.spa
  to   = module.site["live"].aws_cloudfront_function.spa
}
moved {
  from = aws_cloudfront_distribution.site
  to   = module.site["live"].aws_cloudfront_distribution.site
}
moved {
  from = aws_iam_role_policy.email
  to   = module.site["live"].aws_iam_role_policy.email[0]
}
moved {
  from = aws_scheduler_schedule.feedback
  to   = module.site["live"].aws_scheduler_schedule.feedback[0]
}
