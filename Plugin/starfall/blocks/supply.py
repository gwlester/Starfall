"""Supply: how far from its settled sites and its entry point a seat's groups may go.

Data ("supply_range"): range (value supply.range).
"""
from __future__ import annotations

from gamekit.geometry import EPS, Point, dist
from gamekit.state import NOBODY


def reach_of(ctx, sid: str) -> float | None:
    if sid == NOBODY:                                      # nobody's units need no supply
        return None
    return ctx.value("supply.range", ctx.pack.blocks["supply_range"]["range"], sid)


def in_range(ctx, sid: str, p: Point) -> bool:
    limit = reach_of(ctx, sid)
    if limit is None:
        return True
    src = {ctx.map.pos[s.parent] for s in ctx.game.settled(sid) if s.holder is None} | {ctx.map.entry(ctx.game.seat(sid).entry)}
    return any(dist(q, p) <= limit + EPS for q in src)
