# Once a day: a message from the admins 45 and 15 days before a subscription renews by itself; if it does not, 30, 15 and 7 days before it is
# up and on the day (Server/app/plans.py, remind_subscribers).
resource "aws_scheduler_schedule" "subscription_reminders" {
  name                = "${local.name}-subscription-reminders"
  group_name          = aws_scheduler_schedule_group.deadlines.name
  description         = "Once a day: tell players whose subscription is up soon"
  schedule_expression = "cron(30 12 * * ? *)" # 12:30 UTC: 6:30 or 7:30 AM US Central
  flexible_time_window { mode = "OFF" }
  target {
    arn      = aws_lambda_function.api.arn
    role_arn = aws_iam_role.scheduler.arn
    input    = jsonencode({ starfall = "subscription_reminders" })
    retry_policy { maximum_retry_attempts = 2 }
  }
}
