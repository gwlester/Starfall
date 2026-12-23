"""Guests: someone who has not registered may try the tutorial.

A guest is a user with no password and no roles, named guest-<hex>. The browser keeps the guest's session, which
lasts until the guest has done nothing for auth.GUEST_DAYS days; then cleaning up deletes the guest and their
lesson games. A guest may do only what the tutorial needs (GUEST_GET, GUEST_POST, their own lesson games). If the
guest registers from the same browser, the new account takes over the lessons.
"""
from __future__ import annotations

import re
import secrets
import time

from . import auth

GUESTS_PER_HOUR = 5             # from one address
GUEST_GET = {"/api/me", "/api/games", "/api/tutorials", "/api/notices", "/api/dev/users"}
GUEST_POST = {"/api/tutorial", "/api/notices/dismiss"}
GUEST_GAME_RE = re.compile(r"^/api/g/([A-Za-z0-9_-]+)/([a-z_]+)$")
GUEST_GAME_DENY = {"chat_post", "chat_delete", "chat_mute", "feedback"}


def is_guest(u: dict | None) -> bool:
    return bool(u) and bool(u.get("guest"))


class Guests:
    def _guest_starts(self) -> dict:
        if not hasattr(self, "_guest_log"):
            self._guest_log: dict[str, list[float]] = {}
        return self._guest_log

    def start_guest(self, address: str, now: float | None = None):
        """A new guest and their session. Limited to GUESTS_PER_HOUR from one address."""
        now = time.time() if now is None else now
        with self.lock:
            seen = [t for t in self._guest_starts().get(address, []) if t > now - 3600]
            if len(seen) >= GUESTS_PER_HOUR:
                self._guest_starts()[address] = seen
                return 429, {"ok": False, "errors": ["too many guests from here; try again in an hour, or register"]}
            self._guest_starts()[address] = seen + [now]
            while True:
                name = auth.GUEST_PREFIX + secrets.token_hex(4)
                if not self.store.get_user(name):
                    break
            u = {"name": name, "display": "Guest", "email": "", "roles": [], "guest": True, "pw_hash": None,
                 "system_auth": False, "disabled": False, "created": now, "last_seen": now}
            self.store.put_user(u)
            s = auth.new_session(name, guest=True)
            self.store.put_session(s)
        self.log("guest_started", user=name)
        from .service import public_user
        return 200, {"ok": True, "token": s["token"], "user": public_user(u)}

    @staticmethod
    def guest_may(method: str, path: str) -> bool:
        if method == "GET" and path in GUEST_GET or method == "POST" and path in GUEST_POST:
            return True
        m = GUEST_GAME_RE.match(path)
        return bool(m) and m.group(2) not in GUEST_GAME_DENY            # play() checks the guest has a seat

    def _claim_guest(self, guest: dict, name: str):
        """A guest who registers: their lesson games pass to the new account and the guest goes."""
        name = name.lower()
        for rec in self.store.list_games():
            m = rec["meta"]
            if m.get("creator") != guest["name"]:
                continue
            m["creator"] = name
            for s in m["seats"]:
                if s.get("user") == guest["name"]:
                    s["user"] = s["invite"] = name
            self.runs.pop(rec["id"], None)
            run, _ = self._run(rec["id"])
            for p in run.game.players:
                if p.user_id == guest["name"]:
                    p.user_id = name
                    p.name = name if p.name == guest["name"] else p.name
            rec["body"] = run.to_body()
            self.store.put_game(rec)
            self.runs.pop(rec["id"], None)
        self.store.delete_sessions_of(guest["name"])
        self.store.delete_user(guest["name"])
        self.log("guest_registered", guest=guest["name"], user=name)

    def clean_guests(self, now: float | None = None) -> list[str]:
        """Delete guests whose session has ended (they did nothing for GUEST_DAYS days), and their lesson games."""
        now = time.time() if now is None else now
        gone = []
        with self.lock:
            live = self.store.session_users(now)
            for u in self.store.list_users():
                if u.get("guest") and u["name"] not in live and u.get("created", 0) < now - 60:
                    for rec in self.store.list_games():
                        if rec["meta"].get("creator") == u["name"]:
                            self.store.delete_game(rec["id"])
                            self.runs.pop(rec["id"], None)
                    self.store.delete_sessions_of(u["name"])
                    self.store.delete_user(u["name"])
                    gone.append(u["name"])
        for n in gone:
            self.log("guest_deleted", user=n)
        return gone
