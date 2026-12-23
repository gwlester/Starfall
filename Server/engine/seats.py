"""Players leaving and coming back, and the end of a game for lack of humans (ToDo R2-2, R2-3, R2-5, R27).

A human who misses a deadline is kicked; a human may also resign. Either way the game's kicked_policy decides what
happens to the empire: "ai" (an AI of settings.takeover_level plays it on), "freeze" (it stays where it is and does
nothing) or "remove" (its fleets and colonies disappear). While rejoins are left (settings.rejoin_limit), the creator
may let the player back in, unless the empire was removed.
"""
from __future__ import annotations

from .state import AI_LEVELS, Game


def humans(game: Game) -> list:
    """Humans still playing (not left, not taken over by an AI, not frozen or removed)."""
    return [p for p in game.players if p.user_id and not p.is_ai and p.status == "active" and not p.left]


def _audience(game: Game, pid: str) -> list[str]:
    return sorted({pid} | {q.id for q in game.players if pid in q.met})


def skip(game: Game, pid: str) -> list[dict]:
    """A human missed the time limit in a game that skips them: their turn is played as if they had ended it without
    orders (standing orders still act). Returns report events."""
    return [{"type": "turn_skipped", "participants": _audience(game, pid), "player": pid, "turn": game.turn}]


def leave(game: Game, pid: str, how: str) -> list[dict]:
    """A human leaves (how: "kicked" or "resigned"). Returns report events."""
    p = game.player(pid)
    if p.left or not p.user_id:
        return []
    policy = game.settings.kicked_policy
    p.left, p.left_turn = how, game.turn
    if policy == "ai":
        level = game.settings.takeover_level
        if level == "random":
            level = game.rng.choice(list(AI_LEVELS), f"takeover level {pid}")
        p.ai_level = level if level in AI_LEVELS else "balanced"
    else:
        p.status = "kicked"
        if policy == "remove":
            for f in list(game.fleets_of(pid)):
                del game.fleets[f.id]
            for s in game.systems.values():
                for pl in s.planets or []:
                    if pl.colony and pl.colony.owner == pid:
                        pl.colony = None
                    elif pl.colony and pl.colony.conqueror == pid:
                        pl.colony.conqueror = pl.colony.conquered_turn = None
    return [{"type": "player_left", "participants": _audience(game, pid), "player": pid, "how": how,
             "policy": policy, "turn": game.turn}]


def can_rejoin(game: Game, pid: str) -> str | None:
    p = game.player(pid)
    if not p.left:
        return "that player has not left"
    if game.settings.kicked_policy == "remove":
        return "the empire was removed"
    if p.rejoins_used >= game.settings.rejoin_limit:
        return "no rejoins left" if game.settings.rejoin_limit else "this game allows no rejoining"
    if game.phase == "finished":
        return "the game is over"
    return None


def rejoin(game: Game, pid: str) -> tuple[str | None, list[dict]]:
    err = can_rejoin(game, pid)
    if err:
        return err, []
    p = game.player(pid)
    p.left = p.left_turn = None
    p.ai_level = None
    p.status = "active"
    p.rejoins_used += 1
    return None, [{"type": "player_back", "participants": _audience(game, pid), "player": pid, "turn": game.turn}]


def eliminate(game: Game) -> list[dict]:
    """A player still in the game with no fleets and no colonies left is eliminated (ToDo R28-4)."""
    out = []
    for p in game.players:
        if p.status != "active":
            continue
        if any(True for _ in game.fleets_of(p.id)):
            continue
        if any(pl.colony and pl.colony.owner == p.id for s in game.systems.values() for pl in s.planets or []):
            continue
        p.status = "eliminated"
        out.append({"type": "player_eliminated", "participants": _audience(game, p.id), "player": p.id,
                    "turn": game.turn})
    return out


def check_end(game: Game) -> list[dict]:
    """End the game for lack of humans: a game that started with two or more humans ends when one or none is left;
    a solo game ends when its human leaves."""
    if game.phase == "finished":
        return []
    from . import scoring
    started = sum(1 for p in game.players if p.user_id)
    left = humans(game)
    if started >= 2 and len(left) == 1 and not game.settings.capture_the_flag:   # last human standing wins (R31-1, not R37-4)
        return scoring.finish(game, "last_human", [left[0].id])
    if started >= 1 and not left:                       # no humans left (or a solo game's human left): standings
        return scoring.finish(game, "humans")
    return []
