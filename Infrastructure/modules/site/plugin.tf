# Sun Barons' rules, maps and computer players (Plugin/) for the game engine, which calls this function. It keeps nothing: the engine sends the
# game along with every call. So it needs no table.
resource "aws_cloudwatch_log_group" "plugin" {
  name              = "/aws/lambda/${var.name}-plugin"
  retention_in_days = var.log_days
}

resource "aws_iam_role" "plugin" {
  name = "${var.name}-plugin"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "lambda.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy" "plugin" {
  name = "log"
  role = aws_iam_role.plugin.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = "${aws_cloudwatch_log_group.plugin.arn}:*" }]
  })
}

resource "aws_lambda_function" "plugin" {
  function_name = "${var.name}-plugin"
  role          = aws_iam_role.plugin.arn
  runtime       = "python3.14"
  architectures = ["arm64"]
  handler       = "starfall.plugin.handler"
  filename      = var.packages.plugin
  memory_size   = 1769 # one whole processor, for the computer players
  timeout       = 300
  logging_config {
    log_format = "Text"
    log_group  = aws_cloudwatch_log_group.plugin.name
  }
  lifecycle { ignore_changes = [filename, source_code_hash] }
}

resource "aws_lambda_alias" "plugin" {
  name             = "live"
  function_name    = aws_lambda_function.plugin.function_name
  function_version = "$LATEST"
  lifecycle { ignore_changes = [function_version, description] }
}
