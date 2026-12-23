"""Tutorial mode (ToDo 8): scripted practice games, one per lesson. The lessons live in data/tutorial.json and are used
by both the screen and this module. Here the server checks the steps that change orders or fleets, the final word: when
the learner asks to go on, and again at End turn for every step of that turn."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from engine import exploration, fleets as fleetnames, orders
from engine.state import Colony, Fleet, Planet

DATA = Path(__file__).resolve().parent.parent / "data" / "tutorial.json"
SERVER_CHECKED = ("split", "merge", "move", "debark", "production", "standing")
DEFAULT = "basics"


@lru_cache(maxsize=1)
def script() -> dict:
    return json.loads(DATA.read_text())


def lessons() -> list[dict]:
    return script()["lessons"]


def lesson(lid: str | None) -> dict | None:
    return next((x for x in lessons() if x["id"] == (lid or DEFAULT)), None)


def steps(lid: str | None) -> list[dict]:
    return lesson(lid)["steps"]


def summaries() -> list[dict]:
    return [{"id": x["id"], "name": x["name"], "blurb": x["blurb"]} for x in lessons()]


# -- setting a lesson up ----------------------------------------------------------------------------------

def apply_setup(game, gmap, setup: dict) -> None:
    """Put the lesson's extra pieces on the board: fixed star systems ({"star": [[type, capacity, mineral rich]]},
    so a lesson does not depend on what a star rolls), other players' fleets and colonies (their stars explored by
    them)."""
    for star, planets in setup.get("systems", {}).items():
        game.systems[star].planets = [Planet(t, cap, bool(rich)) for t, cap, rich in planets]
    for c in setup.get("colonies", []):
        system = game.systems[c["star"]]
        exploration.reveal_system(game, system)
        if c["owner"] not in system.explored_by:
            system.explored_by.append(c["owner"])
        system.planets[c["planet"]].colony = Colony(owner=c["owner"], population=c["population"],
                                                    missile_bases=c.get("missile_bases", 0))
    for f in setup.get("fleets", []):
        fid = game.new_fleet_id(f["owner"])
        star = gmap.stars[f["at"]]
        game.fleets[fid] = Fleet(fid, f["owner"], dict(f["ships"]), star.pos, f["at"],
                                 name=fleetnames.default_name(game, f["owner"], f["ships"]))


# -- checks -------------------------------------------------------------------------------------------------

def matches(ships: dict, spec: dict | None) -> bool:
    """Whether a fleet's ships fit a step's `fleet` spec: {"only": type} or {"has": [types]}."""
    if not spec:
        return True
    have = {k for k, n in ships.items() if n > 0}
    if "only" in spec:
        return have == {spec["only"]}
    return set(spec["has"]) <= have


def _what(spec: dict) -> str:
    return f"{spec['only']}s" if "only" in spec else " and ".join(f"{t}s" for t in spec["has"])


def _get(d: dict, path: str):
    for k in path.split("."):
        d = d.get(k) if isinstance(d, dict) else None
    return d


def check(step: dict, run, pid: str) -> str | None:
    """None when the step is done in the game as it stands (orders given, fleets as asked); else what is missing."""
    g = run.game
    kind = step["do"]
    mine = {f.id: f for f in g.fleets_of(pid)}
    pend = run.pending.get(pid, orders.OrderSet()).orders
    fits = {fid for fid, f in mine.items() if matches(f.ships, step.get("fleet"))}
    if kind == "split":
        if len(fits) < 2 or not any(sum(mine[f].ships.values()) == step["count"] for f in fits):
            return f"split the {_what(step['fleet'])}: move {step['count']} of them into a new fleet"
        return None
    if kind == "merge":
        return None if fits else f"put the {_what(step['fleet'])} together in one fleet"
    if kind == "move":
        if any(isinstance(o, orders.MoveOrder) and o.destination == step["to"] and o.fleet_id in fits for o in pend):
            return None
        return f"send the {_what(step['fleet'])} to {step['to']}"
    if kind == "debark":
        if any(isinstance(o, orders.DebarkOrder) and o.fleet_id in fits and mine[o.fleet_id].at == step["at"]
               and o.count > 0 for o in pend):
            return None
        return f"land colonists from the transports at {step['at']}"
    if kind == "production":
        po = run.prod_pending.get(pid)
        if not po:
            return "submit production"
        for tech, ip in (step.get("research") or {}).items():
            if sum(int((e.get("research") or {}).get(tech, 0)) for e in po.colonies) < ip:
                return f"put at least {ip} IP into {tech.replace('_', ' ')}"
        return None
    if kind == "standing":
        want = step["want"]
        for o in pend:
            if not isinstance(o, orders.StandingOrder):
                continue
            if step.get("fleet") and o.fleet_id not in fits:
                continue
            if not step.get("fleet") and o.fleet_id is not None:
                continue
            if all(_get(vars(o), k) == v for k, v in want.items()):
                return None
        who = f"the {_what(step['fleet'])}" if step.get("fleet") else "your empire"
        return f"set the standing orders of {who} as asked"
    return None


def at_end_turn(lid: str | None, index: int, run, pid: str) -> list[str]:
    """Before End turn: the step must be an end_turn one, and every server-checked step since the last End turn must
    still hold (a later order may have undone an earlier one)."""
    st = steps(lid)
    if index >= len(st):
        return []
    if st[index]["do"] != "end_turn":
        return [f"finish this step of the tutorial first: {strip(st[index]['say'])}"]
    errors = []
    i = index - 1
    while i >= 0 and st[i]["do"] != "end_turn":
        if st[i]["do"] in SERVER_CHECKED:
            err = check(st[i], run, pid)
            if err:
                errors.append(f"step {i + 1}: {err}")
        i -= 1
    return list(reversed(errors))


def strip(html: str) -> str:
    out, skip = [], False
    for ch in html:
        if ch == "<":
            skip = True
        elif ch == ">":
            skip = False
        elif not skip:
            out.append(ch)
    return "".join(out)
