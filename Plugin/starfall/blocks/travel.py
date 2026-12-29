"""Movement of everyone at once, by time: splitting and merging groups, routes, slow areas, supply range, and being
stopped at a site where an enemy is.

Data ("move_together"): speed, enter_cost, slow_speed, zone (radius around a site), max_merged, max_waypoints,
unlimited (tag of units not tied to supply), pace {unit: how much faster, or slower, than the others of its seat}, charted (tag of units that go only to sites their seat knows, and find out nothing), lots {of, units} (these units split only in lots of so many, or all),
names {unit: plural}, merged_name, mixed_name.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from gamekit import geometry
from gamekit.geometry import EPS, Point, dist
from gamekit.state import Group
from gamekit.blocks import Block, points, register
from . import boats, buoys, capital, cloak, foresight, holds, illusions, interdict, passages, plagues, supply


def rules(ctx) -> dict:
    return ctx.pack.blocks["move_together"]


# -- names -------------------------------------------------------------------------------------------

def clean_name(name) -> str:
    name = re.sub(r"\s+", " ", str(name)).strip()
    if not name or len(name) > 30 or any(not c.isprintable() for c in name):
        raise ValueError("a name has 1 to 30 printable characters")
    return name


def taken(ctx, sid: str, name: str) -> bool:
    return any(g.owner == sid and g.name.lower() == name.lower() for g in ctx.game.groups.values())


def default_name(ctx, sid: str, units: dict, merged: bool = False) -> str:
    r = rules(ctx)
    base = r["merged_name"] if merged else r["names"].get(next(iter(units)), r["mixed_name"]) if len(units) == 1 else r["mixed_name"]
    if not taken(ctx, sid, base):
        return base
    n = 2
    while taken(ctx, sid, f"{base} {n}"):
        n += 1
    return f"{base} {n}"


# -- splitting and merging -----------------------------------------------------------------------------

def reorganize(ctx, sid: str, a: dict) -> str | None:
    """Carry out one split, merge or dissolve order. Returns what is wrong, or None."""
    G = ctx.game.groups
    if any(i in G and illusions.is_one(G[i]) for i in (a["groups"] if a["do"] == "merge" else [a["group"]])):
        return "an illusion cannot be reorganized"
    if any(i in G and "prize" in G[i].flags for i in (a["groups"] if a["do"] == "merge" else [a["group"]])):
        return "a group with a prize takes it home first"
    if any(i in G and "trade" in G[i].flags for i in (a["groups"] if a["do"] == "merge" else [a["group"]])):
        return "a trader on its route cannot be reorganized"
    if a["do"] == "merge":
        ids = a["groups"]
        if len(ids) < 2 or len(set(ids)) != len(ids):
            return "merge needs two or more different groups"
        gs = [G.get(i) for i in ids]
        if any(g is None or g.owner != sid for g in gs):
            return "merge names a group you do not own"
        if len({(g.site, g.pos) for g in gs}) != 1:
            return "groups must be in the same place to merge"
        if a["new_id"] in G and a["new_id"] not in ids:
            return f"group id {a['new_id']!r} already exists"
        n = sum(1 for g in G.values() if g.owner == sid and g.merged) - sum(1 for g in gs if g.merged)
        limit = rules(ctx).get("max_merged")
        if limit is not None and n + 1 > limit:
            return f"at most {limit} merged groups"
        try:
            name = clean_name(a["name"]) if a.get("name") else None
        except ValueError as e:
            return str(e)
        units: dict[str, int] = {}
        for g in gs:
            for t, k in g.units.items():
                units[t] = units.get(t, 0) + k
        for i in ids:
            del G[i]
        if name and taken(ctx, sid, name):
            return f"you already have a group called '{name}'"
        same = all(g.standing == gs[0].standing for g in gs)
        new = G[a["new_id"]] = Group(a["new_id"], sid, units, gs[0].pos, gs[0].site, gs[0].box, left=gs[0].left, merged=True,
                               arrived=max((g.arrived or 0) for g in gs) or None, flags=_ill(*gs) | _aboard(gs),
                               name=name or default_name(ctx, sid, units, merged=True), standing=dict(gs[0].standing) if same else {})
        holds.join(new, gs)
        if buoys.data(ctx):
            all_ = [g.flags.get(buoys.ABOARD, {}) for g in gs]
            buoys.share_out(ctx, {k: sum(x.get(k, 0) for x in all_) for x in all_ for k in x}, [new])
            if any(g.flags.get("hand") for g in gs):
                new.flags["hand"] = True
        return None
    g = G.get(a["group"])
    if g is None or g.owner != sid:
        return f"no such group {a['group']!r}"
    if a["do"] == "split":
        units = a["units"]
        if a["new_id"] in G:
            return f"group id {a['new_id']!r} already exists"
        if not units or any(n <= 0 for n in units.values()):
            return "split needs positive counts"
        for t, n in units.items():
            if g.count(t) < n:
                return f"group {g.id} has only {g.count(t)} {t}"
        if sum(units.values()) == g.total():
            return "cannot split off everything"
        lots = rules(ctx).get("lots")
        if lots and "loads" not in g.flags and any(units.get(t, 0) % lots["of"] and units[t] != g.count(t) for t in lots["units"]):
            return f"carriers move in groups of {lots['of']}"
        try:
            name = clean_name(a["name"]) if a.get("name") else None
        except ValueError as e:
            return str(e)
        if name and taken(ctx, sid, name):
            return f"you already have a group called '{name}'"
        rest, had = {t: n - units.get(t, 0) for t, n in g.units.items()}, buoys.carried(ctx, g) if buoys.data(ctx) else {}
        if g.site is None and g.pos is not None and (boats.stuck(ctx, units) or boats.stuck(ctx, rest)):
            return "boats cannot be left behind between the sites"
        for t, n in units.items():
            g.lose(t, n)
        new = G[a["new_id"]] = Group(a["new_id"], sid, dict(units), g.pos, g.site, g.box, g.goal, list(g.route), g.left, False, g.arrived,
                               name or default_name(ctx, sid, units), dict(g.standing), _ill(g))
        holds.part(g, new, units)
        buoys.share_out(ctx, had, [g, new])
        if "line" in g.flags:                             # (it flies the same way, and lays nothing)
            new.flags["line"] = g.flags["line"] | {"spots": []}
        if g.flags.get("hand"):
            new.flags["hand"] = True
        return None
    if not g.merged:
        return "only a merged group can be dissolved"
    if g.site is None and g.pos is not None and boats.fixed(ctx, g.units):
        return "boats cannot be left behind between the sites"
    ids = {t: a.get("new_ids", {}).get(t, f"{g.id}.{t}") for t in g.units}
    if any(i in G and i != g.id for i in ids.values()) or len(set(ids.values())) != len(ids):
        return "new group ids clash with existing groups"
    del G[g.id]
    for t, n in g.units.items():
        G[ids[t]] = Group(ids[t], sid, {t: n}, g.pos, g.site, g.box, left=g.left, arrived=g.arrived,
                          name=default_name(ctx, sid, {t: n}), standing=dict(g.standing), flags=_ill(g))
        points.put(G[ids[t]], t, points.damaged(g, t))
        if t in g.flags.get("loads", {}):
            holds.put(G[ids[t]], t, holds.loads(g, t))
    if buoys.data(ctx):
        buoys.share_out(ctx, g.flags.get(buoys.ABOARD, {}), [G[i] for i in ids.values()])
    return None


def _aboard(groups) -> dict:
    """The goods and the money of traders that become one group (see blocks/trade.py)."""
    cargo, out = {}, {}
    for g in groups:
        for k, n in g.flags.get("cargo", {}).items():
            cargo[k] = cargo.get(k, 0) + n
    if cargo:
        out = {"cargo": cargo, "from": next(g.flags["from"] for g in groups if g.flags.get("cargo"))}
    money = sum(g.flags.get("money", 0) for g in groups)
    return out | ({"money": money} if money else {})


def _ill(*groups) -> dict:
    """What new groups carry on from the old ones (see blocks/mishaps.py and plagues.py)."""
    worst = max(g.flags.get("carries", 0) for g in groups)
    made = max((g.flags["strain"] for g in groups if g.flags.get("strain")), key=lambda s: s["level"], default=None)
    log = list(dict.fromkeys(s for g in groups for s in g.flags.get("log", [])))
    return ({"carries": worst} if worst else {}) | ({"strain": made} if made else {}) | ({"log": log} if log else {})


# -- one round's travel along a route -------------------------------------------------------------------

@dataclass
class Leg:
    points: list[Point]                    # where it goes this round, from the start
    reached: int                           # waypoints of the route reached
    length: float = field(default=0.0)


def leg(ctx, start: Point, route: list[Point], budget: float) -> Leg:
    """How far a group gets with `budget`. It waits at the edge of a slow area it runs into; one that starts at the edge
    or inside goes at most the slow speed."""
    slow = rules(ctx).get("slow_speed", 1.0)
    pts, gone, reached, inside, cur = [start], 0.0, 0, ctx.map.slow_at(start), start
    if inside:
        budget = min(budget, slow)
    for wp in route:
        seg = dist(cur, wp)
        if seg <= EPS:
            reached += 1
            continue
        limit = budget - gone
        if not inside:
            enter = _slow_entry(ctx.map, cur, wp)
            if enter is not None:
                d = enter * seg
                if d <= 1e-6:
                    budget = min(budget, gone + slow)
                    limit = budget - gone
                    inside = True
                elif d < limit - 1e-9:
                    pts.append(geometry.lerp(cur, wp, enter))
                    return Leg(pts, reached, gone + d)
        if limit <= EPS:
            break
        if limit >= seg - 1e-9:
            pts.append(wp)
            gone += seg
            reached += 1
            cur = wp
        else:
            pts.append(geometry.lerp(cur, wp, limit / seg))
            gone += limit
            break
    return Leg(pts, reached, gone)


def _slow_entry(m, a: Point, b: Point) -> float | None:
    best = None
    for c in m.slow:
        bb = c.bbox
        if max(a[0], b[0]) < bb[0] or min(a[0], b[0]) > bb[2] or max(a[1], b[1]) < bb[1] or min(a[1], b[1]) > bb[3]:
            continue
        for lo, hi in c.intervals(a, b):
            if hi - lo > 1e-9 and (best is None or lo < best):
                best = lo
    return best


def zone_entry(points: list[Point], center: Point, radius: float) -> float | None:
    """Distance along a line at which it first enters a circle (None: never, or it starts inside)."""
    if dist(points[0], center) <= radius + EPS:
        return None
    walked = 0.0
    for a, b in zip(points, points[1:]):
        dx, dy, fx, fy = b[0] - a[0], b[1] - a[1], a[0] - center[0], a[1] - center[1]
        A = dx * dx + dy * dy
        seg = dist(a, b)
        if A >= 1e-18:
            B, C = 2 * (fx * dx + fy * dy), fx * fx + fy * fy - radius * radius
            disc = B * B - 4 * A * C
            if disc >= 0:
                t = (-B - math.sqrt(disc)) / (2 * A)
                if 0 <= t <= 1 + 1e-12:
                    return walked + t * seg
        walked += seg
    return None


def speed(ctx, g: Group) -> float:
    """The seat's speed; a group of one kind of unit may have its own (group.speed.<unit>). Everybody waits for the slowest."""
    v = ctx.value("group.speed", rules(ctx)["speed"], g.owner)
    v = ctx.value(f"group.speed.{next(iter(g.units))}", v, g.owner) if len(g.units) == 1 else v
    return float(min((paced(ctx, v, t) for t in g.units), default=v))


