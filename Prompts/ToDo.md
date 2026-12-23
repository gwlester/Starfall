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

## Planned: housekeeping and sharing

### 1. Smaller game records, and no more star cards (before item 6)

Measured 2026-12-23 on a local 4-player game at turn 12: 135 KB, of which the history (each player's turn reports) is 101 KB and grows about 8 KB a turn; fleet moves are half of the history. DynamoDB items are at most 400 KB (`Docs/dynamodb.md`).

1. Round coordinates in reports (and in stored positions where the engine allows) to 2 decimals: `12.124355652982139` becomes `12.12`. Moves are half the history; this cuts them by about a third.
2. Leave empty fields out of report events (`"from": null`, `"at": null`, empty `lost` and `contacts`); the client treats a missing field as empty.
3. Drop the random-number log (decided 2026-12-23): every draw is SHA-256 of the game's secret seed and a counter, so any roll can be worked out again from the seed and the counter, which stay; the log (8 KB at turn 12, never trimmed) adds only a label per draw. This reverses the round 8 note "every roll logged for audit and replay".

4. No more star cards (decided 2026-12-23, for consistency): every map, the original included, gets its planets from the random generator (`Server/data/random_star_systems.json`) the first time a star is explored, as every other map already does. This reverses R42-4 for the original map (cards there, the generator elsewhere).
   - Goes: `Server/data/star_cards.json`, the decks in the game state, the card draw in exploration and at setup, the "star systems: cards / random" choice on the create form (`star_source`), card fields in reports (`card_id`, `card_drawn`), and the card mentions in `mapcheck`, `gamemap`, the map editor and help.
   - The quick start's home stars (setup draws yellow cards today until one has a large enough terran planet): one fixed home star system, written in the code, the same for every home star (decided 2026-12-23).
   - The tutorial needs no rework: it never stands for a real game. Its lessons may fix the planets they need in their own setup (as they already set up fleets and colonies); only their tests change if what is found changes.
   - Old saved games: none to keep. The two on this computer (made with decks) were deleted 2026-12-23; loading needs no conversion code. (A copy of the database from before is in the session scratchpad.)
- Old saved games keep working: reading ignores a stored log and accepts unrounded numbers.
- Measure again after, and record the sizes here.

### 10. Keep finished games for 90 days

- For everyone (decided 2026-12-23): a finished game, with its chat, is deleted 90 days after it ends. Lesson games are not "finished" in this sense (they go with their player, or the guest rule).
- Local server: in the daily run (startup and 00:00 UTC). AWS: a DynamoDB TTL set when the game ends (item 6).
- Document it: the privacy page ("How long it is kept"), help (the games list and Your account), and a line on a finished game's page ("deleted on <date>").
- Can be done before item 6.

## Planned: platform

### 6. Real backend on AWS (at the stable gate)

- Lambda handlers over `Server/app/`, DynamoDB storage adapter (tested with `moto`). Table layout: `Docs/dynamodb.md` (game state compressed and history one item per turn, for the 400 KB item limit; queries instead of `list_games`).
- Cost (decided 2026-12-23): aim for AWS's lasting free allowances in the KnG account (opened 2019, so no first-year offers):
  - no API Gateway: CloudFront in front of a Lambda function URL; our code checks Cognito's tokens itself (`cryptography` is already a dependency);
  - DynamoDB tables in provisioned mode with small capacity (the free allowance covers provisioned only);
  - first check how much of the account's free allowances KnG already uses (they are per account), and AWS's official pricing pages.
- Address: `starfall.<KnG domain>`. The DNS is at GoDaddy: two CNAME records added there by hand, once (the site to CloudFront, and the certificate check for ACM, made in us-east-1). No Route 53 zone.
- No email to players (no SES): no warning before an inactive account is deleted.
- Cognito sign-in (passwords and passkeys), with Google and Facebook sign-in (R43-2, R44-2; app registrations with both companies, privacy and data-deletion pages); guests keep a session token of our own (R44-3); roles `join` (default: join unstarted games only), `view`, `creator`, `admin` (round 24).
- First admin: Terraform seeds Cognito with the owner's account (every role), by the owner's email. The email goes in a gitignored `terraform.tfvars` (or an SSM parameter), never in this public repo. Cognito emails a temporary password; the owner sets a real one, or a passkey, at the first sign-in. The local server's PAM first user stays as it is.
- Feedback in DynamoDB with an admin-only page.
- Quick games made by themselves (decided 2026-12-23): when the number of open games (public, not started, with a free seat) falls below a threshold, the server makes quick games, as Admin → Quick games does, until it is back at the threshold. Checked when a game starts or is deleted (the moments the count can drop), so no schedule. The threshold, and how many of the new games are real-time, are admin settings (Admin page; stored in the database), with 0 meaning off. The random maps a browser makes for quick games cannot be made here (no browser): the server picks built-in and approved maps only, or the generator is ported back to Python for this one use.
- Terraform; Lambda on Python 3.14.
- One code base that works out at run time (not build time) where it is running and adapts: on AWS (detected from the Lambda environment, e.g. `AWS_LAMBDA_FUNCTION_NAME`) it uses DynamoDB, Cognito and the Lambda handlers; on a Linux box it uses SQLite, the system (PAM) sign-in and the local HTTP server. No build flags or separate packages; an environment variable can force either mode for testing.
- Time limits (decided 2026-12-23): the local server checks every 5 seconds. On AWS there is no standing schedule: each running game with a time limit has one EventBridge Scheduler one-off job at its current turn's deadline, which runs the Lambda once to play the overdue turn. When a turn is played (everyone ended it, or a player opened the game after the deadline), the game replaces its job with one for the next deadline, so the old one never fires; a finished or deleted game deletes its job; jobs delete themselves once they have run. No running games, no runs; most jobs never fire, since players move in time. The check when a player looks at a game or ends a turn stays. No switching to an hourly schedule when busy.
- Clean-up by DynamoDB TTL, no daily scan or schedule (decided 2026-12-23). TTL deletes an item some time after its time (up to about 2 days late), so reads skip items past their time. A DynamoDB Stream on the tables (old image) sends each TTL deletion to a small Lambda that does what has to follow (Lambda reading a stream is free):
  - sessions: TTL = their end;
  - guests: the guest record, their sessions and their lesson games all get TTL = last action + 7 days, moved on as they play;
  - accounts: TTL = last sign-in + 6 months, moved on at each sign-in; none on admins, the first user or the system user (removed when the admin role is given, set when it is taken away). The stream Lambda then does the rest of `delete_user` (seats freed or given up, "former player", private maps and themes, notices);
  - unstarted games: TTL = created + 30 days; their chat and notices with the same TTL;
  - quick games: no timer; they start only when full (decided 2026-12-23), else go as unstarted games.
- The local server keeps its daily run (startup and 00:00 UTC): SQLite has no TTL.
- Real-time games (1-15 minute turns) are off on AWS until item 7 (subscription): the create form offers only days there. The local server keeps them.

### 7. Subscription: real-time games and creators' extras (AWS only)

- A paid subscription (monthly and yearly) gives access to real-time games (1-15 minute turns) and the creators' extras below. Once item 8 is done it also removes the ads.
- Every player in a real-time game needs one, the creator included (R45-1). Players without one still see these games in the lists; pressing Join opens a popup saying a subscription is needed, with the Subscribe button. The create form offers minute time limits only to subscribers.
- Timer: the same one-off job per game deadline as item 6, so nothing new; with turns of minutes a real-time game's job may fire every few minutes, but only while it is played and only when someone misses the limit.
- Real-time quick games: built 2026-12-23 (Admin → Quick games has a turn time limit choice, days or minutes; made by the system user "Starfall", which needs no subscription). On AWS every player who joins one needs a subscription, as for any real-time game.
- Creators' extras (decided 2026-12-23). Only the creator needs the subscription; anyone may join their games, and playing stays free:
  1. Creating games: without a subscription, one game a week (the creator role comes with every account on AWS; lesson games and the admin's quick games do not count). Subscribers create as many as they like.
  2. Making themes (the Themes page: save, upload, offer) is for subscribers. Playing in a game that uses someone's theme stays free.
  3. Making star maps (the map editor: save, upload, offer) is for subscribers. Playing on any public map stays free; a one-off random map in the create form stays free (it is not saved). (The last point is Claude's reading; say if random maps should be for subscribers too.)
  4. Big games: more than 6 players, or a very large map (the 260-star size), need a subscribed creator.
  5. AI seats: without a subscription, at most 3 AI seats in a game; subscribers up to the map's limit.
- Free for everyone, never behind the subscription: joining games, the tutorial and guests, all the rules options, built-in looks, chat, invitation links, invitation-only games, quick games, help and accessibility, passkeys, deleting the account.
- A subscription that ends (cancelled or a failed payment): the player stays in real-time games already started (not removed mid-game) but cannot join or create new ones. Their maps and themes stay (and stay usable in games); they cannot make or change any until they subscribe again; the weekly game limit applies again.
- The local server keeps everything free, as now.
- Payments (decided 2026-12-23, after looking at how KnG sells the VCM Server and MIDI Player): FastSpring through KnG's existing store, not Stripe. FastSpring is the seller of record (it collects and pays sales tax and VAT); KnG's flow is tested in the sandbox (`~/Projects/KnG/Prompts/FastSpring_implementation.md`).
  - In the KnG store: a Starfall subscription product (monthly, yearly) and its own Popup Checkout.
  - The billing code and its Terraform live in the private KnG repo (e.g. `src/starfall_billing/`, `terraform/starfall_billing.tf`), never in this public repo; it reuses the FastSpring API credentials and webhook secret KnG already keeps in SSM. Written fresh on KnG's pattern, not copied into this repo.
  - A billing Lambda of its own (function URL):
    - after the checkout popup closes, the browser sends it the order reference with the player's Cognito token; it checks the token, confirms the order with FastSpring's Orders API, and marks that account subscribed;
    - FastSpring webhooks (signature checked, as KnG's) for renewal, failed payment and cancellation mark it subscribed or not (check the exact subscription event names in FastSpring's docs). A separate webhook from VCM's; each ignores the other's products.
  - The billing Lambda updates the player's own record in Starfall's users table directly (fields such as `subscribed_until` and `fastspring_subscription`), so the change shows at once. Its IAM role may update only those fields of that table (a `dynamodb:Attributes` condition). Starfall's Terraform puts the table's name and ARN in SSM for the KnG Terraform to read. Fallback if that is not workable: a Cognito group "subscriber".
  - Cancelling and card changes: FastSpring's own customer account page (a link from Account), no billing pages of ours.
  - This public repo has only the Subscribe button with FastSpring's popup script (the store name is public), the billing URL, and code that reads `subscribed_until`.
- Check before building: FastSpring's fee for subscriptions in KnG's terms; the privacy page updated for payments (FastSpring as seller), and checked.

### 8. Ads (AWS only)

- Ads only when running on AWS; never on the local server. Players with a subscription (item 7) see none.
- Where (R44-8 in Done.md): the games list, Help and between turns; never on the map while playing. Who: everyone without a subscription, guests included. The game is for 13 and up.
- Signing up for Google AdSense (once Starfall is live on AWS with its privacy page; the applicant must be 18 or older):
  1. Sign in at adsense.google.com with a Google account and add the site. AdSense takes a whole domain, not a subdomain: the KnG domain is the site, and once it is approved the `starfall.` subdomain can show ads too (check this in AdSense's help when applying). So the KnG site's own pages must meet the content rules as well.
  2. Payee details: name and address (KnG Consulting or you), and US tax information (W-9) in AdSense's Payments section.
  3. Prove the site is yours: the AdSense code snippet in the page head (or its meta tag), and an `ads.txt` file at the root of the KnG domain (on the KnG site, not on starfall.) with the line AdSense gives.
  4. Google reviews the site: days to a few weeks. It wants original content, clear navigation, a privacy page, and nothing against its policies.
  5. After approval: ad units placed by hand (Auto ads suit a single-page app badly). Ads between turns: apply to Google's H5 Games Ads (the Ad Placement API, made for web games), which needs its own approval; until then, ordinary ad units only.
  6. Consent: AdSense's own Privacy & messaging tool (a Google-certified consent banner, free) for players in the EU, UK and Switzerland, and its US state privacy messages.
  7. Payment: Google mails a PIN to the address once earnings reach US$10; it pays once the balance passes US$100.
- The Subscribe button and its wording gain "no ads" once this is done.
- Check before building: the privacy page rewritten for ads and cookies (the ad company's data use, consent), and checked.

### 9. Raise test coverage

Target: more than 90% line, branch and function coverage, for the server (`engine/`, `app/`, the local server) and the Svelte client.

- Server measured with `pytest-cov` (`--cov-branch` for branches); function coverage from coverage.py's per-function report.
- Client measured with Vitest's coverage (lines, branches, functions), plus Playwright click-through tests.
- Known gaps now (2026-12-22, 87% lines overall): `local/server.py` HTTP routes 0%, `app/play.py` 55%, `app/auth.py` 62% (the system password check needs a mock).
- Once reached, a test run fails if coverage drops below the target.

---

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–40 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
