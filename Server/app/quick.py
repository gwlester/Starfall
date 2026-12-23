"""Quick games (R44-4): an admin makes public games so that visitors find games to join.

The admin's browser picks each game's number of players (2 to 8) and its map (a built-in map, an approved creator
map, or one it generates), and sends the list; the server makes the games through `create_game`, as the system
user "starfall" (display name "Starfall"), who does not play and cannot sign in. Every seat is open. A quick game
starts by itself when its last seat is taken; one that has waited QUICK_FILL_DAYS with at least 2 players starts
with AI in the empty seats (checked by `daily`). Those with fewer go after 30 days like any lobby.
"""
from __future__ import annotations

import time

SYSTEM_USER = "starfall"
QUICK_MAX = 10
QUICK_PLAYERS = (2, 8)
QUICK_FILL_DAYS = 7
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

    def _quick_full(self, gid: str) -> None:
        """After a join: a quick game whose last seat is now taken starts."""
        rec = self.store.get_game(gid)
        m = rec["meta"] if rec else {}
        if m.get("quick") and m.get("status") == "lobby" and all(s.get("user") or s["kind"] == "ai" for s in m["seats"]):
            self.start(self.system_user(), gid)

    def quick_fill(self, now: float | None = None) -> list[str]:
        """Quick games that waited QUICK_FILL_DAYS with at least 2 players start, AI in the empty seats."""
        now = time.time() if now is None else now
        started = []
        for rec in self.store.list_games():
            m = rec["meta"]
            if (m.get("quick") and m["status"] == "lobby" and m["created"] < now - QUICK_FILL_DAYS * 86400
                    and sum(1 for s in m["seats"] if s.get("user")) >= 2):
                if self.start(self.system_user(), rec["id"], "ai")[1].get("ok"):
                    started.append(rec["id"])
        return started
