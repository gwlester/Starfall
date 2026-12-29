"""Buoys that groups leave behind on their way, and that tell their owner who passes (an experiment: rule "buoys").

They are made where a site produces, go into the seat's store ("points" of the seat) and are laid by an order {"do": "lay", "group", "share"}: at that
percentage of the way the group flies this round. Whoever flies through their range is reported, with where it came in and where it was last. Armed
enemies that pass very close destroy them: the owner learns that it is silent.

Data ("buoys"): requires, cost, life (rounds), range, found (how close armed enemies have to pass), units (that can lay them, besides mobile armed
ones). Values modifiers may change: "buoys.life", "buoys.range"; a buoy that is out already gets better too.
Mark "buoys": [{owner, pos, since}]. Mark "flown": {group: the way it flew this round}, there only between the movement and this block's step.
"""
from __future__ import annotations

import math

from gamekit.blocks import Block, register
from gamekit.geometry import dist, path_length, point_along
from gamekit.state import NOBODY
from . import cloak, illusions

STORE = "buoys"


def data(ctx) -> dict | None:
    return ctx.pack.blocks.get("buoys")


def reach(ctx, sid: str) -> float:
    return ctx.value("buoys.range", data(ctx)["range"], sid)


def life(ctx, sid: str) -> int:
    return ctx.value("buoys.life", data(ctx)["life"], sid)


def of(ctx, sid: str) -> list[dict]:
    return [b for b in ctx.game.marks.get("buoys", []) if b["owner"] == sid]


def known(ctx, sid: str) -> list[dict]:
    return [dict(b) for b in of(ctx, sid)]


def sees(ctx, sid: str, x) -> bool:
    """Is this group within range of a buoy of the seat?"""
    return bool(data(ctx)) and x.pos is not None and any(dist(b["pos"], x.pos) <= reach(ctx, sid) + 1e-9 for b in of(ctx, sid))


def can_lay(ctx, x) -> int:
    """How many this group can lay in one round: one for each ship that is able to."""
    if not data(ctx) or illusions.is_one(x) or "prize" in x.flags:
        return 0
    able = set(data(ctx)["units"]) | ctx.tagged("armed") - ctx.tagged("immobile")
    return sum(n for t, n in x.units.items() if t in able)


def offer(ctx, sid: str, p) -> dict | None:
    d = data(ctx)
    return {"cost": d["cost"]} if d and d["requires"] in ctx.game.seat(sid).mods and p.holder is None else None


def view(ctx, sid: str) -> dict:
    n = life(ctx, sid)
    return {"store": ctx.game.seat(sid).points.get(STORE, 0), "range": reach(ctx, sid), "life": n,
            "out": [{"pos": b["pos"], "left": max(1, n - (ctx.game.round - 1 - b["since"]))} for b in of(ctx, sid)]}


def check_orders(ctx, sid: str, actions: list[dict]) -> list[tuple[int, str]]:
    """(after the groups were reorganized)"""
    bad, laid, by = [], 0, {}
    for i, a in enumerate(actions):
        if a["do"] != "lay":
            continue
        x, n = ctx.game.groups.get(a["group"]), a.get("share", 100)
        if x is None or x.owner != sid:
            bad.append((i, f"no such group {a['group']!r}"))
            continue
        laid, by[x.id] = laid + 1, by.get(x.id, 0) + 1
        if not isinstance(n, int) or not 0 <= n <= 100:
            bad.append((i, "a buoy is laid at 0 to 100 percent of the way"))
        elif not can_lay(ctx, x):
            bad.append((i, "that group cannot lay buoys"))
        elif by[x.id] > can_lay(ctx, x):
            bad.append((i, "each ship lays one buoy a turn"))
        elif laid > ctx.game.seat(sid).points.get(STORE, 0):
            bad.append((i, "you have no more buoys"))
    return bad


def chord(way: list, c, r: float) -> tuple[float, float] | None:
    """The first and the last place of a way inside a circle, as distances along it."""
    first, last, gone = None, None, 0.0
    for a, b in zip(way, way[1:]):
        seg = dist(a, b)
        if seg <= 1e-9:
            continue
        ux, uy, fx, fy = (b[0] - a[0]) / seg, (b[1] - a[1]) / seg, a[0] - c[0], a[1] - c[1]
        B = fx * ux + fy * uy
        disc = B * B - (fx * fx + fy * fy - r * r)
        if disc >= 0:
            lo, hi = max(0.0, -B - math.sqrt(disc)), min(seg, -B + math.sqrt(disc))
            if lo <= hi:
                first, last = gone + lo if first is None else first, gone + hi
        gone += seg
    return None if first is None else (first, last)


@register("buoys")
class Buoys(Block):
    """After the movement: what passed, what was found and destroyed, what is worn out, and then those laid now."""

    def run(self, ctx) -> bool:
        g = ctx.game
        flown = {i: [tuple(p) for p in way] for i, way in g.marks.pop("flown", {}).items() if i in g.groups and path_length([tuple(p) for p in way]) > 1e-6}
        lost = self._passing(ctx, flown)
        rest = []
        for b in g.marks.get("buoys", []):
            if (b["owner"], tuple(b["pos"])) in lost:
                continue
            if g.round - b["since"] >= life(ctx, b["owner"]):
                ctx.emit("buoy_ended", seat=b["owner"], pos=b["pos"])
            elif g.seat(b["owner"]).status not in ("out", "removed"):
                rest.append(b)
        for sid in sorted(g.orders):
            store = g.seat(sid).points
            for a in g.orders[sid]:
                x = g.groups.get(a["group"]) if a["do"] == "lay" else None
                if x is None or x.owner != sid or x.pos is None or store.get(STORE, 0) < 1:
                    continue
                way = flown.get(x.id)
                p = point_along(way, path_length(way) * a.get("share", 100) / 100)[0] if way else x.pos
                store[STORE] -= 1
                rest.append({"owner": sid, "pos": [round(p[0], 3), round(p[1], 3)], "since": g.round})
                ctx.emit("buoy_laid", seat=sid, group=x.id, name=x.name, pos=rest[-1]["pos"])
        if rest or "buoys" in g.marks:
            g.marks["buoys"] = rest
        return True

    @staticmethod
    def _passing(ctx, flown: dict) -> set:
        g, lost, near = ctx.game, set(), data(ctx)["found"]
        armed = ctx.tagged("armed")
        for sid in sorted({b["owner"] for b in g.marks.get("buoys", [])}):
            mine, r = of(ctx, sid), reach(ctx, sid)
            for i, way in sorted(flown.items()):
                x = g.groups[i]
                if not g.enemies(sid, x.owner) or x.owner == NOBODY or (seen := cloak.look(ctx, sid, x)) is None:
                    continue                               # (a cloaked one does not show itself by firing)
                if inside := [q for b in mine if (q := chord(way, b["pos"], r))]:
                    a, z = (point_along(way, d)[0] for d in (min(q[0] for q in inside), max(q[1] for q in inside)))
                    ctx.emit("passed", seat=sid, by=x.owner, start=[round(v, 3) for v in a], to=[round(v, 3) for v in z], **seen)
                if any(t in armed for t in x.units) and not illusions.is_one(x):
                    for b in mine:
                        if (sid, tuple(b["pos"])) not in lost and chord(way, b["pos"], near):
                            lost.add((sid, tuple(b["pos"])))
                            ctx.emit("buoy_silent", seat=sid, pos=b["pos"])
                            ctx.emit("buoy_shot", seat=x.owner, group=x.id, name=x.name, pos=b["pos"])
        return lost
