# Putting Starfall on AWS (ToDo 6)

Steps for the owner. Placeholder: `<kng-domain>` (the KnG domain at GoDaddy). Every command uses your `default` AWS CLI profile.
Run commands from the repo root unless a step says otherwise. Nothing here costs money by itself, except as noted
in step 3.

## 1. Install the tools

```sh
# Terraform (1.10 or later)
wget -O- https://apt.releases.hashicorp.com/gpg | sudo gpg --dearmor -o /usr/share/keyrings/hashicorp.gpg
echo "deb [signed-by=/usr/share/keyrings/hashicorp.gpg] https://apt.releases.hashicorp.com $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/hashicorp.list
sudo apt update && sudo apt install terraform

# AWS CLI v2
curl -sSo /tmp/awscli.zip https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip
unzip -q /tmp/awscli.zip -d /tmp && sudo /tmp/aws/install
```

Check: `terraform version` and `aws --version`.

## 2. Sign the CLI in to the KnG account

Use your console IAM user and the `default` profile (AWS CLI 2.32 or later; no access keys are stored):

```sh
aws login                               # opens the browser; sign in as usual; region us-east-1
aws sts get-caller-identity             # shows user/gwlester
```

Sessions last up to 12 hours; run `aws login` again when a command says the session expired.

If Terraform says it finds no credentials, give it the session for this terminal, then run the Terraform command again:

```sh
eval "$(aws configure export-credentials --format env)"
```

If `aws login` is refused with a permission error, attach the AWS managed policy `SignInLocalDevelopmentAccess` to
your IAM user.

## 3. Check what KnG already uses of the free allowances

The allowances are per account, so KnG's own use counts.

1. Console → Billing and Cost Management → **Free Tier**: note DynamoDB, Lambda, CloudFront and Cognito.
2. DynamoDB provisioned capacity in use (each table and each index counts; the always-free limit is 25 read and 25
   write units in all):
   ```sh
   for t in $(aws dynamodb list-tables --query TableNames --output text); do
     aws dynamodb describe-table --table-name "$t" \
       --query 'Table.[TableName,BillingModeSummary.BillingMode,ProvisionedThroughput.ReadCapacityUnits,ProvisionedThroughput.WriteCapacityUnits,length(GlobalSecondaryIndexes||`[]`)]' --output text
   done
   ```
   Add up the read and write units of the provisioned tables (`None` in the second column is an older provisioned
   table; `PAY_PER_REQUEST` tables do not count).
   Starfall takes 10 read and 10 write units (5 for the table, 5 for its index). If that does not fit, set
   `table_capacity` lower or `billing_mode = "PAY_PER_REQUEST"` (`Docs/dynamodb.md`, Capacity).
3. Check the current prices: aws.amazon.com/dynamodb/pricing, /lambda/pricing, /cloudfront/pricing,
   /cognito/pricing (Starfall uses the **Essentials** tier, for managed login and passkeys), /eventbridge/pricing
   (Scheduler).

Terraform sets up a $10 monthly budget alarm for the account, emailed to you.

## 4. The state bucket

Use KnG's: the `bucket` in `~/Projects/KnG/terraform/versions.tf`. Starfall keeps its state under its own key
(`starfall/prod.tfstate`) with its own lock, so the two never touch.

(No bucket yet? `cd Infrastructure/bootstrap && terraform init && terraform apply` makes one; its output
`state_bucket` is the name. Keep `Infrastructure/bootstrap/terraform.tfstate`.)

## 5. Fill in your settings

```sh
cd Infrastructure/envs/prod
cp backend.hcl.example backend.hcl                 # bucket = KnG's state bucket (step 4)
cp terraform.tfvars.example terraform.tfvars       # your domain, email and user name
```

Both files are gitignored: they hold your email and, later, the Google and Facebook secrets. Never commit them.

