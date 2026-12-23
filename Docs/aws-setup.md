# Putting Starfall on AWS

Starfall goes into the KnG account at `https://starfall.kng-consulting.com`. Already done for you: the tools are
installed, the free allowances fit, Terraform keeps its state in KnG's state bucket, and the settings files
`Infrastructure/envs/prod/backend.hcl` and `terraform.tfvars` are filled in (gitignored; never commit them).

DNS stays at GoDaddy: four CNAME records in all, added in steps 3, 4 and 6. At GoDaddy: My Products →
`kng-consulting.com` → DNS → Add New Record, Type **CNAME**, TTL 1 hour.

## 1. Check your settings

In `Infrastructure/envs/prod/terraform.tfvars`: `owner_email` (your admin account, and the $10 budget alarm) and
`owner_username` (your Starfall user name).

## 2. Sign in

```sh
aws login          # browser opens; sign in as gwlester
```

A sign-in lasts 12 hours.

## 3. Stage 1: everything except the addresses

```sh
Infrastructure/scripts/build_lambda.sh
cd Infrastructure/envs/prod
terraform init -backend-config=backend.hcl
terraform apply
```

Cognito emails you a temporary password; keep it for step 7 (good for 7 days).

At GoDaddy, one CNAME for **each** entry of the `certificate_dns` output: Name = the output's name without
`.kng-consulting.com.` at the end (e.g. `_a1b2c3.starfall`), Value = the output's value.

Wait for `ISSUED` (5–30 minutes):

```sh
aws acm list-certificates --region us-east-1 \
  --query "CertificateSummaryList[?DomainName=='starfall.kng-consulting.com'].Status"
```

## 4. Stage 2: the site's address

In `terraform.tfvars`: `certificate_ready = true`. Then `terraform apply`.

At GoDaddy: Name `starfall`, Value = the `site_dns` output.

## 5. Upload the client

```sh
Infrastructure/scripts/upload_client.sh
```

## 6. Stage 3: the sign-in address

In `terraform.tfvars`: `site_dns_ready = true`. Then `terraform apply`. If it fails saying the parent domain does not
resolve, wait a few minutes for step 4's record and run it again. It can take up to an hour.

At GoDaddy: Name `auth.starfall`, Value = the `auth_dns` output.

## 7. First sign-in

Open `https://starfall.kng-consulting.com` → **Sign in** → your user name and the temporary password → choose a
real password. Admin shows in the header.

## Later

- New server code: `Infrastructure/scripts/build_lambda.sh`, then `terraform apply` in `Infrastructure/envs/prod`.
- New client: `Infrastructure/scripts/upload_client.sh`.
- Server log: `aws logs tail /aws/lambda/starfall --follow`.
- Google and Facebook sign-in (optional): `Docs/aws-social-sign-in.md`.

## If something goes wrong

- Terraform finds no credentials: `aws login`, then `eval "$(aws configure export-credentials --format env)"` in
  the same terminal.
- `terraform apply` fails on `python3.14`: `terraform init -upgrade -backend-config=backend.hcl`.
- Every `/api` call says `{"error": "forbidden"}`: run `terraform apply` again.
- Sign-in says the redirect is not allowed: use exactly `https://starfall.kng-consulting.com`.
- Passkeys fail: step 6 is not done.
