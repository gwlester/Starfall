"""Tutorial mode (ToDo 8): a scripted practice game. The steps live in data/tutorial.json and are used by both the
screen and this module. Here the server checks the steps that change orders or fleets, the final word: when the learner
asks to go on, and again at End turn for every step of that turn."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from engine import orders

DATA = Path(__file__).resolve().parent.parent / "data" / "tutorial.json"
SERVER_CHECKED = ("split", "move", "debark", "production")


@lru_cache(maxsize=1)
def script() -> dict:
    return json.loads(DATA.read_text())


def steps() -> list[dict]:
    return script()["steps"]


def matches(ships: dict, spec: dict | None) -> bool:
    """Whether a fleet's ships fit a step's `fleet` spec ({"only": type})."""
    if not spec:
        return True
    have = {k for k, n in ships.items() if n > 0}
    return have == {spec["only"]}


def check(step: dict, run, pid: str) -> str | None:
    """None when the step is done in the game as it stands (orders given, fleets as asked); else what is missing."""
    g = run.game
    kind = step["do"]
    mine = {f.id: f for f in g.fleets_of(pid)}
    pend = run.pending.get(pid, orders.OrderSet()).orders
    if kind == "split":
        fits = [f for f in mine.values() if matches(f.ships, step.get("fleet"))]
        if len(fits) < 2 or not any(sum(f.ships.values()) == step["count"] for f in fits):
            return f"split the {step['fleet']['only']}s: move {step['count']} of them into a new fleet"
        return None
    if kind == "move":
        if any(isinstance(o, orders.MoveOrder) and o.destination == step["to"] and o.fleet_id in mine
               and matches(mine[o.fleet_id].ships, step.get("fleet")) for o in pend):
            return None
        return f"send a {step['fleet']['only']} fleet to {step['to']}"
    if kind == "debark":
        if any(isinstance(o, orders.DebarkOrder) and o.fleet_id in mine and mine[o.fleet_id].at == step["at"]
               and matches(mine[o.fleet_id].ships, step.get("fleet")) and o.count > 0 for o in pend):
            return None
        return f"land colonists from the transports at {step['at']}"
    if kind == "production":
        return None if pid in run.prod_pending else "submit production"
    return None


def at_end_turn(index: int, run, pid: str) -> list[str]:
    """Before End turn: the step must be an end_turn one, and every server-checked step since the last End turn must
    still hold (a later order may have undone an earlier one)."""
    st = steps()
    if index >= len(st) or st[index]["do"] != "end_turn":
        if index < len(st):
            return [f"finish this step of the tutorial first: {strip(st[index]['say'])}"]
        return []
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
