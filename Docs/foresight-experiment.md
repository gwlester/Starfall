# Foresight and deception: all three parts

Status: 2026-12-28, an experiment on the branch `foresight` (which also has everything of `gates`, `cloaking` and `harvest`). It can be played on the pages as optional rule T. Nothing is released.

Rule `foresight`, code `Plugin/starfall/blocks/foresight.py` and `illusions.py`.

| Path | Level | Technology | EDP |
|---|---|---|---|
| Foresight | 1 | Statistics | 25 |
| | 2 | Forecasting | 45 |
| | 3 | Census | 60 |
| | 4 | Assimilation | 110 |
| Deception | 1 | False signals | 30 |
| | 2 | False course | 50 |
| | 3 | Masks | 70 |
| | 4 | Illusions | 100 |

- **Memory.** With this rule a player sees who lives at a star only while they have a ship or a colony there. After that the game shows what they saw at the end of the last turn they were there, with the turn. Traded star charts (bioweapons) pass on newer reports, as old as they are. Own colonies that are lost, and those of eliminated players, are not remembered.
- **Statistics** add up that memory, for each other player. People are counted only where a census was taken.
- **Forecasting** shows enemy fleets on their way to one's own colonies, wherever they are, where the fleets one can see are going and which star they left last, and the research of players one has met. It leaves out projects for plagues against a species: who made a plague stays a secret.
- **False signals** (order `signals`, for all or one fleet): twice or half the ships. **False course** (orders `course` and `origin`, for one fleet): forecasts show the stars that were named as destination and origin, or cannot tell. A named star is not shown while the fleet is there, which would give the trick away.
- **Masks** (`mask` in a colony's production entry: weak, strong, uninhabited, none): 3 EDP at each production, until it is taken off. Without an order it stays while the colony can pay. The table of what others see is in the help.
- **An "uninhabited" colony** is not attacked, visited or traded with by those taken in, and they do not meet its owner there. The owner sees them. Whoever tries to settle there finds out, and their people stay aboard. Whoever found out, or attacked a weak or strong looking colony, sees it as it is for 4 turns. A capital cannot look uninhabited: everybody knows where it is.
- **What still gives it away:** the owner's ships at the star, a gravity well, a complete swarm.
- **Assimilation** (order `assimilate`, for a colony one holds): 12 turns without its EDP. An armed enemy who is seen at the star starts them again. Then the colony changes hands for good. Both sides are told at the start, at each new start and at the end, and see how many turns are left.
- **Illusions** (`illusions` in a colony's production entry): 10 EDP each, one for every three colonies owned. The order `dispel` ends one and frees its place.
  - **A phantom fleet** shows 1 to 10 scouts, corvettes, cruisers or dreadnoughts, of a kind the player can build. It starts at the colony that makes it and is sent around like a real fleet, but cannot be split, merged or cloaked, nor go through gates and wormholes. Enemies who are fooled stop for it.
  - **A phantom colony** stands on an empty planet the player knows, within 4 hexes of a colony of theirs. It looks weak (a quarter of the people) or strong (full, a shield, 20 missile bases, 10 factories).
  - **The end:** a fleet ends where a battle would have begun, a colony when it is attacked. Warships that are not there also end when they have stood for a turn at a star where fooled players live. Those who were fooled there are told that it was an illusion, and whose. The owner is told how it ended.
  - **They do nothing else:** no points, no exploring, no sight, no control of a star. Anybody can settle where a phantom colony is noted. The owner is told of that only if they can see it.
- **Who is fooled:** a trick of level N fools Foresight N and lower. Forecasting sees through false signals, Census through a false course, Assimilation through masks and illusions. Deep scan sees everything. A battle or siege shows the fleets to those who fought, until the end of the next turn.
- **No origin** is shown for new ships, for traders on a route, and for a fleet that came through a gate or a wormhole: the passage stays a secret. Nothing is shown either of fleets with low emissions.
- **Orders tell nothing.** An order is checked against what the player knows, not against what is so. It is refused only for reasons the player can see, and otherwise fails when it is carried out.

## Different from the design

- Forecasting and Census have changed places, and the same level is now fooled. As designed, nobody able to see a forecast could have been fooled by a false course.
- Forecasting also shows fleets that one could not see otherwise, if they are bound for one's own colonies. Without that it would have shown next to nothing.

- Warships that are not there end after a turn at an enemy's star. In the design they would have stayed until somebody fought them, and for 10 EDP could have kept a colony from building ships for a long time.
- The highest level of Foresight sees through illusions too. By the rule "level N fools N and lower" nobody could ever have done so.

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

## Masks and assimilation in whole games

Four "balanced" computer players, 88 turns, 32 games each, the same with and without the two technologies (all else of the rule in both):

| | Points | Best | Lead of the first | Colonies captured in a game |
|---|---|---|---|---|
| Without | 15.2 | 39.7 | 26.1 | 27.3 |
| With | 15.2 | 38.0 | 24.0 | 25.4 |

- The lead changed by -2.1 (give or take 3.3): it does not grow. No order was refused.
- About half of the players research them, around turn 63 to 65. 1.7 colonies were won over in a game.
- For one of four who has them from the first turn, for nothing (27 games in two sets): masks +2.6 points in both, assimilation +1.6 and +2.9. The spread is larger than that (2 to 6), so more cannot be said.
- In games of 44 turns they do next to nothing: a player loses 0.4 colonies in such a game. These are for long games.
- Computer players only use "uninhabited", for colonies without a shield that have others near. They do not guess that an empty planet may be a trick, and do not send warships to stop an assimilation.

`test_nothing_gives_an_uninhabited_colony_away` plays a whole turn at the star, with nobody there and with such a colony, and compares all that the other player is told, word for word.

## Illusions in whole games

Four "balanced" computer players, 88 turns, 84 games each, the same with and without Illusions (all else of the rule in both):

| | Points | Best | Lead of the first | Colonies captured in a game |
|---|---|---|---|---|
| Without | 15.2 | 38.2 | 23.9 | 28.0 |
| With | 15.2 | 38.5 | 24.6 | 26.8 |

- The lead changed by +0.8 (give or take 2.7): no growth that could be told from chance. No order was refused.
- About half of the players research them, around turn 67. 20 illusions were made in a game, and 13 of them ended by being met, attacked or left standing.
- Computer players make only phantom fleets of 5 warships and send them to stars of others. They do not make phantom colonies. What a person can do with illusions is not measured.

The tests compare what a fooled player is told of a phantom fleet and a phantom colony, word for word, with what they would be told of real ones.

## Open

- Whether Forecasting and False course are worth their price to people, who can draw more from an origin than the computer players do.
- What illusions are worth to people. That needs people to play with them.
