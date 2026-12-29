"""What groups do to sites: settling, destroying stores of a captured site; and the changes at the end of a round.

Data ("land"): order (best kind first), wants {name: [kinds]}, carriers [{unit, kinds it alone may settle}], lots (people land in lots
of so many, or all of them).
Data ("raid"): actions {name: {store, rate (tag value of units) | null, clears}}.
Data ("upkeep"): people (store), capacity (attribute), by (attribute of the whole site that modifiers of capacity may name).
"""
from __future__ import annotations

from gamekit.blocks import Block, register
from . import capital, foresight, holds, illusions
from .ask import let_go, met_in
from .barrage import apart, armed_at


def check_orders(ctx, sid: str, actions: list[dict]) -> list[tuple[int, str]]:
    bad, landing = [], {}
    for i, a in enumerate(actions):
        err = None
        if a["do"] == "land":
            err = check_land(ctx, sid, a, landing.get(a["group"], 0))
            if not err:
                landing[a["group"]] = landing.get(a["group"], 0) + a["count"]
        elif a["do"] == "land_capital":
            err = capital.check_set_down(ctx, sid, a)
        elif a["do"] in ctx.pack.blocks.get("raid", {}).get("actions", {}):
            err = check_raid(ctx, sid, a)
        elif a["do"] == "standing":
            from .ask import check_standing
            g = ctx.game.groups.get(a["group"]) if a.get("group") else None
            err = check_standing(ctx, a) or (f"no such group {a['group']!r}" if a.get("group") and (g is None or g.owner != sid) else None)
        if err:
            bad.append((i, err))
    return bad


def check_land(ctx, sid: str, a: dict, landing: int = 0) -> str | None:
    """`landing`: how many the group's earlier orders already land elsewhere."""
    g = ctx.game.groups.get(a["group"])
    if g is None or g.owner != sid:
        return f"no such group {a['group']!r}"
    if illusions.is_one(g):
        return "an illusion carries nobody"
    if capital.carrier(ctx, sid) == g.id:
        return "the group carrying your capital cannot land people"
    if why := capital.blocked(ctx, sid, [g.id]):
        return why
    if a["count"] < 1:
        return "count must be at least 1"
    if (a.get("part") is None) == (a.get("want") is None):
        return "give either a part or a want"
    if a.get("want") is not None and a["want"] not in ctx.pack.blocks["land"]["wants"]:
        return f"want must be one of {sorted(ctx.pack.blocks['land']['wants'])}"
    lots = ctx.pack.blocks["land"].get("lots")
    if lots and a["count"] % lots and a["count"] < holds.people(ctx, g) - landing:
        return f"people land in groups of {lots} (or all that the group carries)"
    return None


@register("land")
class Land(Block):
    """People leave their carriers and settle a part of the site, or join their own people there."""
    needs = ("order", "wants", "carriers", "people")

    def run(self, ctx) -> bool:
        g, s = ctx.game, ctx.step
        for sid in sorted(g.orders):
            for a in g.orders[sid]:
                if a["do"] != "land":
                    continue
                x = g.groups.get(a["group"])
                why = check_land(ctx, sid, a)
                if why or x is None or x.site is None:
                    ctx.emit("land_failed", seat=sid, group=a["group"], name=x.name if x else "", reason=why or "the group is not at a site")
                    continue
                p, why = self._choose(ctx, sid, x, a)
                usable = [c for c in s["carriers"] if p is not None and (kind_for(ctx, sid, p) not in s["special"] or c.get("special"))]
                n = min(a["count"], sum(sum(holds.loads(x, c["unit"])) for c in usable))
                if p is None or n < 1:
                    ctx.emit("land_failed", seat=sid, group=x.id, name=x.name, reason=why or "no carriers available")
                    continue
                left, log = n, x.flags.get("log")
                for c in usable:                           # ordinary carriers first
                    left -= holds.leave(x, c["unit"], left)
                if not x.units:
                    del g.groups[x.id]
                new = p.owner is None
                if new:
                    p.owner, p.since = sid, g.round
                    if log:                                # (blocks/plagues.py)
                        p.flags["log"] = list(log)
                p.stores[s["people"]] = p.store(s["people"]) + n
                ctx.emit("landed", seat=sid, group=x.id, name=x.name, site=p.parent, part=p.index, count=n, new=new, people=p.store(s["people"]))
        return True

    @staticmethod
    def _choose(ctx, sid, x, a):
        s, site = ctx.step, ctx.game.sites[x.site]
        if not site.opened or sid not in site.known_by:
            return None, "you do not know this site"
        able = any(c.get("special") and x.count(c["unit"]) for c in s["carriers"])
        found = []
        for p in ctx.game.parts(site):
            if a.get("part") is not None and p.index != a["part"]:
                continue
            if p.owner is not None and (p.owner != sid or p.holder is not None) and not foresight.hidden(ctx, sid, p):
                continue
            kind = kind_for(ctx, sid, p)
            if kind is None or kind in s["special"] and not able:
                continue
            if a.get("want") is not None and p.attrs["type"] not in s["wants"][a["want"]]:
                continue
            found.append(p)
        if not found:
            return None, "no suitable place"
        p = min(found, key=lambda p: (s["order"].index(p.attrs["type"]), *(-p.attrs[k] for k in s["prefer"]), p.index))
        if foresight.hidden(ctx, sid, p):
            foresight.unmask(ctx, p, sid)
            met_in(ctx, p.parent, sid, p.owner)
            return None, "somebody lives there already, behind a mask"
        return p, None


