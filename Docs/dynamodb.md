# DynamoDB storage (ToDo 6)

Built: `Server/app/dynamo.py` (`DynamoStorage`), the same `Storage` interface as SQLite (`Server/app/storage.py`).
The whole test suite runs on it with moto: `STARFALL_TEST_STORAGE=dynamo .venv/bin/python -m pytest -q`.
Terraform makes the table (`Infrastructure/modules/site/data.tf`), once for the live site and once for the test site; the tests make the same one
(`create_table` in `dynamo.py`).

## Why one table

- **Cost.** The account's lasting free allowance is 25 GB and 25 provisioned read and 25 write units in all, shared
  with KnG's tables. Each table and each index takes at least 1 of each, so one table with one index uses the least.
- **Item size.** Items are at most 400 KB. A game's body (state and whole history) is stored gzip-compressed, in its
  own item: a 733 KB history compresses to 62 KB. The measured sizes are below.
- **No scans.** Every list is a query on the index `by_kind`. Large parts (game bodies, maps, themes) are separate
  items without `kind`, so lists never read them.
- **Clean-up by TTL.** `expires` (Unix seconds) is the TTL attribute, set from `Server/app/retention.py`. DynamoDB
  deletes up to about 2 days late, so the service treats out-of-date records as gone. The stream (old image) sends
  each TTL deletion to the Lambda for its follow-up work (`Service.ttl_removed`).
- **Passwords, passkeys and emails for sign-in are in Cognito.** Guests have no Cognito account: their sessions are
  here.

## Keys

| Attribute | Type | |
|---|---|---|
| `pk` | S | Partition key, e.g. `user#ann`, `game#3fa2c1d0`. |
| `kind`, `k2` | S | Set on records that are listed: the index `by_kind` (partition `kind`, sort `k2`). |
| `j` | S | The record as JSON. |
| `b` | B | gzip-compressed JSON (bodies). |
| `version` | N | Games only: each save checks it (`ConflictError` on a clash). |
| `expires` | N | TTL. |

## Items

| `pk` | `kind` / `k2` | Holds | `expires` |
|---|---|---|---|
| `user#<name>` | `user` / name | the account (`subscribed_until`: a subscription set by an admin; `bought_until`: a copy of the bought one's end, `bought_id`: its number, `sale_told`: the number the admins were emailed about) | last sign-in (or a bought subscription's end) + 6 months; none for admins, the first user and the system user |
| `session#<token>` | `session` / `<user>#<token>` | a guest's or local session | its end |
| `game#<id>` | `game` / id | the lobby record (meta): seats, status, deadline, `timer_at` | not started: created + 30 days (never, if made by `starfall`); finished: ended + 90 days |
| `gamebody#<id>` | (none) | gz: the game's own map and theme, and where it stands as the engine last said. The game itself is in the engine's table | the same as its game |
| `oldgame#<id>` | (none) | gz: the record of a game from before the engine, as it was then | 30 days |
| `chat#<n>` | `chat:<game>` / n | a chat message | (deleted with the game) |
| `notice#<n>` | `notice:<user>` / n | a notice for a player | |
| `result#<user>#<game>` | `result:<user>` / game | how a player did in a game they finished or left; stays when the game is deleted, goes with the account | |
| `result#:ai#<game>` | `result::ai` / game | how the computer players did in a finished game, by level and race | |
| `template#<user>#<name>` | `template:<user>` / name | settings a creator keeps for new games | |
| `sysnotice#<n>` | `sysnotice` / n | an announcement | |
| `feedback#<n>` | `feedback` / n | feedback (the admin page) | |
| `map#<id>`, `theme#<id>` | `map` / id, `theme` / id | the list entry | |
| `mapbody#<id>`, `themebody#<id>` | (none) | gz: the map or theme | |
| `setting#<key>` | (none) | an admin setting (`quick_keep`: the games to keep open...) | |
| `here#<name>` | (none) | when a player waiting for a real-time game was last on the site | 1 day |
| `counter#<name>` | (none) | the next number id (atomic ADD) | |

- A game save is one transaction: the lobby record (conditional on `version`) and the body.
- `list_games` reads only the lobby records (small), never the bodies.
- When TTL removes a `game#`, the follow-up deletes its body and chat; a `user#`, the rest of `delete_user`
  (seats given up, "former player") and its Cognito account; a guest's `session#`, the guest and their lessons.

## Capacity

(Measured when this table still held the whole game. The engine's own table is `PAY_PER_REQUEST`.)

Writes are counted per 1 KB, and a transaction counts twice. So a game save costs about
2 × (body size in KB, compressed): about 20 write units for a 4-player game, and up to about 120 at the end of a
10-player game on a 260-star map. At the default 5 provisioned units a second, DynamoDB lends unused capacity for up
to 5 minutes, which absorbs occasional saves. A busy server (several real-time games at once) will be slowed
("throttled"; the SDK retries) and then refused.

Terraform's `billing_mode` chooses:
- `PROVISIONED` (default): within the free allowance; can throttle when busy. Raising `table_capacity` uses more of
  the 25 (shared with KnG).
- `PAY_PER_REQUEST`: never throttles. At list prices about $0.63 per million write units: 10,000 saves of 20 units
  is about 13 cents. Not in the free allowance.

Watch the table's `ThrottledRequests` metric in CloudWatch for the first weeks; switch if it is not zero.

## Game sizes

(Of games from before the engine.)

Sizes measured 2026-12-23 (uncompressed JSON, after ToDo 1). Each game had 10 aggressive AI empires, ran 44 turns,
and was played on a 260-star map, the largest built-in size:

| Game | Biggest turn | Typical turn | Whole history | Game state |
|---|---|---|---|---|
| Large Magellanic Cloud, standard | 24 KB (turn 7) | 5–15 KB | 424 KB | 59 KB |
| Orion Arm, quick start | 27 KB (turn 36) | 12–20 KB | 730 KB | 96 KB |

- The worst turn was about 2.7 KB per empire: about 33 KB a turn at the 12-empire limit.
- Uncompressed, the whole history would break the 400 KB limit (both games above did). Compressed it is about a
  tenth, so one body item per game is enough (the plan of one item per turn was dropped).
- The game state stays under 100 KB, so it fits in one item even uncompressed.
- AI players only; human players' reports have the same kinds of events, but this was not measured.

The body item holds the state and the whole history together, gzip-compressed: well under 400 KB even for the
largest games (the 733 KB history above compressed to 62 KB).

## Not stored here

- Passwords, passkeys and emails for sign-in: Cognito (the user record keeps the email Cognito verified, for the
  admin page).
- The server log: CloudWatch Logs, 30 days.
- Payments (ToDo 7a): FastSpring. The billing Lambda (in a private repo) writes two kinds of items here and may touch
  no others: `subscription#<Cognito sub>` (`subscribed_until`, `paid_to`, `state`, `auto_renew`), which the server reads, and
  `fssub#<FastSpring id>`, its own note of whose subscription that is.
