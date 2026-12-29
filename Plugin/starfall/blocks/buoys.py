"""Buoys that groups leave behind on their way, and that tell their owner who passes (an experiment: rule "buoys").

There are kinds of them, "<range>x<life>". A better one is bigger: it costs more and takes more room. A site that produces makes them and keeps them in its
warehouse (flag "buoys" {kind: count} of the part) until ships take them; whoever holds the site has them. A group carries them (its flag "buoys"). At the end
of a round it fills up at its seat's sites, unless its flag "hand" says that it is loaded by order only.

Orders:  {"do": "load", "group", "aboard": {kind: count}}   what it shall have aboard, from and to the warehouses where it is; {"auto": true}: by itself again
         {"do": "lay", "group", "share", "count", "kind"}   so many at that percentage of the way it flies this round
         {"do": "line", "group", "from", "to", "every", "kind"}   fly to one place and from there to the other (sites or points), and leave one every so far
A line takes as many rounds as it takes. One that ends between the sites goes on to the nearest site its seat has explored, unless the seat can give orders
anywhere. A group's flag "line": {from, to, every, kind, spots still to come, tail (how many waypoints belong to the last part of the way)}.

What passes through the range of a buoy is reported, with where it came in and where it was last. Whose it is, is told only if ships or sites of the buoy's owner
have seen a unit of that kind of that seat before (mark "classes"). Armed enemies that pass very close destroy buoys. A cloaked ship is noticed by chance: more likely
where the ranges of several buoys overlap.

Data ("buoys"): requires, per (sizes for one point), ranges and lives (each step makes it one size bigger), found (how close armed enemies have to pass),
room {unit: sizes it carries}, cloaked (chance in percent for one ship and one buoy), most (never more than this). Values that modifiers change: "buoys.life", "buoys.range".
Mark "buoys": [{owner, pos, since, range, life}]. Mark "flown": {group: the way it flew}, there only between the movement and this block's step.
"""
from __future__ import annotations

import math

from gamekit.blocks import Block, register
from gamekit.geometry import dist, path_length, point_along
from gamekit.state import NOBODY
from . import boats, cloak, illusions

ABOARD = STORE = "buoys"


def data(ctx) -> dict | None:
    return ctx.pack.blocks.get("buoys")


# -- kinds, and who carries what ------------------------------------------------------------------------------------------

def parts_of(kind: str) -> tuple[int, int]:
    r, n = kind.split("x")
    return int(r), int(n)


def size(ctx, kind: str) -> int:
    d, (r, n) = data(ctx), parts_of(kind)
    return 1 + d["ranges"].index(r) + d["lives"].index(n)


def kinds(ctx, sid: str) -> list[str]:
    """Those this seat can make, the best first."""
    d = data(ctx)
    if d["requires"] not in ctx.game.seat(sid).mods:
        return []
    far, long = ctx.value("buoys.range", d["ranges"][0], sid), ctx.value("buoys.life", d["lives"][0], sid)
    return [f"{r}x{n}" for r in reversed(d["ranges"]) if r <= far for n in reversed(d["lives"]) if n <= long]


def _best_first(ctx, load: dict) -> list[str]:
    return sorted(load, key=lambda k: (-size(ctx, k), k))


def takes(ctx, load: dict) -> int:
    return sum(size(ctx, k) * n for k, n in load.items())


