"""Capture the Flag (planned item 6; decisions R37-1 to R37-4). A creation option.

- Each player gets a capital: a new star near their entry point (clear of other stars) with one terran planet
  (capacity 60) holding a 20 million colony that produces like any other. In the quick-start scenario the home colony
  is the capital instead.
- Moving it: `load_capital` puts the capital on a fleet with a transport at the capital star (start of the turn);
  `land_capital` makes one of your colonies at the fleet's star the capital (end of the turn). While it travels only
  that fleet can get new orders, unless you have Unlimited Ship Communication; production and research go on. The
  carrying fleet cannot be reorganized or land colonists.
- You are eliminated when your capital colony is conquered or wiped out, or the fleet carrying it is destroyed. Your
  colonies become neutral at once; your fleets become neutral and finish the routes they are on. Neutrals defend but
  never produce or attack, score for nobody, and can be conquered.
- The last capital standing wins (AIs included); the other ways to win and the turn limit still apply; "last human
  standing" does not apply.
"""
from __future__ import annotations

import math

from . import space
from .gamemap import GameMap
from .state import NEUTRAL, Colony, Game, Planet, StarSystem

CAPITAL_NAMES = {1: "Arxa", 2: "Belcor", 3: "Cindra", 4: "Dorvane", 5: "Eskel", 6: "Faroth", 7: "Gemmary",
                 8: "Halcyne", 9: "Isspar", 10: "Jessamar", 11: "Kelmora", 12: "Lunessa"}
CAPITAL_POP = 20
CAPITAL_CAPACITY = 60
CLEARANCE = 1.5                  # map units from any other star
TRANSPORTS = ("transport", "transport_cet")


def on(game: Game) -> bool:
    return bool(getattr(game.settings, "capture_the_flag", False))


def capitals(game: Game) -> dict:
    return game.extras.setdefault("capitals", {})


def of(game: Game, pid: str) -> dict | None:
    return capitals(game).get(pid) if on(game) else None


def carrier(game: Game, pid: str) -> str | None:
    cap = of(game, pid)
    return cap.get("carrier") if cap else None


def in_transit_block(game: Game, pid: str, fleet_ids: list[str]) -> str | None:
    """While the capital travels only its fleet takes new orders (unless Unlimited Ship Communication)."""
    cid = carrier(game, pid)
    if not cid or "unlimited_ship_communication" in game.player(pid).techs:
        return None
    if any(f != cid for f in fleet_ids):
        return "your capital is travelling: only the fleet carrying it can get new orders (Unlimited Ship Communication lifts this)"
    return None


# -- setup --------------------------------------------------------------------------------------------------

def place(game: Game, gmap: GameMap) -> None:
    """Give every player a capital (called at setup, after the scenario's start)."""
    if not on(game):
        return
    caps = capitals(game)
    if game.settings.scenario == "space_gamer_2":                    # the home colony is the capital
        for p in game.players:
            for s in game.systems.values():
                for i, pl in enumerate(s.planets or []):
                    if pl.colony and pl.colony.owner == p.id:
                        caps[p.id] = {"star": s.name, "planet": i, "home": s.name}
        return
    extra = game.extras.setdefault("extra_stars", [])
    taken = [s.pos for s in gmap.stars.values()]
    lo_x, lo_y, hi_x, hi_y = gmap.bounds
    centre = ((lo_x + hi_x) / 2, (lo_y + hi_y) / 2)
    for p in game.players:
        entry = gmap.entries[p.entry]
        pos = _clear_spot(gmap, entry, centre, taken)
        taken.append(pos)
        name = CAPITAL_NAMES.get(p.entry) or f"Capital {p.entry}"
        while name in game.systems:                     # a creator's map may already have a star of that name
            name += "'"
        extra.append({"name": name, "pos": [round(pos[0], 3), round(pos[1], 3)], "color": "yellow"})
        game.systems[name] = StarSystem(name, "yellow", [Planet("terran", CAPITAL_CAPACITY,
                                                               colony=Colony(p.id, CAPITAL_POP, founded_turn=0))],
                                        explored_by=[p.id])
        caps[p.id] = {"star": name, "planet": 0, "home": name}


def _clear_spot(gmap: GameMap, entry, centre, taken) -> tuple:
    base = math.atan2(centre[1] - entry[1], centre[0] - entry[0])
    for d in [1.0 + 0.25 * k for k in range(25)]:
        for step in range(0, 7):
            for sign in ((1,) if step == 0 else (1, -1)):
                a = base + sign * math.radians(20 * step)
                p = (entry[0] + d * math.cos(a), entry[1] + d * math.sin(a))
                if gmap.in_cloud(p) or any(space.dist(p, q) < CLEARANCE for q in taken):
                    continue
                return p
    raise ValueError("no room for a capital star")


# -- orders ---------------------------------------------------------------------------------------------------

