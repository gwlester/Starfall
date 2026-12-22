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

## Built, waiting for your answers

### R29. Announcements and chat (built as decided in round 28)

R29-1. **Elimination.** The engine had no elimination yet, and the chat needs it. Built: at the end of a turn, a player with no fleets and no colonies left is eliminated (no orders, gone from the turn). An eliminated human stops counting as a human, so with one human left the game ends. Keep it?

- **Answer:**

R29-2. **The result in "game over".** There is no scoring yet, so "game over" says only why it ended (last turn played, too few humans). Recommend adding the original end-of-game scoring next (planned item 1a, before rule G), so the announcement and the game page show the standings. OK?

- **Answer:**

R29-3. **Who reads chat without a seat.** Built: the creator (if not playing) and admins can read the public channel with real names, to moderate; they cannot read private messages or post. OK?

- **Answer:**

## Planned: game features (in order)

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

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–28 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
