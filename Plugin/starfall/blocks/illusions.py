"""Things that are not there: groups and settled parts that others take for real ones.

A phantom group is a group with the flag "phantom". It exists only while orders are given and everybody moves: before anything else happens in the
round it is put away, and it comes back at the end. So it holds, besieges, explores and controls nothing, whatever blocks there are. It ends when
there would have been a battle, or when it has stood for a round, armed, where those it fools live. A phantom part is only noted: an empty part that
looks settled to others. It ends when somebody attacks it, and when somebody settles there.

Data ("illusions"): upgrade, beaten (as for the tricks of blocks/foresight.py), cost (at production), one_in (one for so many settled parts), radius (of a phantom part
from a settled one), units (kinds a phantom group may show, if the seat can build them), most (of them), looks {name: {people [times, by], stores}}.
Production entry "illusions": [{unit, count} or {site, part, look}]. Order "dispel" {group} or {site, part}.
Mark "illusions": {sites {part: {owner, look}}, away [groups]}.
Steps: "act" is clash (after movement) or show (at the end of the round).
"""
from __future__ import annotations

import dataclasses

from gamekit.geometry import dist
from gamekit.state import NOBODY, Group
from gamekit.blocks import Block, register


def data(ctx) -> dict | None:
    return ctx.pack.blocks.get("illusions")


def is_one(x) -> bool:
    return "phantom" in x.flags


def able(ctx, sid: str) -> bool:
    return bool(data(ctx)) and sid != NOBODY and data(ctx)["upgrade"] in ctx.game.seat(sid).mods


def fools(ctx, sid: str, owner: str) -> bool:
    """Does this seat believe in what the other one conjures up?"""
    from .foresight import level
    return sid != owner and (sid == NOBODY or level(ctx, sid) < data(ctx)["beaten"])


def noted(ctx) -> dict[str, dict]:
    return ctx.game.marks.get("illusions", {}).get("sites", {})