def paced(ctx, v: float, unit: str) -> float:
    """What a speed comes to for this kind of unit ("pace": {unit: how much faster or slower than the others of its seat}), at least 1."""
    change = rules(ctx).get("pace", {}).get(unit, 0)
    return max(1, v + change) if change else v


def start_of(ctx, g: Group) -> Point:
    return g.pos if g.pos is not None else ctx.map.entry(ctx.game.seat(g.owner).entry)


def stops(ctx, g: Group, route: list[Point]) -> list[Point]:
    """Where a group would be at the end of each coming round."""
    s, pos, route, off, out = speed(ctx, g), start_of(ctx, g), list(route), g.pos is None, []
    for _ in range(80):
        budget = s
        if off:
            route = route[1:] if route and dist(route[0], pos) <= EPS else route
            budget, off = s - rules(ctx)["enter_cost"], False
        if not route:
            if not out and budget < s:
                out.append(pos)
            break
        l = leg(ctx, pos, route, budget)
        pos, route = l.points[-1], route[l.reached:]
        if route and l.length <= EPS:
            break
        out.append(pos)
        if not route:
            break
    return out


def tied(ctx, g: Group) -> bool:
    """Does supply range limit this group? (Not one that takes a prize home.)"""
    if "prize" in g.flags:
        return False
    free = ctx.tagged(rules(ctx)["unlimited"])
    return any(t not in free and n > 0 for t, n in g.units.items())


