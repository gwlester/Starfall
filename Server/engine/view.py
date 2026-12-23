"""What a player is allowed to see (basic fog of war).

Rules used here: all stars and their colors, clouds and entry points are public. A player sees:
own fleets and colonies in full; planets of stars they have explored; enemy ships only at stars
where they have a fleet or a colony; enemy colonies only as "owner + shield" in explored systems.
"""
from __future__ import annotations

from . import advantages, capital, identity, movement, neutral, production, rules, scoring
from .gamemap import GameMap
from .state import Game


def _pt(p) -> list[float]:
    return [round(p[0], 3), round(p[1], 3)]


def static_map(gmap: GameMap) -> dict:
    lo_x, lo_y, hi_x, hi_y = gmap.bounds
    return {
        "id": gmap.id,
        "bounds": [lo_x, lo_y, hi_x, hi_y],
        "stars": [{"name": s.name, "pos": _pt(s.pos), "color": s.color}
                  for s in sorted(gmap.stars.values(), key=lambda s: s.name)],
        "clouds": [[_pt(c) for c in cloud.centers] for cloud in gmap.clouds],      # blob centers, one list per cloud
        "entries": {str(k): _pt(v) for k, v in gmap.entries.items()},
    }


def _player_entry(p) -> dict:
    side = next(sd for sd in rules.sides() if sd["entry"] == p.entry)
    return {"id": p.id, "name": p.name, "ai": p.is_ai, "status": p.status,
            "side": side["id"], "side_name": side["name"], "color": side["color"]}


def colonies_of(game: Game, pid: str) -> list[dict]:
    """Colonies the player holds or has lost to a conqueror (the owner always knows their own)."""
    out = []
    for system in sorted(game.systems.values(), key=lambda s: s.name):
        for i, pl in enumerate(system.planets or []):
            c = pl.colony
            if not c:
                continue
            if c.owner == pid or c.conqueror == pid:
                out.append({"star": system.name, "planet": i, "type": pl.type,
                            "capacity": advantages.capacity(game, system, pl, c.owner),
                            "mineral_rich": pl.mineral_rich, "population": c.population, "factories": c.factories,
                            "missile_bases": c.missile_bases, "adv_missile_bases": c.adv_missile_bases,
                            "mega_missile_bases": c.mega_missile_bases, "shield": c.shield, "plague": c.plague,
                            "founded_turn": c.founded_turn, "due_now": production.is_due(game, c),
                            "next_production": production.next_production(game, c),
                            "research": {t: n for t, n in c.research_paid.get(pid, {}).items()},
                            "status": ("held" if c.conqueror == pid else "conquered" if c.conqueror else "own"),
                            "other": c.owner if c.conqueror == pid else c.conqueror})
    return out


def player_view(game: Game, gmap: GameMap, pid: str) -> dict:
    me = game.player(pid)
    my_stars = {f.at for f in game.fleets_of(pid) if f.at} | {s.name for s, _ in game.colonies_of(pid)}

    fleets = []
    for f in sorted(game.fleets.values(), key=lambda f: f.id):
        if f.owner == pid:
            fleets.append({"id": f.id, "name": f.name, "owner": f.owner, "mine": True, "ships": dict(f.ships),
                           "pos": _pt(f.pos) if f.pos else None, "at": f.at,
                           "destination": f.destination, "route": [_pt(p) for p in f.route],
                           "stops": [_pt(p) for p in movement.turn_stops(game, gmap, f)] if f.route else [],
                           "task_force": f.is_task_force, "last_star": f.last_star, "standing": dict(f.standing)})
        elif f.at in my_stars:
            fleets.append({"id": None, "owner": f.owner, "mine": False, "ships": dict(f.ships),
                           "pos": _pt(f.pos), "at": f.at, "task_force": False})

    systems = []
    for s in sorted(game.systems.values(), key=lambda s: s.name):
        if pid not in s.explored_by:
            continue
        planets = []
        for i, pl in enumerate(s.planets or []):
            c = pl.colony
            entry = {"index": i, "type": pl.type, "capacity": pl.capacity, "mineral_rich": pl.mineral_rich, "colony": None,
                     "bonus": advantages.bonus_for(game, s, pid),                  # rule G: Bwbach's extra capacity
                     "settle_as": advantages.settle_type(game, pid, pl.type)}       # rule G: Alp count types worse
            if c and c.owner == pid:
                entry["colony"] = {"owner": pid, "population": c.population, "factories": c.factories,
                                   "missile_bases": c.missile_bases, "adv_missile_bases": c.adv_missile_bases,
                                   "mega_missile_bases": c.mega_missile_bases,
                                   "shield": c.shield, "conquered_by": c.conqueror}
            elif c:
                entry["colony"] = {"owner": c.owner, "shield": c.shield}
            planets.append(entry)
        systems.append({"name": s.name, "color": s.color, "planets": planets})

    return {
        "game_id": game.id,
        "turn": game.turn,
        "phase": game.phase,
        "me": {"id": pid, "name": me.name, "standing": me.standing, "capital": capital.of(game, pid), "entry": me.entry, "techs": list(me.techs), "left": me.left,
               "advantage": me.advantage, "advantage_text": advantages.NAMES.get(me.advantage),
               "target": me.target,                                    # rule H4: your secret target (only you see it)
               "status": me.status, "ai_level": me.ai_level if me.left else None,
               "speed": movement.speed_of(game, pid), "range": movement.range_limit(game, pid),
               "entry": _pt(gmap.entries[me.entry])},
        "players": identity.seen_by(game, pid),
        "fleets": fleets,
        "systems": systems,
        "research": production.research_overview(game, pid),
        "colonies": colonies_of(game, pid),
        "guards": ({"star": neutral.GUARD_STAR, "state": game.extras.get("guards")}
                   if game.extras.get("guards") else None),               # rule H2: public knowledge
        "score": scoring.score(game, pid),                 # your own only, during the game (R30-3)
        "limits": {"turns": game.settings.turns, "win_conditions": [
            {"id": c, "name": scoring.WIN_CONDITIONS[c]["name"]} for c in game.settings.win_conditions
            if c in scoring.WIN_CONDITIONS]},
        "result": (game.result or {}) | {"table": scoring.final_table(game)} if game.phase == "finished" else None,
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
                   "colony_abandoned", "disaster", "plague") and pid in e.get("participants", []):
            out.append(e)
        elif t in ("production", "research") and e.get("player") == pid:
            out.append(e)
        elif t in ("player_left", "player_back", "player_eliminated", "game_over") and pid in e.get("participants", []):
            out.append(e)
        elif t in ("ravaged", "factories_destroyed", "guards_replenished", "guards_defeated") and pid in e.get("participants", []):
            out.append(e)
        elif t in ("debarked", "debark_failed", "ravage_failed", "factories_failed", "contact", "capital_loaded",
                   "capital_landed", "capital_failed") and e.get("player") == pid:
            out.append(e)
        elif t == "turn_end":
            out.append(e)
    return out
