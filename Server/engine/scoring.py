"""Scoring, ways to win and the end of a game (ToDo rounds 30 and 31).

Points (original rules, R30): 3 per controlled terran planet, 1 per controlled sub-terran, 0 for minimal-terran and
barren. A player controls a planet when any one of these holds ("in the hex" read as "at the star", R30-1):
  (a) their colony is on it, even with enemy ships there (unless someone holds it conquered: see b);
  (b) they hold it as a conquered colony and have a warship at the star (patrol boats, gunboats and monitors too);
  (c) it is empty and they have a ship at the star;
  (d) it is empty, they have a colony on another planet of the star, and no enemy ships are there.

Standings: points, then total population (R30-2); equal on both shares the place. An empire an AI plays or that is
frozen is scored under its name with a note; removed and eliminated empires score 0 (R30-4).

Ways to win (rule H, R31-1), chosen by the creator in settings.win_conditions and checked at the end of every turn:
  "terran10" - control 10 terran planets;  "pop500" - 500 million of your own people.
Two or more at once: the standings decide (R31-2). A game with no turn limit (settings.turns None) needs at least one.
The last human standing always wins, except in a solo game (R31-1); an admin may end a game (R31-3).
"""
from __future__ import annotations

from .state import Game

POINTS = {"terran": 3, "sub_terran": 1, "minimal_terran": 0, "barren": 0}
WARSHIPS = ("corvette", "cruiser", "dreadnought", "patrol_boat", "gunboat", "monitor")
WIN_CONDITIONS = {
    "terran10": {"name": "Control 10 terran planets", "terran": 10},
    "pop500": {"name": "500 million of your own people", "population": 500},
    "guarded_system": {"name": "Take the guarded star (Draconis on the original map) from its 5 neutral guards (turns the guards on)"},
    "secret_target": {"name": "Secret target: win when the player you were given is eliminated (needs rule D)",
                      "requires": "D_weaker_shields"},
}


def last_turn(game: Game) -> int | None:
    """The last turn, or None when the game has no turn limit."""
    return game.settings.turns


def before_end(game: Game, t: int) -> bool:
    """Is turn `t` before the last turn (always true without a turn limit)?"""
    n = last_turn(game)
    return n is None or t < n


def _ships_at(game: Game, star: str) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for f in game.fleets.values():
        if f.at == star and f.total():
            d = out.setdefault(f.owner, {})
            for k, n in f.ships.items():
                d[k] = d.get(k, 0) + n
    return out


def controller(game: Game, star: str, index: int) -> list[str]:
    """Who controls this planet (usually one player or nobody; rule (c) can give several)."""
    s = game.systems[star]
    pl = s.planets[index]
    ships = _ships_at(game, star)
    def warship(p):
        return any(ships.get(p, {}).get(t, 0) for t in WARSHIPS)
    c = pl.colony
    if c:
        if c.conqueror:
            if warship(c.conqueror):
                return [c.conqueror]                                     # (b)
            return [c.owner]                                             # (a): the hold has lapsed
        return [c.owner]                                                 # (a)
    out = [p for p in ships]                                             # (c)
    colonists = {q.colony.conqueror or q.colony.owner for q in s.planets if q.colony}
    for p in colonists:                                                  # (d)
        if p not in out and not any(o != p for o in ships):
            out.append(p)
    return sorted(out)


def population(game: Game, pid: str) -> int:
    """A player's own people: colonies they own that nobody holds conquered."""
    return sum(pl.colony.population for s in game.systems.values() for pl in s.planets or []
               if pl.colony and pl.colony.owner == pid and not pl.colony.conqueror)


def score(game: Game, pid: str, shown: bool = False) -> dict:
    """A player's points and people. `shown`: as the player sees it during the game, without the planets of stars they
    have not explored (a fleet told not to explore may sit at one), because those points would tell what is there."""
    p = game.player(pid)
    out = {"points": 0, "terran": 0, "sub_terran": 0, "population": 0}
    if p.status == "eliminated" or (p.left and game.settings.kicked_policy == "remove"):
        return out
    for s in game.systems.values():
        for i, pl in enumerate(s.planets or []):
            if shown and pid not in s.explored_by and not (pl.colony and pid in (pl.colony.owner, pl.colony.conqueror)):
                continue
            if pid in controller(game, s.name, i):
                out["points"] += POINTS.get(pl.type, 0)
                if pl.type in ("terran", "sub_terran"):
                    out[pl.type] += 1
    out["population"] = population(game, pid)
    return out


