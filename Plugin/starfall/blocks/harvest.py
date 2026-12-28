"""Swarms: things settled parts build around their site, that earn by what kind of site it is.

A swarm has a few pieces, for the whole site, whoever builds them. They are paid for bit by bit, as each part's income allows; what is paid for a piece
that no longer fits comes back with the next income. A complete swarm is seen by everybody; one that is not, only by those who are there.
A siege breaks a piece, and so does a disaster that sweeps the site; a shield prevents both. Who holds the part has the income, and can cut pieces down.

Data ("harvest"): requires (upgrade), store (the pieces a part has), parts (pieces of a site at most), cost (of one), attr (of the site) and earns {value: points
for each piece at each production}. A part's flag "swarm" is what is paid toward its next piece.
"""
from __future__ import annotations

FLAG = "swarm"


def data(ctx) -> dict | None:
    return ctx.pack.blocks.get("harvest")


def pieces(ctx, site: str) -> int:
    return sum(p.store(data(ctx)["store"]) for p in ctx.game.parts(site))


def full(ctx, site: str) -> bool:
    return pieces(ctx, site) >= data(ctx)["parts"]


def rate(ctx, site: str) -> int:
    """What one piece earns there."""
    d = data(ctx)
    return d["earns"].get(ctx.game.sites[site].attrs.get(d["attr"]), 0)


def earned(ctx, p) -> int:
    return p.store(data(ctx)["store"]) * rate(ctx, p.parent) if data(ctx) else 0


def back(ctx, p) -> int:
    """What was paid for a piece that has no place any more."""
    return p.flags.get(FLAG, 0) if data(ctx) and p.holder is None and full(ctx, p.parent) else 0


def seen(ctx, sid: str, here: set) -> dict[str, int]:
    """{part: pieces} of the swarms of others this seat can see."""
    d = data(ctx)
    return {i: p.store(d["store"]) for i, p in ctx.game.sites.items() if p.parent and p.store(d["store"]) and (p.parent in here or full(ctx, p.parent))} if d else {}


def complete(ctx) -> list[str]:
    return sorted({p.parent for p in ctx.game.sites.values() if p.parent and p.store(data(ctx)["store"]) and full(ctx, p.parent)})


def offer(ctx, sid: str, p) -> dict | None:
    """What a producing part may put in: {put, most, cost (of a piece), pieces (of the site), parts, earns (a piece)}."""
    d = data(ctx)
    if not d or p.holder is not None or p.owner != sid or d["requires"] not in ctx.game.seat(sid).mods or full(ctx, p.parent):
        return None
    put, n = p.flags.get(FLAG, 0), pieces(ctx, p.parent)
    return {"put": put, "most": (d["parts"] - n) * d["cost"] - put, "cost": d["cost"], "pieces": n, "parts": d["parts"], "earns": rate(ctx, p.parent)}


def wrong(ctx, sid: str, p, n) -> str | None:
    d = data(ctx)
    if not isinstance(n, int) or n < 0:
        return "swarm must be a whole number, 0 or more"
    if not d or p.holder is not None or p.owner != sid or d["requires"] not in ctx.game.seat(sid).mods:
        return "no swarm can be built here"
    # (not what others have built since: that would undo all this site was told to do. It comes back instead)
    most = (d["parts"] - p.store(d["store"])) * d["cost"] - p.flags.get(FLAG, 0)
    return f"the swarm takes only {most} more" if n > most else None


def put(ctx, sid: str, p, n: int) -> None:
    d, was = data(ctx), pieces(ctx, p.parent)
    paid, new = p.flags.get(FLAG, 0) + n, 0
    while paid >= d["cost"] and was + new < d["parts"]:
        paid, new = paid - d["cost"], new + 1
    p.stores[d["store"]] = p.store(d["store"]) + new
    p.flags[FLAG] = paid
    if not paid:
        del p.flags[FLAG]
    ctx.emit("swarm_paid", seat=sid, site=p.parent, part=p.index, paid=n, put=paid, new=new, pieces=was + new)
    if new and was + new >= d["parts"]:
        ctx.emit("dimmed", seats=[s.id for s in ctx.game.seats], site=p.parent)


def broken(ctx, p, seats: list, why: str) -> None:
    """One piece is lost."""
    d = data(ctx)
    if d and p.store(d["store"]):
        p.stores[d["store"]] -= 1
        ctx.emit("swarm_broken", seats=sorted(seats), site=p.parent, part=p.index, owner=p.owner, why=why, left=pieces(ctx, p.parent))
