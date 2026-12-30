# Boats and carriers

Status: Released on 2026-12-28. Optional rule U, part of the expanded technology.

Code `Plugin/starfall/blocks/boats.py`, rule `carriers`. Patrol boats, gunboats and monitors are in every game: see `turn-resolution.md`, 10n.

| Carrier | Research | Cost | Patrol boats | Class |
|---|---|---|---|---|
| I | 30 | 12 | 10 | 2 |
| II | 50 | 24 | 20 | 3 |
| III | 75 | 36 | 30 | 4 |
| IV | 100 | 48 | 40 | 5 |

- **Aboard** is what is in the carrier's fleet. A fleet leaves only if all its patrol boats have a place. Gunboats and monitors have none (setting `takes`).
- **Guards:** split boats off at a star, merge them to pick them up. Not between the stars.
- **Battle and siege:** the boats launch by themselves and fight as ever. The carrier fires at nobody. Whatever fights on its side at the star screens it: it gets only the shots that the whole screen does not need (setting `screen` of `battle_points`; `turn-resolution.md`, 5.2), whatever the enemy's standing orders say. Its points are in `turn-resolution.md`, 5.2.
- **Lost carrier:** its boats are stranded. **Retreat:** the boats it has launched stay behind.
- **Looks:** others see a dreadnought and no boats, until it has launched, and for the turn after. Deep scan (rule R) sees what it is.
- **Gravity wells:** a fleet of carriers and boats makes none, but is stopped by them. **Gates and wormholes:** a carrier has the mass of a dreadnought, a boat 1.

## What whole games say

Measured with the older battles, before combat by points.

- When all four use them, points hardly change (13.6 → 13.4), and the lead of the first falls a little (14.6 → 13.1). No order was refused.
- Each player builds 32 boats and 1.7 carriers on average, and loses 0.6 carriers.
- Computer players take a carrier for a dreadnought, as people would.

With battles by points, 21 games of 80 turns, four computer players, all else the same:

| | Carriers built in a game | Carriers lost | Points of a player |
|---|---|---|---|
| Without a screen | 3.4 | 2.0 | 15.0 |
| With a screen | 3.4 | 0.5 | 15.0 |

## Open

- Whether gunboats and monitors should go aboard too.
- How people use the disguise. Computer players do not bluff with empty carriers.