def check_load(game: Game, pid: str, o) -> str | None:
    cap = of(game, pid)
    if cap is None:
        return "this game has no capitals"
    if cap.get("carrier"):
        return "your capital is already travelling"
    if "star" not in cap:
        return "you have no capital"
    f = game.fleets.get(o.fleet_id)
    if f is None or f.owner != pid:
        return f"no such fleet {o.fleet_id!r}"
    if f.at != cap["star"]:
        return f"the fleet must be at your capital ({cap['star']})"
    if not any(f.count(t) for t in TRANSPORTS):
        return "the capital needs a transport to travel"
    return None


def check_land(game: Game, pid: str, o) -> str | None:
    cap = of(game, pid)
    if cap is None or cap.get("carrier") != o.fleet_id:
        return "that fleet is not carrying your capital"
    return None


def _land_target(game: Game, pid: str, o):
    f = game.fleets.get(o.fleet_id)
    s = game.systems.get(f.at) if f and f.at else None
    if s is None or not s.planets or not (0 <= o.planet < len(s.planets)):
        return None, "the fleet is not at a star with that planet"
    c = s.planets[o.planet].colony
    if c is None or c.owner != pid or c.conqueror is not None:
        return None, "the capital can land only at a colony of yours"
    return s, None


def _home(cap: dict) -> dict:
    """Where the capital stood at the start: the one place the others know (games from before this was kept have none)."""
    return {"home": cap["home"]} if "home" in cap else {}


def load(game: Game, order_sets: dict) -> list[dict]:
    """Start of the turn: put capitals on their fleets."""
    from .orders import LoadCapitalOrder
    events = []
    for pid in sorted(order_sets):
        for i, o in enumerate(order_sets[pid].orders):
            if isinstance(o, LoadCapitalOrder):
                err = check_load(game, pid, o)
                if err:
                    events.append({"type": "order_rejected", "player": pid, "index": i, "reason": err})
                    continue
                cap = capitals(game)[pid]
                events.append({"type": "capital_loaded", "player": pid, "star": cap["star"], "fleet": o.fleet_id,
                               "name": game.fleets[o.fleet_id].name})
                capitals(game)[pid] = {"carrier": o.fleet_id, "from": cap["star"], **_home(cap)}
    return events


def land(game: Game, order_sets: dict) -> list[dict]:
    """End of the turn (after battles): a carried capital lands at a colony."""
    from .orders import LandCapitalOrder
    events = []
    for pid in sorted(order_sets):
        for i, o in enumerate(order_sets[pid].orders):
            if not isinstance(o, LandCapitalOrder):
                continue
            err = check_land(game, pid, o)
            s = None
            if not err:
                s, err = _land_target(game, pid, o)
            if err:
                events.append({"type": "capital_failed", "player": pid, "reason": err})
                continue
            capitals(game)[pid] = {"star": s.name, "planet": o.planet, **_home(capitals(game)[pid])}
            events.append({"type": "capital_landed", "player": pid, "star": s.name, "planet": o.planet})
    return events


# -- the fall of a capital ------------------------------------------------------------------------------------

def end_of_turn(game: Game) -> list[dict]:
    if not on(game):
        return []
    from .seats import _audience
    events = []
    for p in game.players:
        cap = capitals(game).get(p.id)
        if not cap or "fallen" in cap:
            continue
        why, by = None, None
        if "carrier" in cap:
            f = game.fleets.get(cap["carrier"])
            if f is None or f.owner != p.id or not any(f.count(t) for t in TRANSPORTS):
                why = "carrier_destroyed"
        else:
            s = game.systems.get(cap["star"])
            c = s.planets[cap["planet"]].colony if s and s.planets else None
            if c is None or c.owner != p.id:
                why = "wiped_out"
            elif c.conqueror is not None:
                why, by = "conquered", c.conqueror
        if not why:
            continue
        audience = _audience(game, p.id)
        cap["fallen"] = game.turn
        p.status = "eliminated"
        for s in game.systems.values():
            for pl in s.planets or []:
                if pl.colony and pl.colony.owner == p.id:
                    pl.colony.owner = NEUTRAL
                    pl.colony.plague_due = None
        for f in game.fleets.values():
            if f.owner == p.id:
                f.owner, f.standing = NEUTRAL, {}             # they finish the route they are on, then stay
        events.append({"type": "player_eliminated", "participants": audience, "player": p.id, "turn": game.turn,
                       "how": "capital", "why": why, "by": by, "star": cap.get("star")})
    return events


def last_standing(game: Game) -> list[str] | None:
    """The one player whose capital still stands, when only one is left (else None)."""
    if not on(game) or len(game.players) < 2:
        return None
    alive = [p.id for p in game.players if p.id in capitals(game) and "fallen" not in capitals(game)[p.id]
             and p.status != "eliminated"]
    return alive if len(alive) == 1 else None
