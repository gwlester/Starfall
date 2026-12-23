"""Quick games (R44-4): an admin makes public games so that visitors find games to join.

The admin's browser picks each game's number of players (2 to 8) and its map (a built-in map, an approved creator
map, or one it generates), and sends the list; the server makes the games through `create_game`, as the system
user "starfall" (display name "Starfall"), who does not play and cannot sign in. Every seat is open. A quick game
starts by itself when its last seat is taken, and only then (decided 2026-12-23); one never filled goes after 30
days like any lobby.
"""
from __future__ import annotations

import time

SYSTEM_USER = "starfall"
QUICK_MAX = 10
QUICK_PLAYERS = (2, 8)
QUICK_SETTINGS = {"deadline_days": 3, "missed_turn": "skip", "turns": 44, "scenario": "standard"}


class Quick:
    def system_user(self) -> dict:
        u = self.store.get_user(SYSTEM_USER)
        if not u:
            u = {"name": SYSTEM_USER, "display": "Starfall", "email": "", "roles": ["creator"], "system": True,
                 "pw_hash": None, "system_auth": False, "disabled": False, "created": time.time(), "last_seen": None}
            self.store.put_user(u)
        return u

    def admin_quick_games(self, u, games):
        from .service import has
        if not has(u, "admin"):
            return 403, {"error": "admin only"}
        if not isinstance(games, list) or not 1 <= len(games) <= QUICK_MAX:
            return 200, {"ok": False, "errors": [f"1 to {QUICK_MAX} games at a time"]}
        sysu = self.system_user()
        made, at, errors = [], [], []          # `at`: which of the games asked for each made one is
        for i, g in enumerate(games):
            g = g if isinstance(g, dict) else {}
            n = g.get("players")
            if not (isinstance(n, int) and QUICK_PLAYERS[0] <= n <= QUICK_PLAYERS[1]):
                errors.append(f"game {i + 1}: {QUICK_PLAYERS[0]} to {QUICK_PLAYERS[1]} players")
                continue
            settings = dict(QUICK_SETTINGS)
            if g.get("random_map"):
                settings["random_map"] = g["random_map"]
            else:
                settings["map_id"] = str(g.get("map_id") or "original")
            body = {"name": f"Quick game for {n}", "visibility": "public", "creator_plays": False, "side_choice": "pick",
                    "seats": [{"kind": "open"} for _ in range(n)], "settings": settings}
            st, out = self.create_game(sysu, body, extra_meta={"quick": True})
            if out.get("ok"):
                made.append(out["id"])
                at.append(i)
            else:
                errors += [f"game {i + 1}: {e}" for e in out.get("errors", [out.get("error", "?")])]
        self.log("quick_games", by=u["name"], made=made, errors=len(errors))
        return 200, {"ok": not errors, "made": made, "at": at, "errors": errors}

    def _start_if_full(self, gid: str) -> None:
        """After a join: a game set to start when full (the creator's choice; every quick game) whose last seat is
        now taken starts, as if its creator had pressed Start."""
        rec = self.store.get_game(gid)
        m = rec["meta"] if rec else {}
        if not (m.get("auto_start") or m.get("quick")) or m.get("status") != "lobby":
            return
        if all(s.get("user") or s["kind"] == "ai" for s in m["seats"]):
            who = self.system_user() if m.get("quick") else self.store.get_user(m["creator"])
            if who:
                self.start(who, gid)
