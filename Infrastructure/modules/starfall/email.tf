# The daily email of new feedback to the admins (Server/app/digest.py). The sender's domain (the part of var.domain
# after the first dot, or var.mail_from's) must already be a verified SES identity in this account.
locals {
  mail_from = var.mail_from != "" ? var.mail_from : "starfall@${join(".", slice(split(".", var.domain), 1, length(split(".", var.domain))))}"
}

# In the SES sandbox an address gets mail only once verified: SES emails the owner a link to click. Other admins:
# Docs/aws-setup.md, "The daily feedback email".
resource "aws_sesv2_email_identity" "owner" {
  email_identity = var.owner_email
}

resource "aws_iam_role_policy" "email" {
  name = "email"
  role = aws_iam_role.lambda.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect    = "Allow"
        Action    = "ses:SendEmail"
        Resource  = "arn:aws:ses:${data.aws_region.here.region}:${data.aws_caller_identity.me.account_id}:identity/*"
        Condition = { StringEquals = { "ses:FromAddress" = local.mail_from } }
      },
      {
        Effect   = "Allow"
        Action   = "ses:GetEmailIdentity"
        Resource = "arn:aws:ses:${data.aws_region.here.region}:${data.aws_caller_identity.me.account_id}:identity/*"
      },
      { Effect = "Allow", Action = "ses:GetAccount", Resource = "*" },
    ]
  })
}

resource "aws_scheduler_schedule" "feedback" {
  name                = "${local.name}-feedback-digest"
  group_name          = aws_scheduler_schedule_group.deadlines.name
  description         = "Once a day: email the admins the new feedback"
  schedule_expression = "cron(0 13 * * ? *)" # 13:00 UTC: 7 or 8 AM US Central
  flexible_time_window { mode = "OFF" }
  target {
    arn      = aws_lambda_function.api.arn
    role_arn = aws_iam_role.scheduler.arn
    input    = jsonencode({ starfall = "feedback_digest" })
    retry_policy { maximum_retry_attempts = 2 }
  }
}
