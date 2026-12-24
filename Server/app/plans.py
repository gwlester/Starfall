"""The subscription's rules (ToDo 7): what needs one on AWS. The local server keeps everything free.

Subscribed until the later of two dates (Unix seconds): the user record's `subscribed_until`, which an admin sets by
hand (Admin -> Users), and that of a bought subscription (ToDo 7a), which the billing Lambda writes to an item of its
own (`subscription#<Cognito sub>`). The system user "starfall" (quick games) needs none.

Needs a subscription on AWS:
- real-time games (turns of minutes): every player, the creator included, to create or join one;
- creating more than one game a week (a rolling 7 days from the last counted game; deleted games still count;
  lesson games and the admin's quick games do not count);
- making star maps and themes (save, upload, offer);
- big games: more than BIG_PLAYERS players, or a map of BIG_STARS stars or more;
- more than FREE_AI_SEATS AI seats.
A subscription that ends keeps the player in games already started; only new creates and joins are refused.
"""
from __future__ import annotations

import time

WEEK = 7 * 86400
FREE_AI_SEATS = 3
BIG_PLAYERS = 6
BIG_STARS = 200                       # the 260-star maps; the 170-star ones stay free
NEED = "needs a subscription"


class Plans:
    def subscribed(self, u: dict | None, now: float | None = None) -> bool:
        if not self.cloud or (u and u.get("system")):
            return True
        now = time.time() if now is None else now
        return bool(u) and (self._until(u, self.bought(u)) or 0) > now

    def bought(self, u: dict) -> dict | None:
        """The subscription this player bought: {"until", "state"} (FastSpring's state), else None."""
        return self.store.get_subscription(u["sub"]) if self.cloud and u.get("sub") else None

    @staticmethod
    def _until(u: dict, bought: dict | None) -> float | None:
        return max(u.get("subscribed_until") or 0, bought["until"] if bought else 0) or None

    def billing(self, u: dict) -> dict | None:
        """What the browser needs to sell this player a subscription; None: not on sale (to them). While the sale is
        being tested, with FastSpring's test store, only admins see it."""
        c = self.cloud
        if not c or not c.billing or not u.get("sub"):
            return None
        if c.subscriptions == "live" or (c.subscriptions == "test" and "admin" in u.get("roles", [])):
            return c.billing | {"player": u["sub"]}
        return None

    def next_free_game(self, u: dict, now: float | None = None) -> float | None:
        """When an unsubscribed player may create their next game; None if they may now."""
        if self.subscribed(u, now):
            return None
        return self._next_free(u, time.time() if now is None else now)

    @staticmethod
    def _next_free(u: dict, now: float) -> float | None:
        recent = [t for t in u.get("games_created", []) if t > now - WEEK]
        return max(recent) + WEEK if recent else None

    def plan(self, u: dict) -> dict:
        """For the browser: what this player may do, so it can say so before they try."""
        bought = self.bought(u)
        until, now = self._until(u, bought), time.time()
        sub = not self.cloud or bool(u.get("system")) or (until or 0) > now
        return {"free": not self.cloud, "subscribed": sub, "subscribed_until": until,
                "next_free_game": None if sub else self._next_free(u, now), "free_ai_seats": None if sub else FREE_AI_SEATS,
                "big_players": None if sub else BIG_PLAYERS, "big_stars": None if sub else BIG_STARS,
                "bought": bought["state"] if bought else None, "billing": self.billing(u)}

    def note_bought(self, u: dict) -> None:
        """Keep the bought subscription's end in the user record too: a paying account is not deleted for inactivity
        (retention.py), and the admins see the date."""
        b = self.bought(u)
        if b and b["until"] != u.get("bought_until"):
            u["bought_until"] = b["until"]
            self.store.put_user(u)

    def check_create(self, u: dict, settings, seats: list[dict], n_stars: int, counted: bool) -> str | None:
        """Why this player may not create this game, or None. `counted`: it counts toward the weekly limit."""
        if self.subscribed(u):
            return None
        if settings.deadline_minutes:
            return f"real-time games {NEED}"
        if counted:
            nxt = self.next_free_game(u)
            if nxt:
                return f"one new game a week without a subscription; your next free game: {_when(nxt)} (UTC)"
        if len(seats) > BIG_PLAYERS:
            return f"games of more than {BIG_PLAYERS} players {NEED}"
        if n_stars >= BIG_STARS:
            return f"maps of {BIG_STARS} stars or more {NEED}"
        if sum(1 for s in seats if s.get("kind") == "ai") > FREE_AI_SEATS:
            return f"more than {FREE_AI_SEATS} AI players {NEED}"
        return None

    def note_created(self, u: dict, now: float | None = None) -> None:
        """Count a created game toward the weekly limit (kept for a week; only on AWS)."""
        if not self.cloud or u.get("system"):
            return
        now = time.time() if now is None else now
        u["games_created"] = [t for t in u.get("games_created", []) if t > now - WEEK] + [now]
        self.store.put_user(u)

    def check_join(self, u: dict, meta: dict) -> str | None:
        if meta["settings"].get("deadline_minutes") and not self.subscribed(u):
            return f"real-time games {NEED}"
        return None

    def check_making(self, u: dict, what: str) -> str | None:
        """Saving, uploading or offering a star map or a theme."""
        return None if self.subscribed(u) else f"making {what} {NEED}"


def _when(t: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(t))
