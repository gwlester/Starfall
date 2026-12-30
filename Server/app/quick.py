"""Quick games (R44-4): an admin makes public games so that visitors find games to join.

The admin's browser picks each game's number of players (2 to 8) and its map (a built-in map, an approved creator
map, or one it generates), and sends the list; the server makes the games through `create_game`, as the system
user "starfall" (display name "Sun Barons"), who does not play and cannot sign in. Every seat is open. A quick game
starts by itself when its last seat is taken, and only then (decided 2026-12-23); one never filled goes after 30
days like any lobby.

A solo quick game (decided 2026-12-23) has one open seat and N AI seats (`{"ais": N, "ai_level": level}` in place of
`players`), so the one player who joins fills it and it starts at once.
"""
from __future__ import annotations

import random
import time

from board import gamemap
from board.settings import AI_LEVELS

from .engine import EngineError
from .retention import SYSTEM_NAME, SYSTEM_USER

QUICK_MAX = 10
QUICK_PLAYERS = (2, 8)
SOLO_AIS = (1, 11)                       # AIs in a solo quick game; the map's entry points limit it further
KEEP_ROWS, KEEP_EACH = 12, 10                # the admin's list of games to keep open: at most so many kinds, and games of each
QUICK_SETTINGS = {"deadline_days": 3, "missed_turn": "skip", "turns": 44, "scenario": "standard"}


class Quick:
    def system_user(self) -> dict:
        u = self.store.get_user(SYSTEM_USER)
        if not u:
            u = {"name": SYSTEM_USER, "display": SYSTEM_NAME, "email": "", "roles": ["creator"], "system": True,
                 "pw_hash": None, "system_auth": False, "disabled": False, "created": time.time(), "last_seen": None}
            self.store.put_user(u)
        elif u["display"] != SYSTEM_NAME:                  # (the game had another name when this user was made)
            u["display"] = SYSTEM_NAME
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
                settings["map_id"] = str(g.get("map_id") or gamemap.STANDARD)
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

    # -- games kept open for visitors: as many of each kind as the admin's list says ------------------------------
    def quick_settings(self) -> dict:
        """`keep`: [{"players", "time_limit" ("d3", "m5"), "games"}], as set on the Admin page; empty: none are made."""
        return {"keep": self.store.get_setting("quick_keep", []) or []}

    def admin_quick_settings(self, u, body: dict | None = None):
        """GET (body None), or set the list and make the games missing from it."""
        from .service import has
        if not has(u, "admin"):
            return 403, {"error": "admin only"}
        made = 0
        if body is not None:
            rows = body.get("keep")
            if not isinstance(rows, list) or len(rows) > KEEP_ROWS:
                return 200, {"ok": False, "errors": [f"a list of at most {KEEP_ROWS} kinds of game"]}
            keep = []
            for i, r in enumerate(rows):
                try:
                    n, limit, games = int(r["players"]), str(r["time_limit"]), int(r["games"])
                except (KeyError, TypeError, ValueError):
                    return 200, {"ok": False, "errors": [f"row {i + 1}: numbers, please"]}
                err = self._quick_limit(limit)[1]
                if err or not (QUICK_PLAYERS[0] <= n <= QUICK_PLAYERS[1] and 0 <= games <= KEEP_EACH):
                    return 200, {"ok": False, "errors": [f"row {i + 1}: " + (err or f"{QUICK_PLAYERS[0]} to {QUICK_PLAYERS[1]} players, 0 to {KEEP_EACH} games")]}
                if any((k["players"], k["time_limit"]) == (n, limit) for k in keep):
                    return 200, {"ok": False, "errors": [f"row {i + 1}: the same players and turn time as an earlier row"]}
                keep.append({"players": n, "time_limit": limit, "games": games})
            self.store.put_setting("quick_keep", keep)
            self.log("quick_settings", by=u["name"], keep=keep)
            made = self.keep_games_open()["made"]
        return 200, {"ok": True, "made": made} | self.quick_settings()

    def _open_games(self, now: float | None = None) -> list[dict]:
        """The games anyone can still join (their metas): public, not started, with a free seat."""
        now = now or time.time()
        return [r["meta"] for r in self.store.list_games()
                if r["meta"]["status"] == "lobby" and r["meta"]["visibility"] == "public"
                and not self._expired_lobby(r["meta"], now)
                and any(s["kind"] == "open" and not s.get("user") for s in r["meta"]["seats"])]

    def keep_games_open(self, rnd: random.Random | None = None, now: float | None = None) -> dict:
        """Make the quick games missing from the admin's list: when it is saved, when a game starts or is deleted, and
        once a day. A game counts whoever made it, if it
        has that many seats, none of them an AI's, and that time limit. New ones go on the smallest built-in maps that
        seat the players, other maps than the open ones of the same kind where there are enough."""
        keep = self.quick_settings()["keep"]
        if not keep:
            return {"made": 0}
        rnd = rnd or random.Random()
        games, maps, made, errors = self._open_games(now), self._builtin_maps(), [], []
        for row in keep:
            n, limit = row["players"], row["time_limit"]
            t = self._quick_limit(limit)[0]
            have = [m for m in games if len(m["seats"]) == n and not any(s["kind"] == "ai" for s in m["seats"])
                    and all(m["settings"].get(k) == v for k, v in t.items())]
            size = min(m["max_players"] for m in maps if m["max_players"] >= n)
            fit = [m["id"] for m in maps if m["max_players"] == size]
            used = [m["settings"].get("map_id") for m in have]
            for _ in range(row["games"] - len(have)):
                least = min(used.count(i) for i in fit)
                pick = rnd.choice([i for i in fit if used.count(i) == least])
                used.append(pick)
                out = self._make_quick([{"players": n, "map_id": pick}], limit, by="kept open")[1]
                made += out.get("made", [])
                errors += out["errors"]
        if made or errors:
            self.log("games_kept_open", "error" if errors else "info", made=len(made), errors=errors[:3])
        return {"made": len(made)}

    def refill_games(self, **when) -> None:
        """After a game started or was deleted, and in the local server's daily run. That is done and saved: trouble here
        is only logged (the daily run tries again)."""
        try:
            self.keep_games_open(**when)
        except Exception as e:                            # noqa: BLE001
            self.log("refill_failed", "error", error=f"{type(e).__name__}: {e}")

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

    @staticmethod
    def _full_and_auto(m: dict) -> bool:
        return bool(m.get("auto_start") or m.get("quick")) and all(s.get("user") or s["kind"] == "ai" for s in m["seats"])

    def _start_if_full(self, gid: str) -> None:
        """After a join: a game set to start when full (the creator's choice; every quick game) whose last seat is
        now taken starts, as if its creator had pressed Start."""
        rec = self.store.get_game(gid)
        m = rec["meta"] if rec else {}
        if m.get("status") == "lobby" and self._full_and_auto(m):
            who = self.system_user() if m.get("quick") else self.store.get_user(m["creator"])
            if who:
                try:
                    self.start(who, gid)
                except EngineError as e:                  # the seat is taken all the same; whoever looks at the lobby next tries again
                    self.log("auto_start_failed", "error", game=gid, error=str(e))
