# Star harvesting: swarms and habitats

Status: Swarms were released on 2026-12-28 as optional rule S. Habitats are built on a branch, not released.

Rule `harvesting`, code `Plugin/starfall/blocks/harvest.py`. One technology, Solar collectors (60 EDP).

| Star | Blue | Green | Yellow | Orange | Red |
|---|---|---|---|---|---|
| EDP for each part, at every production | 12 | 10 | 7 | 5 | 3 |

- A star has room for three parts of 30 EDP, whoever builds them. They are paid for bit by bit in the production window. What was paid for a part that no longer fits comes back with the next production.
- A complete swarm dims its star on everybody's map, also for those who were never there, and everybody is told. It does not say whose it is. Fewer parts are seen only by those with a ship or a colony at the star.
- Each siege of the colony breaks one part, and so does a solar flare. A planet shield prevents both.
- A conqueror gets the income, and can cut parts down (order `cut_swarm`).

## Habitats

Code `Plugin/starfall/blocks/habitat.py`. Second technology: Orbital habitats (100 EDP, needs Solar collectors).

- A habitat ship costs 40 EDP and flies like a transport. Order `unfold` (fleet_id): at the end of the turn, before people land, it becomes a place for 20 million people.
- One at each star, also where there are no planets. The star must be explored, and no enemy warship may be there.
- People land in the same turn (order `debark` with `want: "habitat"`) or later. They earn 1 EDP each and can build what a planet can. They do not grow in number.
- It gives no points and is no terran planet. Its people count for the victory with 500 million.
- With rule M it collapses to nobody at 40 million people. The place stays.
- Others learn of it when they have a ship or a colony at the star.

## What whole games say

Four "balanced" computer players, 88 turns. "Give or take" is the range in which chance alone could move the number.

| | Games | Points | Income | Lead of the first |
|---|---|---|---|---|
| For all, without → with | 12 | 15.1 → 15.1 | 4946 → 4922 | 22.5 → 19.5 |
| For one of four | 8 | -1.8 (2.8) | -213 (404) | |

- No order was refused.
- **Computer players do not profit.** Half of them do the research, around turn 47, and each builds 1.4 parts on average. They seldom live at blue or green stars, and in the middle of the game settling and factories bring them more.
- Building swarms everywhere, or doing the research at turn 32, made them clearly poorer. So they now build early only at blue and green stars, and elsewhere only when factories bring less.

Habitats and swarms together (88 turns):

| | Games | Points | Income | Lead of the first |
|---|---|---|---|---|
| For all, without → with | 24 | 15.3 → 15.3 | 5096 → 5121 | 29.5 → 27.2 |
| For one of four who wants habitats before most else (around turn 55) | 18 | -0.4 (3.6) | +190 (587) | |
| The same, other games | 18 | -2.5 (2.9) | -390 (491) | |
| For one of four who does all of this research first (habitats by turn 45) | 14 | -2.1 (4.8) | +44 (937) | |
| The same, other games | 14 | -2.8 (3.9) | -320 (901) | |

- No order was refused.
- Left alone, computer players rarely get that far: a fifth do the research, around turn 54, and one in seven unfolds a habitat.
- A habitat costs 60 EDP with its first people, and earns up to 20 at every production. That looks strong on paper. In these games the 160 EDP of research before it ate up the gain.

## Open

- Whether the yields are right for people, who can plan for a blue star from the start.
- Whether people use habitats better than computer players do: at a far star without planets, for example, as a base.
