# For ToDo 7a: the billing code in the KnG repo reads where the users are.
resource "aws_ssm_parameter" "table_name" {
  name  = "/${local.name}/table/name"
  type  = "String"
  value = module.site["live"].table
}

resource "aws_ssm_parameter" "table_arn" {
  name  = "/${local.name}/table/arn"
  type  = "String"
  value = module.site["live"].table_arn
}