def charted(ctx, g: Group, every: bool = False) -> bool:
    """May this group go only to sites that its seat knows? (every: is it made of nothing but such units?)"""
    held = ctx.tagged(rules(ctx).get("charted"))
    return (all if every else any)(t in held for t in g.units)


def resting(ctx, g: Group) -> bool:
    """Is it in empty space with nowhere to go (it came out of a passage)? Then it takes orders there."""
    return g.pos is not None and g.site is None and not g.route and bool(passages.data(ctx))


def plan(ctx, sid: str, a: dict, spot: bool = False):
    """Check a move order. Returns (problem, route, goal site). `spot`: the place may be anywhere."""
    r, g, m = rules(ctx), ctx.game.groups.get(a["group"]), ctx.map
    if g is None or g.owner != sid:
        return f"no such group {a['group']!r}", None, None
    if "prize" in g.flags:
        return "a group with a prize takes it home first", None, None
    anywhere = ctx.allowed("orders.anywhere", sid)
    off = g.pos is None
    start, to = start_of(ctx, g), a.get("to")
    if to is not None and boats.stuck(ctx, g.units):
        return boats.why(ctx, g.units), None, None
    if not off and not anywhere and g.goal is not None and g.site is None:
        return "the group is under way and cannot be redirected until it reaches a site", None, None
    if to is None:
        return None, [], None
    if isinstance(to, str):
        if to not in m.pos:
            return f"no site called {to!r}", None, None
        dest, goal = m.pos[to], to
    else:
        dest = (float(to[0]), float(to[1]))
        x0, y0, x1, y1 = m.bounds
        if not (x0 - 1 <= dest[0] <= x1 + 1 and y0 - 1 <= dest[1] <= y1 + 1):
            return "that is off the map", None, None
        goal = m.site_near(dest, 0.05)
        dest = m.pos[goal] if goal else dest
    if charted(ctx, g) and (goal is None or sid not in ctx.game.sites[goal].known_by):
        return "some units of this group go only to sites you know", None, None
    if not anywhere:
        if goal is None and not spot:
            return "the destination must be a site", None, None
        if not off and g.site is None and not resting(ctx, g):
            return "a group must be at a site to receive orders", None, None
        if g.left == goal:
            return "cannot return to the site just left", None, None
    if not off and dist(start, dest) <= EPS:
        return "already there", None, None
    if a.get("route"):
        way = [(float(p[0]), float(p[1])) for p in a["route"]]
        if len(way) > r["max_waypoints"]:
            return f"at most {r['max_waypoints']} waypoints", None, None
        if dist(way[-1], dest) > 0.05:
            return "the route must end at the destination", None, None
        way[-1] = dest
    else:
        way = m.obstacles.route(start, dest)[1:]
    route = ([start] if off else []) + way
    return (why, None, None) if (why := out_of_range(ctx, sid, g, route)) else (None, route, goal)


