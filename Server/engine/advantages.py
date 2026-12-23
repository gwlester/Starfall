"""Optional rule G: racial advantages (ToDo round 32).

With rule G on, each race carries one advantage (Humans have none; identity.assign sets Player.advantage):
- beavers: own Industrial Technology from the start; factories always cost 3 IP.
- bwbach: planet capacity by star color for their own colonies: red and orange +10 million, yellow +5.
- alp: terran planets grow by population/4 (not /5); every other type counts as one type worse for growth and for
  colonizing (sub-terran grows like minimal-terran, i.e. not at all; minimal-terran needs CET transports like barren;
  barren can never be colonized). Capacity, industry and points use the real type.
- badgers: fire before the opponent in every barrage round, in ship battles and colony attacks (what they destroy
  does not shoot back).
"""
from __future__ import annotations

from . import rules
from .state import Game, Planet, StarSystem

QUALITY = ["terran", "sub_terran", "minimal_terran", "barren"]
BWBACH_BONUS = {"red": 10, "orange": 10, "yellow": 5}
BEAVER_FACTORY_COST = 3
ALP_TERRAN_GROWTH = 4
NAMES = {
    "beavers": "Starts with Industrial Technology; factories always cost 3 IP.",
    "bwbach": "Own colonies hold more people: red and orange stars +10 million, yellow +5.",
    "alp": "Terran planets grow by a quarter (not a fifth); every other planet type counts as one type worse; "
           "barren planets can never be settled.",
    "badgers": "Fire first in every round of combat: what they destroy does not shoot back.",
}


def of(game: Game, pid: str | None) -> str | None:
    if not pid:
        return None
    try:
        return game.player(pid).advantage
    except KeyError:
        return None


def capacity(game: Game, system: StarSystem, pl: Planet, owner: str | None) -> int:
    """The planet's capacity for a colony of `owner`."""
    if of(game, owner) == "bwbach":
        return pl.capacity + BWBACH_BONUS.get(system.color, 0)
    return pl.capacity


def bonus_for(game: Game, system: StarSystem, pid: str) -> int:
    return BWBACH_BONUS.get(system.color, 0) if of(game, pid) == "bwbach" else 0


def worse(ptype: str) -> str | None:
    i = QUALITY.index(ptype)
    return QUALITY[i + 1] if i + 1 < len(QUALITY) else None


def settle_type(game: Game, pid: str, ptype: str) -> str | None:
    """The type that counts when `pid` settles or grows on a planet of `ptype` (None: cannot be settled)."""
    if of(game, pid) == "alp" and ptype != "terran":
        return worse(ptype)
    return ptype


def growth_per(game: Game | None, owner: str | None, ptype: str) -> int | None:
    std = rules.standard()["population"]["growth_per"]
    if game is not None and of(game, owner) == "alp":
        if ptype == "terran":
            return ALP_TERRAN_GROWTH
        t = settle_type(game, owner, ptype)
        return std.get(t) if t else None
    return std.get(ptype)


def factory_cost(game: Game | None, pid: str | None, normal: int) -> int:
    return BEAVER_FACTORY_COST if game is not None and of(game, pid) == "beavers" else normal


def fires_first(game: Game, pid: str | None) -> bool:
    return of(game, pid) == "badgers"


def start(game: Game) -> None:
    """Advantages that act at the start of the game."""
    for p in game.players:
        if p.advantage == "beavers" and "industrial_technology" not in p.techs:
            p.techs.append("industrial_technology")
