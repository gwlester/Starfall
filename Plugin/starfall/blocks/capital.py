"""Capitals: a seat whose capital falls is out at once, and all it had belongs to nobody. The last capital standing wins.

Data ("capital"): carriers (units that can carry one), site {kind, attrs, part {kind, attrs, stores}} (what is added to the map for
each seat), names {entry: name}, other_name, clearance (from any other site).
Steps: "act" is place (before the game: a site of its own near the seat's entry, or its home where the scenario gives it one), load
(at the start of a round), set_down (after battles) or fall (at the end of a round).

The shared mark "capitals" holds, for each seat, {"site", "part"} or {"carrier", "from"}, with "fallen" (the round) at the end, and
"home": where it stood first, which everybody knows from the map.
"""
from __future__ import annotations

import math

from gamekit.geometry import dist
from gamekit.state import NOBODY, Site
from gamekit.blocks import Block, register

FREE = "orders.anywhere"                   # a seat allowed this may give orders to all its groups while its capital travels


def of(ctx, sid: str) -> dict | None:
    return ctx.game.marks.get("capitals", {}).get(sid) if "capital" in ctx.pack.blocks else None


def carrier(ctx, sid: str) -> str | None:
    return (of(ctx, sid) or {}).get("carrier")


def blocked(ctx, sid: str, groups: list) -> str | None:
    """While a capital travels, only the group that carries it takes new orders."""
    c = carrier(ctx, sid)
    if not c or ctx.allowed(FREE, sid) or all(x == c for x in groups):
        return None
    return "your capital is travelling: only the group carrying it can get new orders"


def known(ctx, sid: str) -> dict:
    """What a seat knows of all capitals: its own, and of the others where they stood first and that they fell."""
    out = {}
    for s, c in ctx.game.marks.get("capitals", {}).items():
        out[s] = c if s == sid else {k: v for k, v in {"site": c.get("home"), "home": c.get("home"), "fallen": c.get("fallen")}.items() if v is not None}
    return out


def _can_carry(ctx, x) -> bool:
    return any(x.count(t) for t in ctx.pack.blocks["capital"]["carriers"])


def check_load(ctx, sid: str, a: dict) -> str | None:
    c, x = of(ctx, sid), ctx.game.groups.get(a["group"])
    if c is None:
        return "this game has no capitals"
    if c.get("carrier"):
        return "your capital is already travelling"
    if "site" not in c:
        return "you have no capital"
    if x is None or x.owner != sid:
        return f"no such group {a['group']!r}"
    if x.site != c["site"]:
        return f"the group must be at your capital ({c['site']})"
    return None if _can_carry(ctx, x) else "nothing in the group can carry a capital"


def check_set_down(ctx, sid: str, a: dict) -> str | None:
    if type(a["part"]) is not int:
        return "the part must be a number"
    return None if carrier(ctx, sid) == a["group"] else "that group is not carrying your capital"


def load(ctx, sid: str, actions: list[dict]) -> list[tuple[int, str]]:
    """Capitals go on board. Returns what was refused."""
    bad = []
    for i, a in enumerate(actions):
        if a["do"] != "load_capital":
            continue
        if why := check_load(ctx, sid, a):
            bad.append((i, why))
            continue
        c = of(ctx, sid)
        ctx.emit("capital_loaded", seat=sid, site=c["site"], group=a["group"], name=ctx.game.groups[a["group"]].name)
        ctx.game.marks["capitals"][sid] = {"carrier": a["group"], "from": c["site"], "home": c["home"]}
    return bad


