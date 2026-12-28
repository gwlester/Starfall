"""Storage behind one small interface (ToDo R26-1).

The tables follow the planned DynamoDB layout: users, sessions, games (lobby data, the engine state, the orders waiting
for the turn and each player's history), feedback, notices (one user's announcements), system notices (the admin's,
for everyone), star maps and chat (one game's messages and events; kept apart from the game so a comment never collides with a
turn being saved). `SqliteStorage` is the local version; a DynamoDB version with
the same methods comes at the stable gate.

Every record is a plain dict. Games carry a `version` number: `put_game` with `expect_version` fails if someone else
saved the game in between (optimistic locking, as DynamoDB will do it).
"""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path


class ConflictError(RuntimeError):
    pass


class Storage:
    """The interface. All methods take and return plain dicts (or lists of them)."""

    # users
    def get_user(self, name: str) -> dict | None: raise NotImplementedError
    def put_user(self, user: dict) -> None: raise NotImplementedError
    def list_users(self) -> list[dict]: raise NotImplementedError
    def count_users(self) -> int: raise NotImplementedError
    def delete_user(self, name: str) -> None: raise NotImplementedError
    # a bought subscription (AWS only: the billing Lambda writes it, the server reads and deletes it), by Cognito sub
    def get_subscription(self, sub: str) -> dict | None: return None
    def delete_subscription(self, sub: str) -> None: pass
    # when a player waiting for a real-time game was last on the site
    def note_here(self, user: str, now: float) -> None: raise NotImplementedError
    def last_here(self, user: str) -> float | None: raise NotImplementedError
    # sessions
    def get_session(self, token: str) -> dict | None: raise NotImplementedError
    def put_session(self, s: dict) -> None: raise NotImplementedError
    def delete_session(self, token: str) -> None: raise NotImplementedError
    def delete_sessions_of(self, user: str) -> None: raise NotImplementedError
    def delete_expired_sessions(self, now: float) -> int: raise NotImplementedError
    def session_users(self, now: float) -> set[str]: raise NotImplementedError       # users with a live session
    # games
    def get_game(self, gid: str) -> dict | None: raise NotImplementedError
    def put_game(self, g: dict, expect_version: int | None = None) -> None: raise NotImplementedError
    def list_games(self) -> list[dict]: raise NotImplementedError
    def delete_game(self, gid: str) -> None: raise NotImplementedError
    # a game's record as it was before the game engine took it over, for going back to the server before (`until`: Unix seconds)
    def keep_old_game(self, rec: dict, until: float) -> None: raise NotImplementedError
    def old_game(self, gid: str) -> dict | None: raise NotImplementedError
    # feedback
    def add_feedback(self, f: dict) -> int: raise NotImplementedError
    def list_feedback(self) -> list[dict]: raise NotImplementedError
    def set_feedback_done(self, fid: int, done: bool) -> bool: raise NotImplementedError
    def put_feedback(self, f: dict) -> None: raise NotImplementedError
    # how a player did in a game (records.py)
    def put_result(self, user: str, gid: str, r: dict) -> None: raise NotImplementedError
    def list_results(self, user: str) -> list[dict]: raise NotImplementedError
    def delete_result(self, user: str, gid: str) -> None: raise NotImplementedError
    # settings a creator keeps under a name (templates.py)
    def put_template(self, user: str, key: str, t: dict) -> None: raise NotImplementedError
    def list_templates(self, user: str) -> list[dict]: raise NotImplementedError
    def delete_template(self, user: str, key: str) -> None: raise NotImplementedError
    # notices (one user's announcements)
    def add_notice(self, n: dict) -> int: raise NotImplementedError
    def list_notices(self, user: str) -> list[dict]: raise NotImplementedError
    def delete_notice(self, nid: int) -> None: raise NotImplementedError
    # messages from the admins to one user (the admins' record; the user gets a notice)
    def add_message(self, m: dict) -> int: raise NotImplementedError
    def list_messages(self) -> list[dict]: raise NotImplementedError
    def put_message(self, m: dict) -> None: raise NotImplementedError
    def delete_message(self, mid: int) -> None: raise NotImplementedError
    # system notices (for everyone)
    def add_system_notice(self, n: dict) -> int: raise NotImplementedError
    def list_system_notices(self) -> list[dict]: raise NotImplementedError
    def delete_system_notice(self, nid: int) -> None: raise NotImplementedError
    # star maps (a creator's own; the built-in ones are files)
    def get_map(self, mid: str) -> dict | None: raise NotImplementedError
    def put_map(self, rec: dict) -> None: raise NotImplementedError
    def list_maps(self) -> list[dict]: raise NotImplementedError        # without the map itself
    def delete_map(self, mid: str) -> None: raise NotImplementedError
    # themes (a creator's own looks; the built-in ones are in the client)
    def get_theme(self, tid: str) -> dict | None: raise NotImplementedError
    def put_theme(self, rec: dict) -> None: raise NotImplementedError
    def list_themes(self) -> list[dict]: raise NotImplementedError    # without the theme itself
    def delete_theme(self, tid: str) -> None: raise NotImplementedError
    # chat
    def add_chat(self, gid: str, msg: dict) -> int: raise NotImplementedError
    def list_chat(self, gid: str) -> list[dict]: raise NotImplementedError
    def put_chat(self, msg: dict) -> None: raise NotImplementedError
    def delete_chat_of(self, gid: str) -> None: raise NotImplementedError
    # settings (admin choices kept in the database)
    def get_setting(self, key: str, default=None): raise NotImplementedError
    def put_setting(self, key: str, value) -> None: raise NotImplementedError


