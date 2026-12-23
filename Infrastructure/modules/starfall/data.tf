locals {
  capacity = var.billing_mode == "PROVISIONED" ? var.table_capacity : null
}

# One DynamoDB table for everything (Docs/dynamodb.md; the tests make the same one with app/dynamo.py create_table).
resource "aws_dynamodb_table" "main" {
  name             = local.name
  billing_mode     = var.billing_mode
  read_capacity    = local.capacity
  write_capacity   = local.capacity
  hash_key         = "pk"
  stream_enabled   = true
  stream_view_type = "OLD_IMAGE" # TTL deletions go to the Lambda for their follow-up work

  attribute {
    name = "pk"
    type = "S"
  }
  attribute {
    name = "kind"
    type = "S"
  }
  attribute {
    name = "k2"
    type = "S"
  }

  global_secondary_index {
    name            = "by_kind"
    hash_key        = "kind"
    range_key       = "k2"
    projection_type = "ALL"
    read_capacity   = local.capacity
    write_capacity  = local.capacity
  }

  ttl {
    attribute_name = "expires"
    enabled        = true
  }

  deletion_protection_enabled = true
  lifecycle { prevent_destroy = true }
}

# For ToDo 7a: the billing code in the KnG repo reads where the users are.
resource "aws_ssm_parameter" "table_name" {
  name  = "/${local.name}/table/name"
  type  = "String"
  value = aws_dynamodb_table.main.name
}

resource "aws_ssm_parameter" "table_arn" {
  name  = "/${local.name}/table/arn"
  type  = "String"
  value = aws_dynamodb_table.main.arn
}
