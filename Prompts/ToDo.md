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

### R22-1. Changing IP

You wrote that you can't change the IP after the initial allocation. I read it as "can't change the production plan after submitting", and the production plan now stays changeable (Change button) until the turn ends. Did you mean something else?
   - **Answer:**

## Built, waiting for your answers

### R27. AI takeover of a kicked player (built with the recommended answers; say if you want any changed)

Already decided: the creator chooses what happens to a kicked player (AI takes over, empire removed, or frozen), and how many times a kicked player may rejoin (default 0).

R27-1. **Which AI.** Recommend: the creator picks the takeover AI level at creation (cowardly, cautious, balanced, aggressive or random; default balanced).
   - **Answer:**

R27-2. **Resigning.** Recommend: a player can resign from the game page at any time; it counts like a kick (same policy), so with "AI takes over" their empire plays on.
   - **Answer:**

R27-3. **Rejoining.** Recommend: on the game's details page the creator can "let back in" a kicked or resigned player while they have rejoins left; the AI hands the empire back from the next turn. Not possible with "empire removed".
   - **Answer:**

R27-4. **Telling the others.** Recommend: players who have met them get a report line ("Terrans left the game; an AI now plays their empire" / "... their empire is frozen" / "... removed"); players who have not met them hear nothing.
   - **Answer:**

R27-5. **End of the game (from R2-5: "until only 1 human player, and also end on no human players").** Recommend: a game that started with two or more humans ends when one human or none is left; a game started with one human (solo against AI) ends when that human leaves. Kicked, resigned and taken-over players do not count as humans. Right?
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

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–26 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
