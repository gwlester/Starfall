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

### R38-1 (again). What the Svelte client buys us, and what a PWA is

You asked. **What it buys over the current pages:** the current pages are three hand-written files (the game page alone is about 1,000 lines of plain JavaScript in one file); every new panel makes them harder to change without breaking something else. Svelte splits the screen into small parts (a fleet card, a star card, the chat) that each manage their own display, TypeScript catches mistakes before the page loads, and the pieces can be tested. Art sets, the tutorial's highlighting and a phone-friendly layout are much easier to build on that. The players see the same game, faster and tidier; the server does not change.

**A PWA** (progressive web app) is an ordinary web site that can also be "installed": on a phone it gets a home-screen icon and opens full screen without the browser's address bar; on a desktop it opens in its own window. Its files are kept on the device, so it starts fast, and it is what allows "your turn" push notifications later (R38-3). No app store, no separate app to maintain.

Recommend: build it (Svelte 5, SvelteKit as a static site, TypeScript, installable). OK?

- **Answer:**

### R39. Plague details (follow-up to R36-3)

R39-1. **Spreading by ships (your R36-3b).** Recommend: any of your ships that leaves a plague star while the plague lasts carries it; when it next arrives at a star with colonies, each colony there (anyone's) catches the same plague level with a 1-in-2 chance, and its length follows that colony owner's medical level. A ship carries it only once. Or should it always spread (no roll)?

- **Answer:**

R39-2. **Coming back (your R36-3c).** Recommend: "same race" means the same player (Humans included). If that player lands colonists on the planet within 8 turns after the plague emptied it, there is a 1-in-2 chance the plague returns (same level) at a random turn within 4 turns of landing. Other players can settle it safely. OK, and is 8 turns the right window?

- **Answer:**

## Planned: game features (in order)

### 1. Rule G advantage effects

Decided (R32): optional, off by default; Humans have no advantage; Beavers own Industrial Technology from the start and pay 3 IP per factory; Bwbach capacity bonus (red/orange +10, yellow +5) belongs to the colony owner and shows on star cards; Alp terran growth 1/4, other types one worse (sub-terran no growth, minimal needs CET, barren never), real type for capacity, industry and points; Badgers fire first in every barrage round, ship battles and colony attacks; own advantage shown, others' once met; AIs tuned lightly per race.

### 2. Optional rules

Including the Draconis guards (rule H2), and the expanded tech variant in the engine. The two remaining rule H ways to win come with them: the guarded central system (with H2) and the secret target color (with rule D).

### 3. Conqueror destroys factories

The other half of rule 4.4.10: the holder of a conquered colony may destroy its factories.

### 4. Standing orders (panel and per-fleet overrides)

Decided (R35-1): a standing-orders panel for the whole empire, plus per-fleet overrides, built now.

### 5. Random disasters

Optional game setting, off by default: plague, meteor impact, asteroid impact, massive solar flare. Effects and odds to be decided.

Defense tech can be used to allivate or elminate impact events.

Also Add Medical Research.

Suggest names for levels.  Each level reduces likehood of plauge and reduces deaths from plauge until that plauge is "cured".  Cure time is 1 + (plauge_level - medical_level).  Plauge kills (1 + plauge_level) * 1,000,000 people per turn.

### 6. Capture the Flag Game

1. Iniital staring position has a star added with one planet -- desginated the capital.
2. A play can transer the capital to any colony - via a transport from the current capital to the colony.
3. While in transist, no order can be issued -- unles they have the unlimited communication tech.
4. If that capital star is caputured the player is emlimnated.

### 7. Real client

Svelte PWA client with selectable art sets.

### 8. Tutorial mode

- A scripted practice game: fixed map seed, one learner against a passive AI, no deadline, can restart. Available to every account, including join-only.
- A step-by-step guide prompts each action: select a fleet, split it, move to a star, land colonists, plan production, end the turn.
- Checked in two places:
  - the screen checks each click at once (right fleet selected, right star tapped), highlights the next button, explains a wrong click on the spot, and covers steps that send nothing, such as opening a star card;
  - the server checks the orders actually sent against the expected ones (the final word, the same check the real game uses).
- Each step is written once as data (prompt, what to highlight, the screen check, the expected orders) and used by both.


### 9. Real-galaxy map

A second map built from real nearby stars.

### 10. Allow Game Creators to submit star maps 

Maps can be either private to them or public.  Public ones need approval.  Private ones can be used in private games they create (i.e. players are either AI or invited).

## Planned: platform

### 11. Real backend on AWS (at the stable gate)

- Lambda handlers over `Server/app/`, DynamoDB storage adapter (tested with `moto`).
- Cognito sign-in; roles `join` (default: join unstarted games only), `view`, `creator`, `admin` (round 24).
- Feedback in DynamoDB with an admin-only page.
- Terraform; Lambda on Python 3.14.

---

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–37 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
