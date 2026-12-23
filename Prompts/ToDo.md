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

### R41. Art sets (follow-up to R40-6)

You listed four code-drawn sets: Retro-SF, Minimalistic, Nautical/parchment, Hi-tech/futuristic.

R41-1. **What a set changes.** Recommend: the whole look, not only icons: map background, star and cloud drawing, ship icons, race emblems, planet and colony markers, panel colors and fonts. Words stay the same in every set (one text for help and the tutorial). Nautical/parchment is a light look, so R40-7's "dark theme only" becomes "each set has its own colors". OK?

- **Answer:**

R41-2. **When.** Recommend: Minimalistic first, built along with steps 1-6 (simplest to read, used by the click-through tests); then Hi-tech, Retro-SF and Nautical/parchment, all done before item 7 closes and the `/old/` pages are deleted. New games default to Minimalistic. OK, or another first/default?

- **Answer:**

## Planned: game features (in order)

### 7. Real client

Svelte PWA with game creator  selectable art sets.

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

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–39 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
