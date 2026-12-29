"""Traders: unarmed ships that carry goods between two sites on their own until they are told otherwise.

Data ("trade"): people (store), every (rounds after which a market is fresh again), units {type: how much it holds}, purse (store that waits
for the next income of a site), goods {kind: {from: {when, per, one_in}, prices [[when, price], ...]}}, safe (hosts do not shoot at traders they let in), exotic (what a market of another race pays more or less for
a kind: one of these by dice, anew when the market is fresh; it is known on arrival), takes (a market buys one unit of a kind for so many
people), far [distance, more for each unit], hungry {kind: what a market pays more for it while more people live there than have room; it sells none of it then}, duty (the owner of a foreign market gets one for so many units sold there; 0: nothing).
A `when` names facts about a part and what they must be: its attributes, and "has_<store>" (true or false).

Order: {"do": "trade", "group", "stops": [site, site]}. At each stop a trader sells what sells there, then takes what brings most at the other.
What it is paid at a site of its own goes into that site's purse; elsewhere it carries the money until it comes to one.
Order: {"do": "market", "seat": another one, "open": true or false}: may its traders use the markets of this seat? They may until told otherwise. Carried
out after this round's trading, so there is a round to react in; both seats hear of it. Traders under way to such a place turn back by themselves.
Mark: "closed" {seat: [the seats it lets in no more]}. A trader that is not let in has no host there: it is an enemy like any other.
Flags: a group's "trade" {stops, next}, "cargo" {kind: n}, "from", "money"; a part's "market" {since, out {kind: n}, in {kind: n}, taste {kind: change of price}}.
"""
from __future__ import annotations

from gamekit.blocks import Block, register
from gamekit.geometry import dist
from gamekit.state import NOBODY
from . import foresight, sites


SHUT = "your traders are not let in there"


def data(ctx) -> dict | None:
    d = ctx.pack.blocks.get("trade")
    return d if d and d.get("goods") else None


def is_trader(ctx, x) -> bool:
    d = data(ctx)
    return bool(d) and x.total() > 0 and all(t in d["units"] for t in x.units)


def hold(ctx, x) -> int:
    return sum(data(ctx)["units"].get(t, 0) * n for t, n in x.units.items())


def _is(p, when: dict) -> bool:
    return all((p.store(k[4:]) > 0) == v if k.startswith("has_") else p.attrs.get(k) == v for k, v in when.items())


def hungry(ctx, d: dict, p) -> bool:
    """Do more people live there than it has room for?"""
    return p.store(d["people"]) > sites.capacity(ctx, p, "capacity", p.owner)


def price(ctx, d: dict, kind: str, p, way: float) -> int:
    """What one unit brings at this part (0: it does not sell)."""
    n = next((n for when, n in d["goods"][kind]["prices"] if _is(p, when)), 0)
    if kind in d.get("hungry", {}) and hungry(ctx, d, p):
        n += d["hungry"][kind]
    return n + (d["far"][1] if n and d.get("far") and way >= d["far"][0] else 0)


def exotic(ctx, d: dict, sid: str, p) -> list[int]:
    """What the price may differ by for this seat here: only where another race lives. Each part has its own taste, kept in its market."""
    from .plagues import race
    return d.get("exotic") or [] if sid not in (p.owner, p.holder) and race(ctx, sid) != race(ctx, p.owner) else []


def pays(ctx, d: dict, sid: str, kind: str, p, way: float) -> int:
    """What one unit really brings now."""
    n, more = price(ctx, d, kind, p, way), exotic(ctx, d, sid, p)
    if not n or not more:
        return n
    taste = market(ctx, d, p).setdefault("taste", {})
    if kind not in taste:
        taste[kind] = more[ctx.game.rng.roll(len(more), "taste") - 1]
    return max(0, n + taste[kind])


def expected(ctx, d: dict, sid: str, kind: str, p, way: float) -> float:
    """What it can be expected to bring there."""
    n, more = price(ctx, d, kind, p, way), exotic(ctx, d, sid, p)
    return sum(max(0, n + k) for k in more) / len(more) if n and more else n


