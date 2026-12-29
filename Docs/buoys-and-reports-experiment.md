# Sensor buoys, and reports from occupied colonies

Two optional rules, each on its own: `V_sensor_buoys` and `W_resistance`. Both are tried on the branch `spies-and-buoys`.
How they work for players is in the help (Sensor buoys; Reports from occupied colonies). This page is for those who change the code.

| | Buoys | Reports |
|---|---|---|
| Code | `Plugin/starfall/blocks/buoys.py` | `Plugin/starfall/blocks/resistance.py`, on top of the game engine's `informers` |
| Numbers | `pack/rules.json`, rule `buoys` | `pack/rules.json`, rule `resistance` |
| When | right after the movement | at the end of the turn |
| Events | `buoy_report`, `buoy_laid`, `buoy_ended`, `buoy_silent`, `buoy_shot` | `overheard` |

- Dice for a report are rolled once, at the end of the turn, and the result is stored. Looking again shows the same.
- A report never says that it is wrong, neither on the page nor in what the server sends.
- With `W_resistance` the founder of a captured colony no longer sees its star. Without the rule the founder sees everything there, as before.
- A kind of buoy is written `<range>x<life>`, such as `2x16`. Its size is 1, and 1 more for each step of range or life.
- Buoys lie in a colony's warehouse (a flag of the planet) or aboard a fleet (a flag of the fleet). `Buoys._fill` loads ships at the end of a turn.
- A line (`buoy_line`) is one order that lasts until it is laid. `buoys.plan` makes the whole route; the fleet arrives only on the last part of it, because a line may pass or start at the star where it ends.
- `marks["classes"]` holds which classes of ships each player has seen of each other player. It decides whether a report names the owner.
- Each cloaked ship is noticed with 1 - (1 - 2%)^n, at most 50%, where n is how many circles overlap at the best place of its way.
- Only the owner is told about buoys. Trading star charts does not pass them on.

Measured with `Plugin/tools/explore.py effect buoys` and `effect resistance`, four computer players, 44 turns, 24 to 40 games each: points, income and
captures stay as they are without the rules, within chance. That holds for 10 and for 20 sizes of buoys for 1 EDP. Computer players buy buoys, load them and leave
them on their way, but do not lay lines and do not act on reports. They did not cloak in these games, so the chance to notice cloaked ships was worked out by
sending fleets across fences of buoys: with 2%, a fence without gaps notices something of 20 ships in 33% of cases and one ship in 2%; with 5%, in 64% and 5%.