- `domain = "starfall.<kng-domain>"`
- `owner_email`: your email (the first admin's account and the budget alarm)
- `owner_username`: the Starfall user name you want (3–24 letters, digits, `.` `_` `-`)

## 6. Build the Lambda package

```sh
Infrastructure/scripts/build_lambda.sh
```

It makes `Infrastructure/build/lambda.zip` (about 5 MB). Run it again before each `terraform apply` that should ship
new server code.

## 7. Stage 1: everything except the address

```sh
cd Infrastructure/envs/prod
terraform init -backend-config=backend.hcl
terraform apply
```

Cognito emails you a temporary password now; keep it for step 11 (it is good for 7 days).

Then, at GoDaddy (My Products → `<kng-domain>` → DNS → Add New Record), for **each** entry of the
`certificate_dns` output:

- Type: **CNAME**
- Name: the output's name **without** `.<kng-domain>.` at the end (e.g. `_a1b2c3.starfall`)
- Value: the output's value
- TTL: 1 hour

Wait until the certificate is issued (5–30 minutes):

```sh
aws acm list-certificates --region us-east-1 \
  --query "CertificateSummaryList[?DomainName=='starfall.<kng-domain>'].Status"
```

`ISSUED`: go on.

## 8. Stage 2: the site's address

In `terraform.tfvars`: `certificate_ready = true`. Then `terraform apply`.

At GoDaddy, add:

- Type: **CNAME**, Name: `starfall`, Value: the `site_dns` output (`dxxxxxxxx.cloudfront.net`)

Check: `dig +short starfall.<kng-domain>` shows CloudFront addresses (a few minutes).

## 9. Upload the client

```sh
Infrastructure/scripts/upload_client.sh
```

Run it again after each client change. Open `https://starfall.<kng-domain>`: the Games page with **Sign in** shows.
Sign-in already works, on Cognito's own address (`login_domain` output); step 10 moves it to `auth.starfall...`
and turns on passkeys.

## 10. Stage 3: the sign-in address, and passkeys

In `terraform.tfvars`: `site_dns_ready = true`. Then `terraform apply` (Cognito's custom domain can take up to
an hour; if apply fails saying the parent domain does not resolve, wait for step 8's DNS and run it again).

At GoDaddy, add:

- Type: **CNAME**, Name: `auth.starfall`, Value: the `auth_dns` output

Check: `dig +short auth.starfall.<kng-domain>`.

## 11. First sign-in

1. Open `https://starfall.<kng-domain>` → **Sign in**.
2. Your user name and the temporary password from the email; choose a real password.
3. You are back on the Games page with every role (Admin shows in the header).
4. Optional: Account → Passkeys → **Add a passkey**.

## 12. Google sign-in (optional)

1. console.cloud.google.com → new project "Starfall".
2. APIs & Services → **OAuth consent screen** (Google Auth Platform): External; app name Starfall; your support
   email; app home page `https://starfall.<kng-domain>`; privacy policy `https://starfall.<kng-domain>/privacy`;
   authorized domain `<kng-domain>`. Scopes: `openid`, `email`, `profile` only.
3. **Clients** → Create client → Web application:
   - Authorized JavaScript origins: `https://auth.starfall.<kng-domain>`
   - Authorized redirect URIs: the `google_redirect_uri` output
4. Copy the client id and secret into `terraform.tfvars` (`google_client_id`, `google_client_secret`), then
   `terraform apply`.
5. Consent screen → **Publish app** (otherwise only test users you list can sign in).

## 13. Facebook sign-in (optional)

1. developers.facebook.com → My Apps → **Create app** → use case "Authenticate and request data from users with
   Facebook Login" → app name Starfall.
2. App settings → Basic: App domains `<kng-domain>`; Privacy policy URL
   `https://starfall.<kng-domain>/privacy`; User data deletion → Data deletion instructions URL
   `https://starfall.<kng-domain>/privacy#data-deletion`; Category: Games.
3. Facebook Login → Settings → Valid OAuth Redirect URIs: the `google_redirect_uri` output (the same address).
4. Permissions: `public_profile` and `email` only.
5. Copy the App ID and App secret into `terraform.tfvars` (`facebook_app_id`, `facebook_app_secret`), then
   `terraform apply`.
6. Switch the app to **Live** (Meta may ask you to confirm your identity or business first).

## 14. Check it works

```sh
cd Infrastructure/envs/prod
curl -s "$(terraform output -raw function_url)api/me"      # {"error": "forbidden"}: only CloudFront gets in
curl -s https://starfall.<kng-domain>/api/me               # {"user": null, ... "mode": "aws" ...}
aws logs tail /aws/lambda/starfall --follow               # the server log
```

- Make a second account (another email, or Google) and check: one new game a week, minute time limits missing,
  the "subscription is needed" popup when joining a real-time game.
- Admin → Users → **Subscribed until**: pick a date for that account; the limits go. Clear it: they come back.
- Admin → Quick games → **Made by themselves**: e.g. keep 3 open games, 0% real-time.

## Later

- New server code: `Infrastructure/scripts/build_lambda.sh`, then `terraform apply` in `Infrastructure/envs/prod`.
- New client: `Infrastructure/scripts/upload_client.sh`.
- Throttling: CloudWatch → DynamoDB → table `starfall` → `ThrottledRequests`. Not zero: see `Docs/dynamodb.md`,
  Capacity.
- Trying the AWS screens locally: `STARFALL_MODE=aws ./run.sh dev` (dev users only; nothing is sent to AWS).

## If something goes wrong

- Terraform finds no credentials, or the session expired: `aws login`, then the `eval` line in step 2.
- `terraform apply` fails on `python3.14`: update the provider (`terraform init -upgrade`).
- The site shows `{"error": "forbidden"}` for every `/api` call: the Lambda's `ORIGIN_SECRET` and CloudFront's
  header differ; run `terraform apply` again.
- Sign-in says the redirect is not allowed: the address in the browser must be exactly `https://starfall.<kng-domain>`
  (the app client allows only `/auth/callback` there).
- Passkeys fail on the sign-in page: stage 3 is not done (passkeys belong to `starfall.<kng-domain>`).
- The table, the user pool and the state bucket are protected from deletion (`prevent_destroy`, deletion
  protection). To really remove Starfall, take those settings out first.
