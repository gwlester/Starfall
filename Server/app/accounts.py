"""Deleting accounts (R44-7): a player's own "Delete my account", and accounts with no sign-in for INACTIVE_DAYS.

Deleting a user removes the user, their sessions, notices, private maps and themes, lesson games and the
unstarted games they created (the others seated there are told). In a game that has not started their seat is
freed; in a running game the seat is handled like a kicked player (the game's own rule). In running and finished
games, chat and feedback their name becomes FORMER ("former player"); public maps and themes stay, credited to
FORMER. Not deleted for being inactive: admins, the system user and the first user (guests have their own rule).
"""
from __future__ import annotations

import time

from . import auth, retention

FORMER = "former-player"
FORMER_DISPLAY = "former player"
from .retention import INACTIVE_DAYS  # noqa: E402  (about 6 months)


class Accounts:
    def delete_account(self, u, password: str):
        """The player's own: they type their password (a system-password user their computer password)."""
        if not u or u.get("guest"):
            return 403, {"error": "sign in first"}
        if u.get("system"):
            return 403, {"error": "the system user cannot be deleted"}
        if self.cloud:                                   # no password here: Cognito checked it, so it must be recent
            if time.time() - self.auth_times.get(u["name"], 0) > 15 * 60:
                return 200, {"ok": False, "reauth": True,
                             "errors": ["for safety, sign in again (within 15 minutes) before deleting your account"]}
            self.cloud.cognito.delete_user(u.get("cognito_user") or u["name"])
            self.delete_user(u["name"], "own request")
            return 200, {"ok": True}
        ok = (auth.system_password_ok(u["name"], password or "") if u.get("system_auth")
              else auth.check_password(password or "", u.get("pw_hash")))
        if not ok:
            return 200, {"ok": False, "errors": ["the password is wrong"]}
        self.delete_user(u["name"], "own request")
        return 200, {"ok": True}

    def _keeps_account(self, u: dict) -> bool:
        return retention.keeps_account(u)

    def delete_inactive(self, now: float | None = None) -> list[str]:
        now = time.time() if now is None else now
        old = now - INACTIVE_DAYS * 86400
        gone = [u["name"] for u in self.store.list_users()
                if not self._keeps_account(u) and (u.get("last_seen") or u.get("created") or now) < old]
        for name in gone:
            self.delete_user(name, "inactive")
        return gone

    def delete_user(self, name: str, why: str) -> None:
        name = name.lower()
        with self.lock:
            for rec in self.store.list_games():
                self._forget_in_game(rec, name)
            for n in self.store.list_notices(name):
                self.store.delete_notice(n["id"])
            self._forget_messages(name, FORMER)
            for r in self.store.list_results(name):
                self.store.delete_result(name, r["game"])
            for t in self.store.list_templates(name):
                self.store.delete_template(name, t["name"].lower())
            for r in self.store.list_maps():
                if r.get("owner") == name:
                    if r["status"] == "public":
                        full = self.store.get_map(r["id"])
                        full["owner"], full["author"] = None, FORMER_DISPLAY
                        full["map"]["author"] = FORMER_DISPLAY
                        self.store.put_map(full)
                    else:
                        self.store.delete_map(r["id"])
            for r in self.store.list_themes():
                if r.get("owner") == name:
                    if r["status"] == "public":
                        full = self.store.get_theme(r["id"])
                        full["owner"], full["author"] = None, FORMER_DISPLAY
                        full["theme"]["author"] = FORMER_DISPLAY
                        self.store.put_theme(full)
                    else:
                        self.store.delete_theme(r["id"])
            for f in self.store.list_feedback():
                if f.get("user") == name:
                    self.store.put_feedback(f | {"user": FORMER})
            self.store.delete_sessions_of(name)
            u = self.store.get_user(name)
            if u and u.get("sub"):
                self.store.delete_subscription(u["sub"])
            self.store.delete_user(name)
        self.log("account_deleted", user=name, why=why)

    def _forget_in_game(self, rec: dict, name: str) -> None:
        m, gid = rec["meta"], rec["id"]
        seated = any(s.get("user") == name or s.get("invite") == name for s in m["seats"]) or name in m.get("invited", [])
        if m.get("creator") != name and not seated:
            return
        rec = self.store.get_game(gid)                   # the list has no game body
        m = rec["meta"]
        if m.get("tutorial") or (m["status"] == "lobby" and m.get("creator") == name):
            for s in m["seats"]:
                if s.get("user") and s["user"] != name:
                    self._notify(s["user"], "game_deleted", None, f"The game '{m['name']}' was deleted: its creator's account was closed.")
            self._drop(gid, m["status"] != "lobby")
            return
        if m["status"] == "lobby":
            for s in m["seats"]:
                if s.get("user") == name:
                    s.update(user=None, race=None, human_name=None, human_color=None, entry=None)
                if s.get("invite") == name:
                    s.update(kind="open", invite=None)
            m["invited"] = [x for x in m.get("invited", []) if x != name]
            for s in m.get("asked", []):
                if s.get("invite") == name:
                    s["invite"] = FORMER
            self.store.put_game(rec)
            return
        def change(rec):
            m = rec["meta"]
            for s in m["seats"]:
                for k in ("user", "invite"):
                    if s.get(k) == name:
                        s[k] = FORMER
            m["invited"] = [x for x in m.get("invited", []) if x != name]
            for s in m.get("asked", []):
                if s.get("invite") == name:
                    s["invite"] = FORMER
            if m.get("creator") == name:
                m["creator"] = FORMER
        pid = self._pid_of(m, name)
        if pid and m["status"] == "running" and not self._game(gid)["body"]["table"]["seats"][pid]["left"]:
            self._leaves(gid, pid, "resigned", change)       # closing the account gives the game up
        else:
            self._update(gid, change)
        for x in self.store.list_chat(gid):
            if x.get("user") == name:
                self.store.put_chat(x | {"user": FORMER})
