"""What a seat remembers, what it can work out from that, and the tricks that make others see something else.

With this rule nobody sees a place where they are not: a seat keeps what it saw there last, and when. All it is told of others comes from that.

Data ("foresight"): ladder (upgrades, each one a level), statistics, forecast, census (which of them allows what), counts (stores a census shows), people
(the store that is people), tricks {signals, course: {upgrade, beaten (the level from which one is not taken in any more)}}.

  statistics   what a seat remembers of the others, added up
  forecast     where groups of others that it sees are going and came from, those that are on their way to its own sites, and what others have researched and pay for
  census       the counts of others' settled parts, where it is
  signals      a standing order: a group looks twice as big ("stronger") or half as big ("weaker") to others
  course       a standing order of one group: the site forecasts show instead of the one it goes to; without it they show nothing.
               The order "origin" is the same for the site it came from

Marks "seen": {seat: {site: {round, parts {index: {owner, stores, attrs}}}}}, written at the end of every round (step "foresight"). A group's flag "bared":
[round, seats]: who fought it then has seen what it is.
"""
from __future__ import annotations

import copy

from gamekit.state import NOBODY
from gamekit.blocks import Block, register


def data(ctx) -> dict | None:
    return ctx.pack.blocks.get("foresight")


def level(ctx, sid: str) -> int:
    mods = ctx.game.seat(sid).mods
    return max((i for i, m in enumerate(data(ctx)["ladder"], 1) if m in mods), default=0)


def can(ctx, sid: str, what: str) -> bool:
    d = data(ctx)
    return bool(d) and d[what] in ctx.game.seat(sid).mods


# -- tricks ---------------------------------------------------------------------------------------------------------------------

def knows_how(ctx, sid: str, trick: str) -> bool:
    d = data(ctx)
    return bool(d) and sid != NOBODY and d["tricks"][trick]["upgrade"] in ctx.game.seat(sid).mods


def _taken_in(ctx, sid: str, owner: str, trick: str) -> bool:
    return sid != owner and knows_how(ctx, owner, trick) and level(ctx, sid) < data(ctx)["tricks"][trick]["beaten"]


def signals(ctx, x) -> str:
    """How a group is to look, as far as its owner knows."""
    return x.standing.get("signals", ctx.game.seat(x.owner).standing.get("signals", "as_is")) if knows_how(ctx, x.owner, "signals") else "as_is"


def disguise(ctx, sid: str, x) -> str:
    """How a group looks to this seat: "as_is", "stronger" or "weaker"."""
    how = signals(ctx, x) if data(ctx) and x.owner != NOBODY else "as_is"
    when, who = x.flags.get("bared", [0, []])
    return "as_is" if how == "as_is" or not _taken_in(ctx, sid, x.owner, "signals") or sid in who and when >= ctx.game.round - 1 else how


