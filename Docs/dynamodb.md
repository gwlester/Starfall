# DynamoDB tables (planned, ToDo item 6)

Status: a plan, not built yet. The local server uses SQLite (`Server/app/storage.py`) behind the same `Storage`
interface; the DynamoDB version implements those methods. This page is the layout to build, and the record of
why it is shaped this way.

## Rules that shape the layout

- **Item size.** DynamoDB items are at most 400 KB. A 4-player game on the original map was 135 KB of JSON at
  turn 12 (state 33 KB, history 101 KB); after ToDo 1 (smaller records) a 4-player game is 99.5 KB at turn 13. A
  10-player game on a 260-star map passes 400 KB before its end (measured below, under `starfall-game-history`). So large parts are stored gzip-compressed (about a tenth of the size), and each turn's
  history is its own item (`starfall-game-history`).
- **Cost.** The KnG account's lasting free allowance is 25 GB of storage and 25 provisioned read and 25 write
  capacity units in all, shared with KnG's own tables. Each table and each index in provisioned mode takes at least 1
  of each. So only the busy tables are provisioned (`users`, `games`, `game-history`, `chat`); the rest are
  on-demand, which at a few thousand requests a month costs cents or nothing. Check what KnG already uses first.
- **No scans in normal use.** A scan reads (and charges for) every item in full. Every list the game shows comes from
  a query on a key or an index; the only scans are admin pages over small tables (feedback, announcements).
- **Clean-up by TTL.** Each table that empties itself has an `expires` attribute (Unix seconds) set as its TTL
  attribute. TTL deletes some time after (up to about 2 days), so reads skip items whose `expires` has passed.
  Where a deletion must be followed by more work, the table has a stream (old image) to the clean-up Lambda.
- **Names.** Tables are prefixed `starfall-`. Times are Unix seconds (numbers). "gz" means a Binary attribute holding
  gzip-compressed JSON.
- **Passwords and emails are in Cognito,** not here. Guests are the exception: they have no Cognito account and
  use `starfall-sessions`.

## Tables

### starfall-users

One item per account (guests and the system user "starfall" included).

| Attribute | Type | Notes |
|---|---|---|
| `name` | S | **Partition key.** Lower case; the Cognito user name. |
| `sub` | S | Cognito's id for the user (none for guests and the system user). |
| `display` | S | Display name. |
| `roles` | SS | `join`, `view`, `creator`, `admin`. |
| `created`, `last_seen` | N | `last_seen`: last sign-in. |
| `guest`, `system`, `first` | BOOL | Present only when true. |
| `chat_read` | M | Game id → id of the last chat message read. |
| `muted` | M | Game id → list of player ids muted in that game. |
| `games_created` | L | Times of the games made in the last 7 days (the weekly limit without a subscription, item 7). |
| `subscribed_until` | N | Written only by the billing Lambda (item 7). |
| `fastspring_subscription` | S | Written only by the billing Lambda. |
| `expires` | N | **TTL.** Last sign-in + 183 days; for a guest, last action + 7 days. None on admins, the first user and the system user. |

- Index `by_sub` (partition `sub`, keys only): find the user from a Cognito token.
- Stream (old image) → clean-up Lambda: when TTL deletes an account, it does the rest of `delete_user` (seats freed
  or given up, "former player" in games and chat, private maps and themes, notices, guest lesson games).
- Provisioned.

### starfall-sessions

Guests' sessions only (everyone else signs in through Cognito).

| Attribute | Type | Notes |
|---|---|---|
| `token` | S | **Partition key.** Random, 32 bytes. |
| `user` | S | The guest's name. |
| `created` | N | |
| `expires` | N | **TTL.** Last action + 7 days. |

- Index `by_user` (partition `user`, keys only): `delete_sessions_of`.
- On-demand.

### starfall-games

One item per game: its lobby data and its current state. Not its history (next table).

