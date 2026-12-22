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

### R30. End-of-game scoring (planned item 1a, next)

From the original rules: at the end, 3 points per controlled terran planet, 1 per sub-terran, 0 for minimal-terran and barren. Control is any one of: (a) your colony is on it, even with enemy ships there; (b) you hold it conquered and have a warship there; (c) it is empty and you have a ship there; (d) it is empty, you have a colony on another planet of that star, and no enemy ships are there.

R30-1. **"In the hex".** We have no hexes. Recommend: "at the star" (a fleet sitting at that star). OK?

- **Answer:**

R30-2. **Ties.** Recommend: equal points share the win; the standings also show total population as information, not as a tiebreak. Or should population break ties?

- **Answer:**

R30-3. **During the game.** Recommend: you see your own current score on the game page all game long; others' scores only at the end (fog of war).

- **Answer:**

R30-4. **Empires whose human left.** Recommend: an empire played by an AI or frozen is scored under its name with a note ("AI since turn 12"); a removed empire scores 0; an eliminated one scores 0.

- **Answer:**

R30-5. **The end screen.** Recommend: when the game ends, everyone sees the standings with every empire's real name and color (unmet players are revealed), and who played each (account name, or AI and level). The game-over announcement says the winner.

- **Answer:**

### R31. No turn limit, ways to win, admin ends a game (planned item 1b)

Already decided (you, 2026-12-22): a "no turn limit" game-length choice; such a game ends by a way to win (rule H) or for lack of humans; an admin can end a game that runs too long.

R31-1. **Which ways to win, and when.** Rule H has four: (1) first to control 10 terran planets; (2) conquer a central system guarded by 5 neutral dreadnoughts that come back; (3) first to 500 million of your own people; (4) a secret target color, which needs rule D. Recommend: build (1) and (3) now; (2) with the Draconis guards (item 2) and (4) with rule D. The creator ticks any of them for any game, limited or not; a no-turn-limit game needs at least one ticked. Checked at the end of each turn, using the same "control" as the scoring. OK?

- **Answer:**

R31-2. **Two at once.** Recommend: if two players reach a way to win on the same turn, the one with more points (R30) wins; equal points share the win.

- **Answer:**

R31-3. **Admin ends a game.** Recommend: the admin page gets a "Running games" list (name, creator, turn, started, last turn played) with "End now". Ending scores the game as it stands (R30) and announces it to everyone ("ended by an admin"). Should the creator also be able to end their own game, or only admins?

- **Answer:**

## Planned: game features (in order)

### 1a. End-of-game scoring

Points for controlled planets at the end; standings on the end screen and in the game-over announcement (R29-2; questions R30).

### 1b. No turn limit, ways to win, admin ends a game

A "no turn limit" game length; rule H ways to win; an admin can end a game that runs too long (questions R31).

### 1. Rule G advantage effects

The four races' advantages (Beavers, Bwbach, Alp, Badgers) are assigned but have no effect yet.

### 2. Optional rules

Including the Draconis guards (rule H2), and the expanded tech variant in the engine.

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

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–29 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
