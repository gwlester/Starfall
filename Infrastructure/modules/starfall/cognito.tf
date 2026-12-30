# Sign-in: Cognito's managed login pages (passwords, passkeys, Google, Facebook). The browser does the PKCE flow
# (Client/src/lib/cognito.ts); the Lambda checks the ID tokens (app/cloud.py).

locals {
  prefix_domain = "${local.name}-${substr(data.aws_caller_identity.me.account_id, -6, 6)}"
  # Until auth.<domain> exists (stage 3), the sign-in pages are at Cognito's own address.
  login_domain = var.site_dns_ready ? local.auth_domain : "${local.prefix_domain}.auth.${data.aws_region.here.region}.amazoncognito.com"
  addresses    = compact([local.site_url, var.test_address])
  idps         = concat(["COGNITO"], var.google_client_id != "" ? ["Google"] : [], var.facebook_app_id != "" ? ["Facebook"] : [])
}

resource "aws_cognito_user_pool" "main" {
  name                = local.name
  user_pool_tier      = "ESSENTIALS" # managed login and passkeys
  deletion_protection = "ACTIVE"

  username_configuration { case_sensitive = false }
  auto_verified_attributes = ["email"]

  schema {
    name                = "email"
    attribute_data_type = "String"
    required            = true
    mutable             = true
    string_attribute_constraints {
      min_length = 3
      max_length = 254
    }
  }

  password_policy {
    minimum_length                   = 8
    require_lowercase                = false
    require_uppercase                = false
    require_numbers                  = false
    require_symbols                  = false
    temporary_password_validity_days = 7
  }

  account_recovery_setting {
    recovery_mechanism {
      name     = "verified_email"
      priority = 1
    }
  }

  # Passkeys need the sign-in pages on our own domain (stage 3): the passkey belongs to <domain>, so the Account
  # page (at <domain>) and the sign-in pages (at auth.<domain>) can both use it.
  sign_in_policy {
    allowed_first_auth_factors = var.site_dns_ready ? ["PASSWORD", "WEB_AUTHN"] : ["PASSWORD"]
  }
  dynamic "web_authn_configuration" {
    for_each = var.site_dns_ready ? [1] : []
    content {
      relying_party_id  = var.domain
      user_verification = "preferred"
    }
  }

  admin_create_user_config {
    allow_admin_create_user_only = false
    invite_message_template {
      email_subject = "Your Sun Barons admin account"
      email_message = "Your Sun Barons user name is {username} and your temporary password is {####}. Sign in at ${local.site_url} to choose your own."
      sms_message   = "Sun Barons: user {username}, temporary password {####}"
    }
  }

  lifecycle { prevent_destroy = true }
}

resource "aws_cognito_user_pool_domain" "prefix" {
  domain                = local.prefix_domain
  user_pool_id          = aws_cognito_user_pool.main.id
  managed_login_version = 2
}

resource "aws_cognito_user_pool_domain" "custom" {
  count                 = var.site_dns_ready ? 1 : 0
  domain                = local.auth_domain
  user_pool_id          = aws_cognito_user_pool.main.id
  certificate_arn       = aws_acm_certificate_validation.site[0].certificate_arn
  managed_login_version = 2
}

resource "aws_cognito_identity_provider" "google" {
  count         = var.google_client_id != "" ? 1 : 0
  user_pool_id  = aws_cognito_user_pool.main.id
  provider_name = "Google"
  provider_type = "Google"
  provider_details = {
    client_id        = var.google_client_id
    client_secret    = var.google_client_secret
    authorize_scopes = "openid email profile"
  }
  attribute_mapping = {
    email          = "email"
    email_verified = "email_verified"
    name           = "name"
    username       = "sub"
  }
}

resource "aws_cognito_identity_provider" "facebook" {
  count         = var.facebook_app_id != "" ? 1 : 0
  user_pool_id  = aws_cognito_user_pool.main.id
  provider_name = "Facebook"
  provider_type = "Facebook"
  provider_details = {
    client_id        = var.facebook_app_id
    client_secret    = var.facebook_app_secret
    authorize_scopes = "public_profile,email"
  }
  attribute_mapping = {
    email    = "email"
    name     = "name"
    username = "id"
  }
}

resource "aws_cognito_user_pool_client" "web" {
  name                                 = "${local.name}-web"
  user_pool_id                         = aws_cognito_user_pool.main.id
  generate_secret                      = false
  allowed_oauth_flows_user_pool_client = true
  allowed_oauth_flows                  = ["code"]
  allowed_oauth_scopes                 = ["openid", "email", "profile", "aws.cognito.signin.user.admin"]
  callback_urls                        = [for a in local.addresses : "${a}/auth/callback"]
  logout_urls                          = [for a in local.addresses : "${a}/"]
  supported_identity_providers         = local.idps
  explicit_auth_flows                  = ["ALLOW_USER_AUTH", "ALLOW_REFRESH_TOKEN_AUTH"]
  prevent_user_existence_errors        = "ENABLED"
  enable_token_revocation              = true
  id_token_validity                    = 60
  access_token_validity                = 60
  refresh_token_validity               = 30
  token_validity_units {
    id_token      = "minutes"
    access_token  = "minutes"
    refresh_token = "days"
  }
  read_attributes  = ["email", "email_verified", "name"]
  write_attributes = ["email", "name"]
  depends_on       = [aws_cognito_identity_provider.google, aws_cognito_identity_provider.facebook]
}

# Managed login's look: Cognito's own, for now.
resource "aws_cognito_managed_login_branding" "web" {
  user_pool_id                = aws_cognito_user_pool.main.id
  client_id                   = aws_cognito_user_pool_client.web.id
  use_cognito_provided_values = true
}

# Members get every role in Sun Barons (app/service.py _cognito_user).
resource "aws_cognito_user_group" "admin" {
  name         = "admin"
  user_pool_id = aws_cognito_user_pool.main.id
  description  = "Sun Barons admins: every role"
}

# The first admin: Cognito emails the owner a temporary password.
resource "aws_cognito_user" "owner" {
  user_pool_id             = aws_cognito_user_pool.main.id
  username                 = var.owner_username
  desired_delivery_mediums = ["EMAIL"]
  attributes = {
    email          = var.owner_email
    email_verified = true
  }
  lifecycle { ignore_changes = [attributes["name"]] }
}

resource "aws_cognito_user_in_group" "owner" {
  user_pool_id = aws_cognito_user_pool.main.id
  group_name   = aws_cognito_user_group.admin.name
  username     = aws_cognito_user.owner.username
}
