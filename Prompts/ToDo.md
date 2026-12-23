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

### R40. Real client (planned item 7)

Already decided: Svelte 5 + SvelteKit static site + TypeScript, installable (R38-1); first art set drawn in code (R38-2); push notifications later with AWS (R38-3). The server and its API stay as they are.

R40-1. **Switch-over.** Recommend: build it next to the current pages, served at `/new/` while it grows; when it does everything lobby, game and admin do, it moves to `/` and the old pages are deleted. OK?

- **Answer:**

R40-2. **Build order.** Recommend: (1) sign-in and lobby, (2) game screen read-only (map, star and fleet cards, History, score), (3) fleet orders (move, split/merge, land colonists, ravage, destroy factories, capital), (4) production and research, (5) chat, standing orders, announcements, (6) create form and admin. Each step usable on its own. OK?

- **Answer:**

R40-3. **Phone layout.** Recommend: on a phone the map fills the screen; panels open as a sheet from the bottom with tabs (Fleets, Colonies, Research, Chat, History, More); a tapped star or fleet shows a small card over the map. On a desktop: map plus a right-hand sidebar, as now. OK?

- **Answer:**

R40-4. **Giving a move.** Recommend: tap a fleet, then tap a star: the card shows the route and turns to get there with a "Send here" button (no move on a single stray tap). Pinch to zoom, drag to pan; on desktop also wheel zoom and right-click on a star as a shortcut for "Send here". OK?

- **Answer:**

R40-5. **Sending orders.** Now you plan, press "Send orders", then "End turn". Recommend: every change is saved to the server as you make it (still changeable until the turn ends), so the only button is "End turn"; a small "saved" mark shows it worked. If the connection drops, changes wait on the device and go when it is back. OK?

- **Answer:**

R40-6. **Art sets.** Recommend: the game's creator picks the art set when creating the game (a list, with the code-drawn set as the only one at first); each player may switch to another set for their own screen only. A set covers race emblems, ship icons, star glyphs, planet and colony markers. OK?

- **Answer:**

R40-7. **Readability.** Recommend: player colors also carry a shape (each race's emblem) on the map so color-blind players can tell empires apart; a text-size setting (normal, large); English only for now; dark theme only for now. OK?

- **Answer:**

R40-8. **Browsers.** Recommend: current Chrome, Edge, Firefox and Safari (desktop), Safari on iPhone/iPad (iOS 16 or later) and Chrome on Android; older browsers get a "please update" page. OK?

- **Answer:**

R40-9. **Testing.** Recommend: unit tests for the parts (Vitest) and click-through tests in a real headless browser against the local dev server (Playwright), run with the Python tests. This also covers what is not checked today: clicking through the forms. OK?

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
