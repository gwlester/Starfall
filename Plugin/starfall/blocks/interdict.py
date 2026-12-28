"""Gravity wells: enemies that come near are stopped at the edge for the rest of the round, and cannot use gates inside.

Data ("interdict"): radius, store (a well at a settled part), slip (tag: groups of nothing but such units pass freely), ships {requires, class}: with that
upgrade, units of this class or more that rest at a site at the start of the round do the same.
"""
from __future__ import annotations

from gamekit.geometry import Point, dist
from gamekit.state import NOBODY
from . import illusions


def data(ctx) -> dict | None:
    return ctx.pack.blocks.get("interdict")


def wells(ctx, sid: str) -> list[tuple[str, str]]:
    """(site, whose) for every well against this seat."""
    d, g, out = data(ctx), ctx.game, set()
    if not d:
        return []
    for p in g.sites.values():
        if p.owner and p.holder is None and p.store(d["store"]) and g.enemies(sid, p.owner):
            out.add((p.parent, p.owner))
    big = ctx.tagged("armed") - ctx.tagged("immobile")
    able = {s.id for s in g.seats if d["ships"]["requires"] in s.mods}
    for x in g.groups.values():
        if x.owner in able and x.owner != NOBODY and x.site and not x.route and not illusions.is_one(x) and g.enemies(sid, x.owner) and (x.arrived or 0) < g.round \
                and any(ctx.pack.units[t]["class"] >= d["ships"]["class"] and t in big for t in x.units):
            out.add((x.site, x.owner))
    return sorted(out)


def slips(ctx, x) -> bool:
    free = ctx.tagged(data(ctx)["slip"])
    return all(t in free for t in x.units)


def held_at(ctx, sid: str, p: Point) -> str | None:
    """Whose well is this place in, for that seat?"""
    d = data(ctx)
    return next((who for s, who in wells(ctx, sid) if dist(ctx.map.pos[s], p) <= d["radius"] + 1e-9), None) if d else None
