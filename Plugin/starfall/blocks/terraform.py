"""Making a settled part of a site into a better kind: a work that takes rounds, and fewer the more is put into it.

Data ("terraform"): attr, works {kind: {to, requires, work, least, most}}. What is put in stays in: every round the work goes on by
all that has been put in so far, and is done when that adds up to `work`. So `work` 60 takes 12 rounds with 5, 6 with 10, 4 with 15.
`least`: the smallest first payment; `most`: what is put in altogether (it sets the shortest time).
The site pays out of its own income when it produces (entry "terraform": n). A part's flag "works" {from, put, done}.
"""
from __future__ import annotations

from gamekit.blocks import Block, register


def data(ctx) -> dict | None:
    d = ctx.pack.blocks.get("terraform")
    return d if d and d.get("works") else None


def job(ctx, sid: str, p) -> dict | None:
    """What this seat could do here now."""
    d = data(ctx)
    it = d and d["works"].get(p.attrs.get(d["attr"]))
    return it if it and p.owner == sid and p.holder is None and it["requires"] in ctx.game.seat(sid).mods else None


def put_in(p) -> int:
    return p.flags.get("works", {}).get("put", 0)


def progress(ctx, p) -> dict | None:
    """How a work stands: {to, put, left (rounds)}."""
    w = p.flags.get("works")
    if not w or not data(ctx):
        return None
    it = data(ctx)["works"][w["from"]]
    return {"to": it["to"], "put": w["put"], "left": -(-(it["work"] - w["done"]) // w["put"])}


def offer(ctx, sid: str, p) -> dict | None:
    """What a producing site may put in: {to, put, least (now), most (now), work (what is left of it)}."""
    it = job(ctx, sid, p)
    if it is None:
        return None
    put = put_in(p)
    return {"to": it["to"], "put": put, "least": max(0, it["least"] - put), "most": it["most"] - put, "work": it["work"] - p.flags.get("works", {}).get("done", 0)}


def wrong(ctx, sid: str, p, n) -> str | None:
    it = job(ctx, sid, p)
    if not isinstance(n, int) or n < 0:
        return "terraform must be a whole number, 0 or more"
    if it is None:
        return "nothing can be terraformed here"
    if put_in(p) + n < it["least"]:
        return f"terraforming starts with at least {it['least']}"
    return f"terraforming takes only {it['most'] - put_in(p)} more" if put_in(p) + n > it["most"] else None


def put(ctx, sid: str, p, n: int) -> None:
    w = p.flags.setdefault("works", {"from": p.attrs[data(ctx)["attr"]], "put": 0, "done": 0})
    w["put"] += n
    ctx.emit("works_paid", seat=sid, site=p.parent, part=p.index, paid=n, put=w["put"])


@register("terraform")
class Terraform(Block):
    needs = ("attr", "works")

    def check(self, pack, step) -> list[str]:
        return super().check(pack, step) + [f"no upgrade {w['requires']!r}" for w in step.get("works", {}).values() if w["requires"] not in pack.modifiers]

    def run(self, ctx) -> bool:
        d = ctx.step
        for site in ctx.game.top_sites():
            for p in ctx.game.parts(site):
                w = p.flags.get("works")
                if not w or p.holder is not None:          # (it stands still while somebody else holds the place)
                    continue
                kind = p.attrs[d["attr"]]
                w["done"] += w["put"]
                if kind != w["from"] or w["done"] >= d["works"][kind]["work"]:
                    del p.flags["works"]
                    if kind == w["from"]:
                        p.attrs[d["attr"]] = d["works"][kind]["to"]
                        ctx.emit("terraformed", seat=p.owner, site=p.parent, part=p.index, was=kind, now=p.attrs[d["attr"]], paid=w["put"])
        return True
