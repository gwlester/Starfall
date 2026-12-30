# Sun Barons and the game engine

Sun Barons' games are run by a separate program, the game engine. It is not in this repository, and neither is its code. This page says who does what.

| Part | Here | Does |
|---|---|---|
| Pages | `Client/` | Shows the game, takes orders. During play it talks to the engine directly |
| Housekeeping | `Server/` | Accounts, subscriptions, lobby, chat, time limits, notices, emails. Knows no rules |
| Plugin | `Plugin/starfall/` | The rules, the maps and the computer players. The engine calls it |
| Game engine | elsewhere | Keeps every game that is being played, checks who may play which seat, calls the plugin |

## During play

1. The page asks housekeeping for its game and gets a **pass**: this game, this seat, good for an hour, signed with a key that housekeeping and the engine share.
2. With the pass it reads its view and report, and sends orders, at `/engine/...` on the same address. The engine never learns who the player is.
3. When it is somebody else's turn, or the game ends, the engine tells housekeeping (`POST /api/engine/news`). Housekeeping then asks the engine what happened, starts the next time limit, and tells people.
4. Housekeeping starts games, lets time run out, gives a seat to a computer player or back to a person, and deletes games. A seat's number goes up when it changes hands, and old passes stop.

The code: `Server/app/engine.py` (the calls), `Server/app/playing.py` (what housekeeping does with them), `Client/src/lib/api.ts`.

## The plugin

| File | |
|---|---|
| `pack/` | The game as data: map, units, technologies, races, optional rules, what happens in a turn |
| `blocks/` | Rules only Sun Barons has: guards, disasters, bioweapons, people aboard transports, capitals, scoring |
| `play.py`, `orders.py`, `translate.py` | Give views, reports and orders the shapes that the pages use |
| `settler.py`, `ai.json` | The [computer players](ai.md) |

`Plugin/tests/` needs the engine's folder: `$KNG_ENGINE_DIR`, or a folder next to this repository whose name ends in `GameEngine`. `recorded.json` holds a mark of every turn of whole games and of odd positions. Those without bioweapons were written down when the rules gave the same results as Sun Barons' first server, turn by turn. If you change a rule on purpose, look at what changed and then write them again with `Plugin/tools/record.py`.

A map exists twice: in `Server/data/maps/`, and in the pack's form. After changing one, run `Plugin/tools/bring_maps.py`; a test compares them.

## Games from before the engine

The first time somebody looks at such a game, the engine takes it over as it stands (`Playing._hand_over_old`). Its old record is kept for 30 days, so the old server could go on with it (`Playing.put_back_old`).