@register("capital")
class Capital(Block):
    needs = ("act", "carriers", "site", "names", "other_name", "clearance")

    def run(self, ctx) -> bool:
        getattr(self, "_" + ctx.step["act"])(ctx)
        return True

    @staticmethod
    def _place(ctx) -> None:
        g, d, caps = ctx.game, ctx.step, ctx.game.marks.setdefault("capitals", {})
        if ctx.pack.scenarios[g.options["scenario"]].get("each_seat", {}).get("home"):
            for s in g.seats:
                p = g.settled(s.id)[-1]
                caps[s.id] = {"site": p.parent, "part": p.index, "home": p.parent}
            return
        m, new, taken = ctx.map, [], list(ctx.map.pos.values())
        x0, y0, x1, y1 = m.bounds
        for s in g.seats:
            entry = m.entry(s.entry)
            at = _clear_spot(m, entry, ((x0 + x1) / 2, (y0 + y1) / 2), taken, d["clearance"])
            taken.append(at)
            name = d["names"].get(str(s.entry)) or f"{d['other_name']} {s.entry}"
            while name in g.sites:                         # somebody's own map may use the name
                name += "'"
            new.append({"id": name, "kind": d["site"]["kind"], "x": round(at[0], 3), "y": round(at[1], 3), "attrs": dict(d["site"]["attrs"])})
            g.sites[name] = Site(name, d["site"]["kind"], (new[-1]["x"], new[-1]["y"]), attrs=dict(d["site"]["attrs"]), opened=True, known_by=[s.id])
            q = d["site"]["part"]
            g.sites[f"{name}/0"] = Site(f"{name}/0", q["kind"], parent=name, attrs=dict(q["attrs"]), owner=s.id, stores=dict(q["stores"]))
            caps[s.id] = {"site": name, "part": 0, "home": name}
        g.options["own_map"] = {**m.raw, "sites": [*m.raw["sites"], *new]}

    @staticmethod
    def _load(ctx) -> None:
        for sid in sorted(ctx.game.orders):
            for i, why in load(ctx, sid, ctx.game.orders[sid]):
                ctx.emit("order_rejected", seat=sid, index=i, reason=why)

    @staticmethod
    def _set_down(ctx) -> None:
        g = ctx.game
        for sid in sorted(g.orders):
            for a in g.orders[sid]:
                if a["do"] != "land_capital":
                    continue
                why = check_set_down(ctx, sid, a)
                x = g.groups.get(a["group"])
                p = g.sites.get(f"{x.site}/{a['part']}") if x is not None and x.site else None
                if not why and p is None:
                    why = "the group is not at a site with that part"
                if not why and (p.owner != sid or p.holder is not None):
                    why = "a capital can land only among your own people"
                if why:
                    ctx.emit("capital_failed", seat=sid, reason=why)
                    continue
                g.marks["capitals"][sid] = {"site": p.parent, "part": p.index, "home": of(ctx, sid)["home"]}
                ctx.emit("capital_landed", seat=sid, site=p.parent, part=p.index)

    @staticmethod
    def _fall(ctx) -> None:
        g = ctx.game
        for s in g.seats:
            c = of(ctx, s.id)
            if not c or "fallen" in c:
                continue
            why = by = None
            if "carrier" in c:
                x = g.groups.get(c["carrier"])
                if x is None or x.owner != s.id or not _can_carry(ctx, x):
                    why = "carrier_destroyed"
            else:
                p = g.sites.get(f"{c['site']}/{c['part']}")
                if p is None or p.owner != s.id:
                    why = "wiped_out"
                elif p.holder is not None:
                    why, by = "captured", p.holder
            if not why:
                continue
            c["fallen"], s.status = g.round, "out"
            for p in g.settled(s.id):
                p.owner = NOBODY
                p.flags.pop("due", None), p.flags.pop("strain_due", None)
            for x in g.groups_of(s.id):                    # they finish the way they are on, then stay
                x.owner, x.standing = NOBODY, {}
            ctx.emit("seat_out", seat=s.id, seats=sorted({s.id} | {q.id for q in g.seats if s.id in q.met}), how="capital", why=why, by=by, site=c.get("site"))


def last(ctx) -> str | None:
    """The seat whose capital is the only one left."""
    caps = ctx.game.marks.get("capitals")
    if not caps or len(ctx.game.seats) < 2:
        return None
    left = [s.id for s in ctx.game.seats if s.id in caps and "fallen" not in caps[s.id] and s.status != "out"]
    return left[0] if len(left) == 1 else None


def _clear_spot(m, entry, centre, taken, clearance: float) -> tuple:
    """The spot nearest to the entry, on the way to the middle of the map if it can be, that is open and clear of all sites."""
    base = math.atan2(centre[1] - entry[1], centre[0] - entry[0])
    for k in range(25):
        d = 1.0 + 0.25 * k
        for step in range(7):
            for sign in (1,) if step == 0 else (1, -1):
                a = base + sign * math.radians(20 * step)
                p = (entry[0] + d * math.cos(a), entry[1] + d * math.sin(a))
                if not m.slow_at(p) and all(dist(p, q) >= clearance for q in taken):
                    return p
    raise ValueError("no room for a capital")
