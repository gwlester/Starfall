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

## Building now

### Humans and unmet players

- A seat is one of the four races or a Human (R19-3). How races are given out is a game-creation choice: each player picks, by entry point, or random.
- Humans pick their own name and color; not a race's name or color, not gray, and clearly different from the other players' colors. Humans have no rule G advantage.
- Players you have not met are gray and nameless ("Unknown 1" ...). Met: your fleets or colonies share a star with theirs at the end of a turn, you fight them, or you sight their ships.
- After contact you see their real name and color, and can give them your own private name and color.

## Planned: game features (in order)

### 1. AI takeover of a kicked player's empire

Creator option (R2-2). A first version exists: on a missed deadline with the "AI takes over" policy, the empire plays on as a balanced AI.

### 2. Rule G advantage effects

The four races' advantages (Beavers, Bwbach, Alp, Badgers) are assigned but have no effect yet.

### 3. Optional rules

Including the Draconis guards (rule H2), and the expanded tech variant in the engine.

### 4. Conqueror destroys factories

The other half of rule 4.4.10: the holder of a conquered colony may destroy its factories.

### 5. Per-fleet standing orders

Only if playtesting shows a need (R16-1).

### 6. Tutorial mode

- A scripted practice game: fixed map seed, one learner against a passive AI, no deadline, can restart. Available to every account, including join-only.
- A step-by-step guide prompts each action: select a fleet, split it, move to a star, land colonists, plan production, end the turn.
- Checked in two places:
  - the screen checks each click at once (right fleet selected, right star tapped), highlights the next button, explains a wrong click on the spot, and covers steps that send nothing, such as opening a star card;
  - the server checks the orders actually sent against the expected ones (the final word, the same check the real game uses).
- Each step is written once as data (prompt, what to highlight, the screen check, the expected orders) and used by both.

### 7. Random disasters

Optional game setting, off by default: plague, meteor impact, asteroid impact, massive solar flare. Effects and odds to be decided.

## Planned: platform

### 8. Real backend on AWS (at the stable gate)

- Lambda handlers over `Server/app/`, DynamoDB storage adapter (tested with `moto`).
- Cognito sign-in; roles `join` (default: join unstarted games only), `view`, `creator`, `admin` (round 24).
- Feedback in DynamoDB with an admin-only page.
- Terraform; Lambda on Python 3.14.

### 9. Real client

Svelte PWA client with selectable art sets.

### 10. Real-galaxy map

A second map built from real nearby stars.

---

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–26 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
