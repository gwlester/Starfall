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
- Only the owner is told about buoys. Trading star charts does not pass them on.

Measured with `Plugin/tools/explore.py effect buoys` and `effect resistance`, four computer players, 44 turns, 24 to 40 games each: points, income and
captures stay as they are without the rules, within chance. Buoys were tried at 1, 2, 3 and 4 EDP. Computer players do not yet act on what buoys tell them.