def price(ctx, load: dict) -> int:
    return -(-takes(ctx, load) // data(ctx)["per"])


def room(ctx, x) -> int:
    if not data(ctx) or illusions.is_one(x) or "prize" in x.flags:
        return 0
    return sum(data(ctx)["room"].get(t, 0) * n for t, n in x.units.items())


def carried(ctx, x) -> dict[str, int]:
    """What the group has aboard. (Ships that were lost took some along, the big ones first.)"""
    load = {k: n for k, n in x.flags.get(ABOARD, {}).items() if n > 0}
    over = takes(ctx, load) - room(ctx, x) if load else 0
    for k in _best_first(ctx, load) if over > 0 else []:
        gone = min(load[k], -(-over // size(ctx, k)))
        load[k] -= gone
        over -= gone * size(ctx, k)
        if over <= 0:
            break
    return {k: n for k, n in load.items() if n > 0}


def put(flags: dict, load: dict) -> None:
    load = {k: n for k, n in sorted(load.items()) if n > 0}
    if load:
        flags[ABOARD] = load
    else:
        flags.pop(ABOARD, None)


def share_out(ctx, load: dict, groups: list) -> None:
    """The groups that came out of others take what these had aboard, each as much as it has room for."""
    if not data(ctx) or not load:
        return
    got, free = {x.id: {} for x in groups}, {x.id: room(ctx, x) for x in groups}
    for k in _best_first(ctx, load):
        for _ in range(load[k]):
            x = max(groups, key=lambda x: (free[x.id] / max(1, room(ctx, x)), free[x.id]))
            if free[x.id] >= size(ctx, k):
                got[x.id][k] = got[x.id].get(k, 0) + 1
                free[x.id] -= size(ctx, k)
    for x in groups:
        put(x.flags, got[x.id])


def warehouses(ctx, sid: str, site: str | None) -> list:
    return [p for p in ctx.game.parts(site) if (p.holder or p.owner) == sid] if site and data(ctx) else []


def stock(ctx, sid: str, site: str | None) -> dict[str, int]:
    out: dict[str, int] = {}
    for p in warehouses(ctx, sid, site):
        for k, n in p.flags.get(STORE, {}).items():
            out[k] = out.get(k, 0) + n
    return out


def _fetch(ctx, sid: str, site: str, kind: str, n: int) -> None:
    for p in warehouses(ctx, sid, site):
        have = dict(p.flags.get(STORE, {}))
        k = min(n, have.get(kind, 0))
        if k:
            put(p.flags, have | {kind: have[kind] - k})
            n -= k


def load(ctx, sid: str, a: dict) -> str | None:
    """Carry out one order to load (or unload). Returns what is wrong, or None."""
    x = ctx.game.groups.get(a["group"])
    if x is None or x.owner != sid:
        return f"no such group {a['group']!r}"
    if not room(ctx, x):
        return "that group cannot carry buoys"
    if a.get("auto"):
        x.flags.pop("hand", None)
        return None
    want, have = {k: n for k, n in (a.get("aboard") or {}).items() if n}, carried(ctx, x)
    if any(not isinstance(n, int) or n < 0 for n in want.values()):
        return "counts must be whole numbers"
    if want != have:
        store = stock(ctx, sid, x.site)
        if not warehouses(ctx, sid, x.site):
            return "buoys are loaded where you have a colony"
        if any(n > have.get(k, 0) + store.get(k, 0) for k, n in want.items()):
            return "there are not so many buoys here"
        if takes(ctx, want) > room(ctx, x):
            return "the group has no room for so many buoys"
        for k, n in want.items():
            _fetch(ctx, sid, x.site, k, max(0, n - have.get(k, 0)))
        p = warehouses(ctx, sid, x.site)[0]
        put(p.flags, {k: p.flags.get(STORE, {}).get(k, 0) + max(0, have.get(k, 0) - want.get(k, 0)) for k in {*p.flags.get(STORE, {}), *have}})
        put(x.flags, want)
    x.flags["hand"] = True
    return None


# -- orders ---------------------------------------------------------------------------------------------------------------

def check_orders(ctx, sid: str, actions: list[dict]) -> list[tuple[int, str]]:
    """(after the groups were reorganized and loaded)"""
    bad, used = [], {}
    for i, a in enumerate(actions):
        if a["do"] != "lay":
            continue
        x, share, n, kind = ctx.game.groups.get(a["group"]), a.get("share", 100), a.get("count", 1), a.get("kind")
        if x is None or x.owner != sid:
            bad.append((i, f"no such group {a['group']!r}"))
            continue
        have, mine = carried(ctx, x), used.setdefault(x.id, {})
        if not isinstance(share, int) or not 0 <= share <= 100:
            bad.append((i, "a buoy is laid at 0 to 100 percent of the way"))
        elif not isinstance(n, int) or n < 1:
            bad.append((i, "counts must be whole numbers"))
        elif not room(ctx, x):
            bad.append((i, "that group cannot carry buoys"))
        else:
            mine[kind] = mine.get(kind, 0) + n
            if sum(mine.values()) > sum(have.values()) or kind and mine[kind] > have.get(kind, 0):
                bad.append((i, "the group has not so many buoys aboard"))
    return bad


def _place(ctx, v):
    """A site or a point, as (where, site or None); None if there is no such place. (Next to a site is at the site: nobody stops there without being at it.)"""
    m = ctx.map
    if isinstance(v, str):
        return (m.pos[v], v) if v in m.pos else None
    try:
        p = (float(v[0]), float(v[1]))
    except (TypeError, ValueError, IndexError):
        return None
    x0, y0, x1, y1 = m.bounds
    if not (x0 - 1 <= p[0] <= x1 + 1 and y0 - 1 <= p[1] <= y1 + 1):
        return None
    s = m.site_near(p, ctx.pack.blocks["move_together"]["zone"])
    return (m.pos[s], s) if s else (p, None)


def plan(ctx, sid: str, a: dict, count: int | None = None):
    """Check an order to lay a line. `count`: as if so many were aboard. Returns (problem, route, goal site, the flag "line")."""
    from . import travel
    no = lambda why: (why, None, None, None)                                                                      # noqa: E731
    x, m = ctx.game.groups.get(a["group"]), ctx.map
    if x is None or x.owner != sid:
        return no(f"no such group {a['group']!r}")
    if boats.stuck(ctx, x.units):
        return no(boats.why(ctx, x.units))
    kind, have, every = a.get("kind"), carried(ctx, x), a.get("every")
    n = min(200, count) if count is not None else have.get(kind, 0) if kind else sum(have.values())
    if not n:
        return no("the group has not so many buoys aboard")
    anywhere, off = ctx.allowed("orders.anywhere", sid), x.pos is None
    if not off and not anywhere and x.site is None and not travel.resting(ctx, x):
        return no("a group must be at a site to receive orders")
    if not isinstance(every, (int, float)) or not 0.1 <= every <= 50:
        return no("buoys of a line are 0.1 to 50 apart")
    ends = [_place(ctx, a.get(k)) for k in ("from", "to")]
    if None in ends:
        return no("that is off the map")
    (p, _), (q, goal) = ends
    if dist(p, q) < 0.1:
        return no("a line needs two different ends")
    if travel.charted(ctx, x):
        return no("some units of this group go only to sites you know")
    start = travel.start_of(ctx, x)
    there, line = ([] if dist(start, p) <= 1e-6 else m.obstacles.route(start, p)[1:]), m.obstacles.route(p, q)[1:]
    on, tail = [], len(line)
    if goal is None and not anywhere:
        known = [s for s in ctx.game.top_sites() if sid in s.known_by]
        if not known:
            return no("a line must end at a site while you know none")
        goal = min(known, key=lambda s: (dist(s.pos, q), s.id)).id
        on = m.obstacles.route(q, m.pos[goal])[1:]
        tail = len(on)
    route = ([start] if off else []) + there + line + on
    if why := travel.out_of_range(ctx, sid, x, route):
        return no(why)
    way = [p, *line]
    length, spots = path_length(way), []
    while len(spots) < n and len(spots) * every <= length + 1e-6:
        spots.append(list(point_along(way, min(length, len(spots) * every))[0]))
    return None, route, goal, {"from": a["from"], "to": a["to"], "every": every, "kind": kind, "spots": spots, "tail": tail}


# -- what a seat knows of buoys -------------------------------------------------------------------------------------------

def of(ctx, sid: str) -> list[dict]:
    return [b for b in ctx.game.marks.get("buoys", []) if b["owner"] == sid]


def known(ctx, sid: str) -> list[dict]:
    return [dict(b) for b in of(ctx, sid)]


def sees(ctx, sid: str, x) -> bool:
    """Is this group within range of a buoy of the seat?"""
    return bool(data(ctx)) and x.pos is not None and any(dist(b["pos"], x.pos) <= b["range"] + 1e-9 for b in of(ctx, sid))


def knows(ctx, sid: str, owner: str, units: dict) -> bool:
    """Have this seat's own ships or sites seen one of these units with that owner before?"""
    seen = ctx.game.marks.get("classes", {}).get(sid, {}).get(owner, [])
    return any(t in seen for t in units)


def watch(ctx) -> None:
    """Everybody remembers what kinds of units their ships and sites see now, and whose they are."""
    from . import resistance
    from .fog import around
    g = ctx.game
    book = g.marks.setdefault("classes", {})
    for s in g.seats:
        here = around(g, s.id, held=not resistance.data(ctx))
        for x in g.groups.values():
            if x.owner not in (s.id, NOBODY) and (x.site in here or cloak.scanned(ctx, s.id, x)) and (how := cloak.look(ctx, s.id, x)):
                old = book.setdefault(s.id, {}).setdefault(x.owner, [])
                old += sorted(t for t in how["units"] if t not in old)


def _kinds(ctx, sid: str) -> list[dict]:
    return [{"kind": k, "range": parts_of(k)[0], "life": parts_of(k)[1], "size": size(ctx, k)} for k in kinds(ctx, sid)]


def offer(ctx, sid: str, p) -> dict | None:
    d = data(ctx)
    return {"per": d["per"], "kinds": _kinds(ctx, sid)} if d and p.holder is None and kinds(ctx, sid) else None


def wrong(ctx, sid: str, p, made) -> str | None:
    if not isinstance(made, dict) or any(not isinstance(n, int) or n < 0 for n in made.values()):
        return "counts must be whole numbers"
    return "these buoys cannot be built here" if not offer(ctx, sid, p) or set(made) - set(kinds(ctx, sid)) else None


def view(ctx, sid: str) -> dict:
    d = data(ctx)
    return {"room": d["room"], "sizes": {f"{r}x{n}": size(ctx, f"{r}x{n}") for r in d["ranges"] for n in d["lives"]},
            "out": [{"pos": b["pos"], "range": b["range"], "left": max(1, b["life"] - (ctx.game.round - 1 - b["since"]))} for b in of(ctx, sid)]}


def about(ctx, x) -> dict:
    """What the view tells of a group of one's own."""
    n = room(ctx, x)
    if not n:
        return {}
    line = x.flags.get("line")
    return {"buoy_room": n, "aboard": carried(ctx, x)} | ({"by_hand": True} if x.flags.get("hand") else {}) \
        | ({"line": {k: line[k] for k in ("from", "to", "every", "kind", "spots")}} if line else {})


# -- the round ------------------------------------------------------------------------------------------------------------

def chord(way: list, c, r: float) -> tuple[float, float] | None:
    """The first and the last place of a way inside a circle, as distances along it."""
    first, last, gone = None, None, 0.0
    for a, b in zip(way, way[1:]):
        seg = dist(a, b)
        if seg <= 1e-9:
            continue
        ux, uy, fx, fy = (b[0] - a[0]) / seg, (b[1] - a[1]) / seg, a[0] - c[0], a[1] - c[1]
        B = fx * ux + fy * uy
        disc = B * B - (fx * fx + fy * fy - r * r)
        if disc >= 0:
            lo, hi = max(0.0, -B - math.sqrt(disc)), min(seg, -B + math.sqrt(disc))
            if lo <= hi:
                first, last = gone + lo if first is None else first, gone + hi
        gone += seg
    return None if first is None else (first, last)


def overlap(inside: list[tuple[float, float]]) -> int:
    """How many of these stretches of a way there are at most in one place."""
    return max((sum(a <= p <= z for a, z in inside) for p, _ in inside), default=0)


def _on(way: list, p, since: float) -> float | None:
    """How far along the way a point of it is, not before `since`."""
    gone = 0.0
    for a, b in zip(way, way[1:]):
        seg = dist(a, b)
        if seg > 1e-9:
            t = max(0.0, min(seg, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / seg))
            if gone + t >= since - 1e-3 and dist(p, (a[0] + (b[0] - a[0]) * t / seg, a[1] + (b[1] - a[1]) * t / seg)) < 1e-3:
                return gone + t
        gone += seg
    return None


@register("buoys")
class Buoys(Block):
    """After the movement: what passed, what was found and destroyed, what is worn out, and then those laid now. With "act": "load", at the end of the round:
    ships fill up."""

    def run(self, ctx) -> bool:
        watch(ctx)
        if ctx.step.get("act") == "load":
            self._fill(ctx)
            return True
        g = ctx.game
        flown = {i: [tuple(p) for p in way] for i, way in g.marks.pop("flown", {}).items() if i in g.groups and path_length([tuple(p) for p in way]) > 1e-6}
        lost, rest, ended = self._passing(ctx, flown), [], {}
        for b in g.marks.get("buoys", []):
            if (b["owner"], tuple(b["pos"])) in lost:
                continue
            if g.round - b["since"] >= b["life"]:
                ended.setdefault(b["owner"], []).append(b["pos"])
            elif g.seat(b["owner"]).status not in ("out", "removed"):
                rest.append(b)
        for sid, at in sorted(ended.items()):
            ctx.emit("buoy_ended", seat=sid, at=at)
        for x in sorted(g.groups.values(), key=lambda x: x.id):
            if x.pos is None or not (have := carried(ctx, x)):
                x.flags.pop("line", None) if not x.route else None
                continue
            way, at = flown.get(x.id), []
            for a in g.orders.get(x.owner, []):
                if a["do"] == "lay" and a["group"] == x.id:
                    p = point_along(way, path_length(way) * a.get("share", 100) / 100)[0] if way else x.pos
                    at += [(p, a.get("kind"))] * a.get("count", 1)
            at += self._line(x, way)
            laid = []
            for p, kind in at:
                kind = kind or next(iter(_best_first(ctx, have)), None)
                if have.get(kind, 0) < 1:
                    continue
                have[kind] -= 1
                have = {k: n for k, n in have.items() if n}
                (r, n), p = parts_of(kind), [round(p[0], 3), round(p[1], 3)]
                rest.append({"owner": x.owner, "pos": p, "since": g.round, "range": r, "life": n})
                laid.append(p)
            put(x.flags, have)
            if laid:
                ctx.emit("buoy_laid", seat=x.owner, group=x.id, name=x.name, at=laid)
        if rest or "buoys" in g.marks:
            g.marks["buoys"] = rest
        return True

    @staticmethod
    def _line(x, way) -> list:
        """The places of its line that this group passed this round."""
        line, out, since = x.flags.get("line"), [], 0.0
        if not line:
            return out
        while way and line["spots"] and (d := _on(way, line["spots"][0], since)) is not None:
            out.append((tuple(line["spots"].pop(0)), line["kind"]))
            since = d
        if not x.route:
            x.flags.pop("line")
        return out

    @staticmethod
    def _fill(ctx) -> None:
        d = data(ctx)["room"]
        for x in sorted(ctx.game.groups.values(), key=lambda x: (-max((d.get(t, 0) for t in x.units), default=0), x.id)):
            free = room(ctx, x)
            if not free or not x.site:
                continue
            have = carried(ctx, x)
            if not x.flags.get("hand"):
                free -= takes(ctx, have)
                store = stock(ctx, x.owner, x.site)
                for k in _best_first(ctx, store):
                    n = min(store[k], free // size(ctx, k))
                    if n > 0:
                        _fetch(ctx, x.owner, x.site, k, n)
                        have[k] = have.get(k, 0) + n
                        free -= n * size(ctx, k)
            put(x.flags, have)

    @staticmethod
    def _passing(ctx, flown: dict) -> set:
        g, d, lost = ctx.game, data(ctx), set()
        armed = ctx.tagged("armed")
        for sid in sorted({b["owner"] for b in g.marks.get("buoys", [])}):
            mine = of(ctx, sid)
            for i, way in sorted(flown.items()):
                x = g.groups[i]
                if not g.enemies(sid, x.owner) or x.owner == NOBODY:
                    continue
                inside = [q for b in mine if (q := chord(way, b["pos"], b["range"]))]
                if not inside:
                    continue
                a, z = (point_along(way, n)[0] for n in (min(q[0] for q in inside), max(q[1] for q in inside)))
                where = {"start": [round(v, 3) for v in a], "to": [round(v, 3) for v in z]}
                seen = cloak.look(ctx, sid, x)
                if seen is None:                           # (a cloaked one does not show itself by firing)
                    if not illusions.is_one(x):
                        chance = min(d["most"] * 100, round((1 - (1 - d["cloaked"] / 100) ** overlap(inside)) * 10000))
                        found = {t: n for t, k in sorted(x.units.items()) if (n := sum(g.rng.roll(10000, "buoys") <= chance for _ in range(k)))}
                        if found:
                            ctx.emit("passed", seat=sid, units={}, cloaked=sum(found.values()), **({"by": x.owner} if knows(ctx, sid, x.owner, found) else {}), **where)
                    continue
                ctx.emit("passed", seat=sid, **({"by": x.owner} if knows(ctx, sid, x.owner, seen["units"]) else {}), **seen, **where)
                if any(t in armed for t in x.units) and not illusions.is_one(x):
                    hit = [b["pos"] for b in mine if (sid, tuple(b["pos"])) not in lost and chord(way, b["pos"], d["found"])]
                    if hit:
                        lost |= {(sid, tuple(p)) for p in hit}
                        ctx.emit("buoy_silent", seat=sid, at=hit)
                        ctx.emit("buoy_shot", seat=x.owner, group=x.id, name=x.name, at=hit)
        return lost
