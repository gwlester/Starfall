# Wish list

Agreed work not built yet, in order. New items go at the back unless the user says otherwise.

1. Humans and unmet players: a seat is a race or Human; unmet players gray with hidden names; after contact each player names and colors the others privately; Humans pick their own name and color, which may not be a race's (R19-3).
2. AI takeover of a kicked player's empire (creator option, R2-2).
3. Rule G advantage effects for the four races.
4. Optional rules, including the Draconis guards (rule H2), and the expanded tech variant in the engine.
5. Conqueror may destroy a held colony's factories (the other half of rule 4.4.10).
6. Per-fleet standing orders, only if playtesting shows a need (R16-1).
7. Real backend: Lambda handlers over `Server/app/`, DynamoDB storage adapter, Cognito sign-in with roles (roles `join` (default: join unstarted games only), `view`, `creator`, `admin`; ToDo round 24); feedback in DynamoDB with an admin-only page. Svelte PWA client with art sets. Terraform and AWS at the stable gate (Lambda on Python 3.14).
8. Real-galaxy map.
9. Optional random disasters (a game setting, off by default): plague, meteor impact, asteroid impact, massive solar flare. Effects and odds to be decided.
10. Tutorial mode: a scripted practice game (fixed map seed, one learner against a passive AI, no deadline, can restart). A step-by-step guide prompts each action (select a fleet, split it, move to a star, land colonists, plan production, end the turn); checked in two places: the screen checks each click at once (right fleet selected, right star tapped, highlights the next button, explains a wrong click on the spot, works for steps that send nothing such as opening a star card), and the server checks the orders actually sent against the expected ones (the final word, and the same check the real game uses). Each tutorial step is written once as data (prompt, what to highlight, the screen check, the expected orders) and used by both. Available to every account, including join-only.
