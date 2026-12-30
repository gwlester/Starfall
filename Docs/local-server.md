# Local server

It needs the game engine, which is not in this repository ([game-engine.md](game-engine.md)): its folder is `$KNG_ENGINE_DIR`, or a folder next to this one whose name ends in `GameEngine`. The server starts the engine by itself, and passes the pages' calls at `/engine/` on to it. To use an engine that is running already: `STARFALL_ENGINE` (its address) and `STARFALL_ENGINE_KEY`.

## Start

- `./run.sh run`: accounts, lobby, games. Open http://localhost:8200.
- `./run.sh dev`: same, plus test users player1–player3 (picker at the top right) and a started demo game. Anyone on the LAN can act as the test users.
- Add `--https` to either: HTTPS with a self-signed certificate (made once in `Server/local/tls/`). Accept the browser warning once per device.
- Demo seats: `STARFALL_SEATS="player1,ai:cowardly,ai:aggressive" ./run.sh dev`.
- Try the AWS screens and subscription rules (ToDo 6, 7) without AWS: `STARFALL_MODE=aws ./run.sh dev` (dev users only; Cognito sign-in is off and nothing is sent to AWS).
- `run` and `dev` serve a copy of the built pages (`Server/local/site/`), so tests and releases can build in `Client/build` while the server is up. Tests use ports and databases of their own.
- Port: `PORT=8090 ./run.sh run`. Only for this computer: `STARFALL_HOST=127.0.0.1`.

## First sign-in

- First start creates user `$USER` with every role.
- Sign in as that user with your Linux password (checked through PAM).

## Accounts

- Anyone can create an account on the sign-in page. New accounts get `join` only.
- Admin page (link at the top right): role check boxes, "system password" (sign in with this computer's account password through PAM), disable, reset password, feedback list.
- PAM can check only the password of the account the server runs as, unless the server runs as root.
- Passkeys (Account page): need `pip --python Server/.venv/bin/python install -r Server/requirements.txt` (`./run.sh setup` does it), and an address with a host name: `http://localhost:8200` on this computer, or `--https` and `https://<host name>:8200` from other devices (not a bare IP address). A passkey works only at the address it was made at.

## Announcements and chat

- Lobby: "Announcements" at the top (game started or over, removed for missing a deadline, let back in, eliminated, your turn is ready, the description of a game you joined changed). Dismiss each one. The game page shows a 📣 count.
- Admin page, Running games: "End now" ends a game that runs too long; it is scored as it stands. Not started: the games still waiting, with "Delete".
- Admin page, Announcements: a message for everyone with an optional start and end time, shown as a banner on every page until dismissed.
- Game page, Chat panel: one channel for the game plus private messages to players you have met. Senders you have not met show as "Unknown n". Turn-numbered event lines (start, resign, removal, rejoin, elimination, game over). 500 characters, 10 a minute. The creator and admins can remove a comment; anyone can mute a player for themselves. Checked every 15 seconds; unread counts on the panel and in the lobby.

## Daily feedback email

Optional. With these set when the server starts, all admins with an email address get one email a day (at startup or
00:00 UTC) with the new feedback. Without `STARFALL_SMTP_HOST` and a sender nothing is sent. An error is logged
(`feedback_digest_failed`), the server carries on, and the feedback goes with the next email.

| Variable | |
|---|---|
| `STARFALL_SMTP_HOST` | e.g. `smtp.gmail.com` |
| `STARFALL_SMTP_PORT` | default 587 (STARTTLS); 465 is TLS from the start |
| `STARFALL_SMTP_USER`, `STARFALL_SMTP_PASSWORD` | the mail account (Gmail: an app password); leave out for a relay without sign-in |
| `STARFALL_SMTP_FROM` | the sender; default: the user |
| `STARFALL_URL` | the server's address, for the link to the Admin page |

## Files

- Data: `Server/local/data/starfall.db` (SQLite). Delete it to start over.
- The games being played, and the engine's log: the folder `engine/` beside the database.
- Log: `Server/local/logs/server.log` (JSON lines, emptied at each start).
- Turn time limits are checked every 5 seconds (and whenever a player looks at a game).
- Daily housekeeping runs at startup and at 00:00 UTC: games not started within 30 days are deleted (not Sun Barons' own), accounts with no sign-in for 6 months are deleted (not admins or the first user).

## Sessions

- A session ends after 15 minutes without activity (`STARFALL_SESSION_MINUTES` changes it), and always 12 hours after sign-in. Each action pushes the end back; the game page's automatic check for a new turn does not. Then the sign-in page shows a note, and after signing in the lobby lists your games and the open games.
- No cookies. Sign-in returns a token; pages send it as `Authorization: Bearer <token>` (`Client/src/lib/session.ts`).
- The token is kept in the browser's local storage. If site storage is blocked as well, it can travel in the URL fragment (`#auth=…`), which is never sent to the server; signing in again is needed after closing the tab.
