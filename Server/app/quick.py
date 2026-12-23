"""Quick games (R44-4): an admin makes public games so that visitors find games to join.

The admin's browser picks each game's number of players (2 to 8) and its map (a built-in map, an approved creator
map, or one it generates), and sends the list; the server makes the games through `create_game`, as the system
user "starfall" (display name "Starfall"), who does not play and cannot sign in. Every seat is open. A quick game
starts by itself when its last seat is taken, and only then (decided 2026-12-23); one never filled goes after 30
days like any lobby.

A solo quick game (decided 2026-12-23) has one open seat and N AI seats (`{"ais": N, "ai_level": level}` in place of
`players`), so the one player who joins fills it and it starts at once.
"""
from __future__ import annotations

import time

from engine.state import AI_LEVELS

SYSTEM_USER = "starfall"
QUICK_MAX = 10
QUICK_PLAYERS = (2, 8)
SOLO_AIS = (1, 11)                       # AIs in a solo quick game; the map's entry points limit it further
QUICK_SETTINGS = {"deadline_days": 3, "missed_turn": "skip", "turns": 44, "scenario": "standard"}


class Quick:
    def system_user(self) -> dict:
        u = self.store.get_user(SYSTEM_USER)
        if not u:
            u = {"name": SYSTEM_USER, "display": "Starfall", "email": "", "roles": ["creator"], "system": True,
                 "pw_hash": None, "system_auth": False, "disabled": False, "created": time.time(), "last_seen": None}
            self.store.put_user(u)
        return u

    def admin_quick_games(self, u, games, time_limit: str | None = None):
        """`time_limit`: "d<days>" (1-30) or "m<minutes>" (1-15, real time); default 3 days."""
        from .service import has
        if not has(u, "admin"):
            return 403, {"error": "admin only"}
        if not isinstance(games, list) or not 1 <= len(games) <= QUICK_MAX:
            return 200, {"ok": False, "errors": [f"1 to {QUICK_MAX} games at a time"]}
        limit, err = self._quick_limit(time_limit)
        if err:
            return 200, {"ok": False, "errors": [err]}
        sysu = self.system_user()
        made, at, errors = [], [], []          # `at`: which of the games asked for each made one is
        for i, g in enumerate(games):
            g = g if isinstance(g, dict) else {}
            ais = g.get("ais")
            if ais is not None:                                 # solo: one open seat and `ais` AI seats
                level = str(g.get("ai_level") or "balanced")
                if not (isinstance(ais, int) and not isinstance(ais, bool) and SOLO_AIS[0] <= ais <= SOLO_AIS[1]):
                    errors.append(f"game {i + 1}: {SOLO_AIS[0]} to {SOLO_AIS[1]} AIs")
                    continue
                if level not in AI_LEVELS + ("random",):
                    errors.append(f"game {i + 1}: unknown AI level {level}")
                    continue
                n = ais + 1
                seats = [{"kind": "open"}] + [{"kind": "ai", "ai_level": level} for _ in range(ais)]
                name = f"Solo {'real-time ' if limit.get('deadline_minutes') else ''}game against {ais} AI{'s' if ais > 1 else ''}"
            else:
                n = g.get("players")
                if not (isinstance(n, int) and QUICK_PLAYERS[0] <= n <= QUICK_PLAYERS[1]):
                    errors.append(f"game {i + 1}: {QUICK_PLAYERS[0]} to {QUICK_PLAYERS[1]} players")
                    continue
                seats = [{"kind": "open"} for _ in range(n)]
                name = f"Quick {'real-time ' if limit.get('deadline_minutes') else ''}game for {n}"
            settings = dict(QUICK_SETTINGS) | limit
            if g.get("random_map"):
                settings["random_map"] = g["random_map"]
            else:
                settings["map_id"] = str(g.get("map_id") or "original")
            body = {"name": name, "visibility": "public", "creator_plays": False, "side_choice": "pick",
                    "seats": seats, "settings": settings}
            st, out = self.create_game(sysu, body, extra_meta={"quick": True} | ({"solo": True} if ais is not None else {}))
            if out.get("ok"):
                made.append(out["id"])
                at.append(i)
            else:
                errors += [f"game {i + 1}: {e}" for e in out.get("errors", [out.get("error", "?")])]
        self.log("quick_games", by=u["name"], made=made, errors=len(errors))
        return 200, {"ok": not errors, "made": made, "at": at, "errors": errors}

    @staticmethod
    def _quick_limit(spec: str | None) -> tuple[dict, str | None]:
        spec = str(spec or "d3")
        try:
            n = int(spec[1:])
        except ValueError:
            n = 0
        if spec[:1] == "d" and 1 <= n <= 30:
            return {"deadline_days": n, "deadline_minutes": None}, None
        if spec[:1] == "m" and 1 <= n <= 15:
            return {"deadline_days": None, "deadline_minutes": n}, None
        return {}, "time limit: 1 to 30 days, or 1 to 15 minutes"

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
