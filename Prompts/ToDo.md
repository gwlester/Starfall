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

## Round 43 - 2026-12-23: passkeys and sign-in with Google, Apple or Facebook

Today: a user name and password (salted PBKDF2), a session token in the browser, and guests for the tutorial. Passkeys and outside sign-in both add a library (`webauthn`, which brings `cryptography` and `cbor2`); both work only on a real web address with HTTPS (a passkey belongs to one address; Google, Apple and Facebook send the player back to a fixed address).

R43-1. **Passkeys.** Recommend: build now. The Account page gets "Add a passkey" (several allowed, each named, each removable); the sign-in page gets "Sign in with a passkey"; the password stays, so a lost phone does not lock anyone out. Locally it works at `https://localhost` and at the server's own host name with the local TLS certificate, not at a bare LAN address. OK?

- **Answer:**

R43-2. **Which outside sign-ins, and when.** Each needs an app registered with the company, a privacy page and a data-deletion page on the real web address, so it belongs with item 13 (AWS). Cost: Google free; Facebook free, but its app review asks for the privacy and deletion pages and a business check; Apple needs the Apple Developer Program, US$99 a year. Recommend: Google at item 13; Apple only if many players are on iPhones; Facebook not for now. OK, or another choice?

- **Answer:**

R43-3. **Our own code or Amazon Cognito.** Cognito could do passwords, passkeys, Google, Apple and Facebook in one place (free up to about 10,000 players a month, then charged per player), but every account would move into it and the local server would not have it. Recommend: keep our own sign-in and add Google with the standard OpenID Connect steps (the code from Google is exchanged directly with Google over HTTPS, so no extra crypto is needed). OK?

- **Answer:**

R43-4. **Linking accounts.** Recommend: an outside sign-in whose email matches an existing account is not joined to it automatically (someone could control an email the player no longer uses); the player signs in the usual way and links it on the Account page. A first-time outside sign-in makes a new account with the join role, as registering does. OK?

- **Answer:**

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
- Cognito sign-in; roles `join` (default: join unstarted games only), `view`, `creator`, `admin` (round 24).
- Feedback in DynamoDB with an admin-only page.
- Terraform; Lambda on Python 3.14.
- One code base that works out at run time (not build time) where it is running and adapts: on AWS (detected from the Lambda environment, e.g. `AWS_LAMBDA_FUNCTION_NAME`) it uses DynamoDB, Cognito and the Lambda handlers; on a Linux box it uses SQLite, the system (PAM) sign-in and the local HTTP server. No build flags or separate packages; an environment variable can force either mode for testing.
- Time limits: the local server checks every 5 seconds; on AWS a schedule (EventBridge, at most once a minute) plus the check that already runs when a player looks at a game or ends a turn. Real-time games (1-15 minute turns) may need a finer timer (e.g. an EventBridge Scheduler one-off at each game's deadline).

---

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–40 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