| Attribute | Type | Notes |
|---|---|---|
| `id` | S | **Partition key.** 8 hex digits. |
| `version` | N | Optimistic locking: every save is conditional on the version read (`ConflictError` otherwise). |
| `status` | S | `lobby`, `running` or `finished`. |
| `created`, `finished` | N | |
| `meta` | M | The lobby record: name, creator, visibility, seats, settings, map summary, turn, deadline, waiting, ready, invite code, auto start, quick, tutorial, art set. Small (about 1-2 KB). |
| `state` | B | gz: the engine state (players, systems, fleets, random-number state). 5-25 KB compressed. |
| `pending`, `prod_pending` | B | gz: orders sent for this turn. |
| `map` | B | gz: the game's own copy of its map (creator and random maps; none for built-in maps). |
| `theme` | B | gz: the game's own copy of a creator's theme, if any. |
| `deadline_job` | S | Name of this turn's EventBridge Scheduler one-off job, if any. |
| `expires` | N | **TTL.** Unstarted: created + 30 days. Finished: finished + 90 days (`FINISHED_DAYS`). Lesson games of a guest: as the guest. None while running. |

- Index `by_status` (partition `status`, sort `created`; projects `meta` only, not the state): the open games
  (`lobby`), and the games in play and finished for players with the view role, without reading any state.
- Stream (old image) → clean-up Lambda: when TTL deletes a game, delete its Scheduler job, and check the
  open-game count for quick games made by themselves (item 6).
- Provisioned.

### starfall-game-members

Which games a user is in or made, for "Your games", without reading every game.

| Attribute | Type | Notes |
|---|---|---|
| `user` | S | **Partition key.** |
| `game` | S | **Sort key.** |
| `seat` | S | Player id (`p1`...), or none for a creator who does not play. |
| `status` | S | Copy of the game's status. |
| `my_move` | BOOL | Copy: this player still has to move this turn. |
| `expires` | N | **TTL.** The same as the game's. |

- Written with the game (in the same transaction) whenever seats, status or who is waiting change.
- Index `by_game` (partition `game`, keys only): everyone in one game (for notices and for deleting a game).
- On-demand.

### starfall-game-history

One item per game per turn: the reports and events of that turn.

| Attribute | Type | Notes |
|---|---|---|
| `game` | S | **Partition key.** |
| `turn` | N | **Sort key.** |
| `events` | B | gz: every player's report for that turn (each player sees only their own, as now). |
| `expires` | N | **TTL.** The same as the game's. |

- A turn's item is written once, when the turn is played. The History panel reads the turns it shows.
- Provisioned.

Sizes measured 2026-12-23 (uncompressed JSON, after ToDo 1). Each game had 10 aggressive AI empires, ran 44 turns,
and was played on a 260-star map, the largest built-in size:

| Game | Biggest turn item | Typical turn | Whole history | Game state |
|---|---|---|---|---|
| Large Magellanic Cloud, standard | 24 KB (turn 7) | 5–15 KB | 424 KB | 59 KB |
| Orion Arm, quick start | 27 KB (turn 36) | 12–20 KB | 730 KB | 96 KB |

- The worst turn was about 2.7 KB per empire. At the 12-empire limit that is about 33 KB a turn, well under 400 KB
  even before compression. A turn's item would pass 300 KB only with about 110 empires.
- The whole history as one item would break the 400 KB limit (both games above did). Hence one item per turn.
- The game state stays under 100 KB, so it fits in one item even uncompressed.
- AI players only; human players' reports have the same kinds of events, but this was not measured.

### starfall-chat

| Attribute | Type | Notes |
|---|---|---|
| `game` | S | **Partition key.** |
| `id` | S | **Sort key.** A time-ordered unique id (ULID), so messages sort by time with no counter. |
| `kind` | S | `comment` or `event`. |
| `from`, `to` | S | Player ids (`to` only for a private message). |
| `user` | S | The sender's user name (`former-player` after an account is deleted). |
| `text`, `what` | S | A comment's text; an event's kind. |
| `turn`, `time` | N | |
| `deleted` | BOOL | Removed by the creator or an admin. |
| `expires` | N | **TTL.** The same as the game's. |

- Kept apart from the game so a comment never collides with a turn being saved.
- Provisioned.

### starfall-notices

One user's announcements (game started, your turn, removed for missing a time limit, map approved...).

| Attribute | Type | Notes |
|---|---|---|
| `user` | S | **Partition key.** |
| `id` | S | **Sort key.** ULID. |
| `kind`, `game`, `text` | S | |
| `time` | N | |

- Deleted when dismissed, and with the user.
- On-demand.

### starfall-announcements

The admin's messages for everyone (the banner on every page).

