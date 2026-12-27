# Done

## 2026-12-22

- Q&A rounds 1–3 completed in ToDo.md; decisions recorded.
- Directory tree, git repo, README, .gitignore created (branch `work/project-skeleton`).
- Step 2 rules digest: private digest, Server/data JSON (map, star cards, random generation, standard rules, expanded tech, scenarios, optional rules), map extraction tool; errata in ToDo Round 6.
- Round 6 errata folded; data files updated (star name spellings, factory/ISW/emigration/command-range notes).
- Round 10 folded; turn-resolution design approved (alliances open).
- Round 11 folded; alliances designed; design complete.
- Engine piece 1: hex grid, map loading, pathfinding and route legality (`Server/engine/`), 29 pytest tests passing. Local test env: `cd Server && python3 -m venv --without-pip .venv && pip --python .venv/bin/python install pytest` (no `python3-venv` package on this box), run `.venv/bin/python -m pytest`.
- Engine piece 2: rules data access, deterministic RNG (seed+counter, logged), game state (JSON round-trip), game setup (standard and Space Gamer #2 scenarios, shuffled decks, random AI level, advantages), opening purchase. 46 tests passing.
- `run.sh` (setup/test/build/run/all/status) and VS Code tasks, settings and launch configs.
- Engine piece 3: orders (split, merge, dissolve, move), validation (routes, destinations, command range, redirects), simultaneous movement with clouds, enemy stops, simultaneous arrivals, persisted routes. 70 tests passing. Space Gamer #2 start now places fleets at the home star.
- Engine piece 4: exploration (risk, cards or random tables, contacts, sightings). `turn.py` (movement then exploration), `view.py` (basic fog of war and private reports). 88 tests.
- Minimal dev viewer: `Server/local/server.py` (stdlib HTTP, dev login stub player1-3, LAN reachable) and `Client/viewer/index.html` (canvas map, no hex outlines, dotted routes with solid/hollow dots, command-range boundary, pan/zoom/pinch). `./run.sh run` starts it on port 8080.
- Engine piece 5: ship combat (`engine/combat.py`): attack table, simultaneous barrage rounds, targeting modes, Improved Ship Weaponry re-fire, withdrawal by standing order, server-picked retreat hex and destination, stalemate rule, 3-sided battles, no-warship case, standing orders (player level). Turn runner runs combat after exploration. 109 tests.
- Rule G advantages named (beavers, bwbach, alp, badgers); badgers limited to first round.
- Sides data (`Server/data/sides.json`: Beavers brown, Bwbach silver, Alp green, Badgers red) shown in the viewer. Engine piece 6: debarking (known planet or conditional "want"), colony attacks (bases, shields, conquest, stop-after-N, factory option), end-of-turn upkeep (capacity, conquest reversion/transfer, abandonment). 129 tests.
- Viewer: clouds drawn as one continuous soft layer per cloud group (prebuilt blurred layer, cached), no longer a set of separate blobs.
- Viewer and engine: fleet names (default names, rename, unique per player; shown in all reports), places shown as star names or (X, Y) from the map centre instead of grid labels, "Fleet 'name' at (X, Y) in transit to 'star'", "Fleet 'name' arrived at 'star'", Colonize panel (planet or best-planet-found, count). `turn.validate_orders` checks debark and standing orders at submission. 134 tests.
- Viewer: End turn warns (confirm dialog) when orders are unsent or when no orders were sent this turn.
- Viewer: real-valued (X, Y) coordinates (1.0 = one hex), straight dotted routes (bends only where the route goes around stars or clouds), "Manage fleets" popup (drag or tap ships between fleets at one place, new fleets, naming). Server `/api/reorganize` applies it immediately before turn 1 (all-or-nothing); later turns it becomes split/merge orders. 135 tests.
- Engine and viewer converted to real distance (no hexes): `space.py` (geometry, cloud routing), `travel.py` (one turn of travel), `gamemap` converts the original map's hex labels to coordinates once; fleets have `pos` and `at`; movement, combat retreat, exploration, view and the viewer all use real distances; waypoints supported in routes. 138 tests.
- Viewer: auto-skip turns when a player can do nothing (engine `turn.can_act`), orange command-range boundary, stars pulse independently, click a star for its card, history grouped by turn (collapsible). 139 tests.
- Production and research: engine (`production.py`: growth, IP, emigration with bonus, ships, installations, research with prerequisites, defaults for a missed submission), dev server endpoint and viewer production dialog; production phase follows turns 4, 8 ... 40. 159 tests.
- Viewer: Colonies panel; research grouped by track with each tech collapsible (owned, in progress, available, locked shown under their track); all panels always shown ('None' when empty). 162 tests.
- Fleet reorganization now applies immediately on any turn (fixes stacked reorganizations conflicting in one order set).
- Production screen offers every ship and installation, enabling those whose tech the current plan's research completes (spend in the same phase); live factory cost and limit. 164 tests.
- Production is now per colony: each colony produces every 4 turns from its settling turn; research progress is per colony and an owned tech works at all colonies at once; Colonies panel, star card and map ring show when production is due. 168 tests.
- Ravage order (rule 4.4.10): kill people of a colony you hold as conqueror, 1/3/5 million per corvette/cruiser/dreadnought at the star per turn; star-card control in the viewer; reports for both sides. 174 tests.
- AI players: rule-based, four levels (cowardly, cautious, balanced, aggressive, or random), same fog of war as humans; dev server seats via STARFALL_SEATS (default adds one balanced AI). Fix: a landing order may name a fleet split off in the same orders. 184 tests.
- Accounts, lobby, game creation and admin screen: SQLite storage (`Server/app/storage.py`), sign-up/sign-in with session cookies, first user `$USER` with every role signing in through PAM, admin can mark any user for PAM sign-in, roles join/view/creator/admin, create/join/leave/start/delete games with seats (open, invite, AI), side choice, visibility, deadline (missed turn kicks with the game policy), opening purchase option; turns resolve when every human has ended theirs; admin page with roles, disable, reset password, feedback list. Viewer moved to game.html?g=<id>; lobby.html and admin.html added. Optional HTTPS (self-signed). `./run.sh dev` for test users and a demo game. 195 tests.
- Sessions use an Authorization: Bearer header instead of a cookie (token in local storage, or in the URL fragment between pages when storage is blocked).
- Sessions end after 15 idle minutes (each action extends; background checks do not) and 12 hours after sign-in; expired sessions are cleaned up; the sign-in page says why. 197 tests.

## 2026-12-23

- Items 7 (real client), 8 (tutorial mode) and 9 (creators' star maps, more than 4 players, shared races) closed; details at the end of this file.
- Items 10 (twelve real-star maps) and 11 (creators' themes) closed; details at the end of this file.
- Turn time limits in minutes (real-time games), skip or kick on a missed limit, time left and settings on the games list and in the game.
- Rounds 43 (passkeys, outside sign-in), 44 (follow-ups) and 45 (real-time games: every player subscribes) answered; moved to the end of this file.
- Guests: "Try the tutorial" on the sign-in and Help pages makes a guest (no password, lessons only, `app/guests.py`); 5 an hour from one address; deleted with their lessons a week after their last action; registering from the same browser keeps the lessons. Closed 2026-12-23 (testing by the user continues; problems come back as new items).
- Quick games for visitors (admin) closed; details at the end of this file.
- Copy an invitation link closed; details at the end of this file.
- Passkeys on the local server closed; details at the end of this file.
- Deleting accounts and old games closed; details at the end of this file.
- Privacy and license pages closed; details at the end of this file.
- Games can start by themselves when every seat is taken: the creator's choice on the create form ("Start the game"); quick games always do, and no longer start after a week with AI.
- Quick games: the admin picks the turn time limit (days, or minutes for real-time quick games).
- Smaller game records, no more star cards (closed): no random-number log, compact reports, planets always generated, a Sol-like home system for the quick start.
- Keep finished games for 90 days (closed): deleted with their chat by the daily run; the game's page shows the date.
- Show / Hide button on password fields (closed).
- Games page (asked 2026-12-23): Learn to play starts folded (open for guests); Your games, Open games and Other games fold (remembered on the device); filters (name, turn time, creator, seats, open seats, state, waiting for my move, map) and sorting (created newest or oldest, name, creator, started, last turn played) (`Client/src/lib/gamefilter.ts`, `GameFilters.svelte`); the list summary gained `started` and `last_turn_at`. Game cards sit in columns on wide screens.
- Wide screens (asked 2026-12-23): the Account page lays its sections out as panels side by side (one column on phones); Help, Privacy and License are widened from 380 px to a reading width (46rem).
- Solo quick games against N AIs (closed); Filter… buttons and more filters on the Games page.
- Quick solo game (asked 2026-12-23): a button on the Games page for creators makes and starts a game against 1 to 7 AIs (random levels, races at random, generated map, standard rules, no time limit, invitation only, named with the date and time, e.g. "Solo game against 3 AIs, 2026-12-23 10:25") and opens it (`Client/src/lib/quick.ts` `soloGameBody`).
- Items 6 and 7 built 2026-12-23 (AWS backend; subscription rules with subscriptions set by hand); not deployed: Docs/aws-setup.md is the owner's step list. 7a (the sale) stays open.
- Looks (decided 2026-12-23, replaces R40-6's "each player may switch for their own screen"): a look the creator picks for a game is what every player sees in it; a game without one ("Account look", the default) uses each player's own look from their Account page, as all other pages do.
- Daily feedback email to all admins (2026-12-23): `Server/app/digest.py`; Amazon SES on AWS (13:00 UTC; admins verify their address once), any SMTP account on a server (skipped without its settings; an error is logged only).
- Starfall is live on AWS at https://starfall.kng-consulting.com (deployed by the owner, 2026-12-23).
- Test coverage (item 9, 2026-12-23): more than 90% of lines, branches and functions, for the server and for the client; `./run.sh test` fails below that. Server: `pytest-cov`, `Server/tools/check_coverage.py`. Client: unit and Playwright tests added up (`Client/scripts/coverage.sh`); branches that Svelte's compiler adds are left out of the check, and the figure with them is printed beside it; the service worker is tested but not measured. Found and fixed on the way: a picture uploaded on the Themes page did not refresh the preview and the checks.
- Item 7a closed 2026-12-24: the subscription sale is live on FastSpring (US$12 a year).

---

# Decision history

Moved from ToDo.md on 2026-12-22: every question round (1–26) with the answers and the "Decisions Added" notes, unchanged. Later decisions override earlier ones (for example, hexes were dropped in round 20 and production became per colony in round 23).

# Claude's Questions and Suggestions (2026-12-22)

Fill in each **Answer:** line. Items marked *(default)* are what I will do if you leave it blank.

## Game rules and scope

1. **Players per game.** Rules say 2–4 players (best at 4). Support exactly 2–4, with the four entry hexes?
   - **Answer:**  Allow 2 to 4 initialy.  Longer term allow larger numbers.  Create "AI"s to allow play play with as little as one real person.

2. **Turn style.** 44 turns, simultaneous movement/orders in the original. Online options: (a) async, each player submits orders and the turn resolves when all have submitted or a deadline passes; (b) real-time live sessions. *(default: async with per-game deadline; cheapest on AWS and suits mobile.)*
   - **Answer:** Go with A

3. **Turn deadline.** Per-game setting chosen by the creator (e.g. 24h / 48h / none)? What happens on a missed turn: skip, auto-hold, or kick?
   - **Answer:** per game setting chosen by creator in days.  Missed == kicked.

4. **Optional rules.** Include "Optional_Rules_for_Stellar_Conquest.pdf" as per-game toggles? *(default: yes, toggles chosen at game creation.)*
   - **Answer:** yes

5. **Star map.** v1 uses the original map (22x17 hex). Random star system generation is in the specs; use the random generator for planet contents (instead of the physical Star Cards), or the original card decks? *(default: card-deck behavior, shuffled per game, server-side secret.)*
   - **Answer:** V1 use the original map. card-deck behavior, shuffled per game, server-side secret.  Give option to use random generator.

6. **Real-galaxy map option.** Which source: real stars within N light-years of Sol (e.g. HYG / Gaia catalog), projected into the hex grid? Make it a map "plug-in" (JSON map definition) so more maps can be added later. *(default: yes, JSON map definition; real-star map is a phase 2 item.)*
   - **Answer:** yes, phase 2

7. **Hidden information.** Server must hide other players' unexplored star contents, hidden forces, and research. Confirm fog-of-war enforced server-side (clients never receive hidden data).
   - **Answer:** yes, confirm fog-of-war.

8. **Combat.** Dice-based in the original. Server rolls dice using a secure RNG, with results logged for replay/audit. OK?
   - **Answer:** yes, ok

9. **AI / solo players.** Out of scope for v1, or wanted (fill empty seats)?
   - **Answer:** yes for V1 -- see answer to #1

## Accounts and permissions

10. **Sign-in.** Suggest Amazon Cognito (free tier covers 50k MAU, supports email/password and Google/Apple sign-in). Alternatives cost more or add code. OK?
    - **Answer:** Go with suggestion

11. **Registration approval.** "Permission to see games to join" and "permission to create a game" — should an admin approve new users, or is self-registration followed by a role grant by admin? *(default: self-register with email verification; role `player` can join; role `creator` granted by admin; role `admin`.)*
    - **Answer:** go with recommendation.

12. **Game visibility.** Public lobby, invite-only (link/code), or both? *(default: both, creator picks.)*
    - **Answer:** both: creator picks

13. **Who is the admin?** Just you initially?
    - **Answer:** just me intiailly

## Architecture (suggestions)

14. **Language.** Python for Lambdas (your first preference). Game engine as one pure-Python module (no AWS imports) so it is unit-testable and reusable. OK?
    - **Answer:** yes

15. **API.** API Gateway HTTP API (cheaper than REST) + Lambda, with Cognito JWT authorizer. WebSocket API for push notifications of "your turn" while a game page is open; otherwise polling. *(default: HTTP API plus polling every 30–60s; add WebSocket later only if needed.)*
    - **Answer:** go with reocmmendation

16. **Storage.** DynamoDB on-demand (pay per request, near-zero idle cost): tables for users, games, game state (one item per game, versioned for optimistic locking), orders, and a move log. Large static map files in S3. OK?
    - **Answer:** go with reocmmendation

17. **Order validation.** All orders go to a Lambda that loads state, validates against the rules engine, and rejects illegal orders. Clients only ever send intents, never state. Turn resolution runs in a separate Lambda triggered when the last order arrives or the deadline fires (EventBridge Scheduler one-shot). OK?
    - **Answer:** go with reocmmendation

18. **Edge.** CloudFront + S3 for the static client; CloudFront also in front of the API for TLS/caching of static map data. Lambda@Edge/CloudFront Functions only where needed (cost). OK?
    - **Answer:** yes, go with reocmmendation

19. **Domain name.** Do you have a domain to use (Route 53 / existing registrar)? Otherwise the default CloudFront URL for development.
    - **Answer:** will be under KnG

20. **Environments.** `dev` and `prod` as separate Terraform workspaces/state, in one AWS account or two? Which AWS profile/region? (KnG uses profile `claude-kng`; same account or a new one?)
    - **Answer:** ues, use KnG

21. **Terraform state.** S3 bucket + DynamoDB lock table, created by a small bootstrap module. OK?
    - **Answer:** go with reocmmendation

22. **Cost guardrails.** Suggest AWS Budget alarm (e.g. $10/month) and Lambda reserved concurrency limits. What monthly ceiling do you want?
    - **Answer:** no reserved. yes $10/month


## Client

23. **Framework.** Options: (a) plain TypeScript + SVG/Canvas, no framework (smallest, fast on mobile); (b) a light framework (Svelte or Preact) for UI panels, with SVG for the hex map. *(Recommend (b) Svelte + TypeScript + Vite, hex map in SVG, installable as a PWA.)*
    - **Answer:** go with reocmmendation

24. **Mobile UX.** Pinch-zoom/pan hex map, bottom-sheet panels for orders and records, PWA installable. Turn notifications via web push (optional). OK?
    - **Answer:** go with reocmmendation

25. **Player Record Sheet and Task Force Card.** Digital versions in the client (auto-tracked) instead of paper? *(default: yes, auto-tracked.)*
    - **Answer:** go with reocmmendation

26. **Artwork/counters.** The "Updated Counters" PDF is original art. Are you OK reusing it, or should I plan for new original graphics (SVG icons)? Also: do you hold rights to publish this game publicly, or is it private/friends-only?
    - **Answer:** reuse, we will start private/friends only -- likely generate our own art for public use.

## Project management and process

27. **Source control.** Git repo (`git init`) for StellarConquest? GitHub repo name and public/private? Prompts/ as a separate private repo like KnG? *(default: private GitHub repo; Prompts/ inside it.)*
    - **Answer:** go with reocmmendation

28. **Directory tree (proposed, for approval before I create it):**
    ```
    StellarConquest/
      Original Game Specs/      (existing)
      Prompts/                  ToDo.md, Done.md
      Client/                   src/ public/ tests/
      Server/
        engine/                 pure game rules (Python)
        lambdas/                handlers: auth, games, orders, resolve, lobby
        tests/
        data/                   maps, star cards, tech charts (JSON)
      Infrastructure/
        bootstrap/              Terraform state bucket/lock
        modules/                cognito, api, dynamodb, cloudfront, s3, scheduler
        envs/dev/  envs/prod/
      Docs/                     rules digest, API spec, architecture, ADRs
      ProjectManagement/        roadmap, milestones, decisions, risks
      Tools/                    scripts: map conversion, deploy, data extraction
    ```
    Adjust anything? (Your request names Client / Server / project management; I added Infrastructure, Docs, Tools.)
    - **Answer:** go with reocmmendation

29. **Rules digest.** Next step after the tree: I extract the PDFs (rules, charts, star cards, tech charts, random generation) into structured Markdown and JSON data under `Server/data/` and `Docs/`, then list ambiguities/errata for you to rule on (the 2021 rules text has OCR typos). OK?
    - **Answer:** go with reocmmendation

30. **Roadmap suggestion.** (1) Rules digest and data. (2) Engine + tests (no AWS). (3) Terraform skeleton + auth. (4) Game create/join API. (5) Client map viewer. (6) Orders + turn resolution. (7) Combat, production, tech. (8) Polish, mobile, real-galaxy map. Reorder?
    - **Answer:** go with reocmmendation, but fold in "Initial Development" section of ToDo.md to the plan.

## Working preferences (confirm for this project)

31. Prefix every message with a timestamp, recommend a model before each task, commit when work is done or when stopping to ask, and use `work/<name>` branches — all carried over from KnG. Apply here too? Any differences (e.g. PRs allowed)?
    - **Answer:** apply all, no differences at this time.  No need for PRs initially, when stable we will switch to them.

## Initial Development

(Your request, folded into the roadmap below.) For initial development and testing, if possible can we do it all local to this box and only when "stable" switch to AWS?

---

# Decisions So Far (folded from your round 1 answers, 2026-12-22)

- **Players:** 2–4 at launch; the map definition carries its entry hexes so larger games can be added later. AI players fill empty seats, so one human can play alone.
- **Turns:** async. The creator sets a deadline in whole days. The turn resolves early once every human has submitted. A human who misses a deadline is kicked (see question R2-2 for what happens to their position).
- **Rules:** the optional rules are per-game toggles chosen at creation.
- **Map and stars:** v1 uses the original 22x17 map. Star contents use shuffled card decks, per game, kept secret on the server. The creator may instead choose the random system generator. The real-galaxy map is phase 2, delivered as a JSON map definition.
- **Fog of war:** enforced on the server. Clients never receive hidden data.
- **Combat:** server-side secure RNG, with every roll logged for audit and replay.
- **Accounts:** Cognito with email verification. Roles are `player` (can join), `creator` (can create a game, granted by admin) and `admin` (you only). Games are public or invite-only, chosen by the creator.
- **Backend:** Python Lambdas. The engine is one pure-Python module with no AWS imports. API Gateway HTTP API with a Cognito JWT authorizer, and polling at 30–60 s (no WebSocket at first). DynamoDB on-demand, with large static data in S3. Orders are validated in a Lambda, and turn resolution runs in a separate Lambda started by the last order or by an EventBridge Scheduler deadline.
- **Edge:** CloudFront + S3 for the client, and CloudFront in front of the API.
- **AWS:** the KnG account (profile `claude-kng`), a subdomain under the KnG domain, separate dev and prod Terraform state, and a bootstrap module for the state bucket and lock table. A $10/month budget alarm. No reserved concurrency.
- **Client:** Svelte + TypeScript + Vite, hex map in SVG, installable PWA, pinch-zoom/pan, bottom-sheet panels, optional web push. The Player Record Sheet and Task Force Card are digital and auto-tracked.
- **Art:** reuse the original counters while the game is private or friends-only. Plan on generating our own art before any public release.
- **Process:** a private GitHub repo with Prompts/ inside it. Timestamps on every message, a model recommendation before each task, commit when done or when stopping to ask, and `work/<name>` branches merged directly. No pull requests until the project is stable, then switch to them. The directory tree in item 28 is approved.

## Roadmap (updated: local first, AWS when stable)

1. **Create directory tree**, `git init`, `.gitignore`, README, `work/` branch convention.
2. **Rules digest and data:** PDFs to Markdown and JSON, plus an errata list for you to rule on.
3. **Engine and tests (pure Python, no AWS):** map, star cards, movement, combat, production, tech and the scoring rules.
4. **AI players** in the engine (rule-based). They take their orders at turn resolution, so they need no connection.
5. **Local backend:** the same Lambda handlers run behind a small local HTTP server. Storage sits behind an interface with an in-memory/SQLite implementation (DynamoDB implementation added later). A dev-only login stub stands in for Cognito and a local timer for EventBridge.
6. **Client** against the local backend: map viewer, then orders, then record sheet, then lobby and game creation.
7. **Playtest locally** with you plus AIs. Rule fixes go back to the engine.
8. **Stable gate:** you declare it. Then Terraform skeleton, Cognito, DynamoDB storage adapter, CloudFront deployment on the KnG account, dev first and then prod. Switch to PRs here.
9. **Friends beta** (private), then art replacement, then the real-galaxy map and larger player counts.

---

# Round 2: Claude's Questions and Suggestions (2026-12-22)

## Game design

R2-1. **AI behaviour.** Suggest a rule-based AI with 2–3 difficulty levels (cautious / balanced / aggressive) chosen per seat at game creation. Seats are filled with AI up to 4. OK, or should difficulty be a single per-game setting?

- **Answer:** go with recomendation.  Let game creator specify difficulty level (with option for random pick of difficulty level)

R2-2. **A kicked player's position.** Options: (a) an AI takes over their empire (keeps the game balanced, recommended); (b) their empire is removed; (c) their ships and colonies freeze in place. Which?
   - **Answer:** Specify by game creator between a, b, and c

R2-3. **Kicked player and rejoining.** Can a kicked player be re-invited by the creator, taking back their seat from the AI?
   - **Answer:** give option to creator as to how many times a player can "rejoin" -- default should be 0

R2-4. **Turn deadline details.** The turn deadline is in days. Does the clock start when the previous turn resolves (recommended)? Minimum 1 day, maximum 14? Also a game "pace" for all-AI/hot-seat test games with no deadline?
   - **Answer:** go with recommenstion, except max is 30 days.

R2-5. **Ending a game.** Original ends after turn 44. Allow a shorter game length as a creator option (e.g. 20 / 32 / 44 turns), and allow early resignation by a player (their empire passes to AI)?
   - **Answer:**  Allow shorter games.  Allow games to go until only 1 human play and also to end on no  human players.

R2-6. **Spectators and replay.** Allow finished games to be replayed turn by turn from the move log (cheap, since we log everything)? Spectating live games is out for v1 because of fog of war. OK?
   - **Answer:** Nospectators.  Allow reply of finished games.  Allow new game based on old game settings and players.

R2-7. **Visible history.** Should each player see a per-turn report ("what happened to you") after resolution? Suggest yes, generated server-side and filtered to what that player may know.
   - **Answer:** go with recommendation

## Local development

R2-8. **Machine tooling.** I'll check what is installed (Python version, Node, Docker, Terraform) before planning. For local AWS emulation I suggest *not* using LocalStack (heavy, and some features need a paid plan). Instead keep a storage interface and test the DynamoDB adapter later against DynamoDB Local or `moto`. OK?
   - **Answer:** go with recommendation

R2-9. **Local login.** A dev-only login stub with a few fixed test users (admin, creator, player1–3), clearly disabled in deployed builds. OK?
   - **Answer:** Yes, might have other players on boxes on my LAN join.

R2-10. **Test tooling.** pytest (engine/server), Vitest (client logic), Playwright (browser tests, including a mobile viewport). OK?
- **Answer:** go with recommendation

R2-11. **Game state versioning.** If a rules fix changes the engine mid-game, running games must not break. Suggest each game records an `engine_version` and rule toggles at creation, and old engines are kept until their games finish (or games are replayed from the log). For local development it can be "wipe and restart". OK to start with the simple version?

- **Answer:** go with recommendation

## AWS and identity (for later, when stable)

R2-12. **Subdomain.** What is the KnG domain, and which name (e.g. `stellar.<domain>`)? Is the DNS zone already in Route 53 in the KnG account?

- **Answer:** yes, go with recommendation

R2-13. **Region.** CloudFront certificates must be in us-east-1. Is your KnG default region also us-east-1?
   - **Answer:** yes

R2-14. **Email.** Cognito's built-in email is capped at about 50 messages per day, which is fine for friends. Move to SES (your KnG SES setup) before any public release. OK?
   - **Answer:** keep capped until I say so

R2-15. **Social sign-in.** Email/password only for now; add Google/Apple sign-in later. OK?

- **Answer:** go with recommendation, how hard to add Google/Apple/facebook sign-in?

## Name and rights

R2-16. **Working name.** "Stellar Conquest" is a published game with a trademark holder. For the private friends version it's fine. Before a public release we need a new name plus new art, rules text in our own words, and a check on the rights. Suggest the repo, the code and the UI use a neutral codename now (e.g. `starfall` or your pick) so renaming later is trivial. Name preference?
   - **Answer:** Galatic Empire -- please check if already used.

R2-17. **Rules text.** The PDFs stay in `Original Game Specs/` and are not served by the app. The in-game help will be written in our own words. OK?
   - **Answer:** yes

## Process

R2-18. **Repo.** Private GitHub repo `gwlester/StellarConquest` (your KnG account naming)? Or another name given R2-16?
   - **Answer:** public like FindIt is ok

R2-19. **Start now?** Say "go" and I will do roadmap step 1 (tree, git init, README, ToDo/Done) and then step 2 (rules digest) on a `work/` branch. The model recommendation for step 2 is Opus 5.5, for the rest of the steps Sonnet 5.5.
   - **Answer:** if everything is answered, yes.


---

# Decisions Added (folded from round 2, 2026-12-22)

- **AI:** rule-based, three levels (cautious / balanced / aggressive). The creator sets the level per AI seat, or picks "random".
- **Kicked player:** the creator chooses per game: (a) an AI takes over, (b) the empire is removed, or (c) it freezes in place.
- **Rejoin:** the creator sets how many times a kicked player may rejoin. Default 0.
- **Deadlines:** 1–30 days. The clock starts when the previous turn resolves. Test games may run with no deadline.
- **Game end:** shorter games are allowed (turn count chosen by the creator). A game also ends when only one human is left, or when no humans are left.
- **Replay:** finished games can be replayed turn by turn from the move log. A new game can be started from an old game's settings and players. No spectators.
- **Turn report:** per player, generated by the server, and limited to what that player may know.
- **Local tooling:** no LocalStack. Storage interface, with the DynamoDB adapter tested later against DynamoDB Local or `moto`. Tests with pytest, Vitest and Playwright.
- **Local login:** dev stub with fixed test users (admin, creator, player1–3). LAN players may join (see R3-3).
- **Engine versioning:** each game records `engine_version` and its rule toggles. Local dev may wipe and restart.
- **AWS:** region us-east-1. Email stays on Cognito's built-in sender (about 50 per day) until you say to move to SES. Email/password sign-in first.
- **Rules text:** in-game help is written in our own words. The PDFs are not served by the app.

# Findings From My Checks (2026-12-22)

- **Name "Galactic Empire":** it is taken by many games. There is a 2023 PC game on Steam, a 2024 browser game, a 1979 Brøderbund game, a "Galactic Empires" multiplayer game and a pending USPTO filing for "GALACTIC EMPIRES" (class 41, not yet examined). Sources: [Epic listing](https://store.epicgames.com/p/galactic-empire-f23125), [Steam](https://store.steampowered.com/app/3627670), [MobyGames](https://www.mobygames.com/game/galactic-empires), [Justia trademark record](https://trademarks.justia.com/976/53/galactic-97653409.html). It is unsafe as a public name, but fine as a working codename. A proper clearance needs a USPTO TESS search, which I can't do from here. See R3-1 for alternatives.
- **Google/Apple/Facebook sign-in (your R2-15 question):** Cognito supports all three as federated identity providers through its hosted login page. Google: easy (a Google OAuth client ID plus about 20 lines of Terraform). Facebook: easy for testers; public use needs Meta app review. Apple: hardest (a paid Apple Developer account at $99/year, a signing key to maintain, and a verified domain). Cost: free-tier limits differ for federated users, so I will check the current Cognito pricing before we enable it (I have not verified it). Suggest: email/password at launch, Google first when friends ask, Apple/Facebook only for a public release.
- **This machine:** Python 3.14.4, Node 26.13.0 and git 2.53 are installed. **Missing:** Docker, Terraform, AWS CLI, GitHub CLI (`gh`). None are needed for the local phase. Terraform, the AWS CLI and `gh` are needed at the stable gate (and `gh` for creating the repo). I will not install anything until you say so (R3-5).
- **FindIt repo:** it's `gwlester/FindIt` on GitHub. I can't check whether it's public from here (no `gh`).

---

# Round 3: Claude's Questions and Suggestions (2026-12-22)

R3-1. **Codename and public name.** "Galactic Empire" is crowded, as noted above. Suggest using it only if you love it, otherwise a distinctive codename. Candidates: `Starfall`, `Hexarch`, `Ember Reach`, `Far Colonies`, `Sol Frontier`. Which should the repo, code and UI use now? (A rename later stays cheap if the name lives in one config file.)

- **Answer:** Go with `Starfall`

R3-2. **Public repo and copyrighted material.** If the repo is public, the PDFs in `Original Game Specs/` and the original counter art would be redistributed publicly, which we should not do. Suggest: `Original Game Specs/` and any extracted original art stay local only (in `.gitignore`), and the public repo holds only our own code, our own data files, and rules written in our own words. The extracted rules digest (tables of costs, odds and so on) is a gray area, so it also stays out of the public repo until you decide (R3-6). Also, Prompts/ would be public. OK, or keep Prompts/ in a separate private repo as in KnG?
   - **Answer:** Go with suggestion.  Generate our own equivelant artwork now. Rewrite rules text as appropriate to not violate copyright.

R3-3. **LAN players.** The local server will listen on your LAN so other machines can join with the dev login. Is that OK on a trusted home network? (The dev login lets anyone on the network sign in as any test user, so I'd add a simple shared "LAN passcode" for the dev server.)
   - **Answer:** yes, that is ok.  No need for LAN passcode.

R3-4. **Domain (R2-12 was not answered).** What is the KnG domain, and what subdomain should the game use (e.g. `<codename>.<kngdomain>`)? Is the DNS zone in Route 53 in the KnG account? Only needed at the stable gate, so "later" is a fine answer.
   - **Answer:** starfall.kng-consulting.com/

R3-5. **Install tools.** Terraform, AWS CLI and `gh` are needed later, not now. Install them when we reach the stable gate. OK? (Docker is not required by this plan.)
   - **Answer:** "gh" is now installed.

R3-6. **Rules digest scope.** Because the repo may be public (R3-2), suggest I write two things: (1) a private digest in `Docs-private/` (gitignored) with exact tables and ambiguities, and (2) data files the engine needs (costs, odds, charts) in `Server/data/`. The rules numbers are facts the engine must have. OK to put the game-mechanics numbers into the public repo, or keep `Server/data/` out of it too?
   - **Answer:** go with suggestion.

R3-7. **Python version.** This machine has Python 3.14. Lambda's newest runtime may lag behind, so I'll develop on 3.13-compatible code (verify the Lambda runtime list at the stable gate). OK?
   - **Answer:**  go wiht 3.14, we will not go to AWS until Lambda supports 3.14

R3-8. **Start now?** Not everything is answered (R3-1, R3-2 and R3-6 change what goes in the repo). If you answer those three, I'll start step 1 (tree, `git init`, README, `.gitignore`, ToDo/Done) on a `work/` branch. Recommended model: Sonnet 5.5 for step 1, Opus 5.5 for step 2 (the rules digest).
   - **Answer:** if all answers are ok. yes start now.  Otherwise continmue Q&A


---

# Decisions Added (folded from round 3, 2026-12-22)

- **Codename:** Starfall (kept in `project.json`).
- **Public repo:** `Original Game Specs/`, `Docs-private/` and any original art are gitignored. We make our own artwork now and write the rules text in our own words. Prompts/ lives in the public repo.
- **Game data:** the numbers the engine needs go in `Server/data/` (public). The exact-table digest goes in `Docs-private/` (local only).
- **LAN:** the local server listens on the LAN with the dev login and no passcode.
- **Domain:** `starfall.kng-consulting.com`. The zone's location in Route 53 is checked at the stable gate.
- **Tools:** `gh` is installed. Terraform and the AWS CLI are installed at the stable gate.
- **Python:** 3.14. We go to AWS only once Lambda supports 3.14.

# Status (2026-12-22)

Roadmap step 1 is done on branch `work/project-skeleton`: directory tree, `git init`, README, `.gitignore`, `project.json`, ProjectManagement files, Done.md. See [ProjectManagement/roadmap.md](../ProjectManagement/roadmap.md).

# Round 4: Questions and Suggestions

R4-1. **GitHub repo.** `gh` is logged in as `gwlester`. Create a public repo `gwlester/Starfall` and push? Publishing is hard to undo, so I'm waiting for your yes. (Name: `Starfall` or `StellarConquest`? The local folder keeps its name either way.)

- **Answer:** use `Starfall`. Create a public repo `gwlester/Starfall` and push.

R4-2. **Step 2, the rules digest.** The work: read all 11 PDFs and produce (a) a private digest in `Docs-private/`, (b) JSON data files in `Server/data/`, and (c) an errata/ambiguity list in this file for you to rule on. Some PDFs are scanned or chart-heavy, so I may need to read them as images. Recommended model: Opus 5.5. Go?
   - **Answer:** go with recommendation.

R4-3. **Own artwork.** Suggest simple, clean vector (SVG) icons, generated by code/hand-written SVG: five star colors, planets by type, three warships, scout, transport, command post, task force. Style: flat, high-contrast, readable at phone size. Any style preference (retro sci-fi, minimal, realistic)? Or use an image-generation AI for concept art and I'd produce the SVGs? (Per your "use other AIs when appropriate" rule.)
   - **Answer:** please produce a set in each style -- let the game creator pick.  You can use another free AI if you want for the concept then convert.

R4-4. **Naming of game terms.** To stay clear of the original's wording, should I rename things in the UI (e.g. "Corvette", "Fighter", "Death Star" are generic or loaded: "Death Star" is a Star Wars trademark)? Suggest renaming at least "Death Star" (e.g. "Dreadnought" or "Planetbreaker") and keeping the other terms. OK, or give your own names?
   - **Answer:** yes, rename -- use generic historic naval terms


---

# Decisions Added (folded from round 4, 2026-12-22)

- **Repo:** public `gwlester/Starfall` on GitHub.
- **Step 2 model:** Opus 5.5 for the rules digest.
- **Art:** several selectable art styles, chosen by the game creator. Each style is a full icon set (SVG). Concept art may come from another free AI, converted to SVG by me.
- **Terms:** generic historic naval terms replace loaded names. Proposed mapping (confirm in R5-1): Scout -> Scout, Colony Transport -> Transport, Corvette -> Corvette, Fighter -> Cruiser, Death Star -> Dreadnought, Task Force -> Task Force, Command Post -> Naval Base.

# Round 5: Questions and Suggestions

R5-1. **Term mapping.** Confirm or change: Scout, Transport, Corvette, Cruiser (was Fighter), Dreadnought (was Death Star), Task Force, Naval Base (was Command Post). Also rename the planet types (Terran / Sub-Terran / Minimal-Terran / Barren) in UI text? Suggest keeping "Terran"-style names only if they are generic; otherwise e.g. Garden / Marginal / Hostile / Barren. Tell me yours.
   - **Answer:**  Terran is generic enough.

R5-2. **Art styles.** Suggest three starting sets: (1) Retro sci-fi (bold outlines, neon on dark), (2) Minimal flat (simple shapes, light/dark themes), (3) Naval chart (parchment and ink, as an old navigation map). Add or swap any? Each style also needs a hex-map look (colors, grid, star glyphs).
   - **Answer:** go with what you listed -- at least for now.

R5-3. **Step 2 and the model.** I'm running on Sonnet 5.5 and can't switch my own model. For the rules digest, please switch the session to Opus 5.5 (`/model`), then say "go". Or tell me to run it on Sonnet 5.5 anyway.
   - **Answer:** if all answers are ok, tell me ans I will swith model to Sonnet for that phase.


---

# Decisions Added (folded from round 5, 2026-12-22)

- **Terms (final):** Scout, Transport, Corvette, Cruiser, Dreadnought, Task Force, Naval Base. Planet types keep the Terran / Sub-Terran / Minimal-Terran / Barren names.
- **Art styles (for now):** Retro sci-fi, Minimal flat, Naval chart. Each includes a hex-map look.
- **Step 2 (rules digest):** all questions are answered. Waiting for you to switch the session model.

# Ready to Start Step 2

Step 2 is the rules digest. To start, switch the session model with `/model` and tell me "go". Your last answer said "Sonnet", but my recommendation was Opus 5.5 for this step because it needs careful reading of charts and rules. Which do you want?
   - **Answer:**


---

# Decisions Added (2026-12-22, during step 2)

- **Maps:** no hex outlines drawn on our maps (your note). The hex grid still exists for movement. The UI can show a hover or selection highlight of the hex under the pointer.

# Step 2 Status (2026-12-22)

Done on branch `work/rules-digest`:
- **Private digest:** `Docs-private/rules-digest.md` (local only).
- **Public data in `Server/data/`:**
  - `maps/original.json`: 54 stars with hex and color, 8 cloud groups and 4 entry hexes, extracted by `Tools/extract_original_map.py` from the local PDF.
  - `star_cards.json`: 78 cards.
  - `random_star_systems.json`
  - `rules_standard.json`: prices, attack table, research, movement, growth and scoring.
  - `research_expanded.json`: the expanded technology variant.
  - `scenarios.json`: the standard start and the Space Gamer #2 start.
  - `optional_rules.json`: rules A–H, summarized in our words.

The engine can't be finished until the questions below are answered. Errata items have a recommended answer, so "go with recommendation" is fine.

# Round 6: Rules Errata and Online Adaptation

## A. Turn structure (biggest design decision)

R6-1. **Simultaneous vs sequential turns.** The original is sequential: player 1 does a whole turn, then player 2, and so on. With deadlines of several days, a sequential game takes up to 4× longer. **Recommend simultaneous turns:**
1. All players submit orders.
2. All movement resolves at once, step by step. Ships stop on entering a star hex that holds enemy ships, even if both arrive in the same step.
3. Then exploration, combat, colony attacks and debarking run, in the original order.
OK?
   - **Answer:**

R6-2. **Who is the "attacker" in simultaneous combat?** The original attacker is the moving player. Recommend: in each contested star hex, both sides fire at the same time each round, as in the original where destroyed ships still fire back. The side that arrived this turn withdraws first. If both arrived, the side with fewer warships withdraws first. OK?
   - **Answer:**

R6-3. **Combat decisions without being online.** The original lets players pick targets and decide each round whether to withdraw. Recommend standing orders set per task force or star hex:
- **Targeting:** spread fire, focus the strongest, or focus the weakest.
- **Withdraw rule:** never, after N rounds, or when outnumbered by X:1.
- **Retreat hex:** the server picks the adjacent hex. The original lets the enemy choose it. Recommend the server picks the hex farthest from friendly support, which keeps the original's intent.

Sensible defaults are applied when none are set. OK?
   - **Answer:**

R6-4. **Colony attack decisions.** Same idea: a standing order to attack or not, and "stop after N rounds". The defender's order to destroy their own factories if the colony is about to fall is also a standing order. OK?
   - **Answer:**

## B. Errata between documents

R6-5. **Factory price.** The price schedule says 3 IP; the tech chart says 4 IP (3 with Robotic Industry). Recommend 4, and 3 with Robotic Industry.
   - **Answer:** go with recommendation

R6-6. **Factories need Industrial Technology?** The tech chart says yes, and the rules list only transports, scouts and corvettes as buyable without research. Recommend yes. (So the 25 IP start bonus can't buy factories.)

- **Answer:** go with recommendation

R6-7. **Improved Ship Weaponry.** The rules say a missed shot may fire again once at the same target. The tech chart says "two barrages per attack". Recommend the rules version (re-fire on a miss).

- **Answer:** go with recommendation

R6-8. **Clouds.** The rules say 7 clouds; the map has 8 groups. I'll use the map as drawn. OK?
   - **Answer:** use map

R6-9. **Emigration bonus wording.** "For every 3 million placed in transports, up to its bonus limit, +1 million is gained." Recommended reading: bonus = min(floor(emigrants ÷ 3), limit), where limit = growth + 3. OK?

- **Answer:** go with recommendation

R6-10. **"Controlled Climate" vs "Controlled Environment" technology.** These are the same tech under two names. I'll use one name (our own wording later).

- **Answer:** go with recommendation

R6-11. **Unlimited Ship Range reduced price** is "40 with 5 hex speed, up". Recommend: the 40 price applies with any speed of 5 or more.

- **Answer:** go with recommendation

## C. Online simplifications

R6-12. **Counter stock limits** (27 scouts, 136 transports, 42 corvettes, 42 cruisers, 27 dreadnoughts, 15 task forces). These were limits of the physical box. Recommend dropping the ship limits, but keeping a task-force cap of 15 as a UI sanity limit (or dropping it too). Which?

- **Answer:**go with recommendation

R6-13. **Command posts.** The original makes them visible markers, so they reveal your colonies. The server can check range secretly, so recommend the tournament rule by default: range is traced to any own colony (or the entry hex) and nothing is revealed, with visible command posts as a game toggle. Also: should a non-scout move that ends beyond range be **rejected** (recommended) rather than destroying the ship as in the original?

- **Answer:** go with recommendations

R6-14. **Ship destinations (communication rule).** The server enforces this: ships get a destination star and a shortest route, and the route can only change at star hexes until Unlimited Communication. The client offers only legal routes. OK?

- **Answer:** go with recommendation

R6-15. **Borrowing star cards.** In the original, a card for an explored star is "lent" between players. Online: each player who explores the star sees the same planets. No change in effect, just confirming.

- **Answer:** go with recommendation

R6-16. **Turn reports reveal.** In the original, battles are fought in front of everyone ("for convenience"). Online, only the participants see a battle. Same for "examine ships passing a colony": only the colony owner is told. OK?

- **Answer:** go with recommendation

## D. Variants and names

R6-17. **Expanded technology variant.** It adds immobile defence ships, Mega Missile Base, Improved Defense, Advanced Ship Range, Planet Climate Control and Scout +1 speed. Offer it as a game toggle? Note that its price list contradicts itself (Mega Missile Base 25 vs 30; recommend 30).

- **Answer:** Offer as a toggle. go with recommendation for cost.

R6-18. **Names in the expanded variant.** It has its own immobile "Cruiser" (fighter-strength), which clashes with our Cruiser. Recommend these immobile ships use: Patrol Boat (class 1), **Gunboat** (class 2) and **Monitor** (class 3), all historic naval terms. OK?

- **Answer:** go with recommendation

R6-19. **Space Gamer #2 start** (a 40 M home colony at a yellow star, extra ships and techs). Offer it as a "quick start" scenario toggle?

- **Answer:** go with recommendation

R6-20. **Star names.** These are real star names, which are public and fine to keep. The two source maps disagree on spelling (Kapetyn/Kapetin, Cephei/Caphei, Hamal/Hamai). I'll use Kapteyn (the real star's spelling), Cephei and Hamal. OK?

- **Answer:** go with recommendation

R6-21. **Optional rule G (racial advantages)** is tied to entry hexes. With AI players and creator-chosen seats, should advantages be picked by the player, assigned by seat, or random? 

- **Answer:** allow game creator to chose if picked by the player, assigned by seat, or random.

R6-22. **Optional rule H2** (a central system guarded by neutral dreadnoughts) names Draconis (Q11), which is near the map center. Keep Draconis? Neutral ships would be a fifth "player" run by the server.
   - **Answer:** Go with recommendation.

## E. Next step

R6-23. Once these are answered, step 3 is the engine and tests in pure Python. Recommended model: **Opus 5.5** for the turn-resolution design (R6-1 to R6-4 make it subtle), then Sonnet 5.5 for the bulk of the coding and tests. Go?
   - **Answer:** wait until I say go


---

# Decisions Added (folded from round 6, 2026-12-22)

- **Errata:**
  - Factories cost 4 IP (3 with Robotic Industry) and need Industrial Technology.
  - Improved Ship Weaponry lets a warship that missed fire once more at the same target.
  - Use the map's 8 clouds.
  - Emigration bonus = min(floor(emigrants ÷ 3), growth + 3).
  - One name for the Controlled Environment tech.
  - Unlimited Ship Range costs 40 with any ship speed of 5 or more.
- **Online simplifications:**
  - No ship stock limits; task forces are capped at 15.
  - Hidden command range is the default, traced to any own colony or the entry hex. Visible command posts are a toggle. A move that ends out of range is rejected.
  - The server enforces destinations and routes.
  - Every player who explores a star sees the same planets.
  - Battles and colony sightings are reported only to the players involved.
- **Variants:**
  - The expanded technology variant is a game toggle, with Mega Missile Base at 30.
  - Its immobile ships are Patrol Boat, Gunboat and Monitor.
  - The Space Gamer #2 start is a "quick start" scenario toggle.
  - Star names: Kapteyn, Cephei, Hamal. Done in the data and the extraction tool.
  - Optional rule G: the creator chooses whether advantages are picked by the player, assigned by seat, or random.
  - Optional rule H2: Draconis is the guarded system, and a server-run neutral side holds it.
- **Step 3:** waits until you say go.

# Round 7: Open Items

R7-1. **R6-1 to R6-4 are still unanswered** (just above section B). They decide how a turn works online, so the engine can't start without them. In short:
- **R6-1:** everyone submits orders and they resolve together (recommended), instead of players taking turns one after another.
- **R6-2:** in a contested star, both sides fire at once each round.
- **R6-3:** combat choices (targets, when to withdraw) come from standing orders you set ahead of time, with defaults.
- **R6-4:** the same for colony attacks.

"Go with recommendations" on R6-1 to R6-4 is enough, or tell me what to change.

- **Answer:** go with recommendations for all, sorry I missed them.

R7-2. **Movement display without hex outlines.** Since the map has no hex outlines, suggest:
- When a ship or task force is selected, its reachable hexes this turn get a soft tint.
- The planned route is drawn as a dotted line with step dots.
- The command-range limit is a faint boundary line.
- The hex under the finger or mouse gets a subtle highlight.

OK?
   - **Answer:** never show hex or hex outline, go with only:
        - The planned route is drawn as a dotted line with step dots.
        - The command-range limit is a faint boundary line.


R7-3. **Neutral side (rule H2).** Its dreadnoughts never move. They fight anyone entering Draconis and regenerate to 5 at each production turn if the attack failed. Is that the right reading? ("If attempts to conquer the system fail, lost neutral death stars are replenished.")
   - **Answer:** go with recommendation.

R7-4. **AI players and the hidden-information rules.** AI players get exactly the same fog-of-war view as a human: no cheating AI, even at the "aggressive" level. Difficulty comes from better decisions only. OK? (Alternative: a "hard" level that gets small bonuses, such as extra starting IP.)
   - **Answer:** yes, go with recommendations


---

# Decisions Added (folded from round 7, 2026-12-22)

- **Turns (R6-1 to R6-4):** all orders are submitted and resolved simultaneously. Movement resolves step by step, and a ship stops on entering a star hex that holds enemy ships. Then exploration, ship combat, colony attacks and debarking, in that order.
- **Combat:** in each contested star, both sides fire at once each round. The side that arrived this turn withdraws first; if both arrived, the side with fewer warships does.
- **Combat orders:** targeting, withdrawal and colony attacks come from standing orders, with defaults. The server picks the retreat hex.
- **Map display:** hexes and hex outlines are never shown. The planned route is a dotted line with step dots, and the command range is a faint boundary line. No reachable-area tint and no hover highlight.
- **Neutral Draconis guards (H2):** 5 dreadnoughts that never move and fight anyone who enters. They are replenished to 5 at each production turn if not conquered.
- **AI:** same fog of war as humans, no cheating. Difficulty comes only from better decisions.

# Round 8: Questions and Suggestions

R8-1. **Picking a destination without visible hexes.** Until a player has Unlimited Ship Communication, destinations must be stars anyway, so the player taps a star. After that tech, suggest the player taps any point on the map and the server snaps it invisibly to the hex underneath. The route line shows where the ship will end up. OK?
   - **Answer:** yes, go with recommendation

R8-2. **Showing this turn's reach.** Without a tint, suggest the route's step dots are solid for this turn's movement and hollow for later turns, so the player sees where the ship stops this turn. OK?

- **Answer:** yes, go with recommendation

R8-3. **Default standing orders.** Suggested defaults when a player sets none:
- **Targeting:** spread fire evenly, warships first.
- **Withdraw:** when the enemy's total combat strength is at least 3× ours after a round. Never withdraw if we are defending a star with our own colony.
- **Colony attack:** attack if we have warships there, and keep going until bases are gone or our warships are.
- **Defender destroying own factories:** never by default.
OK, or change any?
  - **Answer:** yes, go with recommendation

R8-4. **Step 3 (engine).** All design questions are now answered. Say "go" when ready. Model: Opus 5.5 for the turn-resolution design, then Sonnet 5.5 for the bulk of coding and tests. Planned order:
1. Hex grid and pathfinding.
2. Game state and setup.
3. Orders and their validation.
4. Movement.
5. Exploration.
6. Combat.
7. Colonization.
8. Production and research.
9. Scoring.
10. Per-player views (fog of war).

Each piece comes with pytest tests.

- **Answer:** yes, go with Opus 5.5 for the turn-resolution design, then Sonnet 5.5 for the bulk of coding and tests.


---

# Decisions Added (folded from round 8, 2026-12-22)

- **Destinations:** tap a star. After Unlimited Ship Communication, tap any point and it snaps invisibly to the hex underneath.
- **Route dots:** solid for this turn's movement, hollow for later turns.
- **Default standing orders:**
  - Targeting: spread fire, warships first.
  - Withdraw at 3× enemy strength, but never when defending a star with our own colony.
  - Colony attacks run until the bases or our warships are gone.
  - Never destroy our own factories.

# Round 9: Questions and Suggestions

R8-4 (start step 3, the engine) is still open. Please answer it there.

R9-1. **Design note before code.** Suggest that the first piece of step 3 is a short public design doc, `Docs/turn-resolution.md`. It would cover the order phases, the simultaneous movement steps, the combat round algorithm, the standing-order defaults and what each player is told. You review it in the same Answer style before I write the engine around it. Cost: one extra review round; benefit: cheap to change. OK, or skip straight to code?
   - **Answer:** go with recommendation


---

# Decisions Added (folded from round 9, 2026-12-22)

- **Step 3 is go:** Opus 5.5 for the turn-resolution design, then Sonnet 5.5 for the bulk of coding and tests.
- **Design doc first:** [Docs/turn-resolution.md](../Docs/turn-resolution.md) is written (draft). Please review it; the open points are below.
- **Hardware (your note):** this laptop has an Intel Arc 130T/140T integrated GPU and an Intel NPU, with OpenVINO in `/opt/npu-dictate`. We may use them (see R10-9 and R10-10).

# Round 10: Turn-Resolution Design Review

Please read [Docs/turn-resolution.md](../Docs/turn-resolution.md). Comment on anything there, plus these points:

R10-1. **Debarking at unexplored stars.** In the original, transports arrive, the star is explored, and colonists land, all in the same turn. Online, orders are written before exploration, so the player doesn't yet know the planets. Options:
- (a) **Conditional debark orders** (recommended): "land up to N on the best planet of type terran / sub-terran / any, if there is one". The server applies it after exploration.
- (b) Landing only on known planets, which costs a one-turn delay at new stars.
   - **Answer:** a

R10-2. **Production as its own submission round.** Players need to see growth and IP before spending, so production needs a second submission after every 4th turn. Suggest it uses the same deadline as normal turns (or half, at least 1 day). A missed production submission puts the IP into the research funded most recently, and the player is **not** kicked for missing a production round. OK?
   - **Answer:** go with recommendation

R10-3. **Battles with 3 or more players in one star.** All sides fight in the same rounds, and each side targets any enemy. (The original only covers two at a time.) OK? Do you want alliances or diplomacy at all? The original has none. Suggest none for v1, plus an in-game message board between players.

- **Answer:** go with recommendation.  Allow creator to allow alliances or diplomacy

R10-4. **Stalemates.** A corvette can't hurt a dreadnought, so a battle could go on forever. Suggest: after 3 rounds in a row with no kills, the side that arrived this turn withdraws. OK?

- **Answer:** go with recommendation

R10-5. **Retreated ships' new destination.** Default: the nearest star with an own colony other than the one just left; failing that, the nearest other star. Players can change it next turn under the usual rules. OK?

- **Answer:** go with recommendation

R10-6. **Exploring by default.** Every star hex where the player's ships stop is explored unless they mark it "skip". OK?

- **Answer:** go with recommendation

R10-7. **Destinations persist.** Ships keep heading to their destination over several turns without new orders. OK?

- **Answer:** go with recommendation

R10-8. **Colony attack order.** Several colonies in one hex are attacked largest population first. OK?

- **Answer:** go with recommendation

R10-9. **Use the GPU for concept art.** Run a free, local image model (Stable Diffusion through OpenVINO on the Arc GPU) to make concept art for the three art styles, then I convert the chosen designs to SVG. That keeps it free and on this machine. It needs a model download of about 2–5 GB. OK to set this up when we reach the art step?

- **Answer:** go with recommendation

R10-10. **Use the NPU/GPU for AI players (later).** v1 AI is rule-based on the CPU, which is plenty. Later, an optional stronger AI could be trained by self-play on this laptop, then exported small enough to run on the CPU in Lambda. Park this as a phase 2 idea?

- **Answer:** go with recommendation


---

# Decisions Added (folded from round 10, 2026-12-22)

- **Debarking:** conditional debark orders (option a). The best matching planet is chosen after exploration.
- **Production:** its own submission round with the normal deadline. Missing it never gets a player kicked; the IP goes to the research funded most recently.
- **Battles:** with 3+ players, all fight together. A stalemate ends after 3 rounds with no kills. Retreated ships head for the nearest own-colony star.
- **Defaults:** explore by default, destinations persist, and colonies in one hex are attacked largest first.
- **Alliances and diplomacy:** a creator option, off by default. There is a message board between players.
- **Hardware:** local Stable Diffusion on the Arc GPU for concept art at the art step. A self-play AI is a phase 2 idea.
- **Design doc:** [Docs/turn-resolution.md](../Docs/turn-resolution.md) is updated and marked approved. Only alliances (section 11) are open.

# Round 11: Alliances, and Starting the Code

R11-1. **What an alliance does** when the creator allows it. Suggested defaults:
- Allied ships never fight each other and don't stop each other's movement.
- Allies share vision: they see what each other sees.
- Allies may not land on each other's planets, and colonies stay separate.
- An alliance is proposed by one player and accepted by the other. It starts at the next turn.
- **Breaking an alliance:** either side may break it, and it ends at the start of the turn after next. That gives one turn of warning.

OK, or change any?

- **Answer:** go with recommendation.  Make number of turns warning part of the proposal -- 1 min, max 5.

R11-2. **Winning with allies.** Options:
- (a) Scoring stays individual: allies just cooperate, and one player still wins (recommended, closest to the original).
- (b) An alliance can win together on combined points.
- (c) Creator picks (a) or (b).
   - **Answer:** c

R11-3. **Diplomacy beyond alliances.** Suggest v1 has only the message board (public and private messages) plus alliances. No trading of IP, techs or planets. Add trading later if wanted. OK?
   - **Answer:** go with recommendation

R11-4. **Do AI players do diplomacy?** Suggest no for v1: AI players never ally and ignore messages. OK?
   - **Answer:** go with recommendation

R11-5. **Switch model to start coding.** The design is done, so the bulk of the engine code is next. You chose Sonnet 5.5 for that. Switch with `/model` and say "go". Alliances don't block the start, because the engine begins with the hex grid, pathfinding, game state and movement.
   - **Answer:** review my answers then tell me to switch and go


---

# Decisions Added (folded from round 11, 2026-12-22)

- **Alliances:**
  - Allied ships don't fight or block each other, and allies share vision.
  - Colonies stay separate.
  - Each proposal names a warning period of 1–5 turns for breaking the alliance.
  - The creator picks individual or alliance victory.
- **Diplomacy:** a message board only; no trading in v1. AI players never ally.
- **Design doc:** [Docs/turn-resolution.md](../Docs/turn-resolution.md) section 11 is updated. The whole design is now approved, with nothing open.

# Ready for Step 3 Coding

All answers are reviewed and folded in, and nothing blocks the engine. **Switch to Sonnet 5.5 (`/model`) and say "go".** I'll start with the hex grid, pathfinding and map loading, then game state, setup and movement. Each piece comes with pytest tests, on a `work/engine-*` branch merged to main.


---

# Status (2026-12-22): Engine Piece 2

Game state, setup and the opening purchase are in `Server/engine/` (`state.py`, `setup.py`, `rng.py`, `rules.py`), with 46 passing tests. `./run.sh` builds, tests and runs; VS Code has matching tasks.

# Round 12: Assumptions I made, and next steps

R12-1. **Space Gamer #2 home colony.** The source doesn't say which planet holds the 40 million colony. I draw yellow cards until one has a terran planet of capacity 60 or more, put the colony there, and return the rejected cards to the deck. Each player's home star is the nearest of Canis, Bootis, Ceti and Scorpii to their entry hex. OK?
   - **Answer:** go with recommendation

R12-2. **Off-map start.** Starting fleets are stored with no hex ("waiting to enter"). On turn 1 they enter at the player's entry hex, and that counts as the first step of movement (rule 3.4). The fleets are 3 separate groups per player (scouts, corvettes, transports), which players can re-group with task force orders. OK?

- **Answer:** go with recommendation

R12-3. **Rule G advantages.** The names are placeholders `adv_1` to `adv_4`, tied to entry positions (see `Server/data/optional_rules.json`). "Chosen" mode is not built yet. Fine to leave rule G until after the core engine?

- **Answer:** go with recommendation, remind me to look at advatages and given them names.

R12-4. **Local server and client.** `./run.sh run` has nothing to start yet. Suggested order after the core engine (orders, movement, exploration, combat, colonization, production, scoring, views): the local server, then the Svelte client. Or should a simple local server and a throwaway map viewer come first, so you can see and click something sooner? My recommendation: a minimal viewer first, right after movement, since it will catch design problems early.

- **Answer:** go with recommendation

R12-5. **Next piece.** Orders and validation, then movement (the heart of the simultaneous design). Carry on?
   - **Answer:** carry on


---

# Decisions Added (folded from round 12, 2026-12-22)

- **Round 12:** all accepted (home colony choice, off-map start, a minimal viewer right after movement). Rule G advantages stay placeholders for now, and **I will remind you to name them** (also saved to memory).

# Status (2026-12-22): Engine Piece 3, Orders and Movement

In `Server/engine/`: `orders.py` and `movement.py`, 70 tests passing in total. Done:
- **Orders:** split, merge (makes a task force, limit 15), dissolve and move, with JSON parsing.
- **Validation:** a dry run reports each bad order with a reason. It checks route legality, star-only destinations, no return to the last star, no redirecting a fleet in transit, and command range at each turn's end (also for persisted routes).
- **Movement:** all fleets move at the same time. A ship with speed s takes step j at time j/s. A ship stops on entering a star hex with an enemy there, including a simultaneous arrival. Cloud rules apply. Routes persist across turns. A persisted route that would leave command range stops the fleet instead. Resolution is deterministic and doesn't depend on player order.

# Round 13: Questions and Suggestions

R13-1. **Redirecting "when passing a star" (rule 3.7.3).** With simultaneous resolution, orders are only given at turn boundaries, so a ship in the middle of a move can't be redirected as it passes a star. What a player can do is give a route that stops at that star and decide there next turn. I think that is a fair and clear equivalent. OK?

- **Answer:** go with recommendation

R13-2. **Fleets in transit with no orders possible.** A fleet in open space with a persisted route can't change orders until it reaches a star (unless the player has Unlimited Ship Communication). That is the original rule. The server never lets a fleet get stuck in open space with no route, except after a retreat (the retreat rule gives it a destination). OK?
   - **Answer:** yes, ok

R13-3. **Scouts and command range.** A fleet containing any non-scout ship is range-limited as a whole. Players split scouts off to go farther. OK?
   - **Answer:** yes

R13-4. **What the opposing player sees of a stop.** A player whose ship was stopped by an enemy learns that the hex holds an enemy ship only after exploration (the contact rule). Before exploration, a stopped fleet only sees "stopped". Is that right, or should the stop itself reveal the enemy's presence? The original reveals it only through exploration, so I'd keep that.
   - **Answer:** keep it

R13-5. **Next piece: exploration** (risk roll, planets from card decks or the random generator, contacts, passing-ship reports to colony owners), then a minimal viewer so you can see the map and move ships. Carry on?
   - **Answer:** carry on


---

# Decisions Added (folded from round 13, 2026-12-22)

- **Round 13:** all accepted (redirect equivalent, no orders for in-transit fleets, scouts split off for range, a stop reveals nothing until exploration).

# Status (2026-12-22): Exploration and a First Viewer

- **Exploration** is in the engine: risk rolls, planets from card decks or the random tables, contacts, and sightings reported to colony owners. A skip-exploration order exists.
- **Turn runner** (`engine/turn.py`) runs movement then exploration. Combat, colony attacks, debarking and production are not built.
- **Basic fog of war** (`engine/view.py`) and private reports.
- **Minimal viewer:** run `./run.sh run`, then open http://localhost:8080 (other machines on your LAN: `http://<this laptop's IP>:8080`, the IP is printed at start). Pick player1–player3 in the top bar. The demo game has 3 players. Click one of your fleets in the side panel or on the map, click a star to preview the route (dotted line, solid dots for this turn, hollow for later turns), press **Send orders**, then **End turn (dev)** to resolve the turn for everyone. Scouts and corvettes can reach explorable stars within a few turns. Pan by dragging, zoom with the wheel or pinch. There are no hex outlines.
- **Limits of the viewer:** no opening purchase, no task force controls yet, no combat. It is a throwaway for checking the design, not the real client.

# Round 14: Please try the viewer, then answer

R14-1. **Look and feel.** Try it on your desktop and phone. What do you want changed in the map view (colors, star sizes, labels, route lines, fleet markers, side panel)? Anything confusing?
   - **Answer:**  Tell me how to run it.

R14-2. **Next piece: combat** (barrage rounds, standing orders, withdrawal, retreat hex, stalemate rule) then colony attacks and debarking. Carry on, or would you rather get production and research in first so a game can run beyond turn 4? (Combat first is my recommendation, since movement now creates battles but can't resolve them.)
   - **Answer:** go with recommendation

R14-3. **Rule G names.** Reminder: the four racial advantages still have placeholder names (adv_1 to adv_4). When you have a moment, look at the summaries in `Server/data/optional_rules.json` (rule `G_racial_advantages`) and suggest names.
   - **Answer:**  please list each set of advantages here so I can answer with a neame for each one.


---

# How to run the viewer

Terminal:
```
cd ~/Projects/StellarConquest && ./run.sh run
```
Then open http://localhost:8080 in a browser. Stop with Ctrl+C.

Phone or another computer on your network: open the `LAN:` address printed in the terminal.

VS Code: Ctrl+Shift+P, "Tasks: Run Task", "Starfall: Run".

Use: pick player1 in the top bar, click a fleet (side panel or map), click a star, **Send orders**, **End turn (dev)**.

# Decisions Added (folded from round 14, 2026-12-22)

- **Combat next** (barrage rounds, standing orders, withdrawal, retreat, stalemate), then colony attacks and debarking, then production and research.

# Rule G: Racial Advantages, Please Name

Optional rule G gives each entry position (seat) a different advantage. List below; give each a name. My suggestions are in brackets, so "use yours" is a valid answer.

| # | Advantage | Suggested name | Your name |
|---|---|---|---|
| 1 | Starts with Industrial Technology already researched, and builds factories at 3 IP each whatever its industrial level | Industrialists | Beavers |
| 2 | Higher planet capacities by star color: red and orange stars +10 million, yellow +5, green and blue +0 | Settlers | Bwbach |
| 3 | Terran planets grow at 1 million per 4 (instead of per 5), but every other planet type counts as one class worse (barren planets can never be colonized) | Gardeners | Alp |
| 4 | In combat, its barrage fires first each round; the opponent fires only afterwards, with the survivors (no simultaneous fire) | Vanguard | Badgers|

R15-1. **Names.** Answer in the "Your name" column above, or here.
   - **Answer:**

R15-2. **Balance check.** Advantage 4 is very strong (the other side loses ships before it fires). Advantage 3 is weak or strong depending on the map. Keep as written, or should I propose a balanced variant (e.g. advantage 4: fires first only in the first round of each battle)?
   - **Answer:** go with recommendation


---

# Decisions Added (folded from round 14 follow-ups, 2026-12-22)

- Rule G names are waiting for your answer (see "Rule G: Racial Advantages, Please Name").

# Status (2026-12-22): Engine Piece 5, Ship Combat

Ship combat is in `Server/engine/combat.py`, run by the turn runner after exploration. 109 tests pass. What it does:
- **Battles:** in every star hex with ships of two or more players and at least one warship. Hexes go in label order.
- **Rounds:** every warship fires at a target chosen before the round, per the owner's targeting order (spread, strongest or weakest). All sides fire at once, and ships killed this round still fire. A shot aimed at a target already killed by the shooter's own side is lost. Improved Ship Weaponry gives a second shot on a miss.
- **Withdrawal:** after each round, sides decide in order (arrivals first, fewer warships first, ties by a logged roll). Default: leave when the enemy's expected kills per round are at least 3× ours. A side with no warships left leaves at once. A side defending its own colony never leaves.
- **Retreat:** the server picks the neighboring hex farthest from the side's nearest colony (avoiding stars and clouds if possible) and gives the ships a destination (the nearest own-colony star, else the nearest star).
- **Stalemate:** 3 rounds with no kills makes the arriving side withdraw.
- **No warships on any side:** no fight; arrivals are moved out (if all arrived, the side with fewer ships leaves).
- **Three or more sides:** all fight in the same rounds.
- **Standing orders:** set per player (targeting, withdrawal, colony attack, destroy factories) with the `standing` order. Per-fleet or per-star overrides are not built yet.
- **Reports:** only the participants get the battle report.

# Round 15: Questions

R16-1. **Per-fleet standing orders.** At the moment standing orders apply to the whole player. Do you want overrides per fleet or task force (e.g. "this fleet never retreats")? It makes the order screen bigger. Suggest: add per-fleet overrides later, only if playtesting shows a need.
   - **Answer:**

R16-2. **Attacker bias in simultaneous fire.** All sides fire at once, but within one round a side's kills are counted before the other side's losses are removed, so there is no first-strike bonus. The only first-strike rule is optional advantage 4. OK?
   - **Answer:** yes, that is ok

R16-3. **Next piece: colony attacks and debarking**, then production and research (so games can run past turn 4), then the AI. Carry on in that order?
   - **Answer:** yes, go with that order


---

# Decisions Added (folded from round 15, 2026-12-22)

- **Rule G advantage names:** Beavers (1: industrial start, factories at 3 IP), Bwbach (2: higher planet capacities by star color), Alp (3: faster terran growth, other planets one class worse), Badgers (4). Renamed in the data and setup code.
- **Badgers balance:** the advantage is limited to the first barrage round of each battle (the opponent shoots only with survivors in that round). The summary in `optional_rules.json` says so. The engine does not implement the four advantages yet; that comes with the optional rules work.
- **Reminder closed:** names done.

# Round 16 (continued): Still Open, plus a Question

R16-1 to R16-3 above are unanswered. R16-3 is the one that decides what I do next; "go with recommendation" works for all three.

R17-1. **Theme.** Beavers, Bwbach, Alp and Badgers read like four folklore creatures. Do you want the four player sides to have that theme (side names, colors, a small icon each, e.g. a beaver, a goblin, a night spirit, a badger), shown in the UI instead of "player 1" to "player 4"? Suggested colors: Beavers brown, Bwbach green, Alp violet, Badgers silver. The advantage then belongs to the side, which fits "by seat" assignment. If rule G is off, the sides still get names and colors but no advantages. OK?

- **Answer:** yes, but give them an alien look.  have colors as follows: Beavers brown, Bwbach silver, Alp green, Badgers red


---

# Decisions Added (folded from round 16 and 17, 2026-12-22)

- **Round 16:** no first-strike bonus except Badgers; order of work: colony attacks and debarking, then production and research, then the AI. Per-fleet standing orders: not answered, so I treat it as "later, if playtesting shows a need".
- **Themed sides:** Beavers (brown), Bwbach (silver), Alp (green), Badgers (red), with an alien look. The data is in `Server/data/sides.json` and the viewer now uses the side colors. Alien-look names, icons and art come with the art step. The advantage belongs to the side. With 2 players the sides are Beavers and Alp (entries 1 and 3).
- **Playtest:** you haven't tried the viewer yet, so nothing from it is folded in. Run it with `./run.sh run`, open http://localhost:8080 (details in "How to run the viewer" above). Feedback from it is welcome whenever you try it.

# Status (2026-12-22): Colony Attacks and Debarking

In `Server/engine/colony.py`, run by the turn runner after combat. 129 tests pass.
- **Debarking:** `debark` order with a count and either a known planet or a "want" (`terran`, `sub_terran`, `any`) resolved after exploration to the best planet (terran, sub-terran, minimal-terran, barren; larger capacity, then mineral-rich). Never onto an enemy colony or a colony held by an enemy. Barren planets need transports built after Controlled Environment. Transports are used up.
- **Colony attacks:** only by a player who is alone with ships in the hex and has warships there, if their standing order says attack. Largest colony first. Planet shield: cannot be attacked. No bases: falls at once. Otherwise barrage rounds against bases (strongest targeting kills advanced bases first), with an optional stop after N rounds. The colony is conquered when all bases are gone and an attacking warship remains.
- **Defender's factory option:** the defender destroys all factories at the end of a round in which at least half the bases are gone and the colony still stands. Default: never.
- **End of turn:** population over capacity dies; a conquered colony whose conqueror left reverts to the owner, or passes to a single third player who has warships there; colonies with no population disappear.
- **Reports:** colony attacks and conquest go to the two players involved only.

# Round 18: Questions

R18-1. **Destroying conquered population** (rule 4.4.10: 1 million per corvette, 3 per cruiser, 5 per dreadnought per turn). It needs an order. Suggest a `ravage` order: choose a conquered colony and a number, limited by the rates above. OK? Or leave it out of v1?
   - **Answer:** ok

R18-2. **Conquered colonies and the conqueror's research and ships.** A conquered colony produces IP for the conqueror from the second production onward, and builds ships and funds research for them. This is built when production arrives. No question, just so you know.
   - **Answer:** ok

R18-3. **Next piece: production and research** (growth, IP, emigration with the bonus, purchases, research with level and prerequisite rules, tech effects like factory limits and barren colonization, production submission and the 4-turn cycle). It's big and has many rules; I'd start with the calculations and tests first, then the order handling. Go?
   - **Answer:** go


---

# Decisions Added (folded from round 18 and your viewer notes, 2026-12-22)

- **Round 18:** add the `ravage` order (destroy conquered population: 1 million per corvette, 3 per cruiser, 5 per dreadnought per turn). Go ahead with production and research.
- **Viewer notes:**
  - No grid numbers. Places show as the star name, or as (X, Y) from the center of the map (east and north positive; X counts columns, Y counts rows, with half steps in alternate columns).
  - Fleets have names (defaults "Scouts", "Corvettes", "Transports", "Task Force"; a player can rename any of their fleets; unique per player).
  - Text reads "Fleet 'name' at (X, Y) in transit to 'star'" and "Fleet 'name' arrived at 'star'".
  - Clouds look good.
  - Colonizing: your question showed there was no way to do it in the viewer.

# How to colonize (viewer)

1. Move a fleet with transports to a star (click the fleet, click the star, **Send orders**, **End turn (dev)**) until it arrives. An escort of warships protects the transports during the first exploration there.
2. Click the fleet. A **Colonize** box appears under it.
3. Choose how many colonists, and a planet (listed once the star is explored) or "Best ... planet found".
4. Press **Colonize**, then **Send orders**, then **End turn (dev)**. Colonists land at the end of the turn.

You can also pick "Best ... planet found" before the fleet reaches an unexplored star, but the fleet has to be at the star at the end of the turn (so move there first).

R19-1. **Coordinates.** I used X = column number minus 16 (so the west edge is -16 and the east edge is +15) and Y = rows north of the middle row (half steps in the odd columns). Prefer something else, such as light-years from the center (one hex is about 1/8 light-year), or whole numbers only?
   - **Answer:** no need to limit ourselves to integers, use reals and make the paths striaght.


---

# Round 19 additions (2026-12-22, from your fleet-management and color notes)

R19-2. **Fleet management popup.** The engine already does this with split, merge and dissolve orders (up to 15 per task force). I suggest a **Manage fleets** button that opens a popup, one column per fleet at the same star or hex, listing its ships by type with counts.
   - Drag a ship (or a count, on touch and mouse) from one column to another to move it; a "+ New fleet" column creates a fleet. Dragging out the last ship of a fleet removes it.
   - Ships of different speeds can share a fleet (it moves at the slowest speed), which the popup shows. A fleet over 15 ships is shown as invalid.
   - Reorganizing only works for fleets in the same hex, and it takes effect at the start of movement like any other order, so a split fleet can move the same turn.
   - The popup only builds the split, merge and dissolve orders; nothing changes until you press Send orders. On a phone the drag becomes tap a ship type, then tap a target fleet, then pick a count.
   - OK? Build it in the throwaway viewer now, or wait for the Svelte client?
   - **Answer:** build the throw away viewer -- fleets move at the slowest of any of the units.  Initial fleet organization should be allowed.

R19-3. **Human, and unmet players in gray.** My reading of your note:
   - A seat either picks a race (Beavers, Bwbach, Alp, Badgers) or stays **Human**. Humans have no rule G advantage. Their color is a flesh pink (suggest #e8b4a0), and they get a "human" look at the art step.
   - You see your own side in its own color. Any player you have not met is **gray**, and their ships show as "unknown" ships. Met means one of your fleets or colonies has shared a star hex with theirs, or you have sighted their ships.
   - Once met, a Human gets a color you pick or, by default, one of the four race colors unused in this game, so Humans look different from each other. A race keeps its own color.
   - Each player names and colors the others independently. Your name for them (default "Humans 1", "Humans 2", ... or their race name) is stored only for you, and the other player never sees it.
   - Is that right? Questions: (a) Should a race's name also stay hidden until met, so you see "Gray 1" until contact? I suggest yes, and the real name is revealed on contact. (b) Should a race (not a Human) show its true color to everyone once met? Suggest yes. (c) Is Human the default for a seat that picks no race, and do creators still assign advantage (rule G) by race only?
   - **Answer:** (a) yes, (b) yes, (c) yes and yes


# Decisions Added (round 19, 2026-12-22)

- **R19-1:** coordinates are real numbers (X = columns east of center times 0.866, Y = hexes north of center; 1.0 is the distance between neighbouring hexes). Paths are drawn straight, bending only to go around stars and clouds. Movement itself still counts hexes (the step counts stay as they are); say if you want movement in true distances instead.
- **R19-2:** built in the throwaway viewer (select a fleet, "Manage fleets here..."). All ships in a fleet move at the player's speed, which is the same for every ship type, so there is no slowest ship to worry about. Before the first turn, changes apply immediately; afterward they are orders that run at the start of movement (so the new fleets can't be moved until the next turn).
- **R19-3:** (a) yes, (b) yes, (c) yes and yes. A seat is a race or Human. Humans: no rule G advantage, flesh-pink color. Unmet players are gray, and their names are hidden. After contact each player names and colors the others privately. Not built yet: it goes with the view and fog-of-war work after production.


---

# Round 20: Real travel distance (from "go with real travel distance", 2026-12-22)

The Manage fleets button did nothing because the starting fleets are still off the map (waiting at the entry point) and the popup only handled fleets on the map. Fixed: it now works for fleets waiting to enter.

Real travel distance is a change to how movement is counted, so here is how I'd do it. Today a ship with speed 2 moves 2 hexes a turn, and diagonal zigzags count as full hexes. Straight-line distance is up to 13% shorter than the hex count in some directions (for example two hexes in alternating directions are 1.73 apart, not 2).

R20-1. **What a turn's movement is.** A fleet moves up to `speed` distance units along its route each turn (1.0 = distance between neighbouring hexes; speed 2 = 2.0 units). The route is the straight line (bending only around stars and clouds). Distances in rules stay as written (command range, colonization, and so on) but are measured the same real way. OK?
   - **Answer:** yes

R20-2. **Where fleets stop.** A fleet that runs out of movement stops **partway along the line**, at a real position that is not at a hex center or at a star. It stays in transit and continues next turn. A fleet at a real position still belongs to the hex it is inside (used for clouds and for which star it is "at"). Only a position inside a star's hex counts as being at that star, so exploring, battles and colonizing still happen only at stars. OK? (The alternative is to round down to the last whole hex, which keeps the old "positions are hexes" idea and is simpler.)
   - **Answer:** we don't want hexs in the game -- that was to make play manageble by humans on a board.

R20-3. **Meeting enemies in space.** Today ships only fight when they end up in the same star hex. With real positions, I'd keep that: ships passing each other in open space don't see or fight each other, and a ship arriving at a star where an enemy is present at that moment stops there (as now). The arrival time is now the distance divided by speed. OK?
   - **Answer:** ships only fight at a star. 

R20-4. **Timing of the speed rule.** Entering a cloud still ends the move and speed inside a cloud is 1, but measured in distance: speed inside a cloud is 1.0 unit per turn. OK?
   - **Answer:** yes

R20-5. **Rule of thumb for existing tests and saved games.** This changes state (fleets get real positions) and rewrites most movement tests. I'd do it after production and research, on its own branch, so the production work is not blocked. OK, or do it first?
   - **Answer:** ok


# Decisions Added (round 20, 2026-12-22)

- **Real distance everywhere, no hexes in the game.** Hexes were only a board-game convenience. The engine will use real coordinates: stars, entry points and clouds have positions; fleets have a position (a star's position when at a star); movement allowance, command range and any other distance are real distances. The hex labels remain only in the original map data file, converted to coordinates once at load.
- **R20-1:** yes. **R20-2:** fleets stop partway along the line, at a real position (no rounding to hexes). **R20-3:** ships only fight at a star; passing in open space does nothing. A ship whose path comes within half a unit of a star where an enemy is present stops at that star. **R20-4:** yes (1.0 unit per turn in a cloud; a fleet that runs into a cloud waits at its edge, then enters next turn). **R20-5:** ok, done after production and research.
- **Status:** I had already started the conversion on branch `work/real-distance` (map loading, geometry, cloud routing, one-turn travel). It's parked there, unmerged and with tests not yet updated. I'm going back to production and research on `main` now, then resuming it.


# Decisions Added (2026-12-22, human players)

- **Humans choose how they appear.** A player who is "Human" (not one of the races) picks what they call themselves and their color. The name and color may **not** be one of the race names or race colors (Beavers, Bwbach, Alp, Badgers and their colors), and they should differ clearly from the other players' colors and from gray (unmet). Not built yet; it goes with the Human, unmet-player and private-names work (R19-3).
- **Real distance is built** (branch `work/real-distance`): see turn-resolution section 12. Retreat is now one unit directly away from the retreating player's nearest colony, as the original spec said.


---

# Round 21: Production and research (built 2026-12-22)

**What it does now:** after turns 4, 8 ... 40 a production phase opens. Each colony shows its growth and industrial points (IP). You choose emigrants, ships, factories, bases, a shield and research; the viewer shows a live total and warns if a colony overspends. Research can be funded from several colonies and accumulates over phases. A missed submission puts the colony's IP into the most recently funded research, or loses it. In the dev viewer, **End turn (dev)** ends the production phase.

**How to try it:** send the fleets to Scorpii, land 30 colonists ("Best terran planet found"), end turns until turn 5. The production window opens by itself. Try Emigrate 6, one Corvette and research speed 3 for 15 IP.

Assumptions I made (please check):

R21-1. **Mineral-rich planets.** The digest says "1 IP per factory, doubled if mineral-rich". I double only the factories' IP (a mineral-rich planet's people still give 1 each). Right, or should the whole planet's IP double?
   - **Answer:** correct, only factories

R21-2. **Transports and emigrants.** Buying transports is emigration: each transport carries 1 million people taken from the colony (plus the free bonus person for every 3 emigrants, who also needs a transport). You can't buy empty transports. Transports built after Controlled Environment become the newer kind that can settle barren planets. The rule that emigrants can't return to the colony they left is **not** enforced yet. OK to leave it for later?
   - **Answer:** do not enforce it at all

R21-3. **Conquered colonies.** The conqueror gets IP only from the second production after the conquest, and can build ships and fund research there (no growth, no emigration, no installations). A third player who displaces the conqueror starts the wait again. Besieged colonies can't build ships but can build factories, bases and a shield.
   - **Answer:** yes.  Also if a player conquers a colony with a tech they do not have, that colony can continue using the tech and the research cost for that tech for that player is cut in half.

R21-4. **Draconis guards (rule H2)** are not built yet (it needs the optional-rules work). **Ravage** (your yes in R18-1) is next.
   - **Answer:** yes


# Decisions Added (round 21, 2026-12-22)

- **R21-1:** only factories' IP doubles on mineral-rich planets (as built). **R21-2:** the "emigrants can't return" rule is not enforced at all (as built). **R21-3:** conquered colonies as built, plus a new rule, now built: **a conquered colony can keep using the old owner's technology** (for ships built there), and **the conqueror's research into any tech the old owners have costs half** (rounded up) while the conqueror holds those colonies. **R21-4:** ok; Draconis guards come with the optional rules, ravage is next.
- **Log file:** the local server writes JSON lines (one object per line: time, level, event, details) to `Server/local/logs/server.log`, emptied at each start. It records every request, rejected orders and production (with the reasons), turn resolutions and any crash with its traceback. Nothing but the start-up lines goes to the terminal now. The log folder is gitignored; set `STARFALL_LOG` to use another path.
- **Research panel:** a new "Research" section in the side panel shows what is in progress (with a progress bar), what you own by track, what you can research now with the cost and effect, what is locked and why, and techs you can use at conquered colonies.
- **Production can be changed until the phase ends:** the side panel shows your submitted plan per colony, with **Change production...** to reopen it.

R22-1. **Changing IP.** You wrote that you can't change the IP after the initial allocation. I read it as "can't change the production plan after submitting", and I made the plan visible with a Change button until the phase ends. Did you mean something else (for example the 25 IP opening purchase, which the demo game skips, or moving IP between colonies, which the rules don't allow except for research)?
   - **Answer:**


---

# Round 23: Production per colony (from your notes of 2026-12-22)

Your notes change the production rules from "everyone at once after turns 4, 8, ..." to **each colony on its own four-turn cycle, starting from when it was settled**, with research tracked per colony. That is a bigger change than a viewer tweak, so I have not built it yet. Here is how I'd build it. Say "go with the recommendations" or change any of them.

**Picture of the new flow.** A colony settled at the end of turn 3 produces after turns 7, 11, 15 ... Another settled at the end of turn 6 produces after turns 10, 14, 18 ... In a turn when none of your colonies is due, there is nothing to do. In a turn when some are due, only those colonies appear in the production window, and their IP, growth and purchases happen at the end of that turn. There is no longer a separate production phase for everyone. Missing it is not penalized beyond losing that colony's IP (research default applies as now).

R23-1. **Start of a colony's cycle.** A colony's first production comes four turns after the turn it was settled (the turn the colonists landed), then every four turns after that, up to the last turn (no production after the final turn). A colony conquered by someone else keeps its original cycle. OK?
   - **Answer:** yes, for now

R23-2. **When it happens inside a turn.** At the end of the turn, after combat, colony attacks and landing. You give production orders for the due colonies together with that turn's movement orders (same deadline). New ships appear at the colony's star. Techs finished that turn can be used for purchases at once (as now). OK?
   - **Answer:** Ok

R23-3. **Research is per colony.** The IP a colony puts into a tech stays with that colony, and a half-paid tech at one colony does nothing for another colony's half-paid tech. A tech is **owned** (completed) when one colony has paid its full cost. Do you mean exactly that? Questions:
   - (a) Can two colonies work on the same tech at once, each paying separately (so you pay twice if both finish)? Recommend: yes, but the first colony to finish wins and the other's progress on that tech is lost (refunded as nothing).
   - (b) Reduced prices (for example speed 4 is cheaper once you own speed 3) and the half price at conquered colonies work as now. OK?
   - **Answer:** a) yes, b) ok

R23-4. **Propagation of owned tech.** Once one colony completes a tech, the player owns it. "Can propagate to other colonies" could mean:
   - (a) every colony can use it at once (recommended, simplest);
   - (b) each colony gets it at its own next production;
   - (c) a colony gets it only when a ship from a colony that has it visits (travel needed).
   Which?
   - **Answer:** go with recommendation

R23-5. **How to show it.** Recommend: the Colonies panel and the star card show for each colony "settled turn N, next production after turn M (in k turns)", the colony gets a bright ring on the map in a turn when it is due, the top bar shows "N colonies due", and End turn warns if a due colony has no production submitted. OK?
   - **Answer:** go with recommendation

R23-6. **The 25 IP opening purchase and the Space Gamer #2 start.** These are one-time purchases before turn 1 and stay as they are. The home colony in the quick start counts as settled on turn 1 (first production after turn 4, as before). OK?
   - **Answer:** correct


### Decisions Added (Round 23) - 2026-12-22
- R23-1/R23-2 were blank and are treated as accepted: first production four turns after the settling turn, then every four; the cycle is kept after conquest; production runs at the end of the turn after combat, attacks and landing, and its orders go with that turn's orders.
- R23-3 yes; R23-4: an owned tech is usable by every colony at once; R23-5: Colonies panel and star card show settled turn and next production, due colonies are ringed on the map, End turn warns about unsubmitted production; R23-6 as proposed.
- Built: no global production phase; per-colony research progress (first colony to finish wins); per-colony fallback to the default entry.
- R23-1 answered "yes, for now" and R23-2 "Ok": confirmed as built (R23-1 may be revisited).

## Round 24 - 2026-12-22

Built now: a **Feedback** button in the viewer's top bar (kind: bug, idea, rules, other; up to 4000 characters). The dev server appends each one to `Server/local/feedback/feedback.jsonl` (kept across restarts, not committed) with the user, player, game, turn and the star that was open. Added `Prompts/WishList.md`, with random disasters (plague, meteor impact, asteroid impact, massive solar flare) at the back.

R24-1. **Self-registered permissions on AWS.** I read "join permission, not view" as: a self-registered account can join a game it is invited to (link or code) but cannot browse the list of open games or watch replays; an admin grants **view** (browse open games, replays), and **creator** and **admin** stay as before. Roles then are `join` (default), `view`, `creator`, `admin`. Is that what you mean?
   - **Answer:** yes, they can join unstarted created games only.

R24-2. **Feedback on AWS.** Recommend: stored in DynamoDB, listed on an admin-only page with a "done" mark; no email (avoids setting up SES). OK?
   - **Answer:** yes

### Decisions Added (Round 24) - 2026-12-22
- **R24-1:** roles are `join` (the default for self-registered accounts), `view`, `creator` and `admin`. `join` can see and join only games that have been created but not started (public ones in the list, invite-only ones through their link or code), plus their own games. Games that have started or finished, and replays, need `view` (granted by an admin). No live spectating in any case (fog of war).
- **R24-2:** feedback on AWS is stored in DynamoDB and listed on an admin-only page with a "done" mark; no email.

## Round 25 - 2026-12-22: game creation

Built since round 24: AI players, four levels (cowardly, cautious, balanced, aggressive, or random). See `Docs/ai.md`.

**When to do game creation:** now, next, run locally first. Today the dev server has one demo game set by `STARFALL_SEATS`. Game creation is the piece that turns the engine into something several people can play, and the human/race color work (R19-3) sits on top of it. It does not need AWS: the dev server gets a lobby and several games in memory (saved to disk), and the same handlers move to Lambda later.

R25-1. **Creation screen.** Recommend the creator sets: game name; map (original only for now); 2–4 seats, each "open", "invite" (by user name) or "AI (level)"; turn deadline 1–30 days (plus "no deadline" for test games); game length (default 44); scenario (standard or Space Gamer #2); star source (cards or random); optional rules; what happens to a kicked player (AI takes over, removed, or frozen). Anything to add or drop?
   - **Answer:** sounds good like you have it

R25-2. **Seats and sides.** Recommend each joining player picks a free entry point (side), or the creator lets the game assign them at random at start. Humans vs. races (R19-3) comes in right after this round. OK?
   - **Answer:** ok

R25-3. **Starting.** Recommend the creator presses Start once every non-AI seat is filled; open seats left empty can be turned into AI seats at that moment. Games that never start are deleted after 30 days. OK?
   - **Answer:** ok

R25-4. **Lobby list.** Recommend a list of games you are in (with "your move" / "waiting for others"), and of open games you can join (public games not started). Invite-only games appear only to invited users. OK?
   - **Answer:** ok

R25-5. **Opening purchase screen.** The 25 bonus IP purchase (scouts, corvettes, level 1 research) is skipped in the demo. Recommend it becomes the first screen of a standard game before turn 1. OK?
   - **Answer:** that should be an option on game creation, so do not skip if selected.

## Round 26 - 2026-12-22: accounts, admin screen, storage

Your notes: we need a way to create user accounts; the server first creates one user, named after the person who starts it, with all permissions; the admin screen (grant permissions) comes together with the create-game screen.

**Storage today:** nothing is stored. The dev server keeps one demo game in memory, and it is gone on restart. No SQLite and no DynamoDB Local yet. (DynamoDB Local needs Java, which is not installed here.)

R26-1. **Local storage.** Recommend SQLite (built into Python, nothing to install), in one file `Server/local/data/starfall.db` (not committed), behind a storage interface shaped like the DynamoDB tables (users, games, game state, orders, move log, feedback). The DynamoDB version is written at the stable gate and tested with `moto` (pure Python, no Java). OK?
   - **Answer:** use SQLite

R26-2. **Local accounts.** Recommend: sign up with user name, email and password (password stored as a salted PBKDF2 hash; no email is sent locally). A new account gets the `join` role only (R24-1). Sign-in gives a session cookie. On AWS, Cognito takes over sign-up, email check and passwords; the roles stay in our users table. OK?
   - **Answer:** Ok

R26-3. **First user.** Recommend: when the database is empty, the server creates a user named after the person who starts it (the login name, `$USER`), with every role (`join`, `view`, `creator`, `admin`), and prints a one-time password in the terminal; you change it on your account screen. OK?
   - **Answer:** for that special user, can we authenticate the password against their user account password on the system?

R26-4. **Admin screen.** Recommend: list of users (name, email, roles, created, last seen) with a check box per role; disable or re-enable an account; reset a password (prints a new one-time password); the feedback list with a "done" mark (R24-2). An admin cannot remove their own `admin` role. OK? Anything to add?
   - **Answer:** Ok -- at least for a start

R26-5. **Dev user picker.** The player1–player3 picker in the top bar goes away once sign-in exists. Recommend keeping a `--dev` start option that still allows it, for quick tests. OK?
   - **Answer:** ok

R26-6. **Order of work.** Recommend: storage, accounts and sign-in, admin screen, then the create-game screen and lobby (round 25), built and shipped together. OK?
   - **Answer:** ok

### Decisions Added (Rounds 25 and 26) - 2026-12-22
- **R25-1–R25-4:** as recommended (creation screen fields, seats and sides, Start when filled with empty seats turned into AI, lobby lists).
- **R25-5:** the 25 IP opening purchase is a game-creation option; when selected, players get the purchase screen before turn 1.
- **R26-1:** SQLite in `Server/local/data/starfall.db` behind a storage interface; DynamoDB adapter at the stable gate, tested with `moto`.
- **R26-2, R26-4, R26-5, R26-6:** as recommended (R26-4 "at least for a start").
- **R26-3:** the first user (named after `$USER`, all roles) signs in with their **Linux system password**, checked through PAM. **Changed (user, same day):** an admin can mark any user as signing in through this machine's PAM; it is then used for that user whether the sign-in is local or remote. The first user is marked so. (PAM can check only the password of the account the server runs as, unless the server runs as root. The local server is plain HTTP, so the password crosses the LAN unencrypted.)
- Humans and unmet players: a seat is a race or a Human (creator picks: each player chooses, by entry point, or random); Humans choose name and color (not a race's, not gray, clearly different); unmet players gray and "Unknown n"; contact at a shared star, in combat or by sighting; private names and colors for met players (Players panel); lobby hides others' choices. 204 tests.
- AI takeover of players who leave: kicked (missed deadline) or resigned players follow the game policy (AI of the creator-chosen level, frozen, removed); creator can let them back in while rejoins are left; met players are told; the game ends when one human (or none, for solo games) is left. Resign button, "players who left" list, creation settings. 210 tests.

## Round 22-1 and Round 27 - 2026-12-22: changing IP, AI takeover

R22-1. **Changing IP.** Read as "can't change the production plan after submitting"; the plan stays changeable until the turn ends. Did you mean something else?
   - **Answer:** nope, that is what I meant.

R27-1. **Which AI.** Creator picks the takeover AI level at creation (default balanced).
   - **Answer:** go with recommendation

R27-2. **Resigning.** Resign at any time from the game page; counts like a kick.
   - **Answer:** go with recommendation

R27-3. **Rejoining.** Creator can "let back in" while rejoins are left; not with "empire removed".
   - **Answer:** go with recommendation

R27-4. **Telling the others.** Met players get a report line; unmet players hear nothing.
   - **Answer:** go with recommendation

R27-5. **End of the game.** Started with 2+ humans: ends at 1 or 0 humans; solo: ends when the human leaves. Left players do not count as humans.
   - **Answer:** go with recommendation

### Decisions Added (Rounds 22-1 and 27) - 2026-12-22
- **R22-1:** confirmed; the production plan stays changeable until the turn ends (as built).
- **R27-1–R27-5:** as recommended and as built (commit aa7ac34).
- New planned item 0, "Announcement and Chat", added by the user ahead of rule G; questions in round 28.

## Round 28 - 2026-12-22: announcements and chat

R28-1. **Announcements: where.** Recommend: an "Announcements" box at the top of the lobby after sign-in, newest first, each with a "dismiss" (per user). Automatic ones per player: a game you are in started, ended (with the result), you were kicked, you were let back in, it is your turn after a resolution you missed. A small count badge on the game page links back to them.

- **Answer:** go with recommendation

R28-2. **System announcements.** Recommend: on the admin page, write a message with an optional start and end time (e.g. "Down for maintenance 22:00–23:00"); shown to every signed-in user during that window, as a banner on every page until dismissed. No email for now (on AWS, email could come later).

- **Answer:**  go with recommendation

R28-3. **Game chat: who can read.** Fog of war and unmet players make an open channel awkward: a comment would reveal who exists. Recommend: one game-wide channel; every player reads it, but the sender appears as each reader sees them ("Unknown 2" in gray until met). Plus private messages to a player you have met. Kicked/resigned players can read but not post.

- **Answer:**  go with recommendation.

R28-4. **Game chat: events.** Recommend these events appear in the channel: game started, player kicked, resigned, let back in, eliminated, game over. For an unmet player the line reads "an unknown empire left the game". Turn resolutions are not posted (too noisy); the History panel keeps them.

- **Answer:**   go with recommendation. The "date" on each event should be the turn #.

R28-5. **Limits and moderation.** Recommend: comments up to 500 characters, plain text only (no links clickable), at most 10 per minute per player; the creator and admins can delete a comment; each player can mute another player for themselves.

- **Answer:**  go with recommendation.

R28-6. **Delivery.** Recommend: new messages arrive with the game page's existing 15-second check (no WebSockets; cheaper on AWS). A count of unread messages shows on the Chat panel heading and in the lobby game list.

- **Answer:**   go with recommendation.

### Decisions Added (Round 28) - 2026-12-22
- **R28-1–R28-3, R28-5, R28-6:** as recommended.
- **R28-4:** as recommended; each chat event is dated by turn number, not clock time.
- Announcements and chat (round 28): personal announcements in the lobby (game started/over, removed, let back in, eliminated, turn ready; one "turn ready" per game, cleared on opening it), admin announcements with start/end shown as a banner on every page, game chat (channel plus private messages to met players, senders as the reader sees them, turn-numbered event lines, 500 characters, 10 a minute, creator/admin removal, mute, unread counts, 15-second check). Also added: elimination (no fleets, no colonies) and a game_over event at the last turn. 225 tests.

## Round 29 - 2026-12-22: announcements and chat follow-up

R29-1. **Elimination.** The engine had no elimination yet, and the chat needs it. Built: at the end of a turn, a player with no fleets and no colonies left is eliminated (no orders, gone from the turn). An eliminated human stops counting as a human, so with one human left the game ends. Keep it?

- **Answer:** You got it right.

R29-2. **The result in "game over".** There is no scoring yet, so "game over" says only why it ended (last turn played, too few humans). Recommend adding the original end-of-game scoring next (planned item 1a, before rule G), so the announcement and the game page show the standings. OK?

- **Answer:** Ok

R29-3. **Who reads chat without a seat.** Built: the creator (if not playing) and admins can read the public channel with real names, to moderate; they cannot read private messages or post. OK?

- **Answer:** Ok

### Decisions Added (Round 29) - 2026-12-22
- **R29-1:** keep elimination (no fleets and no colonies at the end of a turn).
- **R29-2:** build the original end-of-game scoring next (planned item 1a).
- **R29-3:** a non-playing creator and admins read the public chat with real names; no private messages, no posting.
- **New (user, same day):** a "no turn limit" game-length option; such games end by a rule H way to win or for lack of humans; an admin can end a game that runs too long ("let a human deal with the careful players"). Planned item 1b; questions in round 30 and 31.

## Rounds 30 and 31 - 2026-12-22: scoring, no turn limit, ways to win

### R30. End-of-game scoring

From the original rules: at the end, 3 points per controlled terran planet, 1 per sub-terran, 0 for minimal-terran and barren. Control is any one of: (a) your colony is on it, even with enemy ships there; (b) you hold it conquered and have a warship there; (c) it is empty and you have a ship there; (d) it is empty, you have a colony on another planet of that star, and no enemy ships are there.

R30-1. **"In the hex".** We have no hexes. Recommend: "at the star" (a fleet sitting at that star). OK?

- **Answer:** go with your reommendation

R30-2. **Ties.** Recommend: equal points share the win; the standings also show total population as information, not as a tiebreak. Or should population break ties?

- **Answer:** go with your reommendation, population breaks ties -- but could still have a tie if population is equal.

R30-3. **During the game.** Recommend: you see your own current score on the game page all game long; others' scores only at the end (fog of war).

- **Answer:**  go with your reommendation

R30-4. **Empires whose human left.** Recommend: an empire played by an AI or frozen is scored under its name with a note ("AI since turn 12"); a removed empire scores 0; an eliminated one scores 0.

- **Answer:**  go with your reommendation

R30-5. **The end screen.** Recommend: when the game ends, everyone sees the standings with every empire's real name and color (unmet players are revealed), and who played each (account name, or AI and level). The game-over announcement says the winner.

- **Answer:**  go with your reommendation

### R31. No turn limit, ways to win, admin ends a game (planned item 1b)

Already decided (you, 2026-12-22): a "no turn limit" game-length choice; such a game ends by a way to win (rule H) or for lack of humans; an admin can end a game that runs too long.

R31-1. **Which ways to win, and when.** Rule H has four: (1) first to control 10 terran planets; (2) conquer a central system guarded by 5 neutral dreadnoughts that come back; (3) first to 500 million of your own people; (4) a secret target color, which needs rule D. Recommend: build (1) and (3) now; (2) with the Draconis guards (item 2) and (4) with rule D. The creator ticks any of them for any game, limited or not; a no-turn-limit game needs at least one ticked. Checked at the end of each turn, using the same "control" as the scoring. OK?

- **Answer:**  go with your reommendation -- last human standing is always a win, except in solo games (i.e. when at the start there was 3 AIs in one human).

R31-2. **Two at once.** Recommend: if two players reach a way to win on the same turn, the one with more points (R30) wins; equal points share the win.

- **Answer:**  go with your reommendation

R31-3. **Admin ends a game.** Recommend: the admin page gets a "Running games" list (name, creator, turn, started, last turn played) with "End now". Ending scores the game as it stands (R30) and announces it to everyone ("ended by an admin"). Should the creator also be able to end their own game, or only admins?

- **Answer:**  go with your reommendation

### Decisions Added (Rounds 30 and 31) - 2026-12-22
- **R30-1, R30-3, R30-4, R30-5:** as recommended.
- **R30-2:** total population breaks ties on points; if population is equal too, the win is shared.
- **R31-1:** as recommended, plus: the last human standing always wins (the game ends with them as winner), except in solo games (one human against AIs from the start).
- **R31-2:** as recommended; the same population tiebreak as R30-2 applies before sharing.
- **R31-3:** as recommended; only admins can end a running game (read from "an admin can kill a game"; the creator cannot).
- Scoring and no turn limit (rounds 30 and 31): points for controlled planets (rules a-d at the star), standings with population tiebreak, own score on the game page, end screen with every empire revealed and who played it; "no turn limit" game length; ways to win (10 terran planets, 500 million people) for any game; last human standing wins (not solo); admin "Running games" with "End now". Rule H's guarded system and secret color wait for rule H2 and rule D. 234 tests.

## Round 32 - 2026-12-22: rule G racial advantages

The original rule G (Boardgamer article) gives each entry point an advantage; here each race carries one (decided earlier):
- **Beavers:** start with Industrial Technology; factories cost 3 IP whatever the industrial level (normally 4; 3 only with Robotic Industry).
- **Bwbach:** planet capacities by star color: red and orange +10 million, yellow +5, green and blue +0.
- **Alp:** terran planets grow by 1/4 of the population (normally 1/5); every other planet type counts as one type worse, except for victory; so barren planets can never be colonized.
- **Badgers:** in combat they fire before the opponent instead of at the same time (ships they destroy do not shoot back).

R32-1. **On or off.** Rule G stays a game-creation option (as now), off by default like the original game; with it off, races only differ in name and color. OK, or on by default?

- **Answer:** Ok

R32-2. **Humans.** Humans have no race, so no advantage. Recommend: a Human player picks one of the four advantages not held by a race in that game (each advantage once per game); with "random" races, a Human gets a free one at random. Or: Humans get none (the price of choosing your own name and color), or a new fifth advantage?

- **Answer:** no, humans have no advantage.

R32-3. **Beavers.** Recommend: Industrial Technology is owned from the start (so the next industrial level can be researched at once), and factories always cost 3 IP, also in the opening purchase. OK?

- **Answer:** Ok

R32-4. **Bwbach.** Recommend: the bonus belongs to the colony's owner: a Bwbach colony on a red planet of capacity 40 holds 50; another player's colony there holds 40; a colony Bwbach conquers keeps its owner's capacity. Star cards show it to the Bwbach player as "40 (+10 for you)". OK?

- **Answer:** correct

R32-5. **Alp, "one type worse".** Recommend: for Alp only, sub-terran planets grow like minimal-terran (no growth), minimal-terran planets need CET transports like barren ones, and barren planets cannot be colonized at all; capacity, industry and points stay those of the real type. OK? 

- **Answer:** Ok

R32-6. **Badgers.** The article says Badgers fire before the opponent in combat (every barrage round); our data file had "first round only", which I read as a transcription slip. Recommend: every round, and also in colony attacks (Badger ships fire before the missile bases; Badger missile bases fire before attacking ships). OK?

- **Answer:** Ok

R32-7. **Who knows.** Recommend: your own advantage shows on the game page (Players panel); another player's shows once you have met them (their race is known then). The create form and the lobby explain the four advantages. OK?

- **Answer:** Ok

R32-8. **The AI.** Recommend: AIs play under the same rules (the engine enforces them) with small tuning: Beavers build more factories, Alp avoid sub-terran and minimal planets, Bwbach prefer red and orange stars, Badgers attack at slightly worse odds. OK?

- **Answer:** Ok

### Decisions Added (Round 32) - 2026-12-22
- **R32-1, R32-3–R32-8:** as recommended.
- **R32-2:** Humans have no advantage (the price of choosing their own name and color).
- **Also (user, same day):** planned item 6.c (Command Ship) dropped.

## Rounds 33-38 - 2026-12-22: planned items 2-7

### R33. Optional rules (planned item 2)

None of rules A–F is built yet; they are only recorded. In short: A simpler growth (no emigration bonus; growth 1/5 terran, 1/10 sub-terran, rounded to nearest; option: transports move in groups of 5); B cruisers and advanced missile bases hit corvettes and missile bases more often; C Robotic Industry allows at most 4 factories per million people; D planet shields weaken attacks instead of blocking them, and fall when the bases are gone; E Unlimited Ship Range becomes range 12; F a colony puts at most 1 IP per million people into research.

R33-1. **Build all of A–F.** Recommend: all six, each its own check box (as now), plus A's "groups of 5" as a separate box under A. Order: A, B, C, E, F (small), then D (changes colony combat). OK?

- **Answer:** go with recommendation

R33-2. **Rule H2, Draconis guards.** Recommend: 5 neutral dreadnoughts sit at Draconis from the start, never move, fight anyone who arrives, and come back to 5 at the end of any turn they were not all destroyed. Usable as a hazard on its own (a check box); with the "guarded system" way to win, the first player to destroy all 5 and have a warship at Draconis at the end of that turn wins. OK?

- **Answer:**  go with recommendation

R33-3. **Rule H4, secret target.** The article: everyone secretly draws a color; when a player is eliminated, whoever drew that color wins; it needs rule D. Recommend: each player is secretly given one of the other players (never themselves); when that player is eliminated, you win (if two at once: the standings). Keep "needs rule D" (shields that cannot fall make elimination very hard). OK?

- **Answer:** go with recommendation

R33-4. **Expanded tech variant.** Data is extracted (immobile patrol boats, gunboats, monitors, a mega missile base, corvettes need research, more research items); the engine already switches research lists but nothing else. Recommend: build it fully as one creation option, after A–F and H. OK, or leave it out?

- **Answer:** build it fully as one creation option, after A–F and H.

### R34. Conqueror destroys factories (planned item 3)

R34-1. **The order.** Recommend: on the star card of a colony you hold conquered, a "Destroy factories" box (how many, up to all); done at the end of the turn, reported to you and to the owner. Also usable in the same turn you conquer it. OK?

- **Answer:** go with recommendation

R34-2. **Defender's side.** Already built in the engine but with no screen: a standing order to destroy your own factories when half your missile bases are gone (rule: the defender may destroy factories each combat round). See R35-1.

- **Answer:** go with recommendation

### R35. Standing orders (planned item 4)

R35-1. **They have no screen.** Player-wide standing orders exist in the engine (whom to target, when to withdraw, whether to attack colonies and when to stop, destroy own factories), but the game page cannot change them; everyone plays with the defaults. Recommend: add a "Standing orders" panel now (small), and keep per-fleet overrides for later, only if playtesting asks for it. OK?

- **Answer:** go with the per-fleet overides now

### R36. Random disasters (planned item 5)

R36-1. **Frequency.** Recommend: the creator picks off, rare, normal or often. "Normal": each colony has about a 1-in-60 chance per turn of some disaster (about one per empire every 10–15 turns mid-game). Deterministic like every other roll.

- **Answer:** go with recommendation

R36-2. **Medical research, level names.** Suggest a new research track "Medicine", 5 levels, costs like the other tracks: 1 Sanitation (20 IP), 2 Vaccines (45), 3 Antivirals (80), 4 Gene Therapy (130), 5 Nanomedicine (200). Each level lowers the chance of plague at your colonies by a fifth (level 5: no plague). OK, or other names?

- **Answer:** go with recommendation

R36-3. **Plague.** Your rules: kills (1 + plague level) million per turn; lasts 1 + (plague level − medical level) turns. Suggest plague levels 1–5 (rolled; higher less likely). Questions: (a) when medical ≥ plague level, recommend it lasts 1 turn (never 0); (b) recommend it stays at one colony (no spreading); (c) a colony that reaches 0 is abandoned as usual. OK?

- **Answer:** a) go with recommendation, b) will spread if a ship leaves after the plaugue starts, c) ok, but if attempted to recoloinized by same race, 50% chance of recocurance within 4 turns.

R36-4. **Impacts and the flare.** Suggest:
- Meteor impact (common, small): kills 2 million and destroys 1 factory. A planet shield stops it; each missile base has a 1-in-3 chance to stop it.
- Asteroid impact (rare, large): kills half the population and half the factories and bases. A planet shield halves the damage; advanced missile bases each have a 1-in-3 chance to stop it.
- Massive solar flare (rare, the whole star): every colony at the star loses a quarter of its people (shielded planets none), and ships at the star lose 1 in 6 (rolled).
OK, or other effects?

- **Answer:** go with recommendation

R36-5. **Who hears.** Recommend: the owner gets a History line and an announcement; players with ships at that star see it too. Others hear nothing.

- **Answer:** go with recommendation

### R37. Capture the Flag (planned item 6)

R37-1. **The capital star.** Recommend: a creation option "Capture the flag". Each player gets a new star near their entry point (placed clear of other stars) with one terran planet (capacity 60) holding a 20 million colony that produces like any other. In the quick-start scenario the home colony becomes the capital instead. OK?

- **Answer:** go with recommendation

R37-2. **Moving the capital.** Recommend: a "Move capital" order at the capital loads it onto a transport (it takes a transport, no colonists); landing it at one of your colonies makes that colony the capital. While it travels, your fleets cannot get new orders unless you have Unlimited Ship Communication; production and research still happen. If the transport is destroyed, you are eliminated. OK?

- **Answer:** go with recommendation

R37-3. **Captured.** Recommend: you are eliminated when your capital colony is conquered or wiped out (ravaged to 0). Your other fleets disappear; your other colonies stay as neutral colonies (no owner) that anyone can conquer. Or should the conqueror take them all?

- **Answer:** ships follow their orders and then become neutral at end of order.  Colonies become neutral.  Both will defend but no new production or attack -- does that make sense.

R37-4. **Winning.** Recommend: in a Capture the flag game the last capital standing wins (AIs included); the other ways to win and the turn limit still apply; "last human standing" (R31-1) does not apply in this mode. OK?

- **Answer:** go with recommendation

### R38. Real client (planned item 7)

R38-1. **Stack.** Recommend: Svelte 5 with SvelteKit as a static site (no server code, same API), TypeScript, installable as a PWA; the map drawn on a canvas as now. It replaces lobby, game and admin pages once it can do everything they do. OK?

- **Answer:** - question, what does this buy us over what we have now?  What is a PWA?

R38-2. **Art sets.** "Selectable art sets" needs original art. Recommend: first set drawn in code (SVG: race emblems with an alien look, ship icons per type, star glyphs), so nothing needs licensing; the set is a folder with a fixed list of pictures, so more sets can be added later (drawn by you or commissioned). Do you want to supply or commission art, or stay with drawn-in-code for now?

- **Answer:** go with recommendation

R38-3. **Your-turn notices.** Recommend later (with AWS): optional browser push notifications for "your turn" and chat; in the client, only the in-page announcements for now. OK?

- **Answer:** go with recommendation

### Decisions Added (Rounds 33-38) - 2026-12-22
- **R33-1–R33-3:** as recommended (all of A–F, A's groups of 5 as its own box; Draconis guards as hazard and way to win; secret target among the other players, needs rule D).
- **R33-4:** build the expanded tech variant fully as one creation option, after A–F and H.
- **R34-1, R34-2:** as recommended.
- **R35-1:** build the standing-orders panel and per-fleet overrides now (not "only if needed").
- **R36-1, R36-2, R36-4, R36-5:** as recommended (frequency off/rare/normal/often; Medicine track Sanitation, Vaccines, Antivirals, Gene Therapy, Nanomedicine; impact and flare effects; owner and ships there hear).
- **R36-3:** (a) at least 1 turn; (b) the plague spreads when a ship leaves the star after it starts; (c) an emptied colony is abandoned, but if the same race recolonizes, 50% chance it returns within 4 turns. Details in R39.
- **R37-1, R37-2, R37-4:** as recommended.
- **R37-3:** when a capital falls, the player's ships finish their current orders and then become neutral; their colonies become neutral at once. Neutral ships and colonies defend themselves but never produce or attack; they score for nobody and can be attacked and conquered like any other.
- **R38-1:** the user asked what Svelte buys and what a PWA is; explained in R38-1 (again), still open.
- **R38-2, R38-3:** as recommended (first art set drawn in code; push notifications later with AWS).

## Round 38-1 and 39 - 2026-12-22: Svelte client, plague details

### R38-1 (again). What the Svelte client buys us, and what a PWA is

You asked. **What it buys over the current pages:** the current pages are three hand-written files (the game page alone is about 1,000 lines of plain JavaScript in one file); every new panel makes them harder to change without breaking something else. Svelte splits the screen into small parts (a fleet card, a star card, the chat) that each manage their own display, TypeScript catches mistakes before the page loads, and the pieces can be tested. Art sets, the tutorial's highlighting and a phone-friendly layout are much easier to build on that. The players see the same game, faster and tidier; the server does not change.

**A PWA** (progressive web app) is an ordinary web site that can also be "installed": on a phone it gets a home-screen icon and opens full screen without the browser's address bar; on a desktop it opens in its own window. Its files are kept on the device, so it starts fast, and it is what allows "your turn" push notifications later (R38-3). No app store, no separate app to maintain.

Recommend: build it (Svelte 5, SvelteKit as a static site, TypeScript, installable). OK?

- **Answer:** go with recommendation

### R39. Plague details (follow-up to R36-3)

R39-1. **Spreading by ships (your R36-3b).** Recommend: any of your ships that leaves a plague star while the plague lasts carries it; when it next arrives at a star with colonies, each colony there (anyone's) catches the same plague level with a 1-in-2 chance, and its length follows that colony owner's medical level. A ship carries it only once. Or should it always spread (no roll)?

- **Answer:** 1 in 10 chance to infect another race.  1 in 2 to infect same race.  otherwise as you have it.

R39-2. **Coming back (your R36-3c).** Recommend: "same race" means the same player (Humans included). If that player lands colonists on the planet within 8 turns after the plague emptied it, there is a 1-in-2 chance the plague returns (same level) at a random turn within 4 turns of landing. Other players can settle it safely. OK, and is 8 turns the right window?

- **Answer:** 1 in 20 chance of other races contracting.  otherwise as you have it

### Decisions Added (Rounds 38-1 and 39) - 2026-12-22
- **R38-1:** build the Svelte client as recommended (Svelte 5, SvelteKit static site, TypeScript, installable PWA).
- **R39-1:** a ship leaving a plague star carries the plague; at its next star with colonies, each colony of the carrier's own race catches it with a 1-in-2 chance, each colony of another race with 1-in-10; length follows that colony owner's medical level; a ship carries it once.
- **R39-2:** the same player resettling the emptied planet within 8 turns: 1-in-2 chance the plague returns within 4 turns of landing; another race settling it: 1-in-20.
- Rule G racial advantages (round 32): Beavers (Industrial Technology at start, 3 IP factories), Bwbach (capacity by star color for their own colonies), Alp (terran growth /4, other types one worse, never barren), Badgers (fire first in battles and colony attacks); shown to you and to players who met you; create form explains them; light AI tuning. Optional rules got readable names. 242 tests.
- Optional rules A-F (with A's groups-of-5 option), H2 Draconis guards, and the guarded-system and secret-target ways to win.
- Expanded tech variant: own research tree; corvettes need research; immobile patrol boats, gunboats and monitors; mega missile bases; climate control; Scout Speed +1; Improved Defense. 261 tests.
- Conqueror destroys factories: a "Destroy … factories" box on the star card of a colony you hold; runs at the end of the turn; reported to both. 264 tests.
- Standing orders: empire panel (targeting, withdraw, colony attack, destroy own factories) and per-fleet overrides for targeting, withdraw and colony attack. 268 tests.
- Random disasters (off/rare/normal/often): meteor, asteroid, solar flare, plague with ship spread and return; Medicine research track; History lines and owner announcements; create form also offers the expanded tech variant. 276 tests.
- Capture the Flag: capital stars by the entry points (home colony in the quick start); load and land the capital on a transport fleet; a fallen capital turns the empire neutral; the last capital standing wins; AI guards its capital and attacks others'. 283 tests.

## Round 40 - 2026-12-22: Svelte client

### R40. Real client (planned item 7)

Already decided: Svelte 5 + SvelteKit static site + TypeScript, installable (R38-1); first art set drawn in code (R38-2); push notifications later with AWS (R38-3). The server and its API stay as they are.

R40-1. **Switch-over.** Recommend: build it next to the current pages, served at `/new/` while it grows; when it does everything lobby, game and admin do, it moves to `/` and the old pages are deleted. OK?

- **Answer:** ok, but move the old pages to '/old/' until  we close this item out.

R40-2. **Build order.** Recommend: (1) sign-in and lobby, (2) game screen read-only (map, star and fleet cards, History, score), (3) fleet orders (move, split/merge, land colonists, ravage, destroy factories, capital), (4) production and research, (5) chat, standing orders, announcements, (6) create form and admin. Each step usable on its own. OK?

- **Answer:** go with recommendation

R40-3. **Phone layout.** Recommend: on a phone the map fills the screen; panels open as a sheet from the bottom with tabs (Fleets, Colonies, Research, Chat, History, More); a tapped star or fleet shows a small card over the map. On a desktop: map plus a right-hand sidebar, as now. OK?

- **Answer:**  go with recommendation

R40-4. **Giving a move.** Recommend: tap a fleet, then tap a star: the card shows the route and turns to get there with a "Send here" button (no move on a single stray tap). Pinch to zoom, drag to pan; on desktop also wheel zoom and right-click on a star as a shortcut for "Send here". OK?

- **Answer:** go with recommendation

R40-5. **Sending orders.** Now you plan, press "Send orders", then "End turn". Recommend: every change is saved to the server as you make it (still changeable until the turn ends), so the only button is "End turn"; a small "saved" mark shows it worked. If the connection drops, changes wait on the device and go when it is back. OK?

- **Answer:** go with recommendation

R40-6. **Art sets.** Recommend: the game's creator picks the art set when creating the game (a list, with the code-drawn set as the only one at first); each player may switch to another set for their own screen only. A set covers race emblems, ship icons, star glyphs, planet and colony markers. OK?

- **Answer:** I thought we were going to have several code-drawn art sets:
   1. Retro-sf
   2. Minimalistic
   3. Natical/parchment
   4. Hi tech / futuristic

R40-7. **Readability.** Recommend: player colors also carry a shape (each race's emblem) on the map so color-blind players can tell empires apart; a text-size setting (normal, large); English only for now; dark theme only for now. OK?

- **Answer:**  go with recommendation

R40-8. **Browsers.** Recommend: current Chrome, Edge, Firefox and Safari (desktop), Safari on iPhone/iPad (iOS 16 or later) and Chrome on Android; older browsers get a "please update" page. OK?

- **Answer:** go with recommendation

R40-9. **Testing.** Recommend: unit tests for the parts (Vitest) and click-through tests in a real headless browser against the local dev server (Playwright), run with the Python tests. This also covers what is not checked today: clicking through the forms. OK?

- **Answer:** go with recommendation

### Decisions Added (Round 40) - 2026-12-22
- **R40-1:** build at `/new/`; when it does everything, it moves to `/` and the old pages move to `/old/` until item 7 is closed, then they are deleted.
- **R40-2 to R40-5, R40-7 to R40-9:** as recommended (build order sign-in/lobby, read-only game, fleet orders, production/research, chat/standing orders/announcements, create/admin; bottom-sheet phone layout; tap fleet then star with "Send here"; orders saved as you change them, only "End turn"; emblem shapes with colors, text size, English; current browsers, iOS 16+; Vitest and Playwright).
- **R40-6:** four code-drawn art sets: Retro-SF, Minimalistic, Nautical/parchment, Hi-tech/futuristic; creator picks per game, players may switch for their own screen. Details in R41.

## Round 41 - 2026-12-22: art sets

### R41. Art sets (follow-up to R40-6)

You listed four code-drawn sets: Retro-SF, Minimalistic, Nautical/parchment, Hi-tech/futuristic.

R41-1. **What a set changes.** Recommend: the whole look, not only icons: map background, star and cloud drawing, ship icons, race emblems, planet and colony markers, panel colors and fonts. Words stay the same in every set (one text for help and the tutorial). Nautical/parchment is a light look, so R40-7's "dark theme only" becomes "each set has its own colors". OK?

- **Answer:** go with recommendation.

R41-2. **When.** Recommend: Minimalistic first, built along with steps 1-6 (simplest to read, used by the click-through tests); then Hi-tech, Retro-SF and Nautical/parchment, all done before item 7 closes and the `/old/` pages are deleted. New games default to Minimalistic. OK, or another first/default?

- **Answer:** go with recommendation -- but first generate samples of the art set for me to look at.  Use the local CPUs/GPU/NPU if possible.

### Decisions Added (Round 41) - 2026-12-22
- **R41-1:** an art set is the whole look (map, stars, clouds, ships, emblems, planet and colony markers, panel colors, fonts); words are the same in every set; each set has its own colors (Nautical/parchment is light).
- **R41-2:** Minimalistic first and the default for new games; Hi-tech, Retro-SF and Nautical/parchment before item 7 closes. First: samples of all four sets for review.

## Round 42 - 2026-12-22: what a star map is (for items 9 and 10)

Today there is one map, `Server/data/maps/original.json`: 54 stars (name, hex label, one of 5 colors), 8 clouds (lists of hex cells), 4 entry hexes. Other things tied to it live elsewhere: the quick-start home stars (`scenarios.json`, by hex), the guarded star (`Draconis`, in code), the star card decks (blue 11, green 12, yellow 20, orange 13, red 22: one card per star, drawn the first time a star is explored) and the tutorial lessons (star names). The engine already works in real distances; hexes survive only in that file.

R42-1. **Format.** Recommend: a new map format in real coordinates (1 unit = today's hex spacing; ships move 2-8 units a turn, command range 8): `id, name, author, description`, `stars: [{name, x, y, color}]`, `clouds: [{x, y, r}]` (overlapping discs, simple to draw and check), `entries: [{x, y}]`, `home_stars` (one per entry, for the quick start) and an optional `guarded` star. The original map is converted once to this format; its hex file stays only as the source. OK?

- **Answer:** Ok, but color should be type (B, F, G, K, M) -- see '/home/gerald/Projects/StellarConquest/Original Game Specs/Stellar_Conquest_Random_Star_System_Generation.PDF'

R42-2. **Size and players.** Recommend: 20 to 150 stars, within 80 × 60 units; exactly 4 entry points for now (the engine seats 2 to 4), more when the engine allows more players. OK, or other limits?

- **Answer:** Add max number of players to the file as an attribute.  star count is what it is.

R42-3. **Star colors.** The 5 colors drive the star cards, the random generator and the Bwbach advantage. Recommend: keep exactly these 5. For real stars: O, B, A → blue; F → green (the game's own category, not a real green star); G → yellow; K → orange; M → red; white dwarfs and others left out. OK?

- **Answer:** Use the types (B, F, G, K, M) in '/home/gerald/Projects/StellarConquest/Original Game Specs/Stellar_Conquest_Random_Star_System_Generation.PDF'

R42-4. **Planets on big maps.** A map with more stars of a color than there are cards would run out. Recommend: such a map uses the random generator for that color (the creator sees this when saving). A map may also fix a star's planets itself (for a scenario, or a real star with known planets). OK?

- **Answer:** genarate using '/home/gerald/Projects/StellarConquest/Original Game Specs/Stellar_Conquest_Random_Star_System_Generation.PDF'

R42-5. **Checks when a map is saved.** Must pass: unique names (3-20 letters), stars at least 1 unit apart, no star inside a cloud, entries at the map's edge, every star reachable from every entry within command range by hopping between stars. Warnings only (the creator may still save): uneven start, comparing what each entry has within 8 and 16 units. OK, more, fewer?

- **Answer:** Ok

R42-6. **Making a map.** Recommend: first upload a JSON file (with a preview that shows the checks); then an editor in the browser (place, drag and color stars; paint clouds; set entries), which writes the same JSON. OK, or editor first, or editor only?

- **Answer:** yes, but only to paint clouds.   Also allow editor to generate "random" map.  Input should be number of stars and mak number of players.  Assume  stellar density is about 0.14 stars per cubic parsec, or roughly one star per 7 cubic parsecs (about 0.004 stars per cubic light-year). The average spacing here is around 5 light-years.  after star map is generated, then they paint in the clouds and mark the entry points and guard star (or allow us to randomly pick -- that maybe should be an option)

R42-7. **Running games.** Recommend: a game keeps its own copy of the map from the moment it is created, so editing or deleting a map never changes a game in progress. OK?

- **Answer:** ok.  Maybe allow a game to have a unique random map where the creator specs number of stars and we generate the rest -- use catelog numbers for star names.

R42-8. **Real-galaxy maps (item 9).** Recommend: build them from a public catalog of nearby stars that allows reuse with attribution (the HYG database, CC BY-SA), flattened to 2D (looking down on the galaxy's plane), scaled to fit R42-2; names from the catalog (proper name, else Bayer or Gliese name, shortened to fit). Clouds placed by hand where real nebulae are. Which regions first: the 50 or so nearest stars, then a stretch of a spiral arm, then a globular cluster?

- **Answer:** ok

### Decisions Added (Round 42) - 2026-12-22
- **R42-1, R42-3:** the map format is as recommended, but a star has a **type** (B, F, G, K, M, from the random star system generation tables) instead of a color; the game shows them as blue, green, yellow, orange, red. Real stars: O, B, A → B; white dwarfs and others left out.
- **R42-2:** a map says its `max_players` (one entry per player); no limit on the number of stars.
- **R42-4:** planets on maps other than the original always come from the random generator (those tables); the card decks stay with the original map.
- **R42-5:** checks as recommended.
- **R42-6:** upload a JSON file, or generate a map from the number of stars and the maximum players: real density (0.14 stars per cubic parsec, about 5 light-years apart), flattened to 2D, scaled so the average gap between neighbours is the original map's (2.4 units) so speeds and ranges feel the same. The browser editor is only for painting clouds and marking entries, home stars and the guarded star, with an option to let the generator pick those.
- **R42-7:** a game keeps its own copy of its map; a game may instead have its own one-off random map (number of stars from the creator), with catalogue-style names ("SFC 2381").
- **R42-8:** as recommended.

## Items 8 and 9 - closed 2026-12-23

### Item 8. Tutorial mode

- A scripted practice game: fixed map seed, one learner against a passive AI, no deadline, can restart. Available to every account, including join-only.
- A step-by-step guide prompts each action: select a fleet, split it, move to a star, land colonists, plan production, end the turn.
- Checked in two places:
  - the screen checks each click at once (right fleet selected, right star tapped), highlights the next button, explains a wrong click on the spot, and covers steps that send nothing, such as opening a star card;
  - the server checks the orders actually sent against the expected ones (the final word, the same check the real game uses).
- Each step is written once as data (prompt, what to highlight, the screen check, the expected orders) and used by both.
- Built: four lessons in `Server/data/tutorial.json` (the basics, battles, research, standing orders), each its own practice game with a fixed seed, optional setup (enemy fleets and colonies) and start turn; `Server/app/tutorial.py` (server checks; End turn refused until the turn's steps hold); `Client/src/lib/game/tutorial.ts` + `Tutorial.svelte` (coach, highlights, wrong-click hints that undo the click). Lobby: Learn to play box with one row per lesson; Help → Getting started → The tutorial.
- The basics lesson now starts with reading the map (star types, clouds, range circles).
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

### Item 9. Allow Game Creators to submit star maps 

Maps can be either private to them or public.  Public ones need approval.  Private ones can be used in private games they create (i.e. players are either AI or invited).

What a map is (Round 42):
- File: `id, name, author, description, max_players`, `stars: [{name, x, y, type}]` with type B, F, G, K or M (the random generator's star types; shown as blue, green, yellow, orange, red), `clouds: [{x, y, r}]`, `entries: [{x, y}]` (one per player), `home_stars` (one per entry, quick start) and an optional `guarded` star. Real coordinates: 1 unit is today's spacing. No limit on the number of stars. The original map is converted once; its hex file stays as the source.
- Planets: maps other than the original always use the random generator (the card decks belong to the original map).
- Checks on save: unique names (3-20 letters), stars at least 1 unit apart, no star inside a cloud, entries at the edge, every star reachable from every entry within command range. Warnings only: uneven starts (what each entry has within 8 and 16 units).
- Making one: upload the JSON (preview shows the checks), or **generate** it: the creator gives the number of stars and the maximum players; stars are placed at real density (0.14 per cubic parsec), flattened onto a plane, and scaled so the average gap between neighbours matches the original map (2.4 units). Then, in the browser, the creator paints clouds and marks entries, home stars and the guarded star, or lets the generator pick them (an option).
- A game keeps its own copy of its map. A game may also have its own one-off random map: the creator gives the number of stars, the rest is generated; stars get catalogue-style names (e.g. "SFC 2381").
- More than 4 players: up to the map's `max_players`. The 1–4 limits go (seat count, entry numbers, default entries, quick-start home stars, capital names, create form); entries, home stars and the seat limit come from the map. The creator may give several players the same race; a repeated race keeps its rules but each player gets their own empire name and colour (and capital name in Capture the Flag).
- Built:
  - engine: format-2 maps (`engine/gamemap.py`; the original converted by `tools/convert_original_map.py` from `data/maps/source/original-hex.json`, same positions and clouds), disc clouds, checks (`engine/mapcheck.py`), up to 12 players, the creator option "players may share a race" (without it, seats past the four races play as Humans);
  - server: `app/maps.py` (save, check, offer for review, admin approve or not, with an announcement to the creator), private maps only in invitation games, a game's own map copy, one-off random maps (made by the browser, checked by the server);
  - client: generator in the browser (`lib/maps/mapgen.ts`: entries evenly along the perimeter, home stars, guarded star, clouds; keeps the fairest of 8 layouts; also "let the generator pick" in the editor), so it costs the server nothing; Maps page with the editor (paint and erase clouds, entry points, home stars, guarded star), admin map review, create form (map, up to 12 seats, shared races, random map), lobby entry points from the map, disc clouds on the game map; help section "Star maps".
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## Item 7 - closed 2026-12-23

### Item 7. Real client

Svelte PWA with game creator  selectable art sets.

Built in `Client/` (SvelteKit 3, static), served at `/`.

- Done: sign-in and lobby, game screen, fleet orders that save themselves (offline queue), production and the opening purchase, chat, standing orders, announcements, feedback, resign, create form (with the game's art set), admin, display names, Stars tab, help (only what each reader may do; in-game ? for the game's options), all four art sets on the map, installable PWA (manifest, icons, service worker), "please update" page.
- Phone and iPad checked in emulation (iPhone 13, iPad portrait and landscape: no page wider than the screen; the create form fixed). `Client/viewer/` and the `/old/` route deleted.
- Closed 2026-12-23 (testing on real devices by the user continues; problems come back as new items).

## Item 10 - closed 2026-12-23

### Item 10. Real-galaxy map

Add maps built from real:

1. nearby stars.
2. other area of the milkyway.
3. from other galaxies or globular clusters.

From a public catalogue that allows reuse with attribution (HYG, CC BY-SA), flattened to 2D (looking down on the galaxy's plane) and scaled like generated maps (item 9). Real spectral types map to the game's: O, B, A → B; F, G, K, M as they are; white dwarfs and others left out. Names: proper name, else Bayer or Gliese name, shortened to fit. Clouds placed by hand where real nebulae are. Order: the ~50 nearest stars, then a stretch of a spiral arm, then a globular cluster. Built on item 9's map format.
- Sizes (your answer): 3 small maps (about the original's size) for 4 players, 3 medium for 6, 3 large for 8, 3 very large for 10.
- Built: `Server/tools/real_maps.mts` (catalogues cached in `Server/tools/cache/`, not committed) makes `Server/data/maps/real-*.json`:
  - small (4 players, 55 stars): Sol's Neighbourhood (nearest stars, HYG, seen from above), the Hyades (HYG), the Pleiades (Gaia);
  - medium (6, 100): the Beehive, the Alpha Persei cluster, Orion's Belt and Sword (Gaia);
  - large (8, 170): Forty Light-Years (nearest 170, HYG), Antares and Rho Ophiuchi (Upper Scorpius, Gaia), Omega Centauri (Gaia);
  - very large (10, 260): the Orion Arm (most luminous stars within 500 pc, HYG, with the Sun), 47 Tucanae (Gaia), the Large Magellanic Cloud (Gaia).
  - Clouds where real nebulae are (Orion, Rho Ophiuchi, Pleiades, Tarantula and others), made-up clouds where a region has none (the description says so). Home stars are real G stars where one is close. Credits and licence (CC BY-SA 4.0) in `Server/data/maps/README.md` and each map's description.
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## Item 11 - closed 2026-12-23

### Item 11. Creator-uploaded themes

A game creator can upload their own theme (an art set) instead of the four built in: usable at once in their private games (players are AI or invited); submitted for admin review to be offered in public games, like the creator star maps (item 9). A theme is data, never code: colors, fonts from a safe list, and SVG pictures for the fixed list (stars, clouds, ships, emblems, planets, markers), checked and cleaned on upload (no scripts, links or outside files).
- Built:
  - server: `app/themecheck.py` (a theme is data: a built-in set to start from, a font from a safe list of six, colors, cloud/route/range styles, and SVG pictures for 21 fixed slots: background, star, colony, fleet, entry, 8 ships, 5 emblems, 4 planets; every picture rebuilt from an allow-list of SVG elements and attributes, no scripts, event handlers, styles, links, images, `<use>` or `<foreignObject>`, no DOCTYPE or entities, ids renamed, size and complexity limits); `app/themes.py` (save, check, offer, admin approve or not with an announcement, private themes only in invitation games, a game keeps its own copy); a `themes` table;
  - client: Themes page (start from a set, colors, font, styles, upload a picture per slot, live preview of the cleaned theme, download and upload theme files), `lib/art/theme.ts` (a theme as an art set: anything not changed comes from the base set), the create form offers themes, the game loads its theme, the samples page shows a theme (`/art?set=theme:<id>`), admin review, help section "Themes".
- Players still pick only the four built-in looks for their own screen (Account).
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## Round 43 - 2026-12-23: passkeys and sign-in with Google, Apple or Facebook

Today: a user name and password (salted PBKDF2), a session token in the browser, and guests for the tutorial. Passkeys and outside sign-in both add a library (`webauthn`, which brings `cryptography` and `cbor2`); both work only on a real web address with HTTPS (a passkey belongs to one address; Google, Apple and Facebook send the player back to a fixed address).

R43-1. **Passkeys.** Recommend: build now. The Account page gets "Add a passkey" (several allowed, each named, each removable); the sign-in page gets "Sign in with a passkey"; the password stays, so a lost phone does not lock anyone out. Locally it works at `https://localhost` and at the server's own host name with the local TLS certificate, not at a bare LAN address. OK?

- **Answer:** ok

R43-2. **Which outside sign-ins, and when.** Each needs an app registered with the company, a privacy page and a data-deletion page on the real web address, so it belongs with item 13 (AWS). Cost: Google free; Facebook free, but its app review asks for the privacy and deletion pages and a business check; Apple needs the Apple Developer Program, US$99 a year. Recommend: Google at item 13; Apple only if many players are on iPhones; Facebook not for now. OK, or another choice?

- **Answer:** push to 14 and start with Google and Facebook

R43-3. **Our own code or Amazon Cognito.** Cognito could do passwords, passkeys, Google, Apple and Facebook in one place (free up to about 10,000 players a month, then charged per player), but every account would move into it and the local server would not have it. Recommend: keep our own sign-in and add Google with the standard OpenID Connect steps (the code from Google is exchanged directly with Google over HTTPS, so no extra crypto is needed). OK?

- **Answer:**  an AWS deploy would use it.  Accounts would be different than what we would have on a local server.

R43-4. **Linking accounts.** Recommend: an outside sign-in whose email matches an existing account is not joined to it automatically (someone could control an email the player no longer uses); the player signs in the usual way and links it on the Account page. A first-time outside sign-in makes a new account with the join role, as registering does. OK?

- **Answer:** ok

Decisions Added (2026-12-23): passkeys yes (R43-1; see R44-1 for where); outside sign-in later, Google and Facebook first (R43-2; see R44-2 for which item); on AWS, Cognito does sign-in and AWS accounts are separate from local ones (R43-3); no automatic linking by email (R43-4).

## Round 44 - 2026-12-23: follow-ups to round 43, and the new items

R44-1. **Passkeys, now that AWS uses Cognito.** Cognito offers passkeys itself (its "Essentials" tier, free up to 10,000 active players a month, then about US$0.015 each), so code of our own would serve only the local server. Recommend: no passkey code of our own; passkeys come with Cognito at item 13, and the local server keeps passwords. Or build them for the local server too (about a day, adds the `webauthn` library)?

- **Answer:** no, do paaskeys for local service too

R44-2. **Where outside sign-in goes.** You asked for it at 14, and for ads as item 14. With Cognito, Google and Facebook are mostly Cognito settings plus the two companies' app registrations. Recommend: Google and Facebook sign-in become part of item 13 (they need its web address and privacy pages anyway), and ads stay item 14. Or make sign-in item 14 and ads item 15?

- **Answer:** ok

R44-3. **Guests on AWS.** A guest has no Cognito account. Recommend: on AWS a guest still gets a session token of our own (as now), checked by our code; everything else uses Cognito's tokens, which API Gateway checks for free before our code runs. OK?

- **Answer:** ok

R44-4. **Quick games (item 15).** Recommend: the Admin page gets "Make quick games" with a count (1 to 10). Each game is public, made by a user named "Starfall" (not the admin), with 2 to 8 seats at random, all open, on a random map that fits (a built-in map, an approved creator map, or one made in the admin's browser), standard rules, 3-day time limit, kicked players skipped. Unfilled ones go after 30 days like any lobby. A game starts by itself when every seat is taken; empty seats can be filled by AI when it has waited 7 days with at least 2 players. OK, or other settings (AI seats in some, a time limit in minutes in some)?

- **Answer:**  ok

R44-5. **Copy link (item 16).** Recommend: a seated player sees "Copy invitation link" (on phones "Share…", which opens mail or messages) on the game's page. The link opens the game's page; someone not signed in signs in or registers there and comes back to it. For an invitation-only game the link carries a code that lets its holder take an open seat (the creator can turn the code off or make a new one). OK?

- **Answer:** ok

R44-6. **Privacy and licence pages (item 17).** The repo is public but has no licence file, which means nobody may reuse the code. Which licence for the code? Recommend: MIT for the code; the real-star maps stay CC BY-SA 4.0 (their sources require it); the art and text stay yours (all rights reserved) unless you say otherwise. The privacy page I would write says what is kept (user name, display name, email, password hash, games, chat, feedback, the server log with addresses), that nothing is sold or shared, the deletion periods (guests 7 days, lobbies 30 days, accounts 6 months), and how to delete your account. You should have it checked before ads go in: ads bring cookies, consent rules (EU, UK, California) and the ad company's data use. OK?

- **Answer:** ok

R44-7. **Deleting accounts (item 18).** Recommend: "Delete my account" on the Account page, after typing your password (a PAM user types their computer password). The same happens to an account with no sign-in for 6 months (checked at startup and at 00:00 UTC; the first user and admins are not deleted automatically). Deleting: the user, sessions, notices, private maps and themes and lesson games go; in running games the seat is handled like a kicked player (the game's own rule); in finished games and chat the name becomes "former player"; public maps and themes stay, credited to "former player". There is no email to warn people before the 6 months are up (the local server sends no email; on AWS it could, with SES). OK?

- **Answer:** ok

R44-8. **Ads and the ad-free subscription (item 14).** Questions to settle when we get there; recommend defaults now:
  - where: the games list, Help and between turns; never on the map while playing;
  - who: everyone not subscribed, guests included;
  - network: Google AdSense (needs the site approved, a consent banner from a Google-certified provider for EU and UK players, and the privacy page);
  - subscription: through Stripe (about 2.9% + US$0.30 a payment), monthly and yearly, price to decide; a Cognito group "ad_free" marks subscribers;
  - age: the game is for 13 and up, so no children's-ad rules apply (otherwise COPPA rules limit ads a lot).

  OK as a starting point?

- **Answer:** ok KnG already has a way to sell -- point a point about investigating reusing it.

Decisions Added (2026-12-23): passkeys for the local server too, besides Cognito's on AWS (R44-1, item 19); Google and Facebook sign-in go in item 13, ads stay item 14 (R44-2); guests on AWS keep our own session token (R44-3); quick games, copy link, privacy and licence pages (MIT for the code), deleting accounts as recommended (R44-4 to R44-7); ads and subscription defaults as a starting point, and first look at reusing KnG's existing way to sell (R44-8).

## Quick games (admin) - closed 2026-12-23

- Admin page: make public games so visitors see games to join; random maps (built-in, creator maps and generated ones), 2 to 8 players. Details: R44-4 (in Done.md).
- Built: server `app/quick.py` (`POST /api/admin/quick`, system user "starfall" who cannot sign in, a quick game starts when full, and only then (the start after a week with AI was dropped 2026-12-23); `daily` runs at startup and 00:00 UTC); client `lib/quick.ts` (picks players and maps, makes 30% of maps in the browser), Admin → Quick games, help topic "Quick games for visitors"; tests `test_quick.py`, `quick.spec.ts`, `quick.e2e.ts`.
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## Copy an invitation link - closed 2026-12-23

- A player in a game can copy (or share) a link to send a friend to join. Details: R44-5 (in Done.md).
- Built: a seated player in a game not yet started sees Invite a friend on its Details page: Copy invitation link (or the link to copy by hand where the browser has no clipboard, as on a plain http address), Share… where the browser can, Email…; an invitation-only game gets a link code (`invite_code`, shown only to those in the game) that lets its holder take an open seat; the creator makes a new one or turns it off (`POST /api/games/<id>/code`); help topic "Invite a friend"; tests in `test_service.py`, `invite.e2e.ts`.
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## Passkeys on the local server - closed 2026-12-23

- Account page: "Add a passkey" (several, each named, each removable); sign-in page: "Sign in with a passkey"; the password stays (R43-1).
- Works at `https://localhost` and at the server's host name with the local TLS certificate, not at a bare LAN address.
- Adds the `webauthn` library (with `cryptography`, `cbor2`). On AWS Cognito does passkeys instead.
- Built: server `app/passkeys.py` (`webauthn` library, now in `Server/requirements.txt` and `pyproject.toml`; passkeys kept in the user record; one-use challenges for 5 minutes; refuses a bare IP address and plain http other than localhost; up to 10 per user); routes `/api/me/passkeys` (list, begin, finish, delete) and `/api/passkey/begin|finish` (sign-in); client `lib/passkey.ts`, Account page Passkeys section, sign-in page "Sign in with a passkey" (shown where the browser can); help (Your account) and `Docs/local-server.md`; tests `test_passkeys.py` (a software authenticator: sign-in, several keys, replay, another site), `passkey.spec.ts`, `passkey.e2e.ts` (Chrome's virtual authenticator).
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## Deleting accounts and old games - closed 2026-12-23

- "Delete my account" on the Account page.
- Accounts with no sign-in for 6 months are deleted.
- Unstarted games are deleted after 30 days. This exists (`LOBBY_DAYS`), but is checked every 5 seconds with the time limits; change it to: at startup and at 00:00 UTC (accounts too). On AWS: a DynamoDB TTL on lobby records (TTL may lag up to about 2 days, so the lists also skip expired ones).
- Details: R44-7 (in Done.md).
- Built: server `app/accounts.py` (`delete_account` with the password, `delete_user`, `delete_inactive` after 183 days; not admins, the first user or the system user); `POST /api/me/delete`; `expire_lobbies` and inactive accounts run in `daily` (startup and 00:00 UTC), no longer every 5 seconds; the games list already skips lobbies past 30 days (for the DynamoDB TTL lag on AWS); in games the name becomes `former-player` (shown "former player"), a running seat is given up as resigned; Account page "Delete my account"; help (Your account), `Docs/local-server.md`; tests `test_accounts.py`, `account.e2e.ts`. The DynamoDB TTL itself comes with item 6 (AWS).
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## Privacy and licence pages - closed 2026-12-23

- Two pages, linked from Help (and the sign-in page). Details: R44-6 (in Done.md).
- Built: `LICENSE` (MIT for the code; real-star maps CC BY-SA 4.0; art and game text all rights reserved), README License section; pages `/privacy` (what is kept, what for, how long, how to remove it) and `/license` (code, art and text, real-star map credits, libraries), readable without signing in; links from Help, the sign-in page and the Account page; test `legal.e2e.ts`. Have the privacy page checked before ads (item 7).
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## Round 45 - 2026-12-23: real-time games for subscribers (item 7)

R45-1. **Who must subscribe for a real-time game on AWS.** Recommend: only the creator needs a subscription to create one; anyone may join it (more players for subscribers' games, and a reason to subscribe). Or must every player in it subscribe?

- **Answer:** every player. Players without a subscription see real-time games but cannot join them (a popup when they press join says a subscription is needed).

Decisions Added (2026-12-23): every player in a real-time game on AWS needs a subscription, the creator included; others see such games in the lists, and Join opens a popup saying a subscription is needed, with the Go ad-free button (item 7).

## Smaller game records, and no more star cards (before item 6) - closed 2026-12-23

Measured 2026-12-23 on a local 4-player game at turn 12: 135 KB, of which the history (each player's turn reports) is 101 KB and grows about 8 KB a turn; fleet moves are half of the history. DynamoDB items are at most 400 KB (`Docs/dynamodb.md`).

1. Round coordinates in reports (and in stored positions where the engine allows) to 2 decimals: `12.124355652982139` becomes `12.12`. Moves are half the history; this cuts them by about a third.
2. Leave empty fields out of report events (`"from": null`, `"at": null`, empty `lost` and `contacts`); the client treats a missing field as empty.
3. Drop the random-number log (decided 2026-12-23): every draw is SHA-256 of the game's secret seed and a counter, so any roll can be worked out again from the seed and the counter, which stay; the log (8 KB at turn 12, never trimmed) adds only a label per draw. This reverses the round 8 note "every roll logged for audit and replay".

4. No more star cards (decided 2026-12-23, for consistency): every map, the original included, gets its planets from the random generator (`Server/data/random_star_systems.json`) the first time a star is explored, as every other map already does. This reverses R42-4 for the original map (cards there, the generator elsewhere).
   - Goes: `Server/data/star_cards.json`, the decks in the game state, the card draw in exploration and at setup, the "star systems: cards / random" choice on the create form (`star_source`), card fields in reports (`card_id`, `card_drawn`), and the card mentions in `mapcheck`, `gamemap`, the map editor and help.
   - The quick start's home stars (setup draws yellow cards today until one has a large enough terran planet): one fixed home star system, written in the code, the same for every home star (decided 2026-12-23), modelled on the Sun's four inner planets: barren 10 mineral-rich (Mercury), barren 20 (Venus), terran 60 (Earth, the home planet), minimal terran 20 (Mars). Home stars stay yellow (G) stars, as the maps require.
   - The tutorial needs no rework: it never stands for a real game. Its lessons may fix the planets they need in their own setup (as they already set up fleets and colonies); only their tests change if what is found changes.
   - Old saved games: none to keep. The two on this computer (made with decks) were deleted 2026-12-23; loading needs no conversion code. (A copy of the database from before is in the session scratchpad.)
- Old saved games keep working: reading ignores a stored log, the old `star_source`, `decks` and `card_id` fields, and accepts unrounded numbers.
- As built: rounding and leaving out empty fields apply to the stored turn reports, not to the game state. Only top-level `null` fields are left out (a `null` inside an event can mean something, e.g. "settle as" none); empty lists stay. The explored event's `card_drawn` became `new_system`. Lessons fix a star's planets with `setup.systems` (the basics lesson's Barnard: terran 40); the standing-orders lesson got a new seed for the same battle.
- Measured after (2026-12-23, a 4-empire quick-start test game with 3 AIs, at turn 13): 99.5 KB, of which state 22.8 KB (systems 14 KB, fleets 5.8 KB, random numbers 57 bytes, was 8.3 KB) and history 69 KB.
- Built: the random-number log is no longer kept or stored (`GameRng.KEEP_LOG`, on only in tests); turn reports rounded to 2 decimals with top-level nulls left out (`app/play.py` `compact`); the star cards removed everywhere (data file, decks, `card_id`, `star_source`, the map flag, the create form's choice, the lobby row, help); planets always generated on first exploring; a fixed Sol-like home system for the quick start (`engine/setup.py` `HOME_SYSTEM`); lessons may fix planets (`setup.systems`). Tests updated; 400 server tests, 65 unit and 48 browser tests pass.
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## Keep finished games for 90 days - closed 2026-12-23

- For everyone (decided 2026-12-23): a finished game, with its chat, is deleted 90 days after it ends. Lesson games are not "finished" in this sense (they go with their player, or the guest rule).
- Local server: in the daily run (startup and 00:00 UTC). AWS: a DynamoDB TTL set when the game ends (item 6).
- Document it: the privacy page ("How long it is kept"), help (the games list and Your account), and a line on a finished game's page ("deleted on <date>").
- Can be done before item 6.
- Built: meta `finished` set when a game ends; the daily run deletes a finished game and its chat `FINISHED_DAYS` = 90 days later (`Server/app/service.py` `_delete_at`, `expire_lobbies`, `daily` now reports `games_expired`); lesson games excluded; lists skip games past their date; a game's Details page shows the deletion date (unstarted and finished); privacy page, help (Your account, the games list, Run your game) and `Docs/dynamodb.md` updated. Tests: 2 server, 1 browser (`keep.e2e.ts`); 402 server, 65 unit and 49 browser tests pass. A finished game from before this change has no `finished` time and is kept (none exist now).
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## A "show" button on password fields - closed 2026-12-23

- Every password field (sign in, register, Account: change password, set a password, delete my account) gets a button beside it that shows the password as plain text, and hides it again on a second press.
- The button names what it does for screen readers ("Show password" / "Hide password", `aria-pressed`), works by keyboard, and stays out of the way of the browser's password manager (the field keeps `autocomplete`).
- The password goes back to hidden when the form is sent or the page changes.
- Local server and AWS alike.
- Built: `Client/src/lib/components/PasswordInput.svelte` (Show / Hide button, `aria-pressed`, labelled "Show <field>"; hides again when its form is sent, and when the page changes; keeps `autocomplete`), used for the 5 password fields: sign in, register, Account change password (current, new) and delete my account (there is no separate "set a password" field). E2E: `lobby.e2e.ts` show/hide test; label lookups in 3 e2e files made exact. svelte-check, 65 unit and 50 browser tests pass.
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## Solo quick games against AIs - closed 2026-12-23

- Asked 2026-12-23: Admin → Quick games can also make solo games: one open seat for a player and N AI seats, N chosen by the admin (1 up to the map's entry points minus 1).
- The AI level: chosen by the admin (or random per seat), as on the create form.
- Like other quick games: made by the system user "Starfall", listed as open games, time limit from the admin's choice (days or minutes). The one player joining fills it, so it starts at once (quick games start when full).
- Name: "Solo game against N AIs" ("Solo real-time game against N AIs" with minutes).
- On AWS (item 6), the automatic quick-game top-up could make some solo ones too: a share set on the Admin page.
- Built: `Server/app/quick.py`: a quick game asked for with `ais` (1-11) and `ai_level` (a level or random) gets one open seat and that many AI seats, meta `solo`, named "Solo [real-time ]game against N AI(s)"; the map's entry points are checked by `create_game`; the summary gained `quick` and `solo`. Admin → Quick games: Kind (open to all / solo against AIs), AIs, AI level; `planQuickGames` picks maps that seat N+1. Also, on the Games page: a Filter… button per list (shows how many filters are set) with more filters (made by: quick / solo / a player; AI players; scenario; length; kind of map; who may join; Capture the Flag; disasters) and a time-left sort; a filter shows only when there is something to choose. Tests: 2 server, 4 unit, 1 browser; 405 server, 74 unit and 53 browser tests pass. The AWS top-up share is left to item 6.
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## Real backend on AWS (at the stable gate) - closed 2026-12-23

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
- "Subscriptions coming soon" (asked 2026-12-23): from the first AWS deploy until item 7 is live, a short page (and a line linking to it on the games list, Account and Help) says a subscription is coming and what it will give: real-time games, the creators' extras of item 7 (more than one new game a week, making themes and maps, big games, more AI seats), and, once item 8 is done, no ads. It says what stays free for everyone (item 7's list), gives no price or date, and has no Subscribe button. AWS only, like item 7 (the local server stays all free, so it never shows). Item 7 replaces it with the real Subscribe page.
- Built and deployed 2026-12-23 (the owner's steps: Docs/aws-setup.md). Server/app/dynamo.py (one table, index by_kind, gzip bodies, TTL; the whole suite also runs on it with moto), app/router.py (routes shared by the local server and Lambda), app/cloud.py (Cognito token check, one EventBridge Scheduler job per game deadline kept in step by TimedStorage), Server/aws/handlers.py (one Lambda: API behind CloudFront with a secret header and the viewer address from CloudFront-Viewer-Address; deadline jobs; TTL stream follow-up), quick games topped up to an admin threshold (built-in and approved maps), Client/src/lib/cognito.ts (managed login with PKCE, refresh, sign-out; Account page password and passkeys through Cognito's API; deleting the account asks for a sign-in within 15 minutes), AWS versions of Help, Privacy (with data-deletion steps for Facebook) and License, Infrastructure/ (Terraform: state bucket; table, Lambda python3.14 arm64 with function URL, stream mapping, scheduler group; Cognito Essentials with managed login, passkeys, Google and Facebook, admin group and the owner seeded from the gitignored terraform.tfvars; S3 and CloudFront with the SPA function; ACM; SSM; $10 budget), scripts/build_lambda.sh and upload_client.sh, Docs/dynamodb.md rewritten for the built layout. Changes from the plan: one table and one gzip body item per game instead of a history item per turn; four GoDaddy CNAMEs, not two (the certificate check for starfall and auth.starfall, the site, and auth.starfall for the sign-in pages, so passkeys belong to the site's domain); billing_mode is a Terraform variable (provisioned by default; Docs/dynamodb.md, Capacity, on throttling); real-time games are for subscribers (item 7) instead of off. STARFALL_MODE=aws ./run.sh dev tries the AWS screens locally.
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## Subscription: real-time games and creators' extras (AWS only) - closed 2026-12-23

- A paid subscription (monthly and yearly) gives access to real-time games (1-15 minute turns) and the creators' extras below. Once item 8 is done it also removes the ads.
- Every player in a real-time game needs one, the creator included (R45-1). Players without one still see these games in the lists; pressing Join opens a popup saying a subscription is needed, with the Subscribe button. The create form offers minute time limits only to subscribers.
- Timer: the same one-off job per game deadline as item 6, so nothing new; with turns of minutes a real-time game's job may fire every few minutes, but only while it is played and only when someone misses the limit.
- Real-time quick games: built 2026-12-23 (Admin → Quick games has a turn time limit choice, days or minutes; made by the system user "Starfall", which needs no subscription). On AWS every player who joins one needs a subscription, as for any real-time game.
- Creators' extras (decided 2026-12-23). Only the creator needs the subscription; anyone may join their games, and playing stays free:
  1. Creating games: without a subscription, one game a week (the creator role comes with every account on AWS; lesson games and the admin's quick games do not count). Subscribers create as many as they like.
     - Reaching the limit (decided 2026-12-23): the Games page shows "Your next free game: <day and time>" beside **Create a game** and **Quick solo game**, with a link to the Subscribe page; both buttons stay visible but are disabled until then, so nobody fills in the create form only to be refused. The server refuses a create over the limit with the same message, so calling the API directly does not get round it.
     - The week is a rolling 7 days from the player's last counted game, not a calendar week.
     - A deleted game still counts, even one that never started, so creating and deleting does not dodge the limit.
     - Joining games is never limited. The local server never limits anything.
  2. Making themes (the Themes page: save, upload, offer) is for subscribers. Playing in a game that uses someone's theme stays free.
  3. Making star maps (the map editor: save, upload, offer) is for subscribers. Playing on any public map stays free; a one-off random map in the create form stays free (it is not saved). (The last point is Claude's reading; say if random maps should be for subscribers too.)
  4. Big games: more than 6 players, or a very large map (the 260-star size), need a subscribed creator.
  5. AI seats: without a subscription, at most 3 AI seats in a game; subscribers up to the map's limit.
  - The Games page's **Quick solo game** (built 2026-12-23: the player against 1 to 7 AIs, made and started in one press) follows these rules: it counts toward the one game a week, and more than 3 AIs needs a subscription (the AI count choice then offers 1 to 3, with a note).
- Free for everyone, never behind the subscription: joining games, the tutorial and guests, all the rules options, built-in looks, chat, invitation links, invitation-only games, quick games, help and accessibility, passkeys, deleting the account.
- A subscription that ends (cancelled or a failed payment): the player stays in real-time games already started (not removed mid-game) but cannot join or create new ones. Their maps and themes stay (and stay usable in games); they cannot make or change any until they subscribe again; the weekly game limit applies again.
- The local server keeps everything free, as now.
- Until item 7a (the sale) is done: the Subscribe page is the "Subscriptions coming soon" page of item 6, and an admin can mark an account subscribed until a date, or not, by hand (Admin → Users), so the rules above can be tried and tested.
- Who is subscribed: the user record's `subscribed_until` (Unix seconds) is in the future. Item 7a's billing Lambda writes it; until then only the admin does.
- Built: 2026-12-23. Server/app/plans.py: the rules on AWS only (real-time games for every player; one counted game a rolling week, deleted games count; maps and themes; more than 6 players or 200+ stars; more than 3 AI seats; the system user Starfall exempt); refusals carry subscription: true and the client shows a 'subscription is needed' popup with a link to the Subscribe page ('coming soon': what it will give and what stays free). Games page: 'Your next free game' with Create a game and Quick solo game disabled until then, quick solo capped at 3 AIs; the create form offers minute limits only to subscribers; notes on the Maps, Themes, Account (Plan) and Help pages. Admin -> Users: Subscribed until (a date, through the end of that day UTC). Tests: Server/tests/test_aws.py, Client/tests/e2e/aws.e2e.ts (a second test server with STARFALL_MODE=aws).
- Closed 2026-12-23 (testing by the user continues; problems come back as new items).

## Subscription sale (FastSpring) - closed 2026-12-24

Split out of item 7 on 2026-12-23: the actual sale, built after item 7's rules work.

**Status 2026-12-24:** on sale to everyone, on FastSpring's live store (US$12 a year), with the terms of 2026-12-24.
- The billing Lambda's code is in the private VirtualChurchMusician repo (`starfall_billing/`), not in KnG, which is public. It writes items of its own (`subscription#<sub>`), not the user record. It takes live orders only (`accept_test_orders` off).
- Only a yearly product exists (`starfall-annual-subscription`), its quantity locked to one.
- Tested on the test store: purchase (also by a signed-in player on the Subscribe page), declined card, update, cancel, un-cancel, end. The reminders of 30, 15 and 7 days and of the day itself were tested on the live site.
- Renewal is opt-in in the checkout (Gerald's choice). A daily EventBridge schedule sends messages from the admins: 30, 15 and 7 days before a subscription that does not renew is up, and on the day; 45 and 15 days before one that renews by itself (California's law: 15 to 45 days). None to players who cancelled. FastSpring also sends its own reminders.
- Terms, section 7: a new price has to be set here (`billing.price`) more than 45 days before the first renewal at that price, so that the reminder tells it in time.

Left:
1. A first real purchase, to see FastSpring's live webhook arrive.
2. Not tried: a pause that takes effect, a real renewal, a failed renewal.
3. FastSpring's fee for subscriptions in KnG's terms.

- The Subscribe page replaces "coming soon": the Subscribe button with FastSpring's popup checkout (monthly or yearly), and a link to FastSpring's own account page to cancel or change the card.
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
- Built: 2026-12-24: on sale on FastSpring's live store (US$12 a year); billing Lambda in the private VCM repo (starfall_billing/). The open checks in Left (first real purchase, pause, real and failed renewal, FastSpring's fee) are left to the owner.
- Closed 2026-12-24 (testing by the user continues; problems come back as new items).

## Fix: the stars pulse again - 2026-12-25

The first viewer's stars swelled and glowed, each on its own rhythm (2026-12-22, above). The Svelte map kept only a faint fade, at half the speed, so they looked still. Swell, glow and speed (2.2 to 6 s a pulse) are back in every look; a browser test (`look.e2e.ts`) now guards them. Players whose device asks for less motion still get still stars.

## Fleet cards open fully in view - 2026-12-25

With many fleets, a card opened near the bottom of the list ran off the screen. The list now scrolls so that the opened card is wholly visible, whether it was opened from the list or from the map; a card taller than the list shows from its top. Tests in `orders.e2e.ts`, at a computer's and a phone's size.

## A closed fleet card shows its orders - 2026-12-25

Next to its ships, a closed fleet card says what the fleet is ordered to do this turn: `→ 'Scorpii' (3 turns)`, `holds`, `lands 3 on planet 1`, loading or landing the capital, standing orders of its own. Found with it and fixed: a planned route and its number of turns vanished from the map and the card once the order was saved; they now stay, also after a reload. Tests in `orders.spec.ts`, `text.spec.ts` and `orders.e2e.ts`.

## Fleet list filters - 2026-12-25

Three buttons above the fleet list, each with its count: Need orders, Has orders, All. A fleet has orders when it was given a move (also "stop here"), a landing or a capital order this turn, or is still on its way. A fleet that lands only some of its transports still needs orders. The list shows just what the filter says: an open card closes when its fleet no longer fits, and picking a hidden fleet on the map turns the filter to All. The choice is kept while the game page is open. Tests in `text.spec.ts` and `orders.e2e.ts`.

## Stay here, and a question before an empty turn - 2026-12-25

- **Stay here** on a fleet's open card: it no longer counts as needing orders, on later turns too, until it is sent somewhere (or is driven off). Kept on the player's device: a fleet without a move stays anyway, so the server need not know.
- **End turn** asks first when no order at all was given this turn (nor production sent) and a fleet could take one. Not in lessons, and not when every fleet is travelling or told to stay.
- The second click of a double-click on End turn cannot end the next turn: the button rests until 0.7 s after the new turn is shown.

## Colonies share research, and IP is now EDP - 2026-12-25

- **Shared research** (setting `shared_research`): what any colony pays for a technology goes into one fund of the empire; paid in full, everybody has it. An optional rule on the Create page, on unless the creator switches it off; also on in quick games and lessons. Games begun before it keep research per colony: they stay on the plugin that began them. In the plugin: rule `shared_research` in `pack/rules.json` (`produce.pooled`), and the fund is the seat's `banked`, which the opening purchase already used. Computer players plan for it. The recorded games without the rule did not change.
- **Industrial points (IP)** are called **Excess Domestic Product (EDP)** everywhere players read it. Names in the code and in saved games (`ip`, `pays_ip`) stay.

## Production boxes stop at what can be paid - 2026-12-25

In the Production window and the opening purchase, no number box goes above what is still affordable after everything else in the plan, by its arrows or by typing (more is cut to the most possible). Also kept: a tech's remaining cost, the research cap, the factory limit, one planet shield, the people there are. Tests in `production.spec.ts` and `production.e2e.ts`.

## Shared research in a game's settings - 2026-12-25

The settings list (Details page, Settings on a game's card, the ⚙ in a game) names the rule as the Create page does: "Colonies share research: on / off", with what it means, just above "Other optional rules". It said "Research: each colony on its own", which was easy to miss.

## Bioweapons, and which rules suit a long game - 2026-12-26

- **Bioweapons** (setting `bioweapons`, off by default; rule `bioweapons` in the plugin's pack, `blocks/plagues.py`): research that makes plagues against one species, by chance; any ship releases one, a lone scout too; an optional delay is chosen at the project and the real one differs by up to 25%. Against it: standing orders to turn scouts away (or shoot) and for quarantine, and Medicine. Who made a plague is kept nowhere. Rules: `Docs/turn-resolution.md`, 10g.
- **Medicine** is a rule of its own now, brought in by random disasters or bioweapons. Prices change only with bioweapons, so games with disasters alone are as before. The recorded games did not change.
- **Pages:** Research (plagues held, chances), Production (chance, delay), a planet on the star card (Release a plague), standing orders, reports, help topic Bioweapons.
- **Which rules suit a long game?**: new help topic for creators, and short notes beside the choices on the Create page. The turns come from 24 games of computer players for each choice, up to 100 turns.
- **Star charts** (with bioweapons): scouts and colony ships that may land trade what they know with the colony, so that letting them land is worth something. The colony's owner learns every star those ships have been to, the visitor every star the founding ship had been to. Warships do not trade. Cautious computer players now let scouts land until they were struck once.

## Enhanced life support - 2026-12-26

Optional rule I (`I_life_support`, off by default): research makes new transports carry 2, 4 and 8 million people for the same 1 EDP. A fleet keeps how many are in each transport (`blocks/holds.py`); landing counts people, and a lost ship takes everybody aboard with it. Rules: `Docs/turn-resolution.md`, 10h. Games without the rule did not change.

In games of computer players nobody gains or loses much by it. Over 44 turns level 2 saves about three times its price, level 3 hardly pays, level 4 does not; over 90 turns the fares of all four fell to about a quarter.

## More research paths - 2026-12-26

- **Weapons** is now **Warships** and **Defense**, **Technology** is **Industry** and **Shipboard**, and Controlled Environment (same price) and Planet Climate Control are on **Life support**, in every new game. Each path opens level by level, so missile bases no longer open dreadnoughts, nor factories the ship range.
- **Extended Ship Range** (Shipboard, level 1, 15 EDP): command range 12 instead of 8. Unlimited Ship Range now needs it. Advanced Ship Range (expanded technology) and optional rule E give 16 instead of 12. The rule's id is still `E_range_12`.
- **Enhanced life support** (rule I) adds its three levels to the path Life support; each needs the one before, as Controlled Environment is level 1 too.
- Games already running keep the paths they began with; the Research panel still shows those.
- Of the 50 recorded games 43 went exactly as before; the others changed only through Extended Ship Range and through the levels that no longer open each other.

## Admin page: games not started - 2026-12-26

A section **Not started** under Running games: every game that waits for players or its creator, who joined, free seats, when it will be deleted, a link to its Details page, and **Delete**. People's games come before the quick games. (`/api/admin/games` sends them as `waiting`.)

**Clean-up:** games that Starfall made (quick games) are no longer deleted when they have not started after 30 days.
