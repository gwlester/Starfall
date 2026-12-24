# The one Lambda function (Server/aws/handlers.py): the API behind CloudFront, the games' deadline jobs, the daily feedback email, the
# daily subscription reminders, and the
# follow-up work for TTL deletions from the table's stream.

resource "random_password" "origin" {
  length  = 40
  special = false
}

resource "aws_ssm_parameter" "origin_secret" {
  name  = "/${local.name}/origin-secret"
  type  = "SecureString"
  value = random_password.origin.result
}

resource "aws_cloudwatch_log_group" "api" {
  name              = "/aws/lambda/${local.name}"
  retention_in_days = var.log_days
}

resource "aws_iam_role" "lambda" {
  name = "${local.name}-lambda"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "lambda.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy" "lambda" {
  name = "starfall"
  role = aws_iam_role.lambda.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = "${aws_cloudwatch_log_group.api.arn}:*" },
      {
        Effect = "Allow"
        Action = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:DeleteItem", "dynamodb:Query",
        "dynamodb:BatchWriteItem", "dynamodb:ConditionCheckItem", "dynamodb:DescribeTable"]
        Resource = [aws_dynamodb_table.main.arn, "${aws_dynamodb_table.main.arn}/index/*"]
      },
      {
        Effect   = "Allow"
        Action   = ["dynamodb:DescribeStream", "dynamodb:GetRecords", "dynamodb:GetShardIterator", "dynamodb:ListStreams"]
        Resource = aws_dynamodb_table.main.stream_arn
      },
      {
        Effect   = "Allow"
        Action   = ["scheduler:CreateSchedule", "scheduler:DeleteSchedule", "scheduler:GetSchedule"]
        Resource = "arn:aws:scheduler:${data.aws_region.here.region}:${data.aws_caller_identity.me.account_id}:schedule/${aws_scheduler_schedule_group.deadlines.name}/*"
      },
      { Effect = "Allow", Action = "iam:PassRole", Resource = aws_iam_role.scheduler.arn },
      {
        Effect   = "Allow"
        Action   = ["cognito-idp:AdminDeleteUser", "cognito-idp:AdminResetUserPassword"]
        Resource = aws_cognito_user_pool.main.arn
      },
    ]
  })
}

resource "aws_lambda_function" "api" {
  function_name    = local.name
  role             = aws_iam_role.lambda.arn
  runtime          = "python3.14"
  architectures    = ["arm64"]
  handler          = "aws.handlers.handler"
  filename         = var.lambda_zip
  source_code_hash = filebase64sha256(var.lambda_zip)
  memory_size      = var.lambda_memory
  timeout          = 30
  logging_config {
    log_format = "Text"
    log_group  = aws_cloudwatch_log_group.api.name
  }
  environment {
    variables = {
      STARFALL_TABLE     = aws_dynamodb_table.main.name
      SCHEDULER_GROUP    = aws_scheduler_schedule_group.deadlines.name
      SCHEDULER_ROLE_ARN = aws_iam_role.scheduler.arn
      COGNITO_POOL_ID    = aws_cognito_user_pool.main.id
      COGNITO_CLIENT_ID  = aws_cognito_user_pool_client.web.id
      COGNITO_DOMAIN     = local.login_domain
      SUBSCRIPTIONS      = var.subscriptions
      BILLING            = var.billing == null ? "" : jsonencode(var.billing)
      ORIGIN_SECRET      = random_password.origin.result
      MAIL_FROM          = local.mail_from
      SITE_URL           = "https://${var.domain}"
    }
  }
}

# Public URL, but the code refuses any request without CloudFront's secret header.
resource "aws_lambda_function_url" "api" {
  function_name      = aws_lambda_function.api.function_name
  authorization_type = "NONE"
}

resource "aws_lambda_permission" "url" {
  statement_id           = "public-url"
  action                 = "lambda:InvokeFunctionUrl"
  function_name          = aws_lambda_function.api.function_name
  principal              = "*"
  function_url_auth_type = "NONE"
}

# AWS also wants InvokeFunction for a public URL; this one is good only for calls through the URL, so nobody can
# send the function a fake deadline or stream event.
resource "aws_lambda_permission" "url_invoke" {
  statement_id             = "public-url-invoke"
  action                   = "lambda:InvokeFunction"
  function_name            = aws_lambda_function.api.function_name
  principal                = "*"
  invoked_via_function_url = true
}

# TTL deletions only (DynamoDB itself removing an item); other changes never wake the function.
resource "aws_lambda_event_source_mapping" "ttl" {
  event_source_arn  = aws_dynamodb_table.main.stream_arn
  function_name     = aws_lambda_function.api.arn
  starting_position = "LATEST"
  batch_size        = 25
  filter_criteria {
    filter {
      pattern = jsonencode({ eventName = ["REMOVE"], userIdentity = { type = ["Service"], principalId = ["dynamodb.amazonaws.com"] } })
    }
  }
}

# Each running game with a time limit has one one-off job here (app/cloud.py Timers).
resource "aws_scheduler_schedule_group" "deadlines" {
  name = local.name
}

resource "aws_iam_role" "scheduler" {
  name = "${local.name}-scheduler"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow", Principal = { Service = "scheduler.amazonaws.com" }, Action = "sts:AssumeRole"
      Condition = { StringEquals = { "aws:SourceAccount" = data.aws_caller_identity.me.account_id } }
    }]
  })
}

resource "aws_iam_role_policy" "scheduler" {
  name = "invoke"
  role = aws_iam_role.scheduler.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "lambda:InvokeFunction", Resource = aws_lambda_function.api.arn }]
  })
}
