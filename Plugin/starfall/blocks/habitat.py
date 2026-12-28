"""Places to live that are brought by ship: a unit unfolds at a site and becomes a part of it, empty until people land there.

There is one for each site, after its other parts. It is a part like any other, of a kind of its own. Seats that know the site learn of it when they
have somebody there.

Data ("habitat"): unit, kind (of the new part) and attrs {what it is like}, attr and value (how such a part is told from others).
Order "unfold" {group}. Mark "habitats": {part: [seats that know of it]}. Steps: "act" is unfold (before people land) or look (at the end of the round).
"""
from __future__ import annotations

from gamekit.blocks import Block, register
from gamekit.state import NOBODY, Site


def data(ctx) -> dict | None:
    return ctx.pack.blocks.get("habitat")


def at(ctx, site: str):
    """The one at this site, if there is one."""
    d = data(ctx)
    return next((p for p in ctx.game.parts(site) if p.attrs.get(d["attr"]) == d["attrs"][d["attr"]]), None) if d else None


def unseen(ctx, sid: str, here: set) -> list[str]:
    """Parts this seat knows nothing of."""
    return [i for i, who in ctx.game.marks.get("habitats", {}).items() if sid not in who and ctx.game.sites[i].parent not in here]


def check_orders(ctx, sid: str, actions: list[dict]) -> list[tuple[int, str]]:
    """Only what the seat knows about its own group: the rest is seen when it is done."""
    bad = []
    for i, a in enumerate(actions):
        if a["do"] == "unfold":
            g = ctx.game.groups.get(a["group"])
            if g is None or g.owner != sid:
                bad.append((i, f"no such group {a['group']!r}"))
            elif not g.count(data(ctx)["unit"]):
                bad.append((i, "nothing in the group can unfold"))
    return bad


def why_not(ctx, sid: str, x) -> str | None:
    from .barrage import armed_at
    g = ctx.game
    if x.site is None:
        return "the group is not at a site"
    if sid not in g.sites[x.site].known_by:
        return "you do not know this site"
    if any(armed_at(ctx, x.site, s.id) for s in g.seats if g.enemies(sid, s.id)) or armed_at(ctx, x.site, NOBODY):
        return "armed enemies are there"
    return "there is one already" if at(ctx, x.site) else None


@register("habitat")
class Habitat(Block):
    needs = ("act", "unit", "kind", "attrs", "attr")

    def run(self, ctx) -> bool:
        from .fog import around
        g, d = ctx.game, ctx.step
        if d["act"] == "look":
            for i, who in g.marks.get("habitats", {}).items():
                who += [s.id for s in g.seats if s.id not in who and g.sites[i].parent in around(g, s.id)]
            return True
        for sid in sorted(g.orders):
            for a in g.orders[sid]:
                if a["do"] != "unfold":
                    continue
                x = g.groups.get(a["group"])
                if x is None or x.owner != sid or not x.count(d["unit"]):
                    ctx.emit("unfold_failed", seat=sid, group=a["group"], name=x.name if x else "", reason="it was lost before")
                    continue
                if why := why_not(ctx, sid, x):
                    ctx.emit("unfold_failed", seat=sid, group=x.id, name=x.name, site=x.site, reason=why)
                    continue
                n = len(g.parts(x.site))
                p = g.sites[f"{x.site}/{n}"] = Site(f"{x.site}/{n}", d["kind"], parent=x.site, index=n, attrs=dict(d["attrs"]))
                g.marks.setdefault("habitats", {})[p.id] = [sid]
                ctx.emit("unfolded", seat=sid, site=x.site, part=n, name=x.name)
                x.lose(d["unit"], 1)
                if not x.units:
                    del g.groups[x.id]
        return True
