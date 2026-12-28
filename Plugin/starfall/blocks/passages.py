"""Ways from one place to another that do not lead through the space between: wormholes that were always there, gates of vanished
builders, and gates that seats build themselves.

A wormhole is a pair of ends; an end is at a site, or in empty space. Several with one end in common are a junction. Of some, the second end
does not stay where it is. Nobody is told of them: they have to be found, and where one leads is known only once a survey ship has gone through.
Gates belong together: a group at one may go to any other that its seat can use.

A group with the order "jump" goes to the near end and through it at once, at the end of movement; it arrives with everybody else's. What goes
through closes the passage: for (mass / free)² rounds, so one big fleet costs far more than several small ones.

Data ("passages"): survey (tag of the units that find ends from afar, and go where nobody knows the other end; everybody else sees only an end where it is
itself), theory (upgrade: they see further, and the gates of the vanished work), steady (upgrade: tells
which wormholes have a loose end; until then nobody is told that there is such a thing), light (upgrade: its own mass counts half), see [without, with theory]
(how near one has to be to find an end), mass {unit: n}, free (mass that closes nothing), every [least, die] (rounds between moves of a loose end),
store and parts (a gate is a store of a part, and works from so many on), one_in {ways, junctions, ruins} (one for so many sites; the legs of a junction
count as ways), legs (of a junction), loose (percent of the ways), space (percent of ends in empty space), clear (their distance from sites), apart (least distance
between the two ends), ruins {kind: percent}, find (points toward an upgrade in ruins of the kind "archive").

Shared mark "passages": {ways: [{id, name, ends [{pos, site}, ...], loose, moves, open}], ruins {site: kind}, shut {site: open again}, known {seat: {way: [ends]}}}.
"""
from __future__ import annotations

from gamekit.blocks import Block, register
from . import illusions
from gamekit.geometry import dist

NEAR = 1e-6
NAMES = ("Aster", "Borealis", "Cygnet", "Daedalus", "Ember", "Fathom", "Gossamer", "Harbinger", "Icarus", "Juniper", "Kestrel", "Lantern", "Meridian", "Nocturne", "Orpheus", "Pilgrim",
         "Quill", "Rubicon", "Sable", "Tempest", "Umbra", "Vesper", "Wayfarer", "Zephyr", "Argosy", "Beacon", "Cinder", "Drifter", "Eventide", "Falcon", "Gloaming", "Halcyon", "Ivory", "Jester",
         "Kingfisher", "Lodestar")


def data(ctx) -> dict | None:
    return ctx.pack.blocks.get("passages") if "passages" in ctx.game.marks else None


# -- what there is, and who knows of it ----------------------------------------------------------------------

def way(ctx, i: str) -> dict | None:
    return next((w for w in ctx.game.marks["passages"]["ways"] if w["id"] == i), None)


def knows(ctx, sid: str, w: dict) -> list[int]:
    """The ends of a wormhole that a seat knows."""
    return ctx.game.marks["passages"]["known"].get(sid, {}).get(w["id"], [])


def learned(ctx, sid: str) -> bool:
    return data(ctx)["theory"] in ctx.game.seat(sid).mods


def loose(ctx, sid: str, w: dict) -> bool | None:
    """Does an end of it wander? None: this seat cannot tell."""
    return w["loose"] if data(ctx)["steady"] in ctx.game.seat(sid).mods else None


def gates(ctx, sid: str) -> dict[str, str]:
    """The gates a seat can use: {site: own | old}."""
    d, out = data(ctx), {}
    if learned(ctx, sid):
        out = {s: "old" for s, kind in ctx.game.marks["passages"]["ruins"].items() if kind == "gate" and sid in ctx.game.sites[s].known_by}
    for p in ctx.game.sites.values():
        if p.parent and p.store(d["store"]) >= d["parts"] and (p.holder or p.owner) == sid:
            out[p.parent] = "own"
    return out


def links(ctx, sid: str) -> list[tuple]:
    """(place, place) for every wormhole whose two ends a seat knows."""
    return [tuple(tuple(e["pos"]) for e in w["ends"]) for w in ctx.game.marks["passages"]["ways"] if len(knows(ctx, sid, w)) == 2]


