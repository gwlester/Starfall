"""How a player has done: one small record for each game they finished or left, kept after the game itself is deleted.

Each is written under the player and the game, so writing it twice changes nothing, and nothing has to be counted up under a lock. A player who
is let back in loses the record of having left. Lessons do not count, nor a game that is deleted before its end or that an admin ends.

Record: {game, kind ("people": two or more people began it, "solo"), how (won, lost, resigned, kicked), turn, time} and, for a game played to
its end, points, place (1: won) and of (how many empires).

Mixed into Service: needs self.store.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from board import identity
from board.settings import AI_LEVELS

from .accounts import FORMER

LEFT = ("resigned", "kicked")
AIS = ":ai"                         # the computer players' records are kept under this (no user can be called that), one for each game
TESTS = Path(__file__).with_name("ai_tests.json")      # how they did in games played for this (Plugin/tools/ai_record.py)
COUNTED = ("games", "won", "points", "place", "of")


def totals(records: list[dict]) -> dict:
    """{people, solo}: games, won, lost (with those left), resigned, kicked, points, and the averages over the games played to the end."""
    out = {}
    for kind in ("people", "solo"):
        mine = [r for r in records if r["kind"] == kind]
        done = [r for r in mine if r["how"] not in LEFT]
        n = {how: sum(r["how"] == how for r in mine) for how in ("won", *LEFT)}
        mean = lambda k: round(sum(r[k] for r in done) / len(done), 1) if done else None                                                         # noqa: E731
        out[kind] = {"games": len(mine), "lost": len(mine) - n["won"], **n, "finished": len(done), "points": sum(r["points"] for r in done),
                     "average_points": mean("points"), "average_place": mean("place"), "average_empires": mean("of")}
    return out


class Records:
    def _keep_records(self, rec: dict, events: list[dict]) -> None:
        """Called with what has happened in a game, before the game's own record is saved: if that fails, it is told again."""
        m, gid = rec["meta"], rec["id"]
        if m.get("tutorial"):
            return
        users = {f"p{i + 1}": s["user"] for i, s in enumerate(m["seats"]) if s.get("user")}
        kind = "people" if len(users) > 1 else "solo"
        for e in events:
            t, who = e.get("type"), users.get(e.get("player"))
            if t == "player_left" and who not in (None, FORMER):
                self.store.put_result(who, gid, {"game": gid, "kind": kind, "how": "kicked" if e.get("how") == "kicked" else "resigned", "turn": e.get("turn"), "time": time.time()})
            elif t == "player_back" and who not in (None, FORMER):
                self.store.delete_result(who, gid)
            elif t == "game_over" and e.get("reason") != "admin":
                self._keep_ai_records(rec, e)
                seats = rec["body"]["table"]["seats"]
                for r in e.get("standings") or []:
                    who = users.get(r["player"])
                    if who in (None, FORMER) or seats[r["player"]]["left"]:
                        continue
                    won = r["player"] in (e.get("winners") or [])
                    self.store.put_result(who, gid, {"game": gid, "kind": kind, "how": "won" if won else "lost", "turn": e.get("turn"), "time": time.time(),
                                                     "points": r["points"], "place": 1 if won else r["place"], "of": len(m["seats"])})

    def _keep_ai_records(self, rec: dict, e: dict) -> None:
        """At the end of a game: what each computer player that was one from the beginning did, by its level and race."""
        m, seats, rows = rec["meta"], rec["body"]["table"]["seats"], []
        for r in e.get("standings") or []:
            s = seats[r["player"]]
            if s["human"] or not s["ai"]:
                continue
            me = next(x for x in s["seen"] if x.get("me"))
            won = r["player"] in (e.get("winners") or [])
            rows.append({"level": s["ai"], "race": me.get("race") or "human", "won": won, "points": r["points"], "place": 1 if won else r["place"], "of": len(m["seats"])})
        if rows:
            self.store.put_result(AIS, rec["id"], {"game": rec["id"], "time": time.time(), "rows": rows})

    def admin_ai_record(self, u):
        """For every level and race: what the computer players did in games people played, and in test games."""
        if not u or u.get("disabled") or "admin" not in u.get("roles", []):
            return 403, {"error": "admin only"}
        tests = json.loads(TESTS.read_text()) if TESTS.exists() else {"games": 0, "rows": {}}
        kept, played = self.store.list_results(AIS), {}
        for g in kept:
            for r in g["rows"]:
                t = played.setdefault(f"{r['level']}/{r['race']}", dict.fromkeys(COUNTED, 0))
                for k in COUNTED:
                    t[k] += 1 if k == "games" else r[k]
        races = {k: v["name"] for k, v in identity.races().items()} | {"human": "Human"}
        return 200, {"games": len(kept), "tests": {k: v for k, v in tests.items() if k != "rows"}, "levels": list(AI_LEVELS), "races": [{"id": k, "name": v} for k, v in races.items()],
                     "rows": [{"level": lv, "race": k, "played": played.get(f"{lv}/{k}"), "tests": tests["rows"].get(f"{lv}/{k}")} for lv in AI_LEVELS for k in races]}

    def _forget_records(self, rec: dict | None) -> None:
        """A game is deleted. One that was still going on counts for nobody."""
        if rec and rec["meta"]["status"] == "running" and not rec["meta"].get("tutorial"):
            for s in rec["meta"]["seats"]:
                if s.get("user") not in (None, FORMER):
                    self.store.delete_result(s["user"], rec["id"])

    def my_record(self, u):
        if not u:
            return 401, {"error": "sign in first"}
        return 200, totals(self.store.list_results(u["name"]))

    def _seat_records(self, m: dict) -> dict:
        """Before a game starts, everybody sees how those who joined have done in games of several people. Not later: it could tell who is who."""
        return {i: {k: totals(self.store.list_results(s["user"]))["people"][k] for k in ("games", "won", "resigned", "kicked")}
                for i, s in enumerate(m["seats"]) if s.get("user") not in (None, FORMER)}
