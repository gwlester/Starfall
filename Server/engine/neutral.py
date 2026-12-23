"""Neutral forces: the Draconis guards (optional rule H2, ToDo R33-2).

Five neutral dreadnoughts sit at Draconis from the start. They never move and fight anyone who arrives (simultaneous
fire, never withdrawing). At the end of a turn:
- if some guards are left, the guards come back to five;
- if all were destroyed and some player has a warship at Draconis, the guards are gone for good (with the
  "guarded system" way to win, that player wins: scoring.check_wins);
- if all were destroyed but no warship of anyone is left there, the attempt failed: five guards are back.
"""
from __future__ import annotations

from .state import NEUTRAL, Fleet, Game
from .gamemap import GameMap

GUARD_STAR = "Draconis"
GUARD_FLEET = "draconis-guards"
GUARDS = 5
WARSHIPS = ("corvette", "cruiser", "dreadnought")


def guards_on(game: Game) -> bool:
    return "H2_draconis_guards" in game.settings.optional_rules or "guarded_system" in game.settings.win_conditions


def place_guards(game: Game, gmap: GameMap) -> None:
    if not guards_on(game) or GUARD_STAR not in gmap.stars:
        return
    game.fleets[GUARD_FLEET] = Fleet(GUARD_FLEET, NEUTRAL, {"dreadnought": GUARDS}, gmap.stars[GUARD_STAR].pos,
                                     GUARD_STAR, name="Draconis guards")
    game.extras["guards"] = "standing"


def holders(game: Game) -> list[str]:
    """Players with a warship at Draconis."""
    return sorted({f.owner for f in game.fleets.values() if f.at == GUARD_STAR and f.owner != NEUTRAL
                   and any(f.count(t) for t in WARSHIPS)})


def end_of_turn(game: Game, gmap: GameMap) -> list[dict]:
    if game.extras.get("guards") != "standing":
        return []
    f = game.fleets.get(GUARD_FLEET)
    if f is not None:
        if f.count("dreadnought") < GUARDS:
            lost = GUARDS - f.count("dreadnought")
            f.ships = {"dreadnought": GUARDS}
            return [{"type": "guards_replenished", "star": GUARD_STAR, "restored": lost,
                     "participants": _seen_by(game)}]
        return []
    who = holders(game)
    if who:
        game.extras["guards"] = "defeated"
        game.extras["guards_defeated_by"] = who
        game.extras["guards_defeated_turn"] = game.turn
        game.extras["guards_just_defeated"] = True
        return [{"type": "guards_defeated", "star": GUARD_STAR, "by": who,
                 "participants": [p.id for p in game.players]}]
    place_guards(game, gmap)
    return [{"type": "guards_replenished", "star": GUARD_STAR, "restored": GUARDS, "participants": _seen_by(game)}]


def _seen_by(game: Game) -> list[str]:
    return sorted({f.owner for f in game.fleets.values() if f.at == GUARD_STAR and f.owner != NEUTRAL})
