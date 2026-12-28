# Wormholes, ruins, jump gates and gravity wells

Status: 2026-12-27, an experiment on the branch `gates`. The rules work and computer players use them. The pages do not show them yet, and nothing is released.

Three rules: `wormholes` (with the ruins), `gates` (brings `wormholes`) and `interdiction`. Code: `Plugin/starfall/blocks/passages.py` and `interdict.py`.

## Wormholes

There from the start, and different in every game. On the original map (54 stars):

| Kind | How many | |
|---|---|---|
| Ordinary | 3 | Two ends that stay where they are |
| Loose | 2 | One end moves to a new place every 6 to 11 turns |
| Junction | 1, with 3 legs | Three wormholes that share one end |

- About a third of the ends are in empty space, at least 1.2 hexes from any star. The two ends are always far apart. None is at a home star or at the guarded star.
- **Finding an end:** any ship or colony notices an end exactly where it is. Only a **survey ship** (8 EDP, no weapons, needs no command range) finds one from afar: within 1 hex, or 3 with Wormhole theory.
- **Going through first:** only survey ships go where nobody of that player has been. After that all its ships can. When a loose end moves, it has to be surveyed again.
- **Going through:** a ship flies to the end and is through in the same turn. If it has just come to a star with enemy warships, it has to fight first.
- **Coming out in empty space:** the fleet can be given orders there.
- **Command range goes through** a wormhole whose two ends are known. A fleet that is stranded out of range may fly on if that brings it back.
- Traders, and fleets with a captured trader, cannot go through.

## Mass

What goes through in one turn, from all players together, closes the passage for (mass / 10)² turns, rounded down. Scouts and transports count 1, survey ships and corvettes 2, cruisers 4, dreadnoughts 8.

| Fleet | Mass | Closed for |
|---|---|---|
| 2 cruisers | 8 | 0 turns |
| 3 cruisers | 12 | 1 |
| 5 cruisers | 20 | 4 |
| 10 cruisers | 40 | 16 |

## Ruins

9 stars on the original map, seen when the star is explored: 4 with a gate that still works, 2 with an archive, 3 with nothing but rubble. An archive gives its first settler 25 EDP toward the dearest technology open to them.

## Gates

| Technology | EDP | |
|---|---|---|
| Wormhole theory | 30 | Survey ships see 3 hexes far; old gates work at stars you have explored |
| Jump gates | 60 | A colony can build a gate, in two parts of 20 EDP |
| Mass transit | 80 | Your ships count half when they go through |

From any gate you can use, ships reach any other in one turn. Whoever conquers the colony has its gate.

## Gravity wells

| Technology | EDP | |
|---|---|---|
| Gravity wells | 45 | A colony can build a well for 15 EDP |
| Interdictors | 90 | Your cruisers and dreadnoughts are wells while they rest at a star |

- Enemies that come within 1.5 hexes are stopped at the edge for the rest of the turn, and go on in the next. The owner of the well is told.
- Fleets of only scouts, survey ships and traders pass freely.
- Enemies cannot use a gate inside a well. Wormholes work all the same.

## What whole games say

Four "balanced" computer players. "Give or take" is the range in which chance alone could move the number.

| | Games | Points | Income |
|---|---|---|---|
| Wormholes for all, 44 turns, without → with | 24 | 11.5 → 11.0 | 688 → 651 |
| Gates (and wormholes) for one of four, 88 turns | 14 | -1.3 (3.7) | -517 (578) |
| Interdiction for one of four, 88 turns | 14 | -0.2 (1.8) | -81 (282) |

- **No rule upsets the game,** and no order was refused.
- **Gates do not pay for computer players.** The loss is within chance, but it came out negative both times (before that, at 90 and 120 EDP: -709 give or take 527). They research gates around turn 46, half of them build one, and each uses gates only 3 times in 88 turns. They do not plan attacks around a gate, as a person would.
- The interdiction row was measured before survey ships were added and before gates became cheaper.
- Wormholes are used about 8 times by each player in 44 turns, and 19 times in 88.

Repeat with `Plugin/tools/explore.py effect wormholes` and `worth gates --rounds 88`.

## Open

- The pages: ends and ruins on the map, the order to jump, the new things in production, reports and help.
- Computer players that attack through gates, and guard ends.
- An archive could offer a choice of two technologies.
- Whether allies share what they know of wormholes.
