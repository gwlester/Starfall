# Housekeeping (Server/aws/handlers.py): the API behind CloudFront, the games' deadline jobs, the daily feedback email, the
# daily subscription reminders, and the
# follow-up work for TTL deletions from the table's stream.

resource "aws_cloudwatch_log_group" "api" {
  name              = "/aws/lambda/${var.name}"
  retention_in_days = var.log_days
}

resource "aws_iam_role" "lambda" {
  name = "${var.name}-lambda"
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
    Statement = concat([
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
        Resource = "arn:aws:scheduler:${local.region}:${local.account}:schedule/${aws_scheduler_schedule_group.deadlines.name}/*"
      },
      { Effect = "Allow", Action = "iam:PassRole", Resource = aws_iam_role.scheduler.arn },
      # itself: a call that was not meant for one version goes to the one in use
      { Effect = "Allow", Action = "lambda:InvokeFunction", Resource = "${local.functions}:${var.name}:live" },
      ], var.stage != "live" ? [] : [
      # Accounts belong to the live site; the test site shares the sign-in but may change nobody.
      {
        Effect   = "Allow"
        Action   = ["cognito-idp:AdminDeleteUser", "cognito-idp:AdminResetUserPassword"]
        Resource = var.cognito.pool_arn
      },
    ])
  })
}

resource "aws_lambda_function" "api" {
  function_name = var.name
  role          = aws_iam_role.lambda.arn
  runtime       = "python3.14"
  architectures = ["arm64"]
  handler       = "aws.handlers.handler"
  filename      = var.packages.housekeeping
  memory_size   = var.lambda_memory
  timeout       = 30
  logging_config {
    log_format = "Text"
    log_group  = aws_cloudwatch_log_group.api.name
  }
  environment {
    variables = {
      STARFALL_TABLE     = aws_dynamodb_table.main.name
      SCHEDULER_GROUP    = aws_scheduler_schedule_group.deadlines.name
      SCHEDULER_ROLE_ARN = aws_iam_role.scheduler.arn
      COGNITO_POOL_ID    = var.cognito.pool_id
      COGNITO_CLIENT_ID  = var.cognito.client_id
      COGNITO_DOMAIN     = var.cognito.domain
      SUBSCRIPTIONS      = var.subscriptions
      BILLING            = var.billing == null ? "" : jsonencode(var.billing)
      ORIGIN_SECRET      = var.origin_secret
      MAIL_FROM          = var.mail_from
      SITE_URL           = var.site_url
      STAGE              = var.stage
      IN_USE_ARN         = "${local.functions}:${var.name}:live" # what timers call
      ENGINE_URL         = data.aws_ssm_parameter.engine_url.value
      ENGINE_KEY         = data.aws_ssm_parameter.engine_key.value
    }
  }
  lifecycle { ignore_changes = [filename, source_code_hash] } # scripts/release.py puts in the code
}

# The version in use. scripts/release.py moves it: that is how a new version goes live, and how the site goes back.
resource "aws_lambda_alias" "api" {
  name             = "live"
  function_name    = aws_lambda_function.api.function_name
  function_version = "$LATEST"
  lifecycle { ignore_changes = [function_version, description] }
}

# Public URL, but the code refuses any request without CloudFront's secret header.
resource "aws_lambda_function_url" "api" {
  function_name      = aws_lambda_function.api.function_name
  qualifier          = aws_lambda_alias.api.name
  authorization_type = "NONE"
  lifecycle { create_before_destroy = true }
}

resource "aws_lambda_permission" "url" {
  statement_id           = "public-url"
  action                 = "lambda:InvokeFunctionUrl"
  function_name          = aws_lambda_function.api.function_name
  qualifier              = aws_lambda_alias.api.name
  principal              = "*"
  function_url_auth_type = "NONE"
  lifecycle { create_before_destroy = true }
}

# AWS also wants InvokeFunction for a public URL; this one is good only for calls through the URL, so nobody can
# send the function a fake deadline or stream event.
resource "aws_lambda_permission" "url_invoke" {
  statement_id             = "public-url-invoke"
  action                   = "lambda:InvokeFunction"
  function_name            = aws_lambda_function.api.function_name
  qualifier                = aws_lambda_alias.api.name
  principal                = "*"
  invoked_via_function_url = true
  lifecycle { create_before_destroy = true }
}

# TTL deletions only (DynamoDB itself removing an item); other changes never wake the function.
resource "aws_lambda_event_source_mapping" "ttl" {
  event_source_arn  = aws_dynamodb_table.main.stream_arn
  function_name     = aws_lambda_alias.api.arn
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
  name = var.name
}

resource "aws_iam_role" "scheduler" {
  name = "${var.name}-scheduler"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow", Principal = { Service = "scheduler.amazonaws.com" }, Action = "sts:AssumeRole"
      Condition = { StringEquals = { "aws:SourceAccount" = local.account } }
    }]
  })
}

resource "aws_iam_role_policy" "scheduler" {
  name = "invoke"
  role = aws_iam_role.scheduler.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "lambda:InvokeFunction", Resource = [aws_lambda_function.api.arn, aws_lambda_alias.api.arn] }]
  })
}
