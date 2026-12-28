"""Groups that others cannot see, or cannot see clearly, and the sensors against it.

A cloaked group is not there for anybody else: nobody is stopped by it or stops it, it fights nobody, holds nothing, controls nothing and is told to nobody.
It is the owner who decides, with the standing order "cloak"; to fight, the group has to show itself. Without that order everything is as usual.

Data ("cloak"): units (a group of nothing but these can be cloaked), dim (upgrade: enemies see that groups are there and whether they are armed, not what they
are), full (upgrade: cloaking), scan {upgrade, radius}: free settled parts see enemy groups this far, clearly, also between the sites; net {upgrade, radius}:
near these parts nothing of the enemies' is cloaked, for anybody.

In the copy a seat gets, a group seen unclearly has no units, and the flag "dim": "armed" or "other".
"""
from __future__ import annotations

from gamekit.geometry import dist
from gamekit.state import NOBODY
from . import boats, foresight, illusions


def data(ctx) -> dict | None:
    return ctx.pack.blocks.get("cloak")


def _near(ctx, sid: str, pos, spec: dict) -> bool:
    """Is this place within reach of the sensors of that seat?"""
    return spec["upgrade"] in ctx.game.seat(sid).mods and any(dist(ctx.map.pos[p.parent], pos) <= spec["radius"] + 1e-9 for p in ctx.game.settled(sid) if p.owner == sid and p.holder is None)


def able(ctx, x) -> bool:
    d = data(ctx)
    return bool(d) and x.owner != NOBODY and d["full"] in ctx.game.seat(x.owner).mods and bool(x.units) and all(t in d["units"] for t in x.units) \
        and "prize" not in x.flags and "trade" not in x.flags and not illusions.is_one(x)


def wanted(ctx, x) -> bool:
    """Is it cloaked, as far as its owner knows?"""
    return able(ctx, x) and x.standing.get("cloak", ctx.game.seat(x.owner).standing.get("cloak")) == "on"


def veiled(ctx, x, at=None) -> bool:
    """Is it hidden from everybody else, where it is or at another place?"""
    if not data(ctx) or not wanted(ctx, x):
        return False
    at = at or x.pos
    return at is None or not any(_near(ctx, s.id, at, data(ctx)["net"]) for s in ctx.game.seats if ctx.game.enemies(x.owner, s.id))


def scanned(ctx, sid: str, x) -> bool:
    return bool(data(ctx)) and x.pos is not None and _near(ctx, sid, x.pos, data(ctx)["scan"])


def dimmed(ctx, sid: str, x) -> bool:
    """Does this seat see only that something is there?"""
    d = data(ctx)
    return bool(d) and x.owner != NOBODY and d["dim"] in ctx.game.seat(x.owner).mods and ctx.game.enemies(sid, x.owner) and not scanned(ctx, sid, x)


def look(ctx, sid: str, x) -> dict | None:
    """What a seat that can see the place of a group sees of it: None, {units}, or {units: {}, dim}."""
    if ctx.game.enemies(sid, x.owner) and veiled(ctx, x) or illusions.is_one(x) and sid != x.owner and not illusions.fools(ctx, sid, x.owner):
        return None
    if scanned(ctx, sid, x):
        return {"units": dict(x.units)}
    how = foresight.disguise(ctx, sid, x)
    if dimmed(ctx, sid, x):                                # (no numbers to be wrong about: then it is whether they are armed)
        armed = any(t in ctx.tagged("armed") for t in boats.face(ctx, x))
        return {"units": {}, "dim": "armed" if how == "stronger" or armed and how != "weaker" else "other"}
    return {"units": foresight.looks_like(boats.face(ctx, x), how)}
