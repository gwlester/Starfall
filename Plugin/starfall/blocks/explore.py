"""Exploring a site: a risk for units that arrive alone, then its parts (made by dice the first time) become known.

Data: die, lost_upto, at_risk (tag), escort (tag that removes the risk), parts {kind, count, make}. `count` and each item
of `make` roll on a table of [from, to, result] rows, chosen "by" an attribute of the site or of the part itself."""
from __future__ import annotations

from gamekit import values
from gamekit.state import Site
from gamekit.blocks import Block, register
from . import cloak, foresight, holds, illusions, travel


@register("explore")
class Explore(Block):
    needs = ("die", "lost_upto", "at_risk", "escort", "parts")

    def run(self, ctx) -> bool:
        g, s = ctx.game, ctx.step
        skip = {(sid, x) for sid, acts in g.orders.items() for a in acts if a["do"] == "skip" for x in a["sites"]}
        jobs = {(x.owner, x.site) for x in g.groups.values() if x.site and x.arrived == g.round and not illusions.is_one(x) and g.seat(x.owner).status == "active"}
        risky = sorted((u for u, d in ctx.pack.units.items() if s["at_risk"] in d.get("tags", [])), key=list(ctx.pack.units).index)
        for sid, name in sorted(jobs - skip):
            site, here = g.sites[name], [x for x in g.groups_at(name) if x.owner == sid and not illusions.is_one(x)]
            if sid not in site.known_by and all(travel.charted(ctx, x, every=True) for x in here):
                continue                                   # (they were stopped here on their way, and are no explorers)
            new, lost, gone = sid not in site.known_by, {}, 0
            if new and not any(ctx.has_unit(x, s["escort"]) for x in here):
                for x in here:
                    for t in risky:
                        for _ in range(x.count(t)):
                            if g.rng.roll(s["die"], "explore") <= s["lost_upto"]:
                                gone += holds.lose(ctx, x, t)
                                lost[t] = lost.get(t, 0) + 1
                    if not x.units:
                        del g.groups[x.id]
                here = [x for x in here if x.units]
                holds.tell(ctx, sid, name, gone)
            if not here:
                ctx.emit("explore_failed", seat=sid, site=name, lost=lost)
                continue
            opened = not site.opened
            if opened:
                self._open(ctx, site)
            if new:
                site.known_by.append(sid)
            ctx.emit("explored", seat=sid, site=name, attrs=dict(site.attrs), first=new, opened=opened, lost=lost,
                     parts=[dict(p.attrs) for p in g.parts(site)],
                     groups=[{"owner": x.owner, **seen, "merged": x.merged} for x in g.groups_at(name) if x.owner != sid and (seen := cloak.look(ctx, sid, x))],
                     settled=[{"owner": owner, "part": p.index, "stores": dict(stores)} for p in g.parts(site) if p.owner != sid for owner, stores in [foresight.face(ctx, sid, p)] if owner])
        return True

    @staticmethod
    def _open(ctx, site: Site) -> None:
        d = ctx.step["parts"]
        site.opened = True

        def roll(rule, attrs):
            n = ctx.game.rng.roll(rule["die"], "contents")
            key = attrs[rule["by"]]
            return n <= rule["upto"][key] if "upto" in rule else values.row(rule["table"][key], n)
        for i in range(roll(d["count"], site.attrs)):
            attrs: dict = {}
            for rule in d["make"]:
                attrs[rule["attr"]] = roll(rule, {**{f"site.{k}": v for k, v in site.attrs.items()}, **attrs})
            p = Site(f"{site.id}/{i}", d["kind"], parent=site.id, index=i, attrs=attrs)
            ctx.game.sites[p.id] = p
