"""Who is on the site while waiting for a real-time game (asked 2026-12-24).

A real-time game starts the moment its last seat is taken, and then a turn passes every few minutes. So whoever is not
there at that moment loses their seat, and the game waits for someone else. Only players who wait in such a game are
followed: their page says so every half minute (`POST /api/here`, Client lib/components/Waiting.svelte), and stops when
they have not touched Sun Barons for 30 minutes. Only the last time is kept, for a day at most.

Mixed into Service: needs self.store, self.log, self._pid_of, self._notify.
"""
from __future__ import annotations

import time

HERE_SECONDS = 150                   # browsers slow a page in the background down to one call a minute
JUST_STARTED = 600


class Presence:
    def _is_here(self, name: str, now: float) -> bool:
        return now - (self.store.last_here(name) or 0) <= HERE_SECONDS

    def _here_count(self, m: dict, now: float) -> int:
        return sum(1 for s in m["seats"] if s.get("user") and self._is_here(s["user"], now))

    def here(self, u):
        """A page of this player is open. Tells which real-time games they wait in, and which have just started."""
        if not u:
            return 401, {"error": "sign in first"}
        now, waiting, started = time.time(), [], []
        for rec in self.store.list_games():
            m = rec["meta"]
            if not m["settings"].get("deadline_minutes") or not self._pid_of(m, u["name"]):
                continue
            if m["status"] == "lobby":
                waiting.append((rec["id"], m))
            elif m["status"] == "running" and m.get("turn", 1) in (None, 1) and (m.get("started") or 0) > now - JUST_STARTED:
                started.append({"id": rec["id"], "name": m["name"]})
        if waiting:
            self.store.note_here(u["name"], now)
        return 200, {"started": started, "waiting": [
            {"id": gid, "name": m["name"], "seats": len(m["seats"]), "taken": sum(1 for s in m["seats"] if s.get("user") or s["kind"] == "ai"),
             "auto": bool(m.get("auto_start") or m.get("quick"))} for gid, m in waiting]}

    def _give_up_away_seats(self, m: dict, joining: str) -> list[str]:
        """The last seat of a real-time game that starts by itself is being taken: free the seats of those not here."""
        if not (m["settings"].get("deadline_minutes") and self._full_and_auto(m)):
            return []
        now, away = time.time(), []
        for s in m["seats"]:
            if s.get("user") and s["user"] != joining and not self._is_here(s["user"], now):
                away.append(s["user"])
                self._free_seat(m, s)
        return away

    def _tell_away(self, gid: str, m: dict, away: list[str]) -> None:
        for name in away:
            self._notify(name, "seat_given_up", gid, f"You lost your seat in {m['name']}: its last seat was taken while you were not on the site, "
                         "and a real-time game needs everyone there. You can join again if a seat is free.")
        if away:
            self.log("seats_given_up", game=gid, users=away)

    @staticmethod
    def _free_seat(m: dict, s: dict) -> None:
        s["user"] = None
        s["race"] = s["human_name"] = s["human_color"] = None
        if m.get("side_choice") == "pick" and s["kind"] != "ai":
            s["entry"] = None