def makes(ctx, d: dict, kind: str, p) -> int:
    f = d["goods"][kind]["from"]
    if kind in d.get("hungry", {}) and hungry(ctx, d, p):
        return 0                                           # (they need it themselves)
    return p.store(f["per"]) // f["one_in"] if _is(p, f.get("when", {})) else 0


def market(ctx, d: dict, p) -> dict:
    m = p.flags.get("market")
    if not m or ctx.game.round - m["since"] >= d["every"]:
        m = p.flags["market"] = {"since": ctx.game.round, "out": {}, "in": {}}
    return m


def places(ctx, sid: str, site: str) -> list:
    """The markets a seat may use at a site: its own, and those of others it has met who let its traders in."""
    g, out = ctx.game, []
    for p in g.parts(g.sites[site]):
        if p.owner in (None, NOBODY) or p.holder not in (None, sid):
            continue
        if foresight.hidden(ctx, sid, p):
            continue
        if sid in (p.owner, p.holder) or p.owner in g.seat(sid).met and not barred(ctx, sid, p.owner):
            out.append(p)
    return out


def _note(deals: dict, x, p, how: str, kind: str, n: int, duty: int = 0) -> None:
    if x.owner in (p.owner, p.holder):
        return
    deal = deals.setdefault(p.id, (p, {"sold": {}, "bought": {}, "duty": 0}))[1]
    deal[how][kind] = deal[how].get(kind, 0) + n
    deal["duty"] += duty


def aboard(ctx, sid: str, x) -> dict:
    """What a seat sees of what the traders of another have aboard: all of it while they are on their route at a market of its own that they may use."""
    if not data(ctx) or x.site is None or "trade" not in x.flags or not is_trader(ctx, x) or not any(sid == (p.holder or p.owner) for p in places(ctx, x.owner, x.site)):
        return {}
    return {"aboard": dict(x.flags.get("cargo", {}))}


def barred(ctx, sid: str, host: str) -> bool:
    """Does this host keep the traders of this seat out?"""
    return sid in ctx.game.marks.get("closed", {}).get(host, [])


def shut(ctx, sid: str, site: str) -> bool:
    """Has this seat no market there because somebody keeps it out?"""
    return not places(ctx, sid, site) and any(p.owner and barred(ctx, sid, p.owner) and not foresight.hidden(ctx, sid, p) for p in ctx.game.parts(ctx.game.sites[site]))


def known(ctx, sid: str) -> dict:
    """What a seat knows of closed markets: whom it keeps out, and who keeps it out."""
    return {host: list(who) if host == sid else [sid] for host, who in ctx.game.marks.get("closed", {}).items() if who and (host == sid or sid in who)}


def rules_of(ctx, sid: str) -> dict:
    closed = ctx.game.marks.get("closed", {})
    return {"out": sorted(closed.get(sid, [])), "by": sorted(h for h, who in closed.items() if h != sid and sid in who)}


def about(x) -> dict:
    """What its owner sees of a trader on its route."""
    t = x.flags.get("trade")
    if "prize" in x.flags:
        return {"prize": {"of": x.flags["prize"]["of"], "cargo": x.flags.get("cargo", {}), "money": x.flags.get("money", 0)}}
    return {"trade": {"stops": t["stops"], "cargo": x.flags.get("cargo", {}), "money": x.flags.get("money", 0)}} if t else {}