_SCHEMA = """
CREATE TABLE IF NOT EXISTS users    (name TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, user TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS games    (id TEXT PRIMARY KEY, version INTEGER NOT NULL, meta TEXT NOT NULL, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS feedback (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS notices  (id INTEGER PRIMARY KEY AUTOINCREMENT, user TEXT NOT NULL, data TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS notices_user ON notices (user);
CREATE TABLE IF NOT EXISTS system_notices (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chat     (id INTEGER PRIMARY KEY AUTOINCREMENT, game TEXT NOT NULL, data TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS chat_game ON chat (game, id);
CREATE TABLE IF NOT EXISTS maps     (id TEXT PRIMARY KEY, meta TEXT NOT NULL, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS themes   (id TEXT PRIMARY KEY, meta TEXT NOT NULL, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS results  (user TEXT NOT NULL, game TEXT NOT NULL, data TEXT NOT NULL, PRIMARY KEY (user, game));
CREATE TABLE IF NOT EXISTS templates (user TEXT NOT NULL, key TEXT NOT NULL, data TEXT NOT NULL, PRIMARY KEY (user, key));
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class SqliteStorage(Storage):
    """One SQLite file (or ":memory:" for tests). A game row keeps its lobby data (`meta`) apart from the large
    engine state and history (`body`), so the lobby list does not read every game's state."""

    def __init__(self, path: str | Path):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(_SCHEMA)
        self.lock = threading.Lock()
        self._here: dict[str, float] = {}                # one process: no need to write it down

    def note_here(self, user, now):
        self._here[user] = now

    def last_here(self, user):
        return self._here.get(user)

    def _one(self, sql, args):
        with self.lock:
            row = self.db.execute(sql, args).fetchone()
        return row

    def _all(self, sql, args=()):
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def _exec(self, sql, args=()):
        with self.lock:
            return self.db.execute(sql, args)

    # users
    def get_user(self, name):
        r = self._one("SELECT data FROM users WHERE name = ?", (name.lower(),))
        return json.loads(r[0]) if r else None

    def put_user(self, user):
        self._exec("INSERT OR REPLACE INTO users (name, data) VALUES (?, ?)", (user["name"].lower(), json.dumps(user)))

    def list_users(self):
        return [json.loads(r[0]) for r in self._all("SELECT data FROM users ORDER BY name")]

    def count_users(self):
        return self._one("SELECT COUNT(*) FROM users", ())[0]

    def delete_user(self, name):
        self._exec("DELETE FROM users WHERE name = ?", (name.lower(),))

    # sessions
    def get_session(self, token):
        r = self._one("SELECT data FROM sessions WHERE token = ?", (token,))
        return json.loads(r[0]) if r else None

    def put_session(self, s):
        self._exec("INSERT OR REPLACE INTO sessions (token, user, data) VALUES (?, ?, ?)",
                   (s["token"], s["user"].lower(), json.dumps(s)))

    def delete_session(self, token):
        self._exec("DELETE FROM sessions WHERE token = ?", (token,))

    def delete_sessions_of(self, user):
        self._exec("DELETE FROM sessions WHERE user = ?", (user.lower(),))

    def delete_expired_sessions(self, now):
        gone = [r[0] for r in self._all("SELECT token, data FROM sessions")
                if min(json.loads(r[1])["expires"], json.loads(r[1]).get("max", 1e18)) < now]
        for t in gone:
            self.delete_session(t)
        return len(gone)

    def session_users(self, now):
        out = set()
        for user, data in self._all("SELECT user, data FROM sessions"):
            d = json.loads(data)
            if min(d["expires"], d.get("max", 1e18)) >= now:
                out.add(user)
        return out

    # games
    def get_game(self, gid):
        r = self._one("SELECT version, meta, body FROM games WHERE id = ?", (gid,))
        if not r:
            return None
        return {"id": gid, "version": r[0], "meta": json.loads(r[1]), "body": json.loads(r[2])}

    def put_game(self, g, expect_version=None):
        meta, body = json.dumps(g["meta"]), json.dumps(g["body"])
        with self.lock:
            cur = self.db.execute("SELECT version FROM games WHERE id = ?", (g["id"],)).fetchone()
            have = cur[0] if cur else None
            if expect_version is not None and have != expect_version:
                raise ConflictError(f"game {g['id']} changed (version {have}, expected {expect_version})")
            new = (have or 0) + 1
            self.db.execute("INSERT OR REPLACE INTO games (id, version, meta, body) VALUES (?, ?, ?, ?)",
                            (g["id"], new, meta, body))
        g["version"] = new

    def list_games(self):
        return [{"id": r[0], "version": r[1], "meta": json.loads(r[2])}
                for r in self._all("SELECT id, version, meta FROM games ORDER BY id")]

    def delete_game(self, gid):
        self._exec("DELETE FROM games WHERE id = ?", (gid,))
        self._exec("DELETE FROM settings WHERE key = ?", (f"oldgame#{gid}",))

    def keep_old_game(self, rec, until):
        self.put_setting(f"oldgame#{rec['id']}", {"until": until, "rec": rec})

    def old_game(self, gid):
        return (self.get_setting(f"oldgame#{gid}") or {}).get("rec")

    # feedback
    def add_feedback(self, f):
        with self.lock:
            cur = self.db.execute("INSERT INTO feedback (data) VALUES (?)", (json.dumps(f),))
            return cur.lastrowid

    def list_feedback(self):
        return [dict(json.loads(r[1]), id=r[0]) for r in self._all("SELECT id, data FROM feedback ORDER BY id DESC")]

    def put_feedback(self, f):
        d = {k: v for k, v in f.items() if k != "id"}
        self._exec("UPDATE feedback SET data = ? WHERE id = ?", (json.dumps(d), f["id"]))

    def set_feedback_done(self, fid, done):
        r = self._one("SELECT data FROM feedback WHERE id = ?", (fid,))
        if not r:
            return False
        d = json.loads(r[0])
        d["done"] = bool(done)
        self._exec("UPDATE feedback SET data = ? WHERE id = ?", (json.dumps(d), fid))
        return True

    # how a player did in a game
    def put_result(self, user, gid, r):
        self._exec("INSERT OR REPLACE INTO results (user, game, data) VALUES (?, ?, ?)", (user, gid, json.dumps(r)))

    def list_results(self, user):
        return [json.loads(r[0]) for r in self._all("SELECT data FROM results WHERE user = ? ORDER BY game", (user,))]

    def delete_result(self, user, gid):
        self._exec("DELETE FROM results WHERE user = ? AND game = ?", (user, gid))

    # settings kept under a name
    def put_template(self, user, key, t):
        self._exec("INSERT OR REPLACE INTO templates (user, key, data) VALUES (?, ?, ?)", (user, key, json.dumps(t)))

    def list_templates(self, user):
        return [json.loads(r[0]) for r in self._all("SELECT data FROM templates WHERE user = ? ORDER BY key", (user,))]

    def delete_template(self, user, key):
        self._exec("DELETE FROM templates WHERE user = ? AND key = ?", (user, key))

    # notices
    def _insert(self, sql, args):
        with self.lock:
            return self.db.execute(sql, args).lastrowid

    def add_notice(self, n):
        return self._insert("INSERT INTO notices (user, data) VALUES (?, ?)", (n["user"].lower(), json.dumps(n)))

    def list_notices(self, user):
        return [dict(json.loads(r[1]), id=r[0])
                for r in self._all("SELECT id, data FROM notices WHERE user = ? ORDER BY id DESC", (user.lower(),))]

    def delete_notice(self, nid):
        self._exec("DELETE FROM notices WHERE id = ?", (nid,))

    def add_message(self, m):
        return self._insert("INSERT INTO messages (data) VALUES (?)", (json.dumps(m),))

    def list_messages(self):
        return [dict(json.loads(r[1]), id=r[0]) for r in self._all("SELECT id, data FROM messages ORDER BY id DESC")]

    def put_message(self, m):
        self._exec("UPDATE messages SET data = ? WHERE id = ?", (json.dumps({k: v for k, v in m.items() if k != "id"}), m["id"]))

    def delete_message(self, mid):
        self._exec("DELETE FROM messages WHERE id = ?", (mid,))

    def add_system_notice(self, n):
        return self._insert("INSERT INTO system_notices (data) VALUES (?)", (json.dumps(n),))

    def list_system_notices(self):
        return [dict(json.loads(r[1]), id=r[0]) for r in self._all("SELECT id, data FROM system_notices ORDER BY id DESC")]

    def delete_system_notice(self, nid):
        self._exec("DELETE FROM system_notices WHERE id = ?", (nid,))

    # star maps: `meta` is the summary (owner, status, name ...), `body` the map
    def get_map(self, mid):
        r = self._one("SELECT meta, body FROM maps WHERE id = ?", (mid,))
        return dict(json.loads(r[0]), id=mid, map=json.loads(r[1])) if r else None

    def put_map(self, rec):
        meta = {k: v for k, v in rec.items() if k not in ("id", "map")}
        self._exec("INSERT OR REPLACE INTO maps (id, meta, body) VALUES (?, ?, ?)",
                   (rec["id"], json.dumps(meta), json.dumps(rec["map"])))

    def list_maps(self):
        return [dict(json.loads(r[1]), id=r[0]) for r in self._all("SELECT id, meta FROM maps ORDER BY id")]

    def delete_map(self, mid):
        self._exec("DELETE FROM maps WHERE id = ?", (mid,))

    # themes: `meta` is the summary (owner, status, name ...), `body` the cleaned theme
    def get_theme(self, tid):
        r = self._one("SELECT meta, body FROM themes WHERE id = ?", (tid,))
        return dict(json.loads(r[0]), id=tid, theme=json.loads(r[1])) if r else None

    def put_theme(self, rec):
        meta = {k: v for k, v in rec.items() if k not in ("id", "theme")}
        self._exec("INSERT OR REPLACE INTO themes (id, meta, body) VALUES (?, ?, ?)",
                   (rec["id"], json.dumps(meta), json.dumps(rec["theme"])))

    def list_themes(self):
        return [dict(json.loads(r[1]), id=r[0]) for r in self._all("SELECT id, meta FROM themes ORDER BY id")]

    def delete_theme(self, tid):
        self._exec("DELETE FROM themes WHERE id = ?", (tid,))

    # chat
    def add_chat(self, gid, msg):
        return self._insert("INSERT INTO chat (game, data) VALUES (?, ?)", (gid, json.dumps(dict(msg, game=gid))))

    def list_chat(self, gid):
        return [dict(json.loads(r[1]), id=r[0])
                for r in self._all("SELECT id, data FROM chat WHERE game = ? ORDER BY id", (gid,))]

    def put_chat(self, msg):
        d = {k: v for k, v in msg.items() if k != "id"}
        self._exec("UPDATE chat SET data = ? WHERE id = ?", (json.dumps(d), msg["id"]))

    def delete_chat_of(self, gid):
        self._exec("DELETE FROM chat WHERE game = ?", (gid,))

    # settings
    def get_setting(self, key, default=None):
        r = self._one("SELECT value FROM settings WHERE key = ?", (key,))
        return json.loads(r[0]) if r else default

    def put_setting(self, key, value):
        self._exec("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, json.dumps(value)))