def out_of_range(ctx, sid: str, g: Group, route: list[Point]) -> str | None:
    """Would the group be out of supply range at the end of a round on this way? What is wrong, or None."""
    if tied(ctx, g) and supply.reach_of(ctx, sid) is not None:
        ends = stops(ctx, g, route)
        for p in ends[-1:] if supply.strays(ctx, sid, start_of(ctx, g)) else ends:
            if not supply.in_range(ctx, sid, p):
                return f"the move would end out of supply range at ({p[0]:.1f}, {p[1]:.1f})"
    return None


def regroup(ctx, sid: str, a: dict) -> str | None:
    """`reorganize`, if the seat's capital does not stand in the way."""
    ids, c = a["groups"] if a["do"] == "merge" else [a["group"]], capital.carrier(ctx, sid)
    return capital.blocked(ctx, sid, ids) or ("the group carrying your capital cannot be reorganized" if c and c in ids else reorganize(ctx, sid, a))


def apply_orders(ctx, sid: str, actions: list[dict]) -> list[tuple[int, str]]:
    """Reorganize, then set routes. Returns what was refused."""
    if ctx.game.seat(sid).status != "active":
        return [(0, "you are not playing")]
    bad = []
    for i, a in enumerate(actions):
        if a["do"] in ("split", "merge", "dissolve"):
            err = regroup(ctx, sid, a)
            if err:
                bad.append((i, err))
    for i, a in enumerate(actions):
        if a["do"] == "load" and (err := buoys.load(ctx, sid, a)):
            bad.append((i, err))
    for i, a in enumerate(actions):
        if a["do"] in ("move", "jump", "line"):
            err, route, goal, line = capital.blocked(ctx, sid, [a["group"]]), None, None, None
            if not err and a["do"] == "line":
                err, route, goal, line = buoys.plan(ctx, sid, a)
            elif not err:
                err, route, goal = plan(ctx, sid, a) if a["do"] == "move" else passages.plan(ctx, sid, a)
            if err:
                bad.append((i, err))
                continue
            g = ctx.game.groups[a["group"]]
            g.goal, g.route = goal, list(route)
            g.flags.pop("trade", None)                     # (a move order ends a trade route)
            g.flags.pop("jump", None)
            g.flags.pop("line", None)
            if line:
                g.flags["line"] = line
            if a["do"] == "jump":
                g.flags["jump"] = {k: a[k] for k in ("way", "from", "to") if k in a}
    return bad


