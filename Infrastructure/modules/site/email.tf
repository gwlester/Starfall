# The daily email of new feedback to the admins (Server/app/digest.py): only from the live site.
resource "aws_iam_role_policy" "email" {
  count = var.mail_from != "" ? 1 : 0
  name  = "email"
  role  = aws_iam_role.lambda.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect    = "Allow"
        Action    = "ses:SendEmail"
        Resource  = "arn:aws:ses:${local.region}:${local.account}:identity/*"
        Condition = { StringEquals = { "ses:FromAddress" = var.mail_from } }
      },
      {
        Effect   = "Allow"
        Action   = "ses:GetEmailIdentity"
        Resource = "arn:aws:ses:${local.region}:${local.account}:identity/*"
      },
      { Effect = "Allow", Action = "ses:GetAccount", Resource = "*" },
    ]
  })
}

resource "aws_scheduler_schedule" "feedback" {
  count               = var.mail_from != "" ? 1 : 0
  name                = "${var.name}-feedback-digest"
  group_name          = aws_scheduler_schedule_group.deadlines.name
  description         = "Once a day: email the admins the new feedback"
  schedule_expression = "cron(0 13 * * ? *)" # 13:00 UTC: 7 or 8 AM US Central
  flexible_time_window { mode = "OFF" }
  target {
    arn      = aws_lambda_alias.api.arn
    role_arn = aws_iam_role.scheduler.arn
    input    = jsonencode({ starfall = "feedback_digest" })
    retry_policy { maximum_retry_attempts = 2 }
  }
}