| Attribute | Type | Notes |
|---|---|---|
| `id` | S | **Partition key.** ULID. |
| `text`, `by` | S | `by`: the admin who wrote it. |
| `start`, `end`, `time` | N | `start`, `end`: optional. |
| `expires` | N | **TTL.** The end time, if there is one. |

- Few items: read with a scan (cheap at this size).
- On-demand.

### starfall-maps and starfall-themes

Creators' star maps and themes (the built-in ones are files in the code). The two tables have the same shape.

| Attribute | Type | Notes |
|---|---|---|
| `id` | S | **Partition key.** |
| `owner` | S | User name; none once the owner's account is deleted (credited to "former player"). |
| `name`, `author` | S | |
| `status` | S | `private`, `pending` (offered, waiting for an admin) or `public`. |
| `created`, `updated` | N | |
| `summary` | M | Maps: stars, max players, entries. Themes: base set, font. |
| `body` | B | gz: the map or the theme itself (a theme may be up to 400 KB before compression). |
| `review_note` | S | The admin's note when not approved. |

- Index `by_status` (partition `status`, sort `name`; projects everything but `body`): public maps for the create
  form, pending ones for the admin.
- Index `by_owner` (partition `owner`; projects everything but `body`): a creator's own.
- On-demand.

### starfall-feedback

| Attribute | Type | Notes |
|---|---|---|
| `id` | S | **Partition key.** ULID. |
| `user`, `game`, `player`, `kind`, `text`, `context` | S | `kind`: bug, idea, rules or other. `user` becomes `former-player` when the account is deleted. |
| `turn`, `time` | N | |
| `done` | BOOL | |

- The admin page reads it with a scan (a few hundred items at most).
- On-demand.

### starfall-settings

Admin settings: one item per setting.

| Attribute | Type | Notes |
|---|---|---|
| `key` | S | **Partition key.** For example `quick_threshold`, `quick_real_time_share`. |
| `value` | S, N or M | |

- On-demand.

### starfall-guest-limits

How many guests one address made in the last hour (on Lambda nothing stays in memory between requests).

| Attribute | Type | Notes |
|---|---|---|
| `address` | S | **Partition key.** A salted hash of the address, never the address itself. |
| `times` | L | When each guest was made. |
| `expires` | N | **TTL.** The last time + 1 hour. |

- On-demand.

## Not stored on AWS

- Passwords, emails and passkeys: Cognito.
- Passkey challenges: only the local server's own passkeys need them (in memory there).
- The server log: CloudWatch Logs.
- Payments: FastSpring, and the billing Lambda in the private KnG repo, which may update only `subscribed_until`
  and `fastspring_subscription` in `starfall-users` (item 7).

## The Storage interface on DynamoDB

| Method | How |
|---|---|
| `get_user`, `put_user`, `delete_user` | `starfall-users` by `name`. |
| `list_users`, `count_users` | Admin page only: a scan of `starfall-users` (projection without the large maps). |
| `get_session`, `put_session`, `delete_session` | `starfall-sessions` by `token`. |
| `delete_sessions_of` | Query `by_user`, then delete. |
| `delete_expired_sessions`, `session_users` | Not needed: TTL. |
| `get_game` | `starfall-games` by `id`; history from `starfall-game-history` only when asked for. |
| `put_game(expect_version)` | A transaction: the game (conditional on `version`), its `game-members` items, and the new turn's history item. |
| `list_games` | Replaced by queries: open games (`by_status` = `lobby`), your games (`game-members` by `user`), others (`by_status` = `running` / `finished`, view role only). |
| `delete_game` | The game, its members, history and chat (or let them expire together by TTL). |
| `add_chat`, `list_chat`, `put_chat`, `delete_chat_of` | `starfall-chat` by `game` (and `id`). |
| `add_notice`, `list_notices`, `delete_notice` | `starfall-notices` by `user`. |
| `add_system_notice`, `list_system_notices`, `delete_system_notice` | `starfall-announcements`. |
| `get_map`, `put_map`, `list_maps`, `delete_map` | `starfall-maps`; lists from its indexes. Themes the same. |
| `add_feedback`, `list_feedback`, `set_feedback_done`, `put_feedback` | `starfall-feedback`. |

`list_games` returning every game is a local-server shortcut; the DynamoDB version needs the three queries above,
so the service code moves to them (`open_games`, `games_of(user)`, `games_by_status`) before the adapter is written.
