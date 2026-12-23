# Goal

Create an online game based on an old board game.

## Server side

1. AWS Lambda(s)
    - Python prefered, Typescript second prefrence.
2. Should allow multiple games to be running at the same time.
3. Users need to register
    - Permission to see games to join.
    - Permission to create a game.
4. Minimize AWS charges.
5. Use edge services where appropriate.
6. All orders from clients verified for being allowed.
7. Use Terraform

## Client side

1. Browser based.
    - Should run on mobile browsers as well as desktop

# Context

1. Original rules and other information are in the "Origianl Game Specs" directory.
    - Read for design purposes.
    - Can have original star chart.
    - Would like option of star chart based on actual galaxy/galaxies.

# Request

1. Create directory structure to support development.
    - Tree for Client
    - Tree for Server
    - Tree for project management

---

---

# What is left

## Open questions

## Round 45 - 2026-12-23: real-time games for subscribers (item 7)

R45-1. **Who must subscribe for a real-time game on AWS.** Recommend: only the creator needs a subscription to create one; anyone may join it (more players for subscribers' games, and a reason to subscribe). Or must every player in it subscribe?

- **Answer:**

## Planned: housekeeping and sharing

## Planned: platform

### 6. Real backend on AWS (at the stable gate)

- Lambda handlers over `Server/app/`, DynamoDB storage adapter (tested with `moto`).
- Cost (decided 2026-12-23): aim for AWS's lasting free allowances in the KnG account (opened 2019, so no first-year offers):
  - no API Gateway: CloudFront in front of a Lambda function URL; our code checks Cognito's tokens itself (`cryptography` is already a dependency);
  - DynamoDB tables in provisioned mode with small capacity (the free allowance covers provisioned only);
  - first check how much of the account's free allowances KnG already uses (they are per account), and AWS's official pricing pages.
- Address: `starfall.<KnG domain>`. The DNS is at GoDaddy: two CNAME records added there by hand, once (the site to CloudFront, and the certificate check for ACM, made in us-east-1). No Route 53 zone.
- No email to players (no SES): no warning before an inactive account is deleted.
- Cognito sign-in (passwords and passkeys), with Google and Facebook sign-in (R43-2, R44-2; app registrations with both companies, privacy and data-deletion pages); guests keep a session token of our own (R44-3); roles `join` (default: join unstarted games only), `view`, `creator`, `admin` (round 24).
- Feedback in DynamoDB with an admin-only page.
- Terraform; Lambda on Python 3.14.
- One code base that works out at run time (not build time) where it is running and adapts: on AWS (detected from the Lambda environment, e.g. `AWS_LAMBDA_FUNCTION_NAME`) it uses DynamoDB, Cognito and the Lambda handlers; on a Linux box it uses SQLite, the system (PAM) sign-in and the local HTTP server. No build flags or separate packages; an environment variable can force either mode for testing.
- Time limits: the local server checks every 5 seconds; on AWS one EventBridge Scheduler schedule, hourly (720 runs a month, inside its free allowance), plus the check that already runs when a player looks at a game or ends a turn. A turn whose time is up may wait up to an hour if nobody looks; that is fine for turns of days.
- Clean-up by DynamoDB TTL, no daily scan or schedule (decided 2026-12-23). TTL deletes an item some time after its time (up to about 2 days late), so reads skip items past their time. A DynamoDB Stream on the tables (old image) sends each TTL deletion to a small Lambda that does what has to follow (Lambda reading a stream is free):
  - sessions: TTL = their end;
  - guests: the guest record, their sessions and their lesson games all get TTL = last action + 7 days, moved on as they play;
  - accounts: TTL = last sign-in + 6 months, moved on at each sign-in; none on admins, the first user or the system user (removed when the admin role is given, set when it is taken away). The stream Lambda then does the rest of `delete_user` (seats freed or given up, "former player", private maps and themes, notices);
  - unstarted games: TTL = created + 30 days; their chat and notices with the same TTL;
  - quick games: a timer item with TTL = created + 7 days; when it goes, the stream Lambda starts the game if it has at least 2 players (so 7 to about 9 days).
- The local server keeps its daily run (startup and 00:00 UTC): SQLite has no TTL.
- Real-time games (1-15 minute turns) are off on AWS until item 7: the create form offers only days there. The local server keeps them.

### 7. Ads, and a subscription for ad-free play (AWS only)

- Ads only when running on AWS; never on the local server.
- A paid subscription removes them.
- Real-time games (1-15 minute turns) on AWS only for subscribers (2026-12-23). Needs a finer timer than item 6's once-a-minute schedule (e.g. an EventBridge Scheduler one-off at each game's deadline). Who must subscribe: R45-1.
- First: investigate reusing KnG's existing way to sell (payments, subscriptions) before choosing Stripe or another.
- Details: R44-8 (in Done.md).

### 8. Raise test coverage

Target: more than 90% line, branch and function coverage, for the server (`engine/`, `app/`, the local server) and the Svelte client.

- Server measured with `pytest-cov` (`--cov-branch` for branches); function coverage from coverage.py's per-function report.
- Client measured with Vitest's coverage (lines, branches, functions), plus Playwright click-through tests.
- Known gaps now (2026-12-22, 87% lines overall): `local/server.py` HTTP routes 0%, `app/play.py` 55%, `app/auth.py` 62% (the system password check needs a mock).
- Once reached, a test run fails if coverage drops below the target.

---

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–40 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