def note(game: Game, pid: str) -> str | None:
    p = game.player(pid)
    if p.status == "eliminated":
        return "eliminated"
    if p.left:
        pol = game.settings.kicked_policy
        return {"ai": f"AI since turn {p.left_turn}", "freeze": f"frozen since turn {p.left_turn}",
                "remove": f"removed on turn {p.left_turn}"}[pol]
    return None


def standings(game: Game) -> list[dict]:
    """Every empire, best first, with its place (equal points and population share a place)."""
    rows = [{"player": p.id, **score(game, p.id), "note": note(game, p.id)} for p in game.players]
    rows.sort(key=lambda r: (-r["points"], -r["population"], r["player"]))
    place = 0
    for i, r in enumerate(rows):
        if i == 0 or (r["points"], r["population"]) != (rows[i - 1]["points"], rows[i - 1]["population"]):
            place = i + 1
        r["place"] = place
    return rows


def best_of(game: Game, pids: list[str]) -> list[str]:
    """Of these players, the ones the standings put first (shared when equal)."""
    rows = [r for r in standings(game) if r["player"] in pids]
    if not rows:
        return []
    top = (rows[0]["points"], rows[0]["population"])
    return [r["player"] for r in rows if (r["points"], r["population"]) == top]


def finish(game: Game, reason: str, winners: list[str] | None = None, turn: int | None = None) -> list[dict]:
    """End the game now. Without named winners the standings decide. Returns the game_over event."""
    if game.phase == "finished":
        return []
    game.phase = "finished"
    table = standings(game)
    if winners is None:
        first = [r["player"] for r in table if r["place"] == 1 and (r["points"] or r["population"])]
        winners = first
    from .seats import humans                                            # (seats imports nothing from here)
    game.result = {"reason": reason, "winners": winners, "turn": game.turn if turn is None else turn}
    return [{"type": "game_over", "reason": reason, "turn": game.turn if turn is None else turn,
             "winners": winners, "standings": table, "humans_left": [p.id for p in humans(game)],
             "participants": [p.id for p in game.players]}]


def check_wins(game: Game) -> list[dict]:
    """End-of-turn check of the creator's ways to win. Returns the game_over event, if any."""
    from . import capital
    if game.phase != "finished" and capital.last_standing(game):        # Capture the Flag: the last capital wins
        who = capital.last_standing(game)
        ev = finish(game, "victory", who)
        ev[0]["reached"] = game.result["reached"] = {who[0]: ["last_capital"]}
        game.extras.pop("guards_just_defeated", None)
        return ev
    conds = [c for c in game.settings.win_conditions if c in WIN_CONDITIONS]
    if not conds or game.phase == "finished":
        game.extras.pop("guards_just_defeated", None)
        return []
    reached: dict[str, list[str]] = {}
    for p in game.players:
        if p.status != "active":
            continue
        sc = score(game, p.id)
        for c in conds:
            need = WIN_CONDITIONS[c]
            if sc["terran"] >= need.get("terran", 10 ** 9) or sc["population"] >= need.get("population", 10 ** 9):
                reached.setdefault(p.id, []).append(c)
        if ("guarded_system" in conds and game.extras.get("guards") == "defeated"
                and game.extras.get("guards_just_defeated") and p.id in game.extras.get("guards_defeated_by", [])):
            reached.setdefault(p.id, []).append("guarded_system")
        if "secret_target" in conds and p.target and game.player(p.target).status == "eliminated":
            reached.setdefault(p.id, []).append("secret_target")
    game.extras.pop("guards_just_defeated", None)
    if not reached:
        return []
    ev = finish(game, "victory", best_of(game, list(reached)))
    ev[0]["reached"] = reached
    game.result["reached"] = reached
    return ev


def final_table(game: Game) -> list[dict]:
    """The end screen (R30-5): every empire's real name and color, who played it, points and place."""
    from .identity import real
    res = game.result or {}
    out = []
    for r in standings(game):
        p = game.player(r["player"])
        idn = real(p)
        out.append(r | {"name": idn["name"], "color": idn["color"], "user": p.user_id,
                        "ai_level": p.ai_level if not p.user_id or p.left else None,
                        "winner": r["player"] in res.get("winners", [])})
    return out