def beyond(ctx, sid: str, sources: set, limit: float) -> list[tuple]:
    """Supply goes through passages: [(place, what is left of the range there)]."""
    if not data(ctx) or not sources:
        return []
    out, pos = [], ctx.map.pos
    for a, b in links(ctx, sid):
        for x, y in ((a, b), (b, a)):
            if (left := limit - min(dist(q, x) for q in sources)) > 0:
                out.append((y, left))
    mine = gates(ctx, sid)
    if len(mine) > 1 and (left := limit - min(dist(q, pos[s]) for q in sources for s in mine)) > 0:
        out += [(pos[s], left) for s in mine]
    return out


def shut(ctx, a: dict) -> int:
    """The round in which this passage opens again (0: it is open)."""
    m = ctx.game.marks["passages"]
    n = max(m["shut"].get(a["from"], 0), m["shut"].get(a["to"], 0)) if a["way"] == "gate" else way(ctx, a["way"]).get("open") or 0
    return n if n > ctx.game.round else 0


def known(ctx, sid: str) -> dict:
    """What a seat knows of all this, in the same form."""
    g, m = ctx.game, ctx.game.marks["passages"]
    spots = [x.pos for x in g.groups.values() if x.owner == sid and x.pos and not illusions.is_one(x)] + [ctx.map.pos[p.parent] for p in g.settled(sid)]
    ways = []
    for w in m["ways"]:
        if ks := knows(ctx, sid, w):
            ends = [dict(e) if i in ks else None for i, e in enumerate(w["ends"])]
            here = any(e and dist(e["pos"], q) <= NEAR for e in ends for q in spots)
            ways.append({"id": w["id"], "name": w["name"], "ends": ends, "loose": loose(ctx, sid, w), "open": w["open"] if here else 0})
    mine = gates(ctx, sid)
    return {"ways": ways, "ruins": {s: k for s, k in m["ruins"].items() if sid in g.sites[s].known_by}, "shut": {s: n for s, n in m["shut"].items() if s in mine},
            "known": {sid: {w["id"]: [i for i, e in enumerate(w["ends"]) if e] for w in ways}}}


# -- the order ---------------------------------------------------------------------------------------------------

def ends_of(ctx, sid: str, a: dict) -> tuple[str | None, dict | None, dict | None]:
    """(problem, near end, far end) of a jump order {way, to} or {way: "gate", from, to}. A far end not known yet is None."""
    if a.get("way") == "gate":
        mine = gates(ctx, sid)
        if a.get("from") == a.get("to") or a.get("from") not in mine or a.get("to") not in mine:
            return "you need a working gate at both places", None, None
        return None, *({"pos": ctx.map.pos[s], "site": s} for s in (a["from"], a["to"]))
    w = way(ctx, a.get("way"))
    ks = knows(ctx, sid, w) if w else []
    if a.get("to") not in (0, 1) or 1 - a["to"] not in ks:
        return "you know no such passage", None, None
    return None, w["ends"][1 - a["to"]], w["ends"][a["to"]] if a["to"] in ks else None


def plan(ctx, sid: str, a: dict):
    """Check a jump order. Returns (problem, route to the near end, its site)."""
    from . import supply, travel
    g = ctx.game.groups.get(a["group"])
    if not data(ctx):
        return "there are no passages in this game", None, None
    if g is None or g.owner != sid:
        return f"no such group {a['group']!r}", None, None
    if "prize" in g.flags or "trade" in g.flags or travel.charted(ctx, g):
        return "traders and groups with a prize cannot go through", None, None
    if illusions.is_one(g):
        return "an illusion cannot go through", None, None
    if ctx.has_unit(g, "immobile"):
        return "some units of this group can never leave their site (split them off first)", None, None
    why, near, far = ends_of(ctx, sid, a)
    if why:
        return why, None, None
    if far is None and (travel.tied(ctx, g) or not ctx.has_unit(g, data(ctx)["survey"])):
        return "only survey ships go where nobody knows the other end", None, None
    if travel.tied(ctx, g) and supply.reach_of(ctx, sid) is not None:
        if not supply.in_range(ctx, sid, tuple(far["pos"])):
            return "the other end is out of supply range", None, None
    if g.pos is not None and dist(g.pos, near["pos"]) <= NEAR:
        return None, [], near["site"]
    return travel.plan(ctx, sid, {"group": a["group"], "to": near["site"] or list(near["pos"])}, spot=True)


# -- the steps ---------------------------------------------------------------------------------------------------------