def shown(ctx, sid: str, p) -> dict | None:
    """What a seat knows of a market: the usual prices (as if there were no factories, where it cannot see them), and of its own what it sells for every fresh market and how much it takes of each kind."""
    d = data(ctx)
    if not d or p.owner in (None, NOBODY):
        return None
    own = sid in (p.owner, p.holder)
    if not own and p not in places(ctx, sid, p.parent):
        return None
    out = {"prices": {k: price(ctx, d, k, p, 0) for k in d["goods"]}, "exotic": bool(exotic(ctx, d, sid, p))}
    return out | ({"makes": {k: makes(ctx, d, k, p) for k in d["goods"]}, "takes": p.store(d["people"]) // d["takes"], "purse": p.store(d["purse"])} if own else {})


def left_alone(ctx, x) -> bool:
    """With "safe": a trader on its route is no part of a battle, unless somebody armed is there who is not its host."""
    d = data(ctx)
    if not d or not d.get("safe") or "trade" not in x.flags or not is_trader(ctx, x):
        return False
    from .barrage import armed_at
    hosts = {p.holder or p.owner for p in places(ctx, x.owner, x.site)}
    return not any(armed_at(ctx, x.site, o.owner) for o in ctx.game.groups_at(x.site) if o.owner != x.owner and o.owner not in hosts)


def check_orders(ctx, sid: str, actions: list[dict]) -> list[tuple[int, str]]:
    g, bad = ctx.game, []
    for i, a in enumerate(actions):
        if a["do"] == "market":
            other = a.get("seat")
            if not isinstance(a.get("open"), bool) or other == sid or all(s.id != other for s in g.seats):
                bad.append((i, "a market is open or closed to another player"))
            elif other not in g.seat(sid).met:
                bad.append((i, "you have not met that player"))
        if a["do"] != "trade":
            continue
        x, stops = g.groups.get(a.get("group")), a.get("stops")
        if x is None or x.owner != sid:
            bad.append((i, f"no such group {a.get('group')!r}"))
        elif not is_trader(ctx, x):
            bad.append((i, "only a group of traders can trade"))
        elif not isinstance(stops, list) or len(stops) != 2 or stops[0] == stops[1] or any(s not in ctx.map.pos for s in stops):
            bad.append((i, "a trade route has two different stars"))
        elif any(sid not in g.sites[s].known_by for s in stops):
            bad.append((i, "you do not know both stars"))
        elif any(shut(ctx, sid, s) for s in stops):
            bad.append((i, SHUT))
    return bad


@register("trade")
class Trade(Block):
    needs = ("people", "every", "units", "purse", "goods", "takes", "far", "duty")

    def run(self, ctx) -> bool:
        g, d = ctx.game, ctx.step
        for sid in sorted(g.orders):
            for a in g.orders[sid]:
                x = g.groups.get(a.get("group")) if a["do"] == "trade" else None
                if x is not None and not check_orders(ctx, sid, [a]):
                    x.flags["trade"] = {"stops": list(a["stops"]), "next": a["stops"].index(x.site) if x.site in a["stops"] else 0}
        for _, x in sorted(g.groups.items()):
            t = x.flags.get("trade")
            if not t or x.site is None:
                continue
            if x.site == t["stops"][t["next"]]:
                other = t["stops"][1 - t["next"]]
                deals: dict = {}
                self._sell(ctx, d, x, deals)
                self._load(ctx, d, x, other, deals)
                for p, deal in deals.values():             # (the owner of a foreign market hears what went over its counter)
                    ctx.emit("dealt", seat=p.owner, by=x.owner, site=x.site, part=p.index, **deal)
                t["next"] = 1 - t["next"]
                self._go(ctx, x, other)
            elif not x.route:
                self._go(ctx, x, t["stops"][t["next"]])
        for sid in sorted(g.orders):
            for a in g.orders[sid]:
                if a["do"] == "market" and not check_orders(ctx, sid, [a]) and a["open"] == barred(ctx, a["seat"], sid):
                    out = g.marks.setdefault("closed", {}).setdefault(sid, [])
                    out.remove(a["seat"]) if a["open"] else out.append(a["seat"])
                    ctx.emit("market_rule", seats=sorted([sid, a["seat"]]), by=sid, to=a["seat"], open=a["open"])
                    if not a["open"]:
                        self._turn_back(ctx, a["seat"])
        return True

    @staticmethod
    def _turn_back(ctx, sid: str) -> None:
        """Its traders that are at or on their way to a place where they are not let in any more go to the other end of their route, or else home."""
        g, pos = ctx.game, ctx.map.pos
        homes = [s for s in sorted({p.parent for p in g.settled(sid) if p.holder is None and p.owner == sid})]
        for _, x in sorted(g.groups.items()):
            t = x.flags.get("trade")
            if x.owner != sid or not t or x.pos is None or not shut(ctx, sid, t["stops"][t["next"]]):
                continue
            place, to = t["stops"][t["next"]], t["stops"][1 - t["next"]]
            if places(ctx, sid, to):
                t["next"] = 1 - t["next"]
            else:
                x.flags.pop("trade")
                to = min(homes, key=lambda s: (dist(x.pos, pos[s]), s), default=None)
            x.left = None
            x.route, x.goal = (ctx.map.obstacles.route(x.pos, pos[to])[1:], to) if to and x.site != to else ([], None)
            ctx.emit("turned_back", seat=sid, group=x.id, site=place, to=to)

    @staticmethod
    def _go(ctx, x, to: str) -> None:
        from . import travel
        if shut(ctx, x.owner, to):
            x.flags.pop("trade")
            x.route, x.goal = [], None
            ctx.emit("trade_stopped", seat=x.owner, group=x.id, site=x.site, reason=SHUT)
            return
        x.left = None                                      # (whoever trades goes to and fro)
        bad, route, goal = travel.plan(ctx, x.owner, {"do": "move", "group": x.id, "to": to})
        if bad:
            x.flags.pop("trade")
            ctx.emit("trade_stopped", seat=x.owner, group=x.id, site=x.site, reason=bad)
        else:
            x.route, x.goal = list(route), goal

    @staticmethod
    def _sell(ctx, d, x, deals: dict) -> None:
        cargo, here = x.flags.pop("cargo", {}), places(ctx, x.owner, x.site)
        way = dist(ctx.map.pos[x.flags["from"]], ctx.map.pos[x.site]) if cargo else 0
        room, kept = hold(ctx, x), {}                      # ships that were lost took their cargo along
        for kind, n in sorted(cargo.items()):
            n = min(n, room)
            room -= n
            for each, p in sorted(((pays(ctx, d, x.owner, kind, p, way), p) for p in here), key=lambda t: (-t[0], t[1].index)):
                m = market(ctx, d, p)
                k = min(n, p.store(d["people"]) // d["takes"] - m["in"].get(kind, 0)) if each else 0
                if k <= 0:
                    continue
                n -= k
                m["in"][kind] = m["in"].get(kind, 0) + k
                x.flags["money"] = x.flags.get("money", 0) + k * each
                duty = k // d["duty"] if d["duty"] and x.owner not in (p.owner, p.holder) else 0
                if duty:
                    p.stores[d["purse"]] = p.store(d["purse"]) + duty
                _note(deals, x, p, "sold", kind, k, duty)
                ctx.emit("sold", seat=x.owner, group=x.id, site=x.site, part=p.index, cargo=kind, count=k, paid=k * each, owner=p.owner, duty=duty)
            if n:
                kept[kind] = n
        if kept:
            x.flags["cargo"] = kept
        own = [p for p in here if x.owner in (p.owner, p.holder)]
        if own and x.flags.get("money"):
            p = max(own, key=lambda p: (p.store(d["people"]), -p.index))
            p.stores[d["purse"]] = p.store(d["purse"]) + x.flags.pop("money")

    @staticmethod
    def _load(ctx, d, x, other: str, deals: dict) -> None:
        g, cargo = ctx.game, x.flags.get("cargo", {})
        way, there = dist(ctx.map.pos[x.site], ctx.map.pos[other]), places(ctx, x.owner, other)
        room = hold(ctx, x) - sum(cargo.values())
        for each, kind in sorted(((max([expected(ctx, d, x.owner, k, p, way) for p in there] or [0]), k) for k in d["goods"]), reverse=True):
            for p in places(ctx, x.owner, x.site) if each else []:
                m = market(ctx, d, p)
                n = min(room, makes(ctx, d, kind, p) - m["out"].get(kind, 0), sum(q.store(d["people"]) // d["takes"] for q in there if price(ctx, d, kind, q, way)) - cargo.get(kind, 0))
                if n > 0:
                    m["out"][kind] = m["out"].get(kind, 0) + n
                    _note(deals, x, p, "bought", kind, n)
                    cargo[kind] = cargo.get(kind, 0) + n
                    room -= n
        if cargo:
            x.flags["cargo"], x.flags["from"] = cargo, x.site