# -- everyone moves -----------------------------------------------------------------------------------------

@dataclass
class _Mover:
    gid: str
    speed: float
    points: list[Point]
    zones: list = field(default_factory=list)              # (distance, site, is it the goal?)
    stop_site: str | None = None
    stop_d: float | None = None
    why: str | None = None

    def at(self, t: float) -> Point:
        d = self.speed * t
        return geometry.point_along(self.points, d if self.stop_d is None else min(d, self.stop_d))[0]


@register("move_together")
class MoveTogether(Block):
    needs = ("speed", "enter_cost", "zone", "max_waypoints", "unlimited", "names", "merged_name", "mixed_name")

    def run(self, ctx) -> bool:
        game, m, r = ctx.game, ctx.map, rules(ctx)
        for sid in sorted(game.orders):
            for i, why in apply_orders(ctx, sid, game.orders[sid]):
                ctx.emit("order_rejected", seat=sid, index=i, reason=why)
        plagues.hold(ctx)
        movers: dict[str, _Mover] = {}
        wells = {s.id: interdict.wells(ctx, s.id) for s in game.seats} if interdict.data(ctx) else {}
        for gid, g in sorted(game.groups.items()):
            if game.seat(g.owner).status == "removed" or not g.route:
                continue
            if boats.stuck(ctx, g.units):                  # (it was stopped on its way and has lost a carrier)
                g.goal, g.route = None, []
                continue
            s = speed(ctx, g)
            start, route, budget = start_of(ctx, g), list(g.route), s
            if g.pos is None:
                route = route[1:] if route and dist(route[0], start) <= EPS else route
                budget -= r["enter_cost"]
            points = leg(ctx, start, route, budget).points
            if tied(ctx, g) and supply.reach_of(ctx, g.owner) is not None and not supply.in_range(ctx, g.owner, points[-1]) \
                    and not supply.strays(ctx, g.owner, start):
                d = geometry.path_length(points)
                while d > 0 and not supply.in_range(ctx, g.owner, geometry.point_along(points, d)[0]):
                    d -= 0.05
                points = _cut(points, max(d, 0.0))
                ctx.emit("stopped", group=gid, name=g.name, owner=g.owner, reason="range")
            mv = _Mover(gid, s, points)
            goal = g.goal if (g.goal and route and dist(route[-1], m.pos[g.goal]) <= EPS) else None
            ahead = _last_part(g, start, route, points) if goal and "line" in g.flags else 0.0
            if ahead:                                      # (a line may pass its goal, or start there: it arrives only on the last part)
                d = zone_entry([geometry.point_along(points, ahead)[0], *_beyond(points, ahead)], m.pos[goal], r["zone"]) if ahead < geometry.path_length(points) else None
                if d is not None:
                    mv.zones.append((ahead + d, goal, True))
                goal = None
            for site, pos in m.pos.items():
                if g.site != site:
                    d = zone_entry(points, pos, r["zone"])
                    if d is not None:
                        mv.zones.append((d, site, site == goal))
            for site, who in [] if not wells.get(g.owner) or interdict.slips(ctx, g) else wells[g.owner]:
                d = zone_entry(points, m.pos[site], interdict.data(ctx)["radius"])
                if d is not None and d > 1e-6:
                    mv.zones.append((d, f"~{who}/{site}", False))
            movers[gid] = mv
        self._by_time(ctx, movers)
        if buoys.data(ctx):
            game.marks["flown"] = {gid: [list(q) for q in (mv.points if mv.stop_d is None else [*_cut(mv.points, mv.stop_d), *([m.pos[mv.stop_site]] if mv.stop_site else [])])] for gid, mv in movers.items()}
        for gid, mv in movers.items():
            g, old = game.groups[gid], game.groups[gid].pos
            if g.site is not None:
                g.left = g.site
            if mv.stop_site is not None:
                g.route = [] if mv.why == "arrived" else _rest(g.route, mv.points, mv.stop_d, old is None)
                g.pos, g.site = m.pos[mv.stop_site], mv.stop_site
                if g.goal == mv.stop_site:
                    if not g.route:
                        ctx.emit("arrived", group=gid, name=g.name, owner=g.owner, site=mv.stop_site)
                    g.goal = None
            else:
                if mv.why == "well":
                    mv.points = _cut(mv.points, mv.stop_d)
                g.route = _rest(g.route, mv.points, geometry.path_length(mv.points), old is None)
                g.pos, g.site = mv.points[-1], None
            g.box, g.arrived = None, game.round
            ctx.emit("move", group=gid, name=g.name, owner=g.owner, start=list(old) if old else None, to=list(g.pos), site=g.site)
        return True

    @staticmethod
    def _by_time(ctx, movers) -> None:
        """Stops, in the order they happen: a group is d/speed of the way through the round after distance d."""
        from .ask import met_in
        due = sorted((d / mv.speed, gid, site, is_goal) for gid, mv in movers.items() for d, site, is_goal in mv.zones)
        i = 0
        while i < len(due):
            t, now = due[i][0], []
            while i < len(due) and due[i][0] <= t + 1e-9:
                now.append(due[i])
                i += 1
            stop = []
            for _, gid, site, is_goal in now:
                if movers[gid].stop_d is None:
                    if site[0] == "~":
                        stop.append((gid, site, "well"))
                    elif is_goal:
                        stop.append((gid, site, "arrived"))
                    elif _enemy_there(ctx, movers, ctx.game.groups[gid], site, t):
                        stop.append((gid, site, "enemy"))
            for gid, site, why in stop:
                mv = movers[gid]
                if mv.stop_d is None:
                    mv.stop_site, mv.why = None if why == "well" else site, why
                    mv.stop_d = next(d for d, s, end in mv.zones if s == site and (end or why != "arrived"))
                    if why == "well":
                        g, (who, at) = ctx.game.groups[gid], site[1:].split("/")
                        ctx.emit("stopped", group=gid, name=g.name, owner=g.owner, site=at, reason="well", by=who)
                        if not illusions.is_one(g) or illusions.fools(ctx, who, g.owner):
                            ctx.emit("caught", seat=who, site=at, by=g.owner, **(cloak.look(ctx, who, g) or {"units": dict(g.units)}))
                            met_in(ctx, at, who, g.owner, secretly=illusions.is_one(g))
                    if why == "enemy":
                        g = ctx.game.groups[gid]
                        ctx.emit("stopped", group=gid, name=g.name, owner=g.owner, site=site, reason="enemy")


