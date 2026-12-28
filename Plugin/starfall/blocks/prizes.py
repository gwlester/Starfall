"""Prey: slow unarmed units that never stand and fight. Where an enemy is armed they make off before anybody shoots; who catches one may
fire at it, or make it heave to and take it home as a prize.

Data ("prizes"): prey (tag), catch {sides, upto}: a hunter catches one on a roll of so much or less, 1 more for each point of speed it is faster
and 1 less for each it is slower (never sure, never hopeless); name (of a group with a prize).
Every armed unit on the side of the prey keeps one hunter busy, the strongest first. Units that cannot leave the site and those of nobody do not hunt.
Every other one has one try. The standing order "prizes" of a seat or a group says what it does then: "fire" or "capture".
One hunter goes with every prize to the nearest site of its seat. Until it is there it takes no part in any fight, and gives no
protection: when an enemy is armed where it is, it makes off as well, and the prize may be taken from it.
Flag: a group's "prize" {of: the seat it was taken from}. Acts: chase, home.
"""
from __future__ import annotations

from collections import deque

from gamekit.blocks import Block, register
from gamekit.geometry import dist
from gamekit.state import NOBODY, Group
from . import barrage, trade, travel
from .ask import met_in, standing_of


def data(ctx) -> dict | None:
    d = ctx.pack.blocks.get("prizes")
    return d if d and d.get("prey") else None


def homes(ctx, sid: str) -> list[str]:
    return sorted({p.parent for p in ctx.game.settled(sid) if p.holder is None and p.owner == sid})


def _hunters(ctx, site: str, prey_of: str, used: set) -> list:
    """The units free to go after this seat's prey, the weakest first."""
    g, armed, stuck = ctx.game, ctx.tagged("armed"), ctx.tagged("immobile")
    here = [x for x in g.groups_at(site) if not barrage.escorting(x)]
    guards = sum(n for x in here if x.owner == prey_of for t, n in x.units.items() if t in armed)
    foes = [(ctx.pack.units[t]["class"], x.id, t, i) for x in here if g.enemies(prey_of, x.owner) for t, n in x.units.items() if t in armed for i in range(n)]
    free = sorted(foes)[:max(0, len(foes) - guards)]
    return [f for f in free if f[2] not in stuck and g.groups[f[1]].owner != NOBODY and f not in used]


def _threat(ctx, site: str, sid: str) -> bool:
    return any(barrage.armed_at(ctx, site, o) for o in {x.owner for x in ctx.game.groups_at(site)} if ctx.game.enemies(sid, o))


def _take(ctx, x, t: str, to) -> None:
    """One unit of the prey `x` becomes part of the group `to`, with its share of what is aboard."""
    size, whole = ctx.pack.blocks["trade"]["units"][t], trade.hold(ctx, x)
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


def _chase(ctx, site: str, sid: str, used: set, fresh: set) -> None:
    g, d = ctx.game, ctx.step
    tag = ctx.tagged(d["prey"])
    ours = [x for x in g.groups_at(site) if x.owner == sid and x.id not in fresh and (set(x.units) & tag or barrage.escorting(x)) and not trade.left_alone(ctx, x)]
    if not ours or not _threat(ctx, site, sid):
        return
    prey = deque(sorted(((x.id, t) for x in ours for t in x.units if t in tag for _ in range(x.units[t])), key=lambda p: (-ctx.pack.blocks["trade"]["units"][p[1]], p)))
    lost, taken, made, by = {}, {}, {}, set()
    slow = travel.speed(ctx, ours[0])
    for h in _hunters(ctx, site, sid, used):
        if not prey:
            break
        used.add(h)
        cls, gid, t, _ = h
        hunter = g.groups[gid]
        who = hunter.owner
        by.add(who)
        gid_prey, kind = prey.popleft()
        upto = d["catch"]["upto"] + int(ctx.value("group.speed", travel.rules(ctx)["speed"], who) - slow)
        if g.rng.roll(d["catch"]["sides"], "chase") > max(1, min(d["catch"]["sides"] - 1, upto)):
            prey.append((gid_prey, kind))
            continue
        x = g.groups[gid_prey]
        if standing_of(g, who, gid).get("prizes", "fire") == "capture" and homes(ctx, who):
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
            prey.append((gid_prey, kind))
    fled, leaving = {}, set()
    for x in ours:
        if x.id not in g.groups:
            continue
        for t in set(x.units) & tag:
            fled[t] = fled.get(t, 0) + x.units[t]
        if not set(x.units) & tag:                         # (an escort whose prizes are gone)
            x.flags.pop("prize", None)
        elif not barrage.escorting(x) and set(x.units) - tag:                    # the others stay and fight
            slow_ones = {t: n for t, n in x.units.items() if t in tag}
            i = g.new_group_id(sid)
            y = g.groups[i] = Group(i, sid, slow_ones, x.pos, x.site, arrived=x.arrived, name=travel.default_name(ctx, sid, slow_ones), standing=dict(x.standing),
                                    flags={k: x.flags.pop(k) for k in ("trade", "cargo", "from", "money") if k in x.flags})
            for t, n in slow_ones.items():
                x.lose(t, n)
            x = y
        leaving.add(x.id)
    if leaving:
        b = barrage.Battle(site, [sid], set())
        barrage.retreat(ctx, b, sid, leaving)
    foes = sorted({x.owner for x in g.groups_at(site) if g.enemies(sid, x.owner)} | by)
    ctx.emit("chased", seats=sorted({sid, *foes} - {NOBODY}), site=site, owner=sid, fled=fled, lost=lost, taken=taken)
    met_in(ctx, site, *sorted({sid, *foes}))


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
    i = g.new_group_id(x.owner)
    y = g.groups[i] = Group(i, x.owner, won, x.pos, x.site, arrived=x.arrived, name=travel.default_name(ctx, x.owner, won),
                            flags={k: x.flags.pop(k) for k in ("cargo", "from", "money") if k in x.flags})
    for t, n in won.items():
        x.lose(t, n)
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