@register("passages")
class Passages(Block):
    needs = ("act", "survey", "theory", "steady", "light", "see", "mass", "free", "every", "store", "parts", "one_in", "legs", "loose", "space", "clear", "apart", "ruins", "find")

    def run(self, ctx) -> bool:
        return {"place": self._place, "through": self._through, "look": self._look}[ctx.step["act"]](ctx) or True

    # before the game
    def _place(self, ctx) -> None:
        g, d, m = ctx.game, ctx.step, ctx.map
        kept = {m.raw.get("guarded"), *m.raw.get("homes", {}).values()}
        free = g.rng.shuffle([s for s in sorted(m.pos) if s not in kept], "passages")
        n, names = len(m.pos), g.rng.shuffle(list(NAMES), "passages")
        marks = g.marks["passages"] = {"ways": [], "ruins": {}, "shut": {}, "known": {}}
        ruins = g.rng.shuffle(list(free), "passages")[:max(3, n // d["one_in"]["ruins"])]
        for i, s in enumerate(ruins):                      # (shares, not dice: every game has some of each)
            done, share = 0, 100 * (i + 0.5) / len(ruins)
            for kind, part in d["ruins"].items():
                done += part
                if share < done:
                    marks["ruins"][s] = kind
                    break

        def add(name, a, b, wanders=False):
            if a and b:
                marks["ways"].append({"id": f"w{len(marks['ways']) + 1}", "name": name, "ends": [a, b], "loose": wanders,
                                      "moves": self._wait(ctx) if wanders else None, "open": 0})
        many = max(3, round(n / d["one_in"]["ways"]))
        hubs = min(round(n / d["one_in"]["junctions"]), many // (2 * d["legs"]))                         # (at most half of all are legs)
        stray = max(1, round(many * d["loose"] / 100))
        for i in range(many - hubs * d["legs"]):
            a = self._end(ctx, free)
            add(names.pop(0), a, a and self._end(ctx, free, a), i < stray)
        for _ in range(hubs):
            hub, name = self._end(ctx, free), names.pop(0)
            for i in range(d["legs"]):
                add(f"{name} {i + 1}", hub, hub and self._end(ctx, free, hub))

    @staticmethod
    def _wait(ctx) -> int:
        least, die = ctx.pack.blocks["passages"]["every"]
        return ctx.game.round + least + ctx.game.rng.roll(die, "passages")

    @staticmethod
    def _end(ctx, free: list, other: dict | None = None) -> dict | None:
        """A place for an end: one of the free sites, which is used up, or a spot in empty space."""
        d, m, rng = ctx.pack.blocks["passages"], ctx.map, ctx.game.rng
        x0, y0, x1, y1 = m.bounds
        far = min(d["apart"], (x1 - x0) / 3)
        fine = lambda p: other is None or dist(p, other["pos"]) >= far                       # noqa: E731
        if rng.roll(100, "passages") <= d["space"]:
            for _ in range(60):
                p = (x0 + (x1 - x0) * rng.roll(1000, "passages") / 1000, y0 + (y1 - y0) * rng.roll(1000, "passages") / 1000)
                if fine(p) and not m.slow_at(p) and all(dist(p, q) >= d["clear"] for q in m.pos.values()) and all(dist(p, m.entry(e)) >= 3 for e in m.entries):
                    return {"pos": [round(p[0], 3), round(p[1], 3)], "site": None}
        s = next((s for s in free if fine(m.pos[s])), None)
        if s is None:
            return None
        free.remove(s)
        return {"pos": list(m.pos[s]), "site": s}

    # after movement
    def _through(self, ctx) -> None:
        g, d, m = ctx.game, ctx.step, ctx.game.marks["passages"]
        from . import interdict
        from .barrage import armed_at
        going, mass = [], {}
        for i, x in sorted(g.groups.items()):
            a = x.flags.get("jump")
            if not a or x.pos is None:
                continue
            why, near, far = ends_of(ctx, x.owner, a)
            if why or dist(x.pos, near["pos"]) > NEAR and not x.route:
                del x.flags["jump"]                        # (a gate is gone, or a loose end has moved on)
                ctx.emit("jump_failed", seat=x.owner, group=i, name=x.name, reason=why or "the passage is not here any more")
                continue
            if dist(x.pos, near["pos"]) > NEAR:
                continue
            if x.arrived == g.round and x.site and any(g.enemies(x.owner, s.id) and armed_at(ctx, x.site, s.id) for s in g.seats):
                continue                                   # it has to fight its way first
            if (until := shut(ctx, a)):
                ctx.emit("jump_waits", seat=x.owner, group=i, name=x.name, until=until)
                continue
            if a["way"] == "gate" and (by := interdict.held_at(ctx, x.owner, near["pos"]) or interdict.held_at(ctx, x.owner, far["pos"])):
                del x.flags["jump"]
                ctx.emit("jump_failed", seat=x.owner, group=i, name=x.name, reason="a gravity well holds the gate shut", by=by)
                continue
            w = sum(d["mass"].get(t, 1) * n for t, n in x.units.items()) / (2 if d["light"] in g.seat(x.owner).mods else 1)
            for key in ([a["from"], a["to"]] if a["way"] == "gate" else [a["way"]]):
                mass[key] = mass.get(key, 0) + w
            going.append((x, a))
        for x, a in going:
            del x.flags["jump"]
            to = {"pos": ctx.map.pos[a["to"]], "site": a["to"]} if a["way"] == "gate" else way(ctx, a["way"])["ends"][a["to"]]
            start, x.pos, x.site = x.pos, tuple(to["pos"]), to["site"]
            x.left, x.goal, x.route, x.arrived = None, None, [], g.round
            if a["way"] != "gate":
                m["known"].setdefault(x.owner, {})[a["way"]] = [0, 1]
            ctx.emit("jumped", seat=x.owner, group=x.id, name=x.name, way=a["way"], start=list(start), to=list(x.pos), site=x.site)
        for key, n in mass.items():
            if (rest := int((n / d["free"]) ** 2)):
                if key in ctx.map.pos:
                    m["shut"][key] = g.round + 1 + rest
                else:
                    way(ctx, key)["open"] = g.round + 1 + rest

    # at the end of a round
    def _look(self, ctx) -> None:
        g, d, m = ctx.game, ctx.step, ctx.game.marks["passages"]
        for w in m["ways"]:
            if w["loose"] and w["moves"] <= g.round:
                taken = {e["site"] for v in m["ways"] for e in v["ends"]} | {ctx.map.raw.get("guarded"), *ctx.map.raw.get("homes", {}).values()}
                free = g.rng.shuffle([s for s in sorted(ctx.map.pos) if s not in taken], "passages")
                w["ends"][1], w["moves"] = self._end(ctx, free, w["ends"][0]) or w["ends"][1], self._wait(ctx)
                for ks in m["known"].values():
                    if 1 in ks.get(w["id"], []):
                        ks[w["id"]] = [i for i in ks[w["id"]] if i != 1]
        for s in g.seats:
            if s.status != "active":
                continue
            r = d["see"][learned(ctx, s.id)]
            spots = [(x.pos, r if ctx.has_unit(x, d["survey"]) else 0) for x in g.groups_of(s.id) if x.pos] + [(ctx.map.pos[p.parent], 0) for p in g.settled(s.id)]
            mine = m["known"].setdefault(s.id, {})
            for w in m["ways"]:
                new = [i for i, e in enumerate(w["ends"]) if i not in mine.get(w["id"], []) and any(dist(q, e["pos"]) <= n + NEAR for q, n in spots)]
                if new:
                    mine[w["id"]] = sorted([*mine.get(w["id"], []), *new])
                    ctx.emit("passage_found", seat=s.id, way=w["id"], name=w["name"], loose=loose(ctx, s.id, w), ends=[w["ends"][i] for i in new], leads=len(knows(ctx, s.id, w)) == 2)
        for site, kind in sorted(m["ruins"].items()):
            if kind == "archive" and (who := next((p.owner for p in g.parts(site) if p.owner and p.holder is None), None)):
                m["ruins"][site] = "empty"
                self._archive(ctx, who, site, d["find"])

    @staticmethod
    def _archive(ctx, sid: str, site: str, n: int) -> None:
        """What is written there helps with the dearest upgrade that is open; at least one point of it is left to pay."""
        from . import produce
        seat = ctx.game.seat(sid)
        left = {u: produce.price_for(ctx, sid, u) - seat.banked.get(u, 0) for u, it in produce.rules(ctx)["upgrades"].items() if u not in seat.mods and "against" not in it and produce.is_open(ctx, sid, u)}
        if left:
            u = max(sorted(left), key=left.get)
            seat.banked[u] = seat.banked.get(u, 0) + min(n, left[u] - 1)
            ctx.emit("archive", seat=sid, site=site, item=u, points=min(n, left[u] - 1))
