# AI players

Code: `Server/engine/ai.py`. Rule-based, deterministic, no cheating: an AI seat sees only what a human in that seat would see. AI players never ally and ignore messages.

## Levels

| Level | Fights | Withdraws | Spends on | Research first |
|---|---|---|---|---|
| cowardly | never attacks; keeps away from stars within 3.0 of known enemy ships or colonies; does not defend against a stronger force | after the first round | missile bases 35%, factories 30%, research 30% | missile bases, industry, speed |
| cautious | never attacks; guards its colonies | outnumbered 1.5 : 1 | factories 35%, research 35%, missile bases 20% | industry, missile bases, speed |
| balanced | attacks a known enemy colony with a fleet of value 8 or more | outnumbered 3 : 1 | research 35%, factories 30% | industry, speed, cruisers |
| aggressive | attacks with value 5 or more; kills a held colony's people when enemy ships come to take it back | outnumbered 5 : 1 | research 25%, factories 20%, rest on the biggest ships | cruisers, speed, industry, dreadnoughts |

Fleet value: corvette 1, cruiser 3, dreadnought 6. The rest of a colony's IP buys warships; anything left goes to research.

## Each turn

1. Scouts split off into single-scout fleets; transport groups over 12 split, each taking a warship escort while one is spare.
2. Warship fleets at one star merge (not cowardly or cautious).
3. Transports go to the best known free planets (value by type, room and minerals over distance), or to the nearest unexplored star, landing on arrival if a terran or sub-terran planet is found (any planet with Controlled Environment transports).
4. Scouts go to the nearest unexplored star; later they watch known enemy colonies.
5. Warships: stay at a held conquered colony; defend own colonies with enemy ships at them; attack (by level); otherwise guard an unguarded colony.
6. Production for due colonies: emigrate when the colony is over half full (not in the last 6 turns), research, factories, missile bases, ships.
7. Every order goes through the normal checks; any that fail are dropped.

## Dev server

`STARFALL_SEATS` sets the demo seats, e.g. `STARFALL_SEATS="player1,ai:cowardly,ai:aggressive" ./run.sh run`. Default: `player1,player2,player3,ai:balanced`. Levels: cowardly, cautious, balanced, aggressive, random.