def _enemy_there(ctx, movers, g: Group, site: str, t: float) -> bool:
    if cloak.veiled(ctx, g, ctx.map.pos[site]):
        return False
    for o in ctx.game.groups.values():
        if o.id == g.id or not ctx.game.enemies(g.owner, o.owner) or cloak.veiled(ctx, o, ctx.map.pos[site]) or illusions.is_one(o) and not illusions.fools(ctx, g.owner, o.owner):
            continue
        p = movers[o.id].at(t) if o.id in movers else o.pos
        if p is not None and dist(p, ctx.map.pos[site]) <= rules(ctx)["zone"] + 1e-7:
            return True
    return False


def _cut(points: list[Point], d: float) -> list[Point]:
    out, left = [points[0]], d
    for a, b in zip(points, points[1:]):
        seg = dist(a, b)
        if left >= seg - EPS:
            out.append(b)
            left -= seg
        else:
            if left > EPS:
                out.append(geometry.lerp(a, b, left / seg))
            break
    return out


def _beyond(points: list[Point], d: float) -> list[Point]:
    """The corners of a line after distance d."""
    out, gone = [], 0.0
    for a, b in zip(points, points[1:]):
        gone += dist(a, b)
        if gone > d + 1e-9:
            out.append(b)
    return out


def _last_part(g: Group, start: Point, route: list[Point], points: list[Point]) -> float:
    """How far away the last part of the way of a group with a line begins (0: it is on it)."""
    n = len(route) - g.flags["line"]["tail"]
    return geometry.path_length([start, *route[:n]]) if n > 0 else 0.0