def look(ctx, sid: str, p) -> tuple[str, dict] | None:
    """(owner, stores) of an empty part as this seat sees it, if somebody makes it look settled."""
    n = noted(ctx).get(p.id)
    if n is None or p.owner is not None or not fools(ctx, sid, n["owner"]):
        return None
    it = data(ctx)["looks"][n["look"]]
    times, by = it["people"]
    return n["owner"], {**it["stores"], ctx.pack.blocks["upkeep"]["people"]: max(1, p.attrs["capacity"] * times // by)}


# -- making and ending them ----------------------------------------------------------------------------------------------------

def used(ctx, sid: str) -> int:
    away = ctx.game.marks.get("illusions", {}).get("away", [])
    return sum(is_one(x) for x in ctx.game.groups_of(sid)) + sum(x["owner"] == sid for x in away) + sum(n["owner"] == sid for n in noted(ctx).values())


def most(ctx, sid: str) -> int:
    return sum(p.owner == sid and p.holder is None for p in ctx.game.settled(sid)) // data(ctx)["one_in"]


def places(ctx, sid: str) -> list:
    """Parts that could be made to look settled, as far as this seat knows (only in the copy a seat gets: there an empty part is one that looks empty)."""
    g, d = ctx.game, data(ctx)
    own = [ctx.map.pos[p.parent] for p in g.settled(sid) if p.owner == sid and p.holder is None]
    near = {s.id for s in g.top_sites() if sid in s.known_by and any(dist(ctx.map.pos[s.id], q) <= d["radius"] + 1e-9 for q in own)}
    return [p for s in g.top_sites() if s.id in near for p in g.parts(s) if p.owner is None and p.attrs and p.id not in noted(ctx)]


def kinds(ctx, sid: str) -> list[str]:
    return [t for t in data(ctx)["units"] if ctx.pack.units[t].get("requires") in (None, *ctx.game.seat(sid).mods)]


def offer(ctx, sid: str, p) -> dict | None:
    """What a producing part can conjure up: {cost, left (how many), most (units in one), units, looks}."""
    if not able(ctx, sid) or p.owner != sid or p.holder is not None:
        return None
    d = data(ctx)
    return {"cost": d["cost"], "left": max(0, most(ctx, sid) - used(ctx, sid)), "most": d["most"], "units": kinds(ctx, sid), "looks": list(d["looks"])}


def summary(ctx, sid: str) -> dict | None:
    """For its owner (`ctx`: with the copy it gets)."""
    if not able(ctx, sid) and not used(ctx, sid):
        return None
    mine = [{"site": i.split("/")[0], "part": ctx.game.sites[i].index, "look": n["look"]} for i, n in sorted(noted(ctx).items()) if n["owner"] == sid and i in ctx.game.sites]
    return {"most": most(ctx, sid), "used": used(ctx, sid), "sites": mine, "places": [{"site": p.parent, "part": p.index} for p in places(ctx, sid)] if able(ctx, sid) else []}


def wrong(ctx, sid: str, p, items) -> str | None:
    """Can this part conjure these up? (Whether a place is empty is looked at when the order is given.)"""
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        return "illusions must be a list"
    if not items:
        return None
    it = offer(ctx, sid, p)
    if it is None:
        return "no illusions can be made here"
    if len(items) > it["left"]:
        return f"at most {it['left']} more illusions"
    own = [ctx.map.pos[q.parent] for q in ctx.game.settled(sid) if q.owner == sid and q.holder is None]
    for i in items:
        if "unit" in i:
            if i["unit"] not in it["units"]:
                return f"no illusion can show {i['unit']!r}"
            if type(i.get("count")) is not int or not 1 <= i["count"] <= it["most"]:
                return f"an illusion shows 1 to {it['most']} units"
        else:
            q = ctx.game.sites.get(f"{i.get('site')}/{i.get('part')}")
            if q is None or sid not in ctx.game.sites[q.parent].known_by:
                return f"you know nothing of {i.get('site')}"
            if i.get("look") not in it["looks"]:
                return f"look must be one of {it['looks']}"
            if not any(dist(ctx.map.pos[q.parent], o) <= data(ctx)["radius"] + 1e-9 for o in own):
                return "that is too far from your own people"
    return None


def check_orders(ctx, sid: str, actions: list[dict]) -> list[tuple[int, str]]:
    """`ctx`: with the copy the seat gets."""
    bad = []
    for i, a in enumerate(actions):
        if a["do"] == "produce" and data(ctx):
            free = {p.id for p in places(ctx, sid)}
            for e in a["sites"]:
                for it in e.get("illusions") or []:
                    if isinstance(it, dict) and "unit" not in it:
                        k = f"{it.get('site')}/{it.get('part')}"
                        if k not in free:
                            bad.append((i, "an illusion needs an empty place near your own people"))
                        free.discard(k)
        if a["do"] == "dispel":
            x = ctx.game.groups.get(a.get("group"))
            if not (x is not None and x.owner == sid and is_one(x) if a.get("group") else noted(ctx).get(f"{a.get('site')}/{a.get('part')}", {}).get("owner") == sid):
                bad.append((i, "that is no illusion of yours"))
    return bad


def make(ctx, sid: str, p, items: list[dict]) -> None:
    from .travel import default_name
    g = ctx.game
    m = g.marks.setdefault("illusions", {"sites": {}, "away": []})
    for i in items:
        if "unit" in i:
            gid, units = g.new_group_id(sid), {i["unit"]: i["count"]}
            m["away"].append(dataclasses.asdict(Group(gid, sid, units, ctx.map.pos[p.parent], p.parent, name=default_name(ctx, sid, units), flags={"phantom": True})))
        else:
            m["sites"][f"{i['site']}/{i['part']}"] = {"owner": sid, "look": i["look"]}


@register("illusions")
class Illusions(Block):
    needs = ("act", "upgrade", "beaten", "cost", "one_in", "radius", "units", "most", "looks")

    def run(self, ctx) -> bool:
        {"clash": self._clash, "show": self._show}[ctx.step["act"]](ctx)
        return True

    @staticmethod
    def _end(ctx, how: str, owner: str, site: str, seats, **what) -> None:
        """Everybody is told alone: who else was there is nobody's business."""
        for s in sorted({owner, *seats} - {NOBODY}):
            ctx.emit("illusion", seat=s, how=how, site=site, owner=owner, **what)

    def _clash(self, ctx) -> None:
        from . import cloak, trade
        from .ask import met_in, standing_of
        from .barrage import apart, armed_at
        g, armed = ctx.game, ctx.tagged("armed")
        for sid in sorted(g.orders):
            for a in g.orders[sid]:
                if a["do"] == "dispel":
                    if a.get("group"):
                        if (x := g.groups.get(a["group"])) is not None and x.owner == sid and is_one(x):
                            del g.groups[x.id]
                    elif noted(ctx).get(k := f"{a['site']}/{a['part']}", {}).get("owner") == sid:
                        del noted(ctx)[k]
        ghosts = [x for _, x in sorted(g.groups.items()) if is_one(x)]
        for x in ghosts:
            del g.groups[x.id]
        stay = []
        for x in ghosts:
            here = [y for y in g.groups_at(x.site) if g.enemies(x.owner, y.owner) and fools(ctx, y.owner, x.owner) and not apart(ctx, y)] if x.site else []
            lives = {p.holder or p.owner for p in g.parts(x.site) if p.owner and g.enemies(x.owner, p.holder or p.owner)} if x.site else set()
            lives = {s for s in lives if fools(ctx, s, x.owner)}
            for s in sorted(({y.owner for y in here} | lives) - {NOBODY}):
                met_in(ctx, x.site, s, x.owner, secretly=True)
            fight = [y for y in here if not trade.left_alone(ctx, y)]
            mine = any(t in armed for t in x.units)
            if fight:
                self._end(ctx, "battle", x.owner, x.site, {y.owner for y in here} | lives, units=dict(x.units))
            elif mine and lives and (x.arrived or 0) < g.round:
                self._end(ctx, "stood", x.owner, x.site, {y.owner for y in here} | lives, units=dict(x.units))
            else:
                stay.append(dataclasses.asdict(x))
        if stay or "illusions" in g.marks:
            g.marks.setdefault("illusions", {"sites": {}, "away": []})["away"] = stay
        for i, n in sorted(noted(ctx).items()):
            p = g.sites[i]
            here = {y.owner for y in g.groups_at(p.parent) if not cloak.veiled(ctx, y) and fools(ctx, y.owner, n["owner"])}
            if p.owner is not None:
                continue
            for s in sorted(here - {NOBODY}):
                met_in(ctx, p.parent, s, n["owner"], secretly=True)
            who = {y.owner for y in g.groups_at(p.parent) if not apart(ctx, y)}
            if len(who) == 1 and (sid := next(iter(who))) in here and g.enemies(sid, n["owner"]) and armed_at(ctx, p.parent, sid) \
                    and any(standing_of(g, sid, y.id)["siege"]["attack"] for y in g.groups_at(p.parent) if not apart(ctx, y)):
                del g.marks["illusions"]["sites"][i]
                self._end(ctx, "siege", n["owner"], p.parent, here, part=p.index)

    def _show(self, ctx) -> None:
        from .foresight import face
        from .fog import around
        g, m = ctx.game, ctx.game.marks.get("illusions")
        if not m:
            return
        there = lambda s: g.seat(s).status in ("active", "frozen") and bool(g.settled(s) or g.groups_of(s))                                       # noqa: E731
        for x in m["away"]:
            if there(x["owner"]):
                g.groups[x["id"]] = Group(**x)
        m["away"] = []
        for i, n in sorted(m["sites"].items()):
            p = g.sites[i]
            known = p.owner is not None and (p.owner == n["owner"] or p.parent in around(g, n["owner"]) and face(ctx, n["owner"], p)[0] is not None)
            if known or not there(n["owner"]):             # (somebody lives there really; if its owner cannot know, it is not told)
                del m["sites"][i]
                if known and p.owner != n["owner"]:
                    self._end(ctx, "settled", n["owner"], p.parent, (), part=p.index)
