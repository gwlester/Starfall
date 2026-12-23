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

None right now.

## Planned: game features (in order)

### 12. Raise test coverage

Target: more than 90% line, branch and function coverage, for the server (`engine/`, `app/`, the local server) and the Svelte client.

- Server measured with `pytest-cov` (`--cov-branch` for branches); function coverage from coverage.py's per-function report.
- Client measured with Vitest's coverage (lines, branches, functions), plus Playwright click-through tests.
- Known gaps now (2026-12-22, 87% lines overall): `local/server.py` HTTP routes 0%, `app/play.py` 55%, `app/auth.py` 62% (the system password check needs a mock).
- Once reached, a test run fails if coverage drops below the target.

## Planned: platform

### 13. Real backend on AWS (at the stable gate)

- Lambda handlers over `Server/app/`, DynamoDB storage adapter (tested with `moto`).
- Cognito sign-in (passwords and passkeys), with Google and Facebook sign-in (R43-2, R44-2; app registrations with both companies, privacy and data-deletion pages); guests keep a session token of our own (R44-3); roles `join` (default: join unstarted games only), `view`, `creator`, `admin` (round 24).
- Feedback in DynamoDB with an admin-only page.
- Terraform; Lambda on Python 3.14.
- One code base that works out at run time (not build time) where it is running and adapts: on AWS (detected from the Lambda environment, e.g. `AWS_LAMBDA_FUNCTION_NAME`) it uses DynamoDB, Cognito and the Lambda handlers; on a Linux box it uses SQLite, the system (PAM) sign-in and the local HTTP server. No build flags or separate packages; an environment variable can force either mode for testing.
- Time limits: the local server checks every 5 seconds; on AWS a schedule (EventBridge, at most once a minute) plus the check that already runs when a player looks at a game or ends a turn. Real-time games (1-15 minute turns) may need a finer timer (e.g. an EventBridge Scheduler one-off at each game's deadline).

### 14. Ads, and a subscription for ad-free play (AWS only)

- Ads only when running on AWS; never on the local server.
- A paid subscription removes them.
- First: investigate reusing KnG's existing way to sell (payments, subscriptions) before choosing Stripe or another.
- Details: R44-8 (in Done.md).

## Planned: housekeeping and sharing

Order of work: 15 to 19 before 12 (coverage), so their tests count too.

### 15. Quick games (admin)

- Admin page: make public games so visitors see games to join; random maps (built-in, creator maps and generated ones), 2 to 8 players. Details: R44-4 (in Done.md).

### 16. Copy an invitation link

- A player in a game can copy (or share) a link to send a friend to join. Details: R44-5 (in Done.md).

### 17. Privacy and licence pages

- Two pages, linked from Help (and the sign-in page). Details: R44-6 (in Done.md).

### 18. Deleting accounts and old games

- "Delete my account" on the Account page.
- Accounts with no sign-in for 6 months are deleted.
- Unstarted games are deleted after 30 days. This exists (`LOBBY_DAYS`), but is checked every 5 seconds with the time limits; change it to: at startup and at 00:00 UTC (accounts too). On AWS: a DynamoDB TTL on lobby records (TTL may lag up to about 2 days, so the lists also skip expired ones).
- Details: R44-7 (in Done.md).

### 19. Passkeys on the local server

- Account page: "Add a passkey" (several, each named, each removable); sign-in page: "Sign in with a passkey"; the password stays (R43-1).
- Works at `https://localhost` and at the server's host name with the local TLS certificate, not at a bare LAN address.
- Adds the `webauthn` library (with `cryptography`, `cbor2`). On AWS Cognito does passkeys instead (item 13).

---

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–40 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
