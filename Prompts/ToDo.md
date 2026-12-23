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

### 7. Real client

Svelte PWA with game creator  selectable art sets.

Built in `Client/` (SvelteKit 3, static), served at `/`; the old pages are at `/old/` until this item closes.

- Done: sign-in and lobby, game screen, fleet orders that save themselves (offline queue), production and the opening purchase, chat, standing orders, announcements, feedback, resign, create form (with the game's art set), admin, display names, Stars tab, help (only what each reader may do; in-game ? for the game's options), all four art sets on the map, installable PWA (manifest, icons, service worker), "please update" page.
- Left: try it on a phone and an iPad; then delete `Client/viewer/` and the `/old/` route.

### 8. Tutorial mode

- A scripted practice game: fixed map seed, one learner against a passive AI, no deadline, can restart. Available to every account, including join-only.
- A step-by-step guide prompts each action: select a fleet, split it, move to a star, land colonists, plan production, end the turn.
- Checked in two places:
  - the screen checks each click at once (right fleet selected, right star tapped), highlights the next button, explains a wrong click on the spot, and covers steps that send nothing, such as opening a star card;
  - the server checks the orders actually sent against the expected ones (the final word, the same check the real game uses).
- Each step is written once as data (prompt, what to highlight, the screen check, the expected orders) and used by both.
- Built: four lessons in `Server/data/tutorial.json` (the basics, battles, research, standing orders), each its own practice game with a fixed seed, optional setup (enemy fleets and colonies) and start turn; `Server/app/tutorial.py` (server checks; End turn refused until the turn's steps hold); `Client/src/lib/game/tutorial.ts` + `Tutorial.svelte` (coach, highlights, wrong-click hints that undo the click). Lobby: Learn to play box with one row per lesson; Help → Getting started → The tutorial.
- Left: you try the new lessons.

### 9. Real-galaxy map

Add maps built from real:
1. nearby stars.
2. other area of the milkyway.
3. from other galaxies or globular clusters.

### 10. Allow Game Creators to submit star maps 

Maps can be either private to them or public.  Public ones need approval.  Private ones can be used in private games they create (i.e. players are either AI or invited).

### 11. Creator-uploaded themes

A game creator can upload their own theme (an art set) instead of the four built in: usable at once in their private games (players are AI or invited); submitted for admin review to be offered in public games, like the creator star maps (item 10). A theme is data, never code: colors, fonts from a safe list, and SVG pictures for the fixed list (stars, clouds, ships, emblems, planets, markers), checked and cleaned on upload (no scripts, links or outside files).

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

---

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–40 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
