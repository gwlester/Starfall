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

## Round 42 - 2026-12-22: what a star map is (for items 9 and 10)

Today there is one map, `Server/data/maps/original.json`: 54 stars (name, hex label, one of 5 colors), 8 clouds (lists of hex cells), 4 entry hexes. Other things tied to it live elsewhere: the quick-start home stars (`scenarios.json`, by hex), the guarded star (`Draconis`, in code), the star card decks (blue 11, green 12, yellow 20, orange 13, red 22: one card per star, drawn the first time a star is explored) and the tutorial lessons (star names). The engine already works in real distances; hexes survive only in that file.

R42-1. **Format.** Recommend: a new map format in real coordinates (1 unit = today's hex spacing; ships move 2-8 units a turn, command range 8): `id, name, author, description`, `stars: [{name, x, y, color}]`, `clouds: [{x, y, r}]` (overlapping discs, simple to draw and check), `entries: [{x, y}]`, `home_stars` (one per entry, for the quick start) and an optional `guarded` star. The original map is converted once to this format; its hex file stays only as the source. OK?

- **Answer:**

R42-2. **Size and players.** Recommend: 20 to 150 stars, within 80 × 60 units; exactly 4 entry points for now (the engine seats 2 to 4), more when the engine allows more players. OK, or other limits?

- **Answer:**

R42-3. **Star colors.** The 5 colors drive the star cards, the random generator and the Bwbach advantage. Recommend: keep exactly these 5. For real stars: O, B, A → blue; F → green (the game's own category, not a real green star); G → yellow; K → orange; M → red; white dwarfs and others left out. OK?

- **Answer:**

R42-4. **Planets on big maps.** A map with more stars of a color than there are cards would run out. Recommend: such a map uses the random generator for that color (the creator sees this when saving). A map may also fix a star's planets itself (for a scenario, or a real star with known planets). OK?

- **Answer:**

R42-5. **Checks when a map is saved.** Must pass: unique names (3-20 letters), stars at least 1 unit apart, no star inside a cloud, entries at the map's edge, every star reachable from every entry within command range by hopping between stars. Warnings only (the creator may still save): uneven start, comparing what each entry has within 8 and 16 units. OK, more, fewer?

- **Answer:**

R42-6. **Making a map.** Recommend: first upload a JSON file (with a preview that shows the checks); then an editor in the browser (place, drag and color stars; paint clouds; set entries), which writes the same JSON. OK, or editor first, or editor only?

- **Answer:**

R42-7. **Running games.** Recommend: a game keeps its own copy of the map from the moment it is created, so editing or deleting a map never changes a game in progress. OK?

- **Answer:**

R42-8. **Real-galaxy maps (item 9).** Recommend: build them from a public catalog of nearby stars that allows reuse with attribution (the HYG database, CC BY-SA), flattened to 2D (looking down on the galaxy's plane), scaled to fit R42-2; names from the catalog (proper name, else Bayer or Gliese name, shortened to fit). Clouds placed by hand where real nebulae are. Which regions first: the 50 or so nearest stars, then a stretch of a spiral arm, then a globular cluster?

- **Answer:**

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
