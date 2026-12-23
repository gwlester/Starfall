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

import random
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
        return self._make_quick(games, time_limit, by=u["name"])

    def _make_quick(self, games, time_limit: str | None, by: str):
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
        self.log("quick_games", by=by, made=made, errors=len(errors))
        return 200, {"ok": not errors, "made": made, "at": at, "errors": errors}

    # -- topping up (ToDo 6): keep at least `threshold` open games for visitors -------------------------------
    def quick_settings(self) -> dict:
        return {"threshold": int(self.store.get_setting("quick_threshold", 0) or 0),
                "realtime_share": float(self.store.get_setting("quick_realtime_share", 0) or 0)}

    def admin_quick_settings(self, u, body: dict | None = None):
        """GET (body None) or set: the open-game threshold (0: off) and the share of real-time games it makes."""
        from .service import has
        if not has(u, "admin"):
            return 403, {"error": "admin only"}
        if body is not None:
            try:
                th, share = int(body.get("threshold", 0)), float(body.get("realtime_share", 0))
            except (TypeError, ValueError):
                return 200, {"ok": False, "errors": ["numbers, please"]}
            if not (0 <= th <= QUICK_MAX and 0 <= share <= 1):
                return 200, {"ok": False, "errors": [f"threshold 0 to {QUICK_MAX}; real-time share 0 to 1"]}
            self.store.put_setting("quick_threshold", th)
            self.store.put_setting("quick_realtime_share", share)
            self.log("quick_settings", by=u["name"], threshold=th, realtime_share=share)
        return 200, {"ok": True} | self.quick_settings()

    def open_game_count(self, now: float | None = None) -> int:
        now = now or time.time()
        return sum(1 for r in self.store.list_games()
                   if r["meta"]["status"] == "lobby" and r["meta"]["visibility"] == "public"
                   and not self._expired_lobby(r["meta"], now)
                   and any(s["kind"] == "open" and not s.get("user") for s in r["meta"]["seats"]))

    def top_up_quick(self, rnd: random.Random | None = None) -> list[str]:
        """Called when a game starts or is deleted (the moments the open count can drop): makes quick games on
        built-in maps until there are `threshold` open games again."""
        cfg = self.quick_settings()
        missing = cfg["threshold"] - self.open_game_count() if cfg["threshold"] else 0
        if missing <= 0:
            return []
        rnd = rnd or random.Random()
        made = []
        for _ in range(missing):
            n = rnd.randint(*QUICK_PLAYERS)
            fit = [m for m in self._builtin_maps() if m["max_players"] >= n]
            limit = "m5" if rnd.random() < cfg["realtime_share"] else "d3"
            out = self._make_quick([{"players": n, "map_id": rnd.choice(fit)["id"] if fit else "original"}], limit,
                                   by="top-up")[1]
            made += out.get("made", [])
        return made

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
