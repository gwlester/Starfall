# Star harvesting: swarms

Status: 2026-12-27, an experiment on the branch `harvest` (which also has everything of `gates` and `cloaking`). It can be played on the pages as optional rule S. Nothing is released. Habitats, the second technology of the design, are not built yet.

Rule `harvesting`, code `Plugin/starfall/blocks/harvest.py`. One technology, Solar collectors (60 EDP).

| Star | Blue | Green | Yellow | Orange | Red |
|---|---|---|---|---|---|
| EDP for each part, at every production | 12 | 10 | 7 | 5 | 3 |

- A star has room for three parts of 30 EDP, whoever builds them. They are paid for bit by bit in the production window. What was paid for a part that no longer fits comes back with the next production.
- A complete swarm dims its star on everybody's map, also for those who were never there, and everybody is told. It does not say whose it is. Fewer parts are seen only by those with a ship or a colony at the star.
- Each siege of the colony breaks one part, and so does a solar flare. A planet shield prevents both.
- A conqueror gets the income, and can cut parts down (order `cut_swarm`).

## What whole games say

Four "balanced" computer players, 88 turns. "Give or take" is the range in which chance alone could move the number.

| | Games | Points | Income | Lead of the first |
|---|---|---|---|---|
| For all, without → with | 12 | 15.1 → 15.1 | 4946 → 4922 | 22.5 → 19.5 |
| For one of four | 8 | -1.8 (2.8) | -213 (404) | |

- No order was refused.
- **Computer players do not profit.** Half of them do the research, around turn 47, and each builds 1.4 parts on average. They seldom live at blue or green stars, and in the middle of the game settling and factories bring them more.
- Building swarms everywhere, or doing the research at turn 32, made them clearly poorer. So they now build early only at blue and green stars, and elsewhere only when factories bring less.

## Open

- Whether the yields are right for people, who can plan for a blue star from the start.
- Habitats.
