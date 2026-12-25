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
