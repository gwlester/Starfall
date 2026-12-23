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

## Round 44 - 2026-12-23: follow-ups to round 43, and the new items

R44-1. **Passkeys, now that AWS uses Cognito.** Cognito offers passkeys itself (its "Essentials" tier, free up to 10,000 active players a month, then about US$0.015 each), so code of our own would serve only the local server. Recommend: no passkey code of our own; passkeys come with Cognito at item 13, and the local server keeps passwords. Or build them for the local server too (about a day, adds the `webauthn` library)?

- **Answer:**

R44-2. **Where outside sign-in goes.** You asked for it at 14, and for ads as item 14. With Cognito, Google and Facebook are mostly Cognito settings plus the two companies' app registrations. Recommend: Google and Facebook sign-in become part of item 13 (they need its web address and privacy pages anyway), and ads stay item 14. Or make sign-in item 14 and ads item 15?

- **Answer:**

R44-3. **Guests on AWS.** A guest has no Cognito account. Recommend: on AWS a guest still gets a session token of our own (as now), checked by our code; everything else uses Cognito's tokens, which API Gateway checks for free before our code runs. OK?

- **Answer:**

R44-4. **Quick games (item 15).** Recommend: the Admin page gets "Make quick games" with a count (1 to 10). Each game is public, made by a user named "Starfall" (not the admin), with 2 to 8 seats at random, all open, on a random map that fits (a built-in map, an approved creator map, or one made in the admin's browser), standard rules, 3-day time limit, kicked players skipped. Unfilled ones go after 30 days like any lobby. A game starts by itself when every seat is taken; empty seats can be filled by AI when it has waited 7 days with at least 2 players. OK, or other settings (AI seats in some, a time limit in minutes in some)?

- **Answer:**

R44-5. **Copy link (item 16).** Recommend: a seated player sees "Copy invitation link" (on phones "Share…", which opens mail or messages) on the game's page. The link opens the game's page; someone not signed in signs in or registers there and comes back to it. For an invitation-only game the link carries a code that lets its holder take an open seat (the creator can turn the code off or make a new one). OK?

- **Answer:**

R44-6. **Privacy and licence pages (item 17).** The repo is public but has no licence file, which means nobody may reuse the code. Which licence for the code? Recommend: MIT for the code; the real-star maps stay CC BY-SA 4.0 (their sources require it); the art and text stay yours (all rights reserved) unless you say otherwise. The privacy page I would write says what is kept (user name, display name, email, password hash, games, chat, feedback, the server log with addresses), that nothing is sold or shared, the deletion periods (guests 7 days, lobbies 30 days, accounts 6 months), and how to delete your account. You should have it checked before ads go in: ads bring cookies, consent rules (EU, UK, California) and the ad company's data use. OK?

- **Answer:**

R44-7. **Deleting accounts (item 18).** Recommend: "Delete my account" on the Account page, after typing your password (a PAM user types their computer password). The same happens to an account with no sign-in for 6 months (checked at startup and at 00:00 UTC; the first user and admins are not deleted automatically). Deleting: the user, sessions, notices, private maps and themes and lesson games go; in running games the seat is handled like a kicked player (the game's own rule); in finished games and chat the name becomes "former player"; public maps and themes stay, credited to "former player". There is no email to warn people before the 6 months are up (the local server sends no email; on AWS it could, with SES). OK?

- **Answer:**

R44-8. **Ads and the ad-free subscription (item 14).** Questions to settle when we get there; recommend defaults now:
  - where: the games list, Help and between turns; never on the map while playing;
  - who: everyone not subscribed, guests included;
  - network: Google AdSense (needs the site approved, a consent banner from a Google-certified provider for EU and UK players, and the privacy page);
  - subscription: through Stripe (about 2.9% + US$0.30 a payment), monthly and yearly, price to decide; a Cognito group "ad_free" marks subscribers;
  - age: the game is for 13 and up, so no children's-ad rules apply (otherwise COPPA rules limit ads a lot).

  OK as a starting point?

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

### 14. Ads, and a subscription for ad-free play (AWS only)

- Ads only when running on AWS; never on the local server.
- A paid subscription removes them.
- Details: R44-8.

## Planned: housekeeping and sharing

Order of work: 15 to 18 before 12 (coverage), so their tests count too.

### 15. Quick games (admin)

- Admin page: make public games so visitors see games to join; random maps (built-in, creator maps and generated ones), 2 to 8 players. Details: R44-4.

### 16. Copy an invitation link

- A player in a game can copy (or share) a link to send a friend to join. Details: R44-5.

### 17. Privacy and licence pages

- Two pages, linked from Help (and the sign-in page). Details: R44-6.

### 18. Deleting accounts and old games

- "Delete my account" on the Account page.
- Accounts with no sign-in for 6 months are deleted.
- Unstarted games are deleted after 30 days. This exists (`LOBBY_DAYS`), but is checked every 5 seconds with the time limits; change it to: at startup and at 00:00 UTC (accounts too). On AWS: a DynamoDB TTL on lobby records (TTL may lag up to about 2 days, so the lists also skip expired ones).
- Details: R44-7.

---

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–40 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