def looks_like(units: dict[str, int], how: str) -> dict[str, int]:
    return {t: 2 * n if how == "stronger" else -(-n // 2) if how == "weaker" else n for t, n in units.items()}


def bare(ctx, groups, seats) -> None:
    """These seats have fought these groups: they know them."""
    if data(ctx):
        for x in groups:
            if x.id in ctx.game.groups and x.owner != NOBODY:
                x.flags["bared"] = [ctx.game.round, sorted({*seats} - {NOBODY, x.owner})]


# -- where they are going, and where from ------------------------------------------------------------------------------------------------------------

def _goal(ctx, sid: str, x):
    """Where a seat thinks a group is going: a site, a point, "" (it cannot tell) or None (nowhere)."""
    if not x.route:
        return None
    if _taken_in(ctx, sid, x.owner, "course"):
        return _elsewhere(x, "course")
    return x.goal or list(x.route[-1])


def _origin(ctx, sid: str, x):
    """Where a seat thinks a group came from: a site, "" (it cannot tell) or None (it is new, or came through a passage)."""
    if _taken_in(ctx, sid, x.owner, "course") and (x.left or x.standing.get("origin")):
        return _elsewhere(x, "origin")
    return x.left if x.left != x.site else None


def _elsewhere(x, order: str) -> str | None:
    """The site its owner names; not the one where it is, which would give the trick away."""
    named = x.standing.get(order) or ""
    return named if not named or named != x.site else None


def forecast(ctx, sid: str, x) -> dict:
    """What a forecast adds to a group that is seen: {goal, origin}, each only if there is one."""
    if not can(ctx, sid, "forecast") or x.owner == NOBODY:
        return {}
    return {k: v for k, v in (("goal", _goal(ctx, sid, x)), ("origin", _origin(ctx, sid, x))) if v is not None}


def coming(ctx, sid: str, x) -> bool:
    """Is this group on its way to a site of this seat, as far as forecasts tell?"""
    return can(ctx, sid, "forecast") and x.owner != NOBODY and x.pos is not None and any(p.parent == _goal(ctx, sid, x) for p in ctx.game.settled(sid))


def foretold(ctx, sid: str) -> dict[str, dict]:
    """{seat: {has [upgrades], pays {upgrade: paid so far}}} of those it has met. Nobody is told of projects against a species."""
    if not can(ctx, sid, "forecast"):
        return {}
    items = {m for m, it in ctx.pack.blocks["produce"]["upgrades"].items() if "against" not in it}
    out = {}
    for s in ctx.game.seats:
        if s.id in ctx.game.seat(sid).met and s.status != "out":
            pays: dict[str, int] = {}
            for paid in [s.banked, *(p.paid.get(s.id, {}) for p in ctx.game.sites.values() if p.parent)]:
                for m, n in paid.items():
                    if n and m in items and m not in s.mods:
                        pays[m] = pays.get(m, 0) + n
            out[s.id] = {"has": [m for m in s.mods if m in items], "pays": dict(sorted(pays.items()))}
    return out


# -- memory -------------------------------------------------------------------------------------------------------------------------

def stores_seen(ctx, sid: str) -> list[str]:
    """What of others' settled parts a seat sees where it is."""
    return [*ctx.pack.blocks["fog"]["stores"], *(data(ctx)["counts"] if can(ctx, sid, "census") else [])]


def _snapshot(ctx, sid: str, site) -> dict:
    from . import harvest
    show = [*stores_seen(ctx, sid), *([harvest.data(ctx)["store"]] if harvest.data(ctx) else [])]
    parts = {str(p.index): {"owner": p.owner, "stores": {k: v for k, v in p.stores.items() if k in show and v}} for p in ctx.game.parts(site) if p.owner}
    return {"round": ctx.game.round, "parts": parts}


@register("foresight")
class Remember(Block):
    """Every seat remembers what it sees now, where it has a group or a settled part."""

    def run(self, ctx) -> bool:
        from .fog import around
        g, seen = ctx.game, ctx.game.marks.setdefault("seen", {})
        for s in g.seats:
            for name in sorted(around(g, s.id)):
                if s.id in g.sites[name].known_by:
                    seen.setdefault(s.id, {})[name] = _snapshot(ctx, s.id, g.sites[name])
        return True


def memory(ctx, sid: str) -> dict[str, dict]:
    return ctx.game.marks.get("seen", {}).get(sid, {})


def remembered(ctx, sid: str, p) -> tuple[str | None, dict]:
    """(owner, stores) of a part where the seat is not, as it saw it last. Its own that are gone and those of seats that are out are not there any more."""
    was = memory(ctx, sid).get(p.parent, {}).get("parts", {}).get(str(p.index))
    if was is None or was["owner"] == sid or was["owner"] != NOBODY and ctx.game.seat(was["owner"]).status == "out":
        return None, {}
    return was["owner"], dict(was["stores"])


def owner_seen(ctx, sid: str, p, here: set) -> str | None:
    """Whose is this part, as far as the seat knows?"""
    return p.owner if not data(ctx) or sid in (p.owner, p.holder) or p.parent in here else remembered(ctx, sid, p)[0]


def tell(ctx, to: str, was: dict, log: list, here: set) -> list[str]:
    """A seat hears what another one remembered (`was`) of the sites in `log`. Returns those of which it knew something older."""
    if not data(ctx):
        return []
    mine, fresh = ctx.game.marks.setdefault("seen", {}).setdefault(to, {}), []
    for s in log:
        if s in was and s not in here and was[s]["round"] > mine.get(s, {"round": -1})["round"]:
            if s in mine:
                fresh.append(s)
            mine[s] = copy.deepcopy(was[s])
    return sorted(fresh)


# -- added up --------------------------------------------------------------------------------------------------------------------------

def statistics(c, sid: str, when: dict[str, int]) -> list[dict] | None:
    """Of every other seat it knows a settled part of: {seat, points, parts, sites, people (of those counted), counted, oldest (round of the oldest report)}.
    `c`: with the copy of the game the seat may know, so that nothing else can get in. `when`: the round it was last at a site where it is not now."""
    if not can(c, sid, "statistics"):
        return None
    d, points, out = data(c), c.pack.blocks["tally"], {}
    for p in c.game.sites.values():
        if not p.parent or p.owner in (None, NOBODY) or not p.attrs:
            continue
        who = p.holder if p.holder and sid in (p.owner, p.holder) else p.owner
        if who == sid:
            continue
        r = out.setdefault(who, {"seat": who, "points": 0, "parts": 0, "sites": set(), "people": 0, "counted": 0, "oldest": c.game.round})
        r["points"] += points["points"].get(p.attrs[points["attr"]], 0)
        r["parts"] += 1
        r["sites"].add(p.parent)
        r["oldest"] = min(r["oldest"], when.get(p.parent, c.game.round))
        if p.holder is None and p.store(d["people"]):
            r["people"] += p.store(d["people"])
            r["counted"] += 1
    return [r | {"sites": len(r["sites"])} for _, r in sorted(out.items())]
