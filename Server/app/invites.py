"""Inviting players: finding them by name, and asking more of them than a game has seats.

A game's `invited` are user names its creator asked. Each is told, sees the game among those they can join, and may take any open seat: the
first to come get them. When the game starts, those who did not get in are told. (A seat of the kind "invite" is something else: it is kept for
one user. They are told as well.)

Mixed into Service: needs self.store, self.lock, self.log, self._notify, self._clear_notices, self.display_of.
"""
from __future__ import annotations

MOST = 30                           # invited to one game
FOUND = 10                          # found by one search
LETTERS = 3                         # to search for at least


def names(m: dict) -> list[str]:
    """Everybody asked to a game, in either way."""
    return list(dict.fromkeys([s["invite"] for s in m["seats"] if s.get("invite")] + m.get("invited", [])))


class Invites:
    def _may_be_invited(self, x: dict | None) -> bool:
        return bool(x) and not x.get("guest") and not x.get("disabled")

    def find_players(self, u, text: str):
        """Users whose user name, or a word of whose display name, begins with `text`; not those who do not want to be found."""
        if not u:
            return 401, {"error": "sign in first"}
        if u.get("disabled") or "creator" not in u.get("roles", []):
            return 403, {"error": "you need the creator role to look for players"}
        text = " ".join(str(text or "").lower().split())
        if len(text) < LETTERS:
            return 200, {"players": [], "more": False}
        found = []
        for x in self.store.list_users():
            shown = " ".join((x.get("display") or x["name"]).lower().split())
            if x["name"] != u["name"] and self._may_be_invited(x) and not x.get("unlisted") and (x["name"].startswith(text) or f" {shown}".find(f" {text}") >= 0):
                found.append({"name": x["name"], "display": x.get("display") or x["name"]})
        found.sort(key=lambda x: (x["display"].lower(), x["name"]))
        return 200, {"players": found[:FOUND], "more": len(found) > FOUND}

    def set_findable(self, u, on: bool):
        u["unlisted"] = not on
        self.store.put_user(u)
        return 200, {"ok": True, "findable": on}

    def _check_invited(self, u, given) -> tuple[list[str], list[str]]:
        """(names, what is wrong)"""
        if not isinstance(given or [], list):
            return [], ["invited players: a list of user names"]
        want = [n for n in dict.fromkeys(str(x).strip().lower() for x in given or []) if n and n != u["name"]]
        if len(want) > MOST:
            return [], [f"at most {MOST} players can be invited to a game"]
        return want, [f"no user called {n!r}" for n in want if not self._may_be_invited(self.store.get_user(n))]

    def _tell_invited(self, gid: str, m: dict, who: list[str]) -> None:
        for n in who:
            if n != m["creator"]:
                self._notify(n, "invited", gid, f"{self.display_of(m['creator'])} invites you to the game '{m['name']}'. " + (
                    "A seat is kept for you." if any(s.get("invite") == n for s in m["seats"]) else "The first to take the open seats get in."), replace=True)

    def _invitations_over(self, gid: str, m: dict, started: bool) -> None:
        """The game has started or is gone: the invitations go, and those who were not in time are told."""
        for n in names(m):
            self._clear_notices(n, gid, "invited")
            if started and n != m["creator"] and not any(s.get("user") == n for s in m["seats"]):
                self._notify(n, "too_late", None, f"'{m['name']}' has started without you: its seats were taken by others or given to computer players.")

    def set_invited(self, u, gid: str, given):
        """The creator changes who is invited, until the game starts. Whoever has a seat keeps it."""
        want, errors = self._check_invited(u, given)
        with self.lock:
            rec = self.store.get_game(gid)
            if not rec:
                return 404, {"error": "no such game"}
            m = rec["meta"]
            if m["creator"] != u["name"]:
                return 403, {"error": "only the creator can invite players"}
            if m["status"] != "lobby":
                errors = ["the game has started"]
            if errors:
                return 200, {"ok": False, "errors": errors}
            before = m.get("invited", [])
            m["invited"] = want
            self.store.put_game(rec, expect_version=rec["version"])
        for n in set(before) - set(want):
            self._clear_notices(n, gid, "invited")
        self._tell_invited(gid, m, [n for n in want if n not in before and not any(s.get("user") == n for s in m["seats"])])
        self.log("invited", game=gid, by=u["name"], players=len(want))
        return 200, {"ok": True}
