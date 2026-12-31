# Putting Sun Barons on AWS

Sun Barons goes into the KnG account at `https://sunbarons.kng-consulting.com`. Already done for you: the tools are
installed, the free allowances fit, Terraform keeps its state in KnG's state bucket, and the settings files
`Infrastructure/envs/prod/backend.hcl` and `terraform.tfvars` are filled in (gitignored; never commit them).

DNS stays at GoDaddy: four CNAME records in all, added in steps 3, 4 and 6. At GoDaddy: My Products →
`kng-consulting.com` → DNS → Add New Record, Type **CNAME**, TTL 1 hour.

(On a new account the game engine goes first: its Terraform, then its `release.py keys`.)

## 1. Check your settings

In `Infrastructure/envs/prod/terraform.tfvars`: `owner_email` (your admin account, and the $10 budget alarm) and
`owner_username` (your Sun Barons user name).

## 2. Sign in

```sh
aws login          # browser opens; sign in as gwlester
```

A sign-in lasts 12 hours.

## 3. Stage 1: everything except the addresses

```sh
Server/.venv/bin/python Infrastructure/scripts/release.py build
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
  --query "CertificateSummaryList[?DomainName=='sunbarons.kng-consulting.com'].Status"
```

## 4. Stage 2: the site's address

In `terraform.tfvars`: `certificate_ready = true`. Then `terraform apply`.

At GoDaddy: Name `starfall`, Value = the `site_dns` output.

## 5. Put in the code and the pages

See [A release](#a-release-test-first-then-live): `test`, then `live`.

## 6. Stage 3: the sign-in address

In `terraform.tfvars`: `site_dns_ready = true`. Then `terraform apply`. If it fails saying the parent domain does not
resolve, wait a few minutes for step 4's record and run it again. It can take up to an hour.

At GoDaddy: Name `auth.starfall`, Value = the `auth_dns` output.

## 7. First sign-in

Open `https://sunbarons.kng-consulting.com` → **Sign in** → your user name and the temporary password → choose a
real password. Admin shows in the header.

## A release: test first, then live

There are two sites. **Live** is what everybody uses. **Test** has its own address (`terraform output test_site`), its own data and the same sign-in. It sends no email, sells nothing, and cannot change anybody's account.

```sh
aws login
R="Server/.venv/bin/python Infrastructure/scripts/release.py"
$R test        # builds what is here and puts it on the test site
               # now try it there
$R live        # the live site gets exactly what the test site uses
$R back        # if something is wrong: back to what was live before
$R status      # what is in use
$R announce    # tell search engines about every public page
```

- `live` adds the new version beside the old one and checks it. Then the site switches in a few seconds. If the check fails, nothing changes for anybody.
- People who have a page open can go on. They get a note that a new version is ready.
- `$R sample` copies the live site's maps, themes and games from before the game engine to the test site, without any accounts.
- After `live` and `back`, search engines hear which public pages (the front page and "How to play") are new, changed or gone. This goes through [IndexNow](https://www.indexnow.org), which passes it on to Bing and others, not to Google. If it fails, the release stands. The key is the file with the long name in `Client/static/`; it is meant to be public.
- The game engine has its own repository and its own `release.py`, with a test and a live engine. If both change, release the engine first.
- Changed settings (`terraform apply`) also reach people only with a release. A change to Terraform itself: `$R build` once if `Infrastructure/build/` is empty.
- Versions: the help page shows four, one on each line: `F:` the pages, `H:` the housekeeping server, `E:` the game engine, `P:` the plugin. Each is `YYYYMMDD.nnnn`: the day that part was put on the test site, and how many times that had been done that day (from `0001`). A part that has not changed keeps its version, and the live site gets the versions that were tested. On a computer the number is `0000`.
- How it works: each release is a new version of the Lambda functions, and the alias `live` says which is in use. The bucket has the pages in `test/`, `live/` and `before/`.
- Server log: `aws logs tail /aws/lambda/starfall --follow` (test: `starfall-test`; the rules: `starfall-plugin`).
- Google and Facebook sign-in (optional): `Docs/aws-social-sign-in.md`.

### The first time with two sites (once)

Nobody notices steps 1 to 4: the live site keeps the code and pages it has.

1. The engine's Terraform and `release.py keys` (the engine's own docs).
2. `$R build`, then `$R prepare` (copies the pages to where the live site will look), then `terraform apply`.
3. Put the output `test_site` into `terraform.tfvars` as `test_address`, and `terraform apply` again: people may now sign in there. Give `<test_site>/api/engine` to the test engine for its news, and release the test engine.
4. `$R test`, `$R sample`, and try it.
5. Release the live engine, then `$R live`. Games being played move to the engine when somebody next looks at them.

At this one switch, people who have a game page open must reload it; the page says so. Orders already saved are kept.

Going back from this one release takes `$R back --before-engine`: running games then stand as they were when the engine took them over, and games begun since cannot be played.

## The daily feedback email

Every day at 13:00 UTC all admins get one email with the new feedback (none on a day without). It comes from
`starfall@kng-consulting.com`, through Amazon SES, where KnG's domain is already verified.

SES is in its test mode, so each admin's address must be verified once. Yours: `terraform apply` makes SES email you a
link; click it. For another admin (the address exactly as the Admin page shows it), then they click their link:

```sh
aws sesv2 create-email-identity --region us-east-1 --email-identity admin@example.com
```

Admins not verified yet are left off and named in the email. To send one now:

```sh
aws lambda invoke --function-name starfall:live --cli-binary-format raw-in-base64-out \
  --payload '{"starfall":"feedback_digest"}' /dev/stdout
```

## The terms of service

On AWS every player agrees to the terms at their first sign-in; a local server has none. The text (it names Gerald
W. Lester and Louisiana law: change it if you run your own site) is `Client/src/lib/components/TermsText.svelte`.
To change it, change the text and its date, then the version in both `Client/src/lib/terms.ts` and `Server/app/terms.py`.
After the release everyone is asked to agree again.

## If something goes wrong

- Terraform finds no credentials: `aws login`, then `eval "$(aws configure export-credentials --format env)"` in
  the same terminal.
- `terraform apply` fails on `python3.14`: `terraform init -upgrade -backend-config=backend.hcl`.
- Every `/api` call says `{"error": "forbidden"}`: run `terraform apply` again.
- Sign-in says the redirect is not allowed: use exactly `https://sunbarons.kng-consulting.com`.
- Passkeys fail: step 6 is not done.
