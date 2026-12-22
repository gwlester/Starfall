# Local server

## Start

- `./run.sh run`: accounts, lobby, games. Open http://localhost:8080.
- `./run.sh dev`: same, plus test users player1–player3 (picker at the top right) and a started demo game. Anyone on the LAN can act as the test users.
- Add `--https` to either: HTTPS with a self-signed certificate (made once in `Server/local/tls/`). Accept the browser warning once per device.
- Demo seats: `STARFALL_SEATS="player1,ai:cowardly,ai:aggressive" ./run.sh dev`.
- Port: `PORT=8090 ./run.sh run`.

## First sign-in

- First start creates user `$USER` with every role.
- Sign in as that user with your Linux password (checked through PAM).

## Accounts

- Anyone can create an account on the sign-in page. New accounts get `join` only.
- Admin page (link at the top right): role check boxes, "system password" (sign in with this computer's account password through PAM), disable, reset password, feedback list.
- PAM can check only the password of the account the server runs as, unless the server runs as root.

## Files

- Data: `Server/local/data/starfall.db` (SQLite). Delete it to start over.
- Log: `Server/local/logs/server.log` (JSON lines, emptied at each start).
- Turn deadlines are checked every minute.

## Sessions

- A session ends after 15 minutes without activity (`STARFALL_SESSION_MINUTES` changes it), and always 12 hours after sign-in. Each action pushes the end back; the game page's automatic check for a new turn does not. Then the sign-in page shows a note, and after signing in the lobby lists your games and the open games.
- No cookies. Sign-in returns a token; pages send it as `Authorization: Bearer <token>` (`Client/viewer/session.js`).
- The token is kept in the browser's local storage. If site storage is blocked as well, it travels between pages in the URL fragment (`#auth=…`), which is never sent to the server; signing in again is needed after closing the tab.
