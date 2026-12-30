# Google and Facebook sign-in (optional)

Do this after `Docs/aws-setup.md` is finished. The `google_redirect_uri` output comes from
`cd Infrastructure/envs/prod && terraform output google_redirect_uri`.

## Google

1. console.cloud.google.com → new project "Sun Barons".
2. APIs & Services → **OAuth consent screen** (Google Auth Platform): External; app name Sun Barons; your support
   email; app home page `https://sunbarons.kng-consulting.com`; privacy policy `https://sunbarons.kng-consulting.com/privacy`;
   authorized domain `kng-consulting.com`. Scopes: `openid`, `email`, `profile` only.
3. **Clients** → Create client → Web application:
   - Authorized JavaScript origins: `https://auth.sunbarons.kng-consulting.com`
   - Authorized redirect URIs: the `google_redirect_uri` output
4. Copy the client id and secret into `Infrastructure/envs/prod/terraform.tfvars` (`google_client_id`,
   `google_client_secret`), then `terraform apply` there.
5. Consent screen → **Publish app** (otherwise only test users you list can sign in).

## Facebook

1. developers.facebook.com → My Apps → **Create app** → use case "Authenticate and request data from users with
   Facebook Login" → app name Sun Barons.
2. App settings → Basic: App domains `kng-consulting.com`; Privacy policy URL
   `https://sunbarons.kng-consulting.com/privacy`; User data deletion → Data deletion instructions URL
   `https://sunbarons.kng-consulting.com/privacy#data-deletion`; Category: Games.
3. Facebook Login → Settings → Valid OAuth Redirect URIs: the `google_redirect_uri` output (the same address).
4. Permissions: `public_profile` and `email` only.
5. Copy the App ID and App secret into `Infrastructure/envs/prod/terraform.tfvars` (`facebook_app_id`,
   `facebook_app_secret`), then `terraform apply` there.
6. Switch the app to **Live** (Meta may ask you to confirm your identity or business first).
