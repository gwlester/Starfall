"""People of captured parts report to the seat they belong to (an experiment: rule "resistance").

Without this rule, the owner of a captured part sees everything at its site. With it, the owner is told what groups are there, what is paid for upgrades
and what is built, and a report may be missing or wrong (gamekit.blocks.informers). Of a payment that is reported, a share counts for the owner too.

Data ("resistance"): what informers needs, share (one point in so many of a payment), people (the store that is people). An entry of a producing captured
part may have "watch": points paid to keep things quiet until it produces again.
A part's flags: "watch", and "were" (how many people there were when it was captured). Marks: "heard" (what was produced this round, only until this
block's step) and "told" {seat: {site: {round, groups [{owner, units} or {owner, dim}]}}}, the reports of this round.
"""
from __future__ import annotations

from gamekit.blocks import Block, informers, register
from gamekit.state import NOBODY
from . import cloak


def data(ctx) -> dict | None:
    return ctx.pack.blocks.get("resistance")


def quiet(ctx, sid: str, p) -> dict | None:
    """What the holder can pay at this part: {now: what it paid last}."""
    return {"now": p.flags.get("watch", 0)} if data(ctx) and p.holder == sid and p.owner not in (None, NOBODY, sid) else None


def wrong(ctx, sid: str, p, n) -> str | None:
    if not isinstance(n, int) or n < 0:
        return "watch must be a whole number, 0 or more"
    return None if not n or quiet(ctx, sid, p) else "there is nobody to keep quiet here"


def made(ctx, p, sid: str, pay: dict, units: dict) -> None:
    """A captured part has produced: its people will tell."""
    if data(ctx) and p.holder == sid and p.owner not in (None, NOBODY):
        ctx.game.marks.setdefault("heard", []).append({"owner": p.owner, "by": sid, "part": p.id, "pay": {m: n for m, n in pay.items() if n}, "units": {t: n for t, n in units.items() if n}})


def chance(ctx, p) -> int:
    d, armed = data(ctx), ctx.tagged("armed")
    guards = sum(n for x in ctx.game.groups_at(p.parent) if x.owner == p.holder and "phantom" not in x.flags for t, n in x.units.items() if t in armed)
    return informers.chance(d, guards, p.flags.get("watch", 0), p.store(d["people"]) / max(1, p.flags.get("were", 1)))


def credit(ctx, sid: str, m: str, n: int) -> tuple[int, bool]:
    """Points toward an upgrade that a seat did not pay itself: (how many count, does it have the upgrade now?)."""
    from . import produce
    g, seat = ctx.game, ctx.game.seat(sid)
    if n < 1 or m in seat.mods or "against" in produce.rules(ctx)["upgrades"][m] or not produce.is_open(ctx, sid, m):
        return 0, False
    before = max([p.paid.get(sid, {}).get(m, 0) for p in produce.mine(ctx, sid)] or [0]) + seat.banked.get(m, 0)
    n = min(n, produce.price_for(ctx, sid, m) - before)
    if before + n < produce.price_for(ctx, sid, m):
        seat.banked[m] = seat.banked.get(m, 0) + max(0, n)
        return max(0, n), False
    seat.mods.append(m)
    seat.banked.pop(m, None)
    for p in g.sites.values():
        p.paid.get(sid, {}).pop(m, None)
    return max(0, n), True


@register("resistance")
class Resistance(Block):
    """At the end of the round, when everybody is where they will be seen."""

    def run(self, ctx) -> bool:
        from .fog import around
        g, d, rng = ctx.game, data(ctx), ctx.game.rng
        for p in g.sites.values():
            if p.holder is None:
                p.flags.pop("watch", None), p.flags.pop("were", None)
            elif p.owner:
                p.flags.setdefault("were", max(1, p.store(d["people"])))
        for h in g.marks.pop("heard", []):
            p = g.sites[h["part"]]
            if p.owner != h["owner"] or p.holder != h["by"] or not p.store(d["people"]) or g.seat(p.owner).status != "active":
                continue
            n = chance(ctx, p)
            paid, units, shared, got = informers.counts(rng, d, h["pay"], n), informers.counts(rng, d, h["units"], n), {}, []
            for m in paid:                                 # (what they could smuggle out is worth the same however well they counted)
                more, new = credit(ctx, p.owner, m, (2 * h["pay"][m] + d["share"]) // (2 * d["share"]))
                if more:
                    shared[m] = more
                if new:
                    got.append(m)
            if paid or units:
                ctx.emit("overheard", seat=p.owner, site=p.parent, part=p.index, by=h["by"], pay=paid, built=units, shared=shared, acquired=got)
        told: dict = {}
        for p in sorted((p for p in g.sites.values() if p.owner and p.holder and p.store(d["people"])), key=lambda p: (p.owner, p.parent, -chance(ctx, p), p.index)):
            if p.owner == NOBODY or p.parent in told.get(p.owner, {}) or p.parent in around(g, p.owner, held=False):
                continue
            n, out = chance(ctx, p), []
            for x in sorted(g.groups_at(p.parent), key=lambda x: x.id):
                if x.owner == p.owner or (seen := cloak.look(ctx, p.owner, x)) is None:
                    continue
                if "dim" in seen:
                    if informers.heard(rng, d, n):
                        out.append({"owner": x.owner, "units": {}, "dim": seen["dim"]})
                elif units := informers.counts(rng, d, seen["units"], n, together=True):
                    out.append({"owner": x.owner, "units": units})
            told.setdefault(p.owner, {})[p.parent] = {"round": g.round, "groups": out}
        g.marks["told"] = told
        return True


def reports(ctx, sid: str) -> dict:
    return ctx.game.marks.get("told", {}).get(sid, {})
