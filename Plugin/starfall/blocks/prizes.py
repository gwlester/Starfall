"""Prey: slow unarmed units that never stand and fight. Where an enemy is armed they make off before anybody shoots; who catches one may
fire at it, or make it heave to and take it home as a prize.

Data ("prizes"): prey (tag), catch {sides, upto}: a hunter catches one on a roll of so much or less, 1 more for each point of speed it is faster
and 1 less for each it is slower (never sure, never hopeless); ways (parts of a group that scatters), name (of a group with a prize).
Every armed unit on the side of the prey keeps one hunter busy, the strongest first. Units that cannot leave the site and those of nobody do not hunt.
Every other one has one try. The standing order "prizes" of a seat or a group says what it does then: "fire" or "capture".
One hunter goes with every prize to the nearest site of its seat. Until it is there it takes no part in any fight, and gives no
protection: when an enemy is armed where it is, it makes off as well, and the prize may be taken from it.
Traders always flee. Carriers of people do so only where they scatter: with the standing order "flee": "scatter", when others have more armed
units there than their own seat. Then each unarmed group breaks up into at most `ways` parts, which go off in different directions and to different
homes, and a hunter that misses one gets no other try at it. What stays together ("together") can be tried again by the next.
Flag: a group's "prize" {of: the seat it was taken from}. Acts: chase, home.
"""
from __future__ import annotations

from collections import deque

from gamekit.blocks import Block, register
from gamekit.geometry import dist
from gamekit.state import NOBODY, Group
from . import barrage, capital, cloak, holds, trade, travel
from .ask import met_in, standing_of


def data(ctx) -> dict | None:
    d = ctx.pack.blocks.get("prizes")
    return d if d and d.get("prey") else None


def homes(ctx, sid: str) -> list[str]:
    return sorted({p.parent for p in ctx.game.settled(sid) if p.holder is None and p.owner == sid})


def _hunters(ctx, site: str, prey_of: str, used: set) -> list:
    """The units free to go after this seat's prey, the weakest first."""
    g, armed, stuck = ctx.game, ctx.tagged("armed"), ctx.tagged("immobile")
    here = [x for x in g.groups_at(site) if not barrage.apart(ctx, x)]
    guards = sum(n for x in here if x.owner == prey_of for t, n in x.units.items() if t in armed)
    foes = [(ctx.pack.units[t]["class"], x.id, t, i) for x in here if g.enemies(prey_of, x.owner) for t, n in x.units.items() if t in armed for i in range(n)]
    free = sorted(foes)[:max(0, len(foes) - guards)]
    return [f for f in free if f[2] not in stuck and g.groups[f[1]].owner != NOBODY and f not in used]


def _threat(ctx, site: str, sid: str) -> int:
    """How many armed units of others are there."""
    return sum(barrage.armed_at(ctx, site, o) for o in {x.owner for x in ctx.game.groups_at(site)} if ctx.game.enemies(sid, o))


def _size(ctx, t: str) -> int:
    return (trade.data(ctx) or {}).get("units", {}).get(t, 0)