def _rest(route: list[Point], points: list[Point], d: float, off: bool) -> list[Point]:
    """The waypoints still ahead after distance d."""
    out, gone, prev = [], 0.0, points[0]
    for wp in route[1:] if off and route else route:
        gone += dist(prev, wp)
        prev = wp
        if gone > d + 1e-7:
            out.append(wp)
    return out


@register("sight")
class Sight(Block):
    """Owners of settled sites learn of enemy groups that came to them this round."""

    def run(self, ctx) -> bool:
        from .ask import met_in
        from . import resistance
        for gid, site in _came(ctx):
            g = ctx.game.groups.get(gid)
            if g is None:
                continue
            for owner in sorted({p.owner for p in ctx.game.parts(site) if p.owner and p.owner != g.owner and not (p.holder and resistance.data(ctx))}):
                if (seen := cloak.look(ctx, owner, g)) is None:
                    continue
                ctx.emit("sighting", seat=owner, site=site, by=g.owner, **seen)
                met_in(ctx, site, owner, g.owner, secretly=illusions.is_one(g) or not foresight.in_sight(ctx, g.owner, owner, site))
        return True


def _came(ctx) -> list[tuple[str, str]]:
    return [(gid, g.site) for gid, g in sorted(ctx.game.groups.items()) if g.site and g.arrived == ctx.game.round]
