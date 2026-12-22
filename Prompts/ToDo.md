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

### R33. Optional rules (planned item 2)

None of rules A–F is built yet; they are only recorded. In short: A simpler growth (no emigration bonus; growth 1/5 terran, 1/10 sub-terran, rounded to nearest; option: transports move in groups of 5); B cruisers and advanced missile bases hit corvettes and missile bases more often; C Robotic Industry allows at most 4 factories per million people; D planet shields weaken attacks instead of blocking them, and fall when the bases are gone; E Unlimited Ship Range becomes range 12; F a colony puts at most 1 IP per million people into research.

R33-1. **Build all of A–F.** Recommend: all six, each its own check box (as now), plus A's "groups of 5" as a separate box under A. Order: A, B, C, E, F (small), then D (changes colony combat). OK?

- **Answer:**

R33-2. **Rule H2, Draconis guards.** Recommend: 5 neutral dreadnoughts sit at Draconis from the start, never move, fight anyone who arrives, and come back to 5 at the end of any turn they were not all destroyed. Usable as a hazard on its own (a check box); with the "guarded system" way to win, the first player to destroy all 5 and have a warship at Draconis at the end of that turn wins. OK?

- **Answer:**

R33-3. **Rule H4, secret target.** The article: everyone secretly draws a color; when a player is eliminated, whoever drew that color wins; it needs rule D. Recommend: each player is secretly given one of the other players (never themselves); when that player is eliminated, you win (if two at once: the standings). Keep "needs rule D" (shields that cannot fall make elimination very hard). OK?

- **Answer:**

R33-4. **Expanded tech variant.** Data is extracted (immobile patrol boats, gunboats, monitors, a mega missile base, corvettes need research, more research items); the engine already switches research lists but nothing else. Recommend: build it fully as one creation option, after A–F and H. OK, or leave it out?

- **Answer:**

### R34. Conqueror destroys factories (planned item 3)

R34-1. **The order.** Recommend: on the star card of a colony you hold conquered, a "Destroy factories" box (how many, up to all); done at the end of the turn, reported to you and to the owner. Also usable in the same turn you conquer it. OK?

- **Answer:**

R34-2. **Defender's side.** Already built in the engine but with no screen: a standing order to destroy your own factories when half your missile bases are gone (rule: the defender may destroy factories each combat round). See R35-1.

- **Answer:**

### R35. Standing orders (planned item 4)

R35-1. **They have no screen.** Player-wide standing orders exist in the engine (whom to target, when to withdraw, whether to attack colonies and when to stop, destroy own factories), but the game page cannot change them; everyone plays with the defaults. Recommend: add a "Standing orders" panel now (small), and keep per-fleet overrides for later, only if playtesting asks for it. OK?

- **Answer:**

### R36. Random disasters (planned item 5)

R36-1. **Frequency.** Recommend: the creator picks off, rare, normal or often. "Normal": each colony has about a 1-in-60 chance per turn of some disaster (about one per empire every 10–15 turns mid-game). Deterministic like every other roll.

- **Answer:**

R36-2. **Medical research, level names.** Suggest a new research track "Medicine", 5 levels, costs like the other tracks: 1 Sanitation (20 IP), 2 Vaccines (45), 3 Antivirals (80), 4 Gene Therapy (130), 5 Nanomedicine (200). Each level lowers the chance of plague at your colonies by a fifth (level 5: no plague). OK, or other names?

- **Answer:**

R36-3. **Plague.** Your rules: kills (1 + plague level) million per turn; lasts 1 + (plague level − medical level) turns. Suggest plague levels 1–5 (rolled; higher less likely). Questions: (a) when medical ≥ plague level, recommend it lasts 1 turn (never 0); (b) recommend it stays at one colony (no spreading); (c) a colony that reaches 0 is abandoned as usual. OK?

- **Answer:**

R36-4. **Impacts and the flare.** Suggest:
- Meteor impact (common, small): kills 2 million and destroys 1 factory. A planet shield stops it; each missile base has a 1-in-3 chance to stop it.
- Asteroid impact (rare, large): kills half the population and half the factories and bases. A planet shield halves the damage; advanced missile bases each have a 1-in-3 chance to stop it.
- Massive solar flare (rare, the whole star): every colony at the star loses a quarter of its people (shielded planets none), and ships at the star lose 1 in 6 (rolled).
OK, or other effects?

- **Answer:**

R36-5. **Who hears.** Recommend: the owner gets a History line and an announcement; players with ships at that star see it too. Others hear nothing.

- **Answer:**

### R37. Capture the Flag (planned item 6)

R37-1. **The capital star.** Recommend: a creation option "Capture the flag". Each player gets a new star near their entry point (placed clear of other stars) with one terran planet (capacity 60) holding a 20 million colony that produces like any other. In the quick-start scenario the home colony becomes the capital instead. OK?

- **Answer:**

R37-2. **Moving the capital.** Recommend: a "Move capital" order at the capital loads it onto a transport (it takes a transport, no colonists); landing it at one of your colonies makes that colony the capital. While it travels, your fleets cannot get new orders unless you have Unlimited Ship Communication; production and research still happen. If the transport is destroyed, you are eliminated. OK?

- **Answer:**

R37-3. **Captured.** Recommend: you are eliminated when your capital colony is conquered or wiped out (ravaged to 0). Your other fleets disappear; your other colonies stay as neutral colonies (no owner) that anyone can conquer. Or should the conqueror take them all?

- **Answer:**

R37-4. **Winning.** Recommend: in a Capture the flag game the last capital standing wins (AIs included); the other ways to win and the turn limit still apply; "last human standing" (R31-1) does not apply in this mode. OK?

- **Answer:**

### R38. Real client (planned item 7)

R38-1. **Stack.** Recommend: Svelte 5 with SvelteKit as a static site (no server code, same API), TypeScript, installable as a PWA; the map drawn on a canvas as now. It replaces lobby, game and admin pages once it can do everything they do. OK?

- **Answer:**

R38-2. **Art sets.** "Selectable art sets" needs original art. Recommend: first set drawn in code (SVG: race emblems with an alien look, ship icons per type, star glyphs), so nothing needs licensing; the set is a folder with a fixed list of pictures, so more sets can be added later (drawn by you or commissioned). Do you want to supply or commission art, or stay with drawn-in-code for now?

- **Answer:**

R38-3. **Your-turn notices.** Recommend later (with AWS): optional browser push notifications for "your turn" and chat; in the client, only the in-page announcements for now. OK?

- **Answer:**

## Planned: game features (in order)

### 1. Rule G advantage effects

Decided (R32): optional, off by default; Humans have no advantage; Beavers own Industrial Technology from the start and pay 3 IP per factory; Bwbach capacity bonus (red/orange +10, yellow +5) belongs to the colony owner and shows on star cards; Alp terran growth 1/4, other types one worse (sub-terran no growth, minimal needs CET, barren never), real type for capacity, industry and points; Badgers fire first in every barrage round, ship battles and colony attacks; own advantage shown, others' once met; AIs tuned lightly per race.

### 2. Optional rules

Including the Draconis guards (rule H2), and the expanded tech variant in the engine. The two remaining rule H ways to win come with them: the guarded central system (with H2) and the secret target color (with rule D).

### 3. Conqueror destroys factories

The other half of rule 4.4.10: the holder of a conquered colony may destroy its factories.

### 4. Per-fleet standing orders

Only if playtesting shows a need (R16-1).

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

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–32 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