def _take(ctx, x, t: str, to) -> None:
    """One unit of the prey `x` becomes part of the group `to`, with its share of what is aboard."""
    size, whole = _size(ctx, t), trade.hold(ctx, x)
    room, cargo = size, x.flags.get("cargo", {})
    for kind in sorted(cargo):
        n = min(room, cargo[kind] if size == whole else -(-cargo[kind] * size // whole))
        room -= n
        cargo[kind] -= n
        if n:
            to.flags.setdefault("cargo", {})[kind] = to.flags.get("cargo", {}).get(kind, 0) + n
            to.flags["from"] = x.flags["from"]
    if money := x.flags.get("money", 0) * size // whole:
        to.flags["money"] = to.flags.get("money", 0) + money
        x.flags["money"] -= money
    for k in ("cargo", "money"):
        if not x.flags.get(k) or k == "cargo" and not any(cargo.values()):
            x.flags.pop(k, None)
    x.lose(t, 1)
    to.units[t] = to.units.get(t, 0) + 1


def _split_off(ctx, x, units: dict, name: str | None = None):
    """These units become a group of their own, with the people aboard them."""
    g = ctx.game
    i = g.new_group_id(x.owner)
    y = g.groups[i] = Group(i, x.owner, dict(units), x.pos, x.site, arrived=x.arrived, left=x.left, name=name or travel.default_name(ctx, x.owner, units),
                            standing=dict(x.standing), flags=travel._ill(x))
    for t, n in units.items():
        x.lose(t, n)
    holds.part(x, y, units)
    return y


def _scatter(ctx, x) -> list:
    """Break a group up into nearly equal parts, as many as there are ways to go. What traders have aboard is shared out."""
    ships = [t for t in sorted(x.units, key=lambda t: (-_size(ctx, t), t)) for _ in range(x.units[t])]
    n, out = min(ctx.step["ways"], len(ships)), [x]
    for k in range(1, n):
        units: dict[str, int] = {}
        for t in ships[k::n]:
            units[t] = units.get(t, 0) + 1
        if all(_size(ctx, t) for t in units):
            y = _split_off(ctx, x, {})
            for t, m in units.items():
                for _ in range(m):
                    _take(ctx, x, t, y)
            y.name = travel.default_name(ctx, x.owner, units)
            if "trade" in x.flags:
                y.flags["trade"] = {**x.flags["trade"], "stops": list(x.flags["trade"]["stops"])}
        else:
            y = _split_off(ctx, x, units)
        out.append(y)
    return out


def _chase(ctx, site: str, sid: str, used: set, fresh: set) -> None:
    g, d = ctx.game, ctx.step
    tag, soft = ctx.tagged(d["prey"]), set(holds.carriers(ctx))
    foes, own = _threat(ctx, site, sid), barrage.armed_at(ctx, site, sid)
    if not foes:
        return
    head = capital.carrier(ctx, sid)
    wild = {x.id for x in g.groups_at(site) if x.owner == sid and foes > own and x.id != head and not barrage.escorting(x) and standing_of(g, sid, x.id).get("flee") == "scatter"}
    runs = lambda x: tag | soft if x.id in wild else tag                                                 # noqa: E731
    ours = [x for x in g.groups_at(site) if x.owner == sid and x.id not in fresh and not cloak.veiled(ctx, x) and (set(x.units) & runs(x) or barrage.escorting(x)) and not trade.left_alone(ctx, x)]
    if not ours:
        return
    prey = deque(sorted(((x.id, t) for x in ours for t in x.units if t in runs(x) for _ in range(x.units[t])), key=lambda p: (-_size(ctx, p[1]), p)))
    lost, taken, made, by = {}, {}, {}, set()
    for h in _hunters(ctx, site, sid, used):
        if not prey:
            break
        used.add(h)
        cls, gid, t, _ = h
        hunter = g.groups[gid]
        who = hunter.owner
        by.add(who)
        gid_prey, kind = prey.popleft()
        again = [(gid_prey, kind)] if gid_prey not in wild else []                 # (a second try only at those who stay together)
        base = travel.rules(ctx)["speed"]
        upto = d["catch"]["upto"] + int(ctx.value("group.speed", base, who) - travel.paced(ctx, ctx.value("group.speed", base, sid), kind))
        if g.rng.roll(d["catch"]["sides"], "chase") > max(1, min(d["catch"]["sides"] - 1, upto)):
            prey.extend(again)
            continue
        x = g.groups[gid_prey]
        if kind in tag and standing_of(g, who, gid).get("prizes", "fire") == "capture" and homes(ctx, who):
            if who not in made:
                i = g.new_group_id(who)
                fresh.add(i)
                name, n = d["name"], 2
                while travel.taken(ctx, who, name):
                    name, n = f"{d['name']} {n}", n + 1
                made[who] = g.groups[i] = Group(i, who, {}, hunter.pos, site, arrived=hunter.arrived, name=name, flags={"prize": {"of": sid}})
            to = made[who]
            _take(ctx, x, kind, to)
            hunter.lose(t, 1)
            to.units[t] = to.units.get(t, 0) + 1
            taken.setdefault(who, {})[kind] = taken.get(who, {}).get(kind, 0) + 1
            for y in (x, hunter):
                if not y.units:
                    g.groups.pop(y.id, None)
        elif barrage.shoot(ctx, barrage.Unit("hunter", who, gid, t, cls, True), barrage.Unit("prey", sid, x.id, kind, ctx.pack.units[kind]["class"], False), ctx.value("battle.shots", 1, who)):
            barrage.remove(ctx, [barrage.Unit("prey", sid, x.id, kind, 0, False)])
            lost[kind] = lost.get(kind, 0) + 1
        else:
            prey.extend(again)
    fled, leaving = {}, []
    for x in ours:
        if x.id not in g.groups:
            continue
        off = {t: n for t, n in x.units.items() if t in runs(x)}
        for t, n in off.items():
            fled[t] = fled.get(t, 0) + n
        if not off:                                        # (an escort whose prizes are gone)
            x.flags.pop("prize", None)
            leaving.append(x)
            continue
        apart = x.id in wild
        if not barrage.escorting(x) and set(x.units) - set(off):                   # the others stay and fight
            y = _split_off(ctx, x, off)
            y.flags |= {k: x.flags.pop(k) for k in ("trade", "cargo", "from", "money") if k in x.flags}
            x = y
        leaving += _scatter(ctx, x) if apart else [x]
    if leaving:
        _make_off(ctx, site, sid, leaving, bool(wild))
    others = sorted({x.owner for x in g.groups_at(site) if g.enemies(sid, x.owner) and not cloak.veiled(ctx, x)} | by)
    ctx.emit("chased", seats=sorted({sid, *others} - {NOBODY}), site=site, owner=sid, fled=fled, lost=lost, taken=taken, scattered=bool(wild & {x.id for x in ours}))
    met_in(ctx, site, *sorted({sid, *others}))


def _make_off(ctx, site: str, sid: str, groups: list, apart: bool) -> None:
    """Together: as in a retreat. Apart: each its own way round, and to a home nobody else goes to, as long as there is one."""
    if not apart:
        barrage.retreat(ctx, barrage.Battle(site, [sid], set()), sid, {x.id for x in groups})
        return
    ways, taken = barrage.ways_off(ctx, ctx.map.pos[site], len(groups)), set()
    for x, to in zip(groups, ways):
        x.pos, x.site, x.arrived, x.left = to, None, ctx.game.round, site
        barrage._head_home(ctx, x, site, taken)
        taken.add(x.goal)


def _bring_home(ctx, x) -> None:
    g, d, own = ctx.game, ctx.step, homes(ctx, x.owner)
    if own and x.site not in own:
        if x.goal not in own or not x.route:
            way = {s: ctx.map.obstacles.route(x.pos, ctx.map.pos[s]) for s in own}
            x.goal = min(own, key=lambda s: (sum(dist(a, b) for a, b in zip(way[s], way[s][1:])), s))
            x.route = way[x.goal][1:]
        return
    if x.site is None:                                     # (no home left, and between two places)
        return
    tag, of = ctx.tagged(d["prey"]), x.flags.pop("prize")["of"]
    won = {t: n for t, n in x.units.items() if t in tag}
    y = _split_off(ctx, x, won)
    y.flags |= {k: x.flags.pop(k) for k in ("cargo", "from", "money") if k in x.flags}
    x.route, x.goal, x.left = [], None, None
    if x.name.startswith(d["name"]) and x.units:
        x.name = travel.default_name(ctx, x.owner, x.units)
    if not x.units:
        del g.groups[x.id]
    money, purse = y.flags.pop("money", 0) if own else 0, ctx.pack.blocks["trade"]["purse"]
    if money:
        p = max((p for p in g.parts(g.sites[x.site]) if p.owner == x.owner and p.holder is None), key=lambda p: (p.store(ctx.pack.blocks["trade"]["people"]), -p.index))
        p.stores[purse] = p.store(purse) + money
    ctx.emit("prize_home", seat=x.owner, site=x.site, of=of, units=won, money=money)


@register("prizes")
class Prizes(Block):
    needs = ("act", "prey", "catch", "name")

    def run(self, ctx) -> bool:
        g = ctx.game
        if ctx.step["act"] == "home":
            for x in [x for _, x in sorted(g.groups.items()) if barrage.escorting(x)]:
                _bring_home(ctx, x)
            return True
        for site in sorted({x.site for x in g.groups.values() if x.site}):
            used, fresh = set(), set()                     # (hunters that had their try, prizes just taken)
            for sid in sorted({x.owner for x in g.groups_at(site)} - {NOBODY}):
                _chase(ctx, site, sid, used, fresh)
        return True
