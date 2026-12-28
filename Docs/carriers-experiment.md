# Boats and carriers

Status: built on a branch, not released. Optional rule U, part of the expanded technology.

Code `Plugin/starfall/blocks/boats.py`, rule `carriers`. Patrol boats, gunboats and monitors are in every game: see `turn-resolution.md`, 10n.

| Carrier | Research | Cost | Patrol boats | Class when shot at |
|---|---|---|---|---|
| I | 30 | 12 | 10 | 2 |
| II | 50 | 24 | 20 | 3 |
| III | 75 | 36 | 30 | 4 |
| IV | 100 | 48 | 40 | 5 |

- **Aboard** is what is in the carrier's fleet. A fleet leaves only if all its patrol boats have a place. Gunboats and monitors have none (setting `takes`).
- **Guards:** split boats off at a star, merge them to pick them up. Not between the stars.
- **Battle and siege:** the boats launch by themselves and fight as ever. The carrier fires at nobody, but is shot at like the warships. Only class 3 can hit class 4 (17%) and class 5 (8%).
- **Lost carrier:** its boats are stranded. **Retreat:** the boats it has launched stay behind.
- **Looks:** others see a dreadnought and no boats, until it has launched, and for the turn after. Deep scan (rule R) sees what it is.
- **Gravity wells:** a fleet of carriers and boats makes none, but is stopped by them. **Gates and wormholes:** a carrier has the mass of a dreadnought, a boat 1.

## What whole games say

What it is worth for one of four "balanced" computer players to use carriers when the others do not. They research them early; 66 turns. "Give or take" is the range in which chance alone could move the number.

| EDP for each level | Games | Points |
|---|---|---|
| 12 | 18 | +2.1 (2.2) |
| 12, other games | 18 | +0.2 (2.2) |
| 18, other games | 18 | -1.1 (2.1) |
| 24, other games | 18 | -0.8 (2.0) |

- So 12, 24, 36 and 48 EDP stay.
- When all four use them, points hardly change (13.6 → 13.4), and the lead of the first falls a little (14.6 → 13.1). No order was refused.
- Each player builds 32 boats and 1.7 carriers on average, and loses 0.6 carriers.
- Computer players take a carrier for a dreadnought, as people would.

## Open

- Whether gunboats and monitors should go aboard too.
- How people use the disguise. Computer players do not bluff with empty carriers.
