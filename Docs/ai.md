# Sun Barons: computer players

Four levels: cowardly, cautious, balanced and aggressive. The code is `Plugin/starfall/settler.py`; what each level does and what units and planets are worth is data, in `Plugin/starfall/ai.json`. No cheating: each knows only what a person in that seat would see. They never ally, and ignore messages.

Without race advantages they play as they always did. With race advantages each race has a style of its own (new at the end of 2026).

## How they play

1. Scouts go out alone to the nearest unexplored star, and later watch enemy colonies.
2. Transports travel in groups of 12, with a warship while there is one to spare. They go to the best known planets, or explore if none is known.
3. Warships defend colonies under attack, attack enemy colonies if the level allows it, and otherwise guard.
4. Colonies spend on settlers, research, factories, missile bases and ships, in shares set by the level.

| Level | Attacks a colony with a fleet worth | Leaves a battle when outnumbered |
|---|---|---|
| cowardly | never, and keeps away from known enemies | after one round |
| cautious | never | 1.5 : 1 |
| balanced | 8 | 3 : 1 |
| aggressive | 5 | 5 : 1 |

A corvette is worth 1, a cruiser 3, a dreadnought 6. A damaged ship counts for the part of its points it has left. A fleet that lost 30% or more of its points goes to a colony for repairs.

## With chosen rules

- **Capture the Flag:** they keep a guard at their own capital, and strong fleets go for enemy capitals first. They know only where a capital stood at the start, not where it went.
- **Research limit:** they plan within it and spend the rest elsewhere.
- **Expanded technology:** those who attack research corvettes first, cautious ones just before cruisers.
- **Ship range:** balanced and aggressive ones research Extended Ship Range late. Bought right after Speed 3 it made neither of them bigger (20 games each).
- **Enhanced life support:** they research level 2 early, level 3 with 30 and level 4 with 40 turns left, and keep the number of settlers they send: with more they emptied their colonies and lost.
- **Agriculture and terraforming:** they research what suits their planets, and put up to 40% of a colony's income into its planet.
- **Trade:** they buy a trader where it should pay for itself within 14 turns, and give each the best route they know. Their warships capture enemy traders. Their traders and transports scatter where they are outnumbered.
- **Disasters:** they add medicine to their research.
- **Bioweapons:** they add medicine too, and keep their fleets at a sick colony. Cowardly ones forbid scouts to land; cautious and balanced ones let them, for the star charts they bring, until a colony of theirs is sick; aggressive ones shoot at them. Balanced and aggressive ones make plagues, up to two at a time, and send a scout with each, or a small armed fleet where scouts were turned away in the last 12 turns. Balanced ones choose a delay.

## Races

Race styles apply when a game uses race advantages. They work on top of the level.

**What all four races do**, because it helped every one of them:

- Gather warships into one fleet, attack with a fleet 40% smaller than the level asks, and stay in a battle for less long when outnumbered.
- Research Speed 3 and cruisers first, and put 10% less of the income into research (25% instead of 35% for a balanced player).
- Send settlers earlier, while a colony still has room, and to planets with room first.
- Stop building factories 16 turns before the end, when they no longer pay back.

**What each does differently**

| Race | Advantage | Its own style |
|---|---|---|
| Beavers | Industrial Technology from the start, factories cost 3 | Much more of the income on factories, but stops 20 turns before the end |
| Bwbach | More people at red, orange and yellow stars | Spreads fastest: sends settlers from almost every colony, and values room most |
| Alp | Terran planets grow faster, all others count as one type worse | Goes for terran planets most of all, never settles barren ones |
| Badgers | Fire first | The shared style as it is, which was first made for them |

## What they know

Each is given a copy of the game with only what its seat may know, the same copy its view is made from. A test changes everything hidden from a player and checks that the orders stay the same.

## How it was checked

- Without the race styles, the orders equal those of Sun Barons' first server for all four levels in every turn of 16 whole games, half of them with race advantages, and in 64 positions with random technology, defenses and captured colonies.
- In 280 whole games no order was refused.

## Results

**Do the styles help?** One player with its race's style against three of the same level without. The table shows the points gained by the style, on games not used for tuning.

| Race | Standard start, balanced (60 games) | Quick start, aggressive (48 games) |
|---|---|---|
| Beavers | +5.3 ± 1.4 | +4.8 ± 3.0 |
| Bwbach | +4.5 ± 1.4 | +3.7 ± 1.8 |
| Alp | +2.7 ± 1.4 | +4.2 ± 2.2 |
| Badgers | +4.4 ± 1.4 | +4.4 ± 2.8 |

**Race against race, each with its style.** Times first in 60 games:

| Race | Standard, balanced | Standard, cautious | Quick, aggressive |
|---|---|---|---|
| Beavers | 11 | 7 | 13 |
| Bwbach | 8 | 11 | 16 |
| Alp | 23 | 32 | 19 |
| Badgers | 18 | 10 | 12 |

**The levels**, 64 games each with four players and rotated starting places. Points are 3 for a terran and 1 for a sub-terran planet, for settled planets only. "First" means most points, then most people.

| Level | Standard start: points | first | Quick start: points | first |
|---|---|---|---|---|
| cowardly | 8.0 | 5 | 11.3 | 4 |
| cautious | 8.7 | 10 | 11.4 | 1 |
| balanced | 13.9 | 23 | 15.5 | 13 |
| aggressive | 14.1 | 26 | 23.8 | 46 |

- In the standard start, balanced and aggressive are about equal. In the quick start aggressive is clearly best.
- The Alp still come first most often in the standard start, less so in the quick start. Smaller differences may be luck.
- This is how the computer uses the races. It does not show that the races are unfair between people.

Repeat with `python Plugin/tools/duel.py levels`, `races` or `styles` (its first lines say how).

## Dev server

`STARFALL_SEATS` sets the demo seats, e.g. `STARFALL_SEATS="player1,ai:cowardly,ai:aggressive" ./run.sh dev`.
