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

### R32. Rule G racial advantages (planned item 1)

The original rule G (Boardgamer article) gives each entry point an advantage; here each race carries one (decided earlier):
- **Beavers:** start with Industrial Technology; factories cost 3 IP whatever the industrial level (normally 4; 3 only with Robotic Industry).
- **Bwbach:** planet capacities by star color: red and orange +10 million, yellow +5, green and blue +0.
- **Alp:** terran planets grow by 1/4 of the population (normally 1/5); every other planet type counts as one type worse, except for victory; so barren planets can never be colonized.
- **Badgers:** in combat they fire before the opponent instead of at the same time (ships they destroy do not shoot back).

R32-1. **On or off.** Rule G stays a game-creation option (as now), off by default like the original game; with it off, races only differ in name and color. OK, or on by default?

- **Answer:**

R32-2. **Humans.** Humans have no race, so no advantage. Recommend: a Human player picks one of the four advantages not held by a race in that game (each advantage once per game); with "random" races, a Human gets a free one at random. Or: Humans get none (the price of choosing your own name and color), or a new fifth advantage?

- **Answer:**

R32-3. **Beavers.** Recommend: Industrial Technology is owned from the start (so the next industrial level can be researched at once), and factories always cost 3 IP, also in the opening purchase. OK?

- **Answer:**

R32-4. **Bwbach.** Recommend: the bonus belongs to the colony's owner: a Bwbach colony on a red planet of capacity 40 holds 50; another player's colony there holds 40; a colony Bwbach conquers keeps its owner's capacity. Star cards show it to the Bwbach player as "40 (+10 for you)". OK?

- **Answer:**

R32-5. **Alp, "one type worse".** Recommend: for Alp only, sub-terran planets grow like minimal-terran (no growth), minimal-terran planets need CET transports like barren ones, and barren planets cannot be colonized at all; capacity, industry and points stay those of the real type. OK?

- **Answer:**

R32-6. **Badgers.** The article says Badgers fire before the opponent in combat (every barrage round); our data file had "first round only", which I read as a transcription slip. Recommend: every round, and also in colony attacks (Badger ships fire before the missile bases; Badger missile bases fire before attacking ships). OK?

- **Answer:**

R32-7. **Who knows.** Recommend: your own advantage shows on the game page (Players panel); another player's shows once you have met them (their race is known then). The create form and the lobby explain the four advantages. OK?

- **Answer:**

R32-8. **The AI.** Recommend: AIs play under the same rules (the engine enforces them) with small tuning: Beavers build more factories, Alp avoid sub-terran and minimal planets, Bwbach prefer red and orange stars, Badgers attack at slightly worse odds. OK?

- **Answer:**

## Planned: game features (in order)

### 1. Rule G advantage effects

The four races' advantages (Beavers, Bwbach, Alp, Badgers) are assigned but have no effect yet.

### 2. Optional rules

Including the Draconis guards (rule H2), and the expanded tech variant in the engine. The two remaining rule H ways to win come with them: the guarded central system (with H2) and the secret target color (with rule D).

### 3. Conqueror destroys factories

The other half of rule 4.4.10: the holder of a conquered colony may destroy its factories.

### 4. Per-fleet standing orders

Only if playtesting shows a need (R16-1).

### 5. Tutorial mode

- A scripted practice game: fixed map seed, one learner against a passive AI, no deadline, can restart. Available to every account, including join-only.
- A step-by-step guide prompts each action: select a fleet, split it, move to a star, land colonists, plan production, end the turn.
- Checked in two places:
  - the screen checks each click at once (right fleet selected, right star tapped), highlights the next button, explains a wrong click on the spot, and covers steps that send nothing, such as opening a star card;
  - the server checks the orders actually sent against the expected ones (the final word, the same check the real game uses).
- Each step is written once as data (prompt, what to highlight, the screen check, the expected orders) and used by both.

### 6. Random disasters

Optional game setting, off by default: plague, meteor impact, asteroid impact, massive solar flare. Effects and odds to be decided.

Defense tech can be used to allivate or elminate impact events.

Also Add Medical Research.

Suggest names for levels.  Each level reduces likehood of plauge and reduces deaths from plauge until that plauge is "cured".  Cure time is 1 + (plauge_level - medical_level).  Plauge kills (1 + plauge_level) * 1,000,000 people per turn.

### 6.b Capture the Flag Game

1. Iniital staring position has a star added with one planet -- desginated the capital.
2. A play can transer the capital to any colony - via a transport from the current capital to the colony.
3. While in transist, no order can be issued -- unles they have the unlimited communication tech.
4. If that capital star is caputured the player is emlimnated.


## Planned: platform

### 7. Real backend on AWS (at the stable gate)

- Lambda handlers over `Server/app/`, DynamoDB storage adapter (tested with `moto`).
- Cognito sign-in; roles `join` (default: join unstarted games only), `view`, `creator`, `admin` (round 24).
- Feedback in DynamoDB with an admin-only page.
- Terraform; Lambda on Python 3.14.

### 8. Real client

Svelte PWA client with selectable art sets.

### 9. Real-galaxy map

A second map built from real nearby stars.

### 10. Allow Game Creators to submit star maps 

Maps can be either private to them or public.  Public ones need approval.  Private ones can be used in private games they create (i.e. players are either AI or invited).

---

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–31 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
