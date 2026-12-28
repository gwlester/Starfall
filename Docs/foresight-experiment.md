# Foresight and deception: the first part

Status: 2026-12-28, an experiment on the branch `foresight` (which also has everything of `gates`, `cloaking` and `harvest`). It can be played on the pages as optional rule T. Nothing is released. Masks, assimilation and illusions are not built yet.

Rule `foresight`, code `Plugin/starfall/blocks/foresight.py`.

| Path | Level | Technology | EDP |
|---|---|---|---|
| Foresight | 1 | Statistics | 25 |
| | 2 | Forecasting | 45 |
| | 3 | Census | 60 |
| Deception | 1 | False signals | 30 |
| | 2 | False course | 50 |

- **Memory.** With this rule a player sees who lives at a star only while they have a ship or a colony there. After that the game shows what they saw at the end of the last turn they were there, with the turn. Traded star charts (bioweapons) pass on newer reports, as old as they are. Own colonies that are lost, and those of eliminated players, are not remembered.
- **Statistics** add up that memory, for each other player. People are counted only where a census was taken.
- **Forecasting** shows enemy fleets on their way to one's own colonies, wherever they are, where the fleets one can see are going and which star they left last, and the research of players one has met. It leaves out projects for plagues against a species: who made a plague stays a secret.
- **False signals** (order `signals`, for all or one fleet): twice or half the ships. **False course** (orders `course` and `origin`, for one fleet): forecasts show the stars that were named as destination and origin, or cannot tell. A named star is not shown while the fleet is there, which would give the trick away.
- **Who is fooled:** a trick of level N fools Foresight N and lower. Forecasting sees through false signals, Census through a false course. Deep scan sees everything. A battle or siege shows the fleets to those who fought, until the end of the next turn.
- **No origin** is shown for new ships, for traders on a route, and for a fleet that came through a gate or a wormhole: the passage stays a secret. Nothing is shown either of fleets with low emissions.
- **Orders tell nothing.** An order is checked against what the player knows, not against what is so. It is refused only for reasons the player can see, and otherwise fails when it is carried out.

## Different from the design

- Forecasting and Census have changed places, and the same level is now fooled. As designed, nobody able to see a forecast could have been fooled by a false course.
- Forecasting also shows fleets that one could not see otherwise, if they are bound for one's own colonies. Without that it would have shown next to nothing.

## What whole games say

Four "balanced" computer players, 66 turns. "Give or take" is the range in which chance alone could move the number.

| | Games | Points | Income | Lead of the first |
|---|---|---|---|---|
| For all, without → with | 12 | 14.8 → 14.9 | 2253 → 2420 | 20.6 → 13.0 |
| For all, other games | 8 | 13.6 → 13.8 | 2081 → 2230 | 11.9 → 11.1 |
| Both paths, for one of four | 6 | -1.0 (1.2) | -11 (16) | |
| Deception alone, for one of four | 6 | +0.5 (1.3) | +3 (7) | |

- No order was refused.
- About half of the players do the research, around turn 52 to 57.

With all of Foresight from the first turn (6 games of 44 turns), for each player and turn:

| Turns | Enemy fleets between the stars | of them forecast | Known stars with a colony where memory is wrong about the owner |
|---|---|---|---|
| 1-10 | 14.8 | 0.05 | - |
| 11-21 | 4.4 | 0.11 | 42% |
| 22-32 | 1.2 | 0.05 | 58% |
| 33-43 | 0.8 | 0.03 | 72% |

- **Memory matters.** Computer players seldom go back to look.
- **Forecasts of fleets are rare:** one in about 10 to 30 turns. Ships are soon so fast that they arrive in the turn they leave. What Forecasting is worth lies in what it tells of the others' research, and False course has little to hide.

- **Origins are seen more often** (added later, same games): from turn 11 on a player sees 0.15 to 0.21 enemy fleets each turn, about one in 5 to 7 turns, and nearly all of them with their origin. That is still not often, because computer players leave few ships where others can see them.

The computer players do not use origins yet, and do not name false ones.

## Open

- Whether Forecasting and False course are worth their price to people, who can draw more from an origin than the computer players do.
- Masks, assimilation, illusions.
