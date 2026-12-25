output "table" { value = aws_dynamodb_table.main.name }
output "table_arn" { value = aws_dynamodb_table.main.arn }
output "function_url" { value = aws_lambda_function_url.api.function_url }
output "address" { value = aws_cloudfront_distribution.site.domain_name }
output "distribution_id" { value = aws_cloudfront_distribution.site.id }
output "distribution_arn" { value = aws_cloudfront_distribution.site.arn }
