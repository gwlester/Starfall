# Wish list

Agreed work not built yet, in order. New items go at the back unless the user says otherwise.

1. Game creation and lobby, run locally first: create a game (map, seats, AI levels, deadline, length, options), invite or open seats, join, start; several games at once on the dev server (ToDo round 25).
2. Humans and unmet players: a seat is a race or Human; unmet players gray with hidden names; after contact each player names and colors the others privately; Humans pick their own name and color, which may not be a race's (R19-3).
3. AI takeover of a kicked player's empire (creator option, R2-2).
4. Rule G advantage effects for the four races.
5. Optional rules, including the Draconis guards (rule H2), and the expanded tech variant in the engine.
6. Conqueror may destroy a held colony's factories (the other half of rule 4.4.10).
7. Per-fleet standing orders, only if playtesting shows a need (R16-1).
8. Real backend: Lambda handlers, DynamoDB storage, Cognito sign-in with roles (roles `join` (default: join unstarted games only), `view`, `creator`, `admin`; ToDo round 24); feedback in DynamoDB with an admin-only page. Svelte PWA client with art sets. Terraform and AWS at the stable gate (Lambda on Python 3.14).
9. Real-galaxy map.
10. Optional random disasters (a game setting, off by default): plague, meteor impact, asteroid impact, massive solar flare. Effects and odds to be decided.