def check_raid(ctx, sid: str, a: dict) -> str | None:
    site = ctx.game.sites.get(a["site"])
    if a["count"] < 1:
        return "count must be at least 1"
    if site is None or sid not in site.known_by or not ctx.game.parts(site):
        return f"you know nothing of {a['site']}"
    p = ctx.game.sites.get(f"{a['site']}/{a['part']}")
    if p is None or p.owner is None:
        return "nobody lives there"
    if p.owner == sid and p.holder is None:
        return "you cannot do that to your own people"
    return "someone else holds it" if p.holder not in (None, sid) else None


@register("raid")
class Raid(Block):
    """The holder of a captured site destroys one of its stores, at most as much as its units there can."""
    needs = ("actions", "only")

    def run(self, ctx) -> bool:
        g, name = ctx.game, ctx.step["only"]
        d = ctx.step["actions"][name]
        for sid in sorted(g.orders):
            used: dict[str, int] = {}
            for a in g.orders[sid]:
                if a["do"] != name:
                    continue
                p = g.sites.get(f"{a['site']}/{a['part']}")
                if p is None or p.owner is None or p.holder != sid:
                    ctx.emit("raid_failed", action=name, seat=sid, site=a["site"], part=a["part"], reason="you do not hold that site")
                    continue
                left = a["count"]
                if d.get("rate"):
                    can = sum(ctx.pack.units[t].get(d["rate"], 0) * n for x in g.groups_at(a["site"]) if x.owner == sid and not apart(ctx, x) for t, n in x.units.items())
                    left = can - used.get(a["site"], 0)
                n = max(0, min(a["count"], left, p.store(d["store"])))
                if not n and d.get("rate"):
                    ctx.emit("raid_failed", action=name, seat=sid, site=a["site"], part=a["part"], reason="no armed units left there to do it")
                    continue
                used[a["site"]] = used.get(a["site"], 0) + n
                p.stores[d["store"]] = p.store(d["store"]) - n
                ctx.emit("raided", action=name, seats=[sid, p.owner], by=sid, owner=p.owner, site=a["site"], part=a["part"], destroyed=n,
                         asked=a["count"], left=p.store(d["store"]))
                if d.get("clears"):
                    met_in(ctx, a["site"], *sorted((sid, p.owner)))
                    if p.store(d["store"]) <= 0:
                        ctx.emit("abandoned", seats=[sid, p.owner], site=p.parent, part=p.index)
                        p.clear()
        return True


@register("upkeep")
class Upkeep(Block):
    """Captured sites whose holder has no armed units left change hands or go back; people over capacity are lost; empty
    sites are abandoned."""
    needs = ("people", "capacity")

    def run(self, ctx) -> bool:
        g, s = ctx.game, ctx.step
        for site in g.top_sites():
            for p in g.parts(site):
                if p.owner is None:
                    continue
                if p.holder is not None and not armed_at(ctx, site.id, p.holder):
                    rivals = [x.id for x in g.seats if x.id not in (p.owner, p.holder) and armed_at(ctx, site.id, x.id)]
                    if not armed_at(ctx, site.id, p.owner) and len(rivals) == 1:
                        let_go(ctx, p, "taken", rivals[0])
                        p.holder, p.held_since = rivals[0], g.round
                        ctx.emit("captured", seats=[p.owner, rivals[0]], site=site.id, part=p.index, by=rivals[0])
                        met_in(ctx, site.id, *sorted((p.owner, rivals[0])))
                    else:
                        let_go(ctx, p, "left")
                        p.holder = p.held_since = None
                        ctx.emit("freed", seats=[p.owner], site=site.id, part=p.index)
                over = p.store(s["people"]) - capacity(ctx, p, s["capacity"])
                if over > 0 and not ctx.pack.blocks["produce"].get("crowding"):
                    p.stores[s["people"]] -= over
                    ctx.emit("overcrowded", seats=[p.owner], site=site.id, part=p.index, lost=over)
                if p.store(s["people"]) <= 0:
                    let_go(ctx, p, "empty")
                    ctx.emit("abandoned", seats=[p.owner], site=site.id, part=p.index)
                    p.clear()
        return True


def capacity(ctx, p, attr: str, who: str | None = None) -> int:
    """How many people a part holds, for its owner or for `who`. Modifiers may change site.capacity, and
    site.capacity.<value> for one value of the attribute `by` of the whole site."""
    who, by = who or p.owner, ctx.pack.blocks["upkeep"].get("by")
    n = ctx.value("site.capacity", p.attrs[attr], who)
    n = ctx.value(f"site.capacity.{ctx.game.sites[p.parent].attrs[by]}", n, who) if by else n
    own = ctx.pack.blocks["upkeep"].get("by_part")         # (and for one value of this attribute of the part itself)
    return ctx.value(f"site.capacity.{p.attrs[own]}", n, who) if own else n


def kind_for(ctx, sid: str, p) -> str | None:
    """The kind this part counts as when the seat settles there or its people grow (None: not for them at all).
    Modifiers may change site.counts_as.<kind>."""
    return ctx.value(f"site.counts_as.{p.attrs['type']}", p.attrs["type"], sid)
