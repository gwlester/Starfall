"""What a player is allowed to see (basic fog of war).

Rules used here: all stars and their colors, clouds and entry hexes are public. A player sees:
own fleets and colonies in full; planets of stars they have explored; enemy ships only in hexes
where they have a fleet or a colony; enemy colonies only as "owner + shield" in explored systems.
"""
from __future__ import annotations

from . import hexgrid, movement, rules
from .gamemap import GameMap
from .state import Game

GEOMETRY = {"x0": 41.2, "dx": 48.4, "y_even": 51.7, "y_odd": 79.8, "dy": 56.25, "width": 1584.75, "height": 1224.75}


def static_map(gmap: GameMap) -> dict:
    return {
        "id": gmap.id,
        "geometry": GEOMETRY,
        "columns": hexgrid.COLUMN_NAMES,
        "stars": [{"name": s.name, "hex": hexgrid.label(s.hex), "color": s.color}
                  for s in sorted(gmap.stars.values(), key=lambda s: s.name)],
        "clouds": sorted(hexgrid.label(h) for h in gmap.clouds),
        "entries": {str(k): hexgrid.label(v) for k, v in gmap.entry_hexes.items()},
    }


def _player_entry(p) -> dict:
    side = next(sd for sd in rules.sides() if sd["entry"] == p.entry)
    return {"id": p.id, "name": p.name, "ai": p.is_ai, "status": p.status,
            "side": side["id"], "side_name": side["name"], "color": side["color"]}


def player_view(game: Game, gmap: GameMap, pid: str) -> dict:
    me = game.player(pid)
    my_hexes = {f.hex for f in game.fleets_of(pid) if f.hex} | {s.hex for s, _ in game.colonies_of(pid)}

    fleets = []
    for f in sorted(game.fleets.values(), key=lambda f: f.id):
        if f.owner == pid:
            fleets.append({"id": f.id, "name": f.name, "owner": f.owner, "mine": True, "ships": dict(f.ships), "hex": f.hex,
                           "destination": f.destination, "route": list(f.route), "task_force": f.is_task_force,
                           "last_star": f.last_star})
        elif f.hex in my_hexes:
            fleets.append({"id": None, "owner": f.owner, "mine": False, "ships": dict(f.ships), "hex": f.hex,
                           "task_force": False})

    systems = []
    for s in sorted(game.systems.values(), key=lambda s: s.name):
        if pid not in s.explored_by:
            continue
        planets = []
        for i, pl in enumerate(s.planets or []):
            c = pl.colony
            entry = {"index": i, "type": pl.type, "capacity": pl.capacity, "mineral_rich": pl.mineral_rich, "colony": None}
            if c and c.owner == pid:
                entry["colony"] = {"owner": pid, "population": c.population, "factories": c.factories,
                                   "missile_bases": c.missile_bases, "adv_missile_bases": c.adv_missile_bases,
                                   "shield": c.shield, "conquered_by": c.conqueror}
            elif c:
                entry["colony"] = {"owner": c.owner, "shield": c.shield}
            planets.append(entry)
        systems.append({"name": s.name, "hex": s.hex, "color": s.color, "planets": planets})

    return {
        "game_id": game.id,
        "turn": game.turn,
        "phase": game.phase,
        "me": {"id": pid, "name": me.name, "entry": me.entry, "techs": list(me.techs),
               "speed": movement.speed_of(game, pid), "range": movement.range_limit(game, pid),
               "entry_hex": hexgrid.label(gmap.entry_hexes[me.entry])},
        "players": [_player_entry(p) for p in game.players],
        "fleets": fleets,
        "systems": systems,
    }


def report_for(events: list[dict], pid: str) -> list[dict]:
    """The events a player may read."""
    out = []
    for e in events:
        t = e["type"]
        if t in ("move", "stopped", "arrived") and e.get("owner") == pid:
            out.append(e)
        elif t in ("order_rejected",) and e.get("player") == pid:
            out.append(e)
        elif t in ("explored", "exploration_failed", "sighting") and e.get("player") == pid:
            out.append(e)
        elif t in ("battle", "colony_attack", "colony_conquered", "colony_reverted", "overpopulation",
                   "colony_abandoned") and pid in e.get("participants", []):
            out.append(e)
        elif t in ("debarked", "debark_failed") and e.get("player") == pid:
            out.append(e)
        elif t == "turn_end":
            out.append(e)
    return out
