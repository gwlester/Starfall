"""How long records are kept: one place for the local server's daily run and for DynamoDB's TTL (`expires`)."""
from __future__ import annotations

DAY = 86400
SYSTEM_USER = "starfall"              # who makes the quick games
SYSTEM_NAME = "Sun Barons"            # what players see
LOBBY_DAYS = 30                       # unstarted games are deleted after this (R25-3)
FINISHED_DAYS = 90                    # finished games are deleted this long after they end (decided 2026-12-23)
INACTIVE_DAYS = 183                   # accounts with no sign-in for about 6 months (R44-7)


def game_delete_at(m: dict) -> float | None:
    """When a game is deleted by the clean-up: unstarted games LOBBY_DAYS after they were made, finished ones
    FINISHED_DAYS after they ended; lesson games never this way (they go with their player), nor Sun Barons' own games
    that wait for players."""
    if m.get("tutorial"):
        return None
    if m.get("status") == "lobby":
        return None if m.get("creator") == SYSTEM_USER else m["created"] + LOBBY_DAYS * DAY
    if m.get("status") == "finished" and m.get("finished"):
        return m["finished"] + FINISHED_DAYS * DAY
    return None


def keeps_account(u: dict) -> bool:
    """Accounts never deleted for inactivity: the system user, the first user, admins; guests go with their session."""
    return bool(u.get("system") or u.get("first") or u.get("guest") or "admin" in (u.get("roles") or []))


def user_delete_at(u: dict) -> float | None:
    if keeps_account(u):
        return None
    seen = u.get("last_seen") or u.get("created") or 0
    return max(seen, u.get("bought_until") or 0) + INACTIVE_DAYS * DAY      # never while a bought subscription runs


def session_delete_at(s: dict) -> float:
    return min(s["expires"], s.get("max", s["expires"]))
