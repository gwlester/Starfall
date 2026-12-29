"""What a seat knows where places have to be explored: its own things in full, others' groups only where it is itself, and
what is at a place only once it has been there. Seats that have not met have no names for each other.

Data ("fog"): stores (what is seen of a part somebody else has settled), looks (facts about a seat that those who met it
see), known_as (which of the looks is its name, the first there is; otherwise the seat's name), own (carried facts a seat sees
about itself), stranger (what a seat not met is called). The map itself, with every top site's attributes, is public.

The view is made from the cut-down copy of the game, never from the game: what is not in the copy cannot get out.
"""
from __future__ import annotations

from gamekit.blocks import points
from gamekit.state import NOBODY, Group
from . import buoys, capital, cloak, foresight, habitat, harvest, illusions, passages, plagues, produce, resistance, sites, supply, tally, terraform, trade, travel

FAR = 1_000_000


def around(g, sid: str, held: bool = True) -> set[str]:
    """Sites where this seat has a group or has settled. `held`: those too where somebody else holds all it has settled."""
    return {x.site for x in g.groups.values() if x.owner == sid and x.site and not illusions.is_one(x)} | {p.parent for p in g.settled(sid) if held or p.holder is None}


def _looks(d: dict, s) -> dict:
    return {k: s.info[k] for k in d["looks"] if s.info.get(k) is not None}


def _traits(ctx, s) -> list[str]:
    return [m for m in s.mods if ctx.pack.modifiers.get(m, {}).get("kind") == "trait"]


def known_game(ctx, sid: str):
    """A copy of the game with nothing in it that this seat may not know. For its view and for computer players."""
    from gamekit.geometry import GameRng
    g, d = ctx.game, ctx.pack.blocks["fog"]
    rng, g.rng = g.rng, None
    try:
        new = g.copy()
    finally:
        g.rng = rng
    new.rng = GameRng("0" * 32)
    here = around(g, sid, held=not resistance.data(ctx))
    seen = [(x, how) for x in g.groups.values() if x.owner != sid and (x.site in here or cloak.scanned(ctx, sid, x) or buoys.sees(ctx, sid, x) or foresight.coming(ctx, sid, x)) and (how := cloak.look(ctx, sid, x))]
    strange = {x.id for x, how in seen if buoys.data(ctx) and x.owner != NOBODY and not (x.site in here or cloak.scanned(ctx, sid, x) or foresight.coming(ctx, sid, x)) and not buoys.knows(ctx, sid, x.owner, how["units"])}
    clear = [(x.pos, x.site, NOBODY, dict(sorted(how["units"].items())), {"unknown": True}) if x.id in strange else (x.pos, x.site, x.owner, dict(sorted(how["units"].items())), foresight.forecast(ctx, sid, x) | (trade.aboard(ctx, sid, x) if how["units"] == x.units else {})) for x, how in seen if "dim" not in how]
    dim: dict = {}                                         # (not even how many groups they are)
    for x, how in seen:
        if "dim" in how:
            owner = NOBODY if x.id in strange else x.owner
            key = (x.site or x.pos if buoys.data(ctx) else x.site, owner)
            dim[key] = (x.pos, x.site, owner, {}, {"dim": "armed" if "armed" in (how["dim"], dim.get(key, [{}])[-1].get("dim")) else "other"} | ({"unknown": True} if x.id in strange else {}))
    sure = {(site, owner) for _, site, owner, *_ in [*clear, *dim.values()]}                      # what is seen needs nobody to tell it
    said = [(g.sites[s].pos, s, x["owner"], dict(x["units"]), {"told": r["round"]} | {k: x[k] for k in ("dim",) if k in x})
            for s, r in resistance.reports(ctx, sid).items() if s not in here for x in r["groups"] if (s, x["owner"]) not in sure]
    others = sorted([*clear, *dim.values(), *said], key=lambda x: (x[1] or "", x[2], sorted(x[3].items()), x[0], str(x[4])))
    new.groups = {i: x for i, x in new.groups.items() if x.owner == sid}
    for n, (pos, site, owner, units, flags) in enumerate(others, 1):                      # no ids: they would tell which is which from round to round
        new.groups[f"?{n}"] = Group(f"?{n}", owner, units, pos, site, flags=flags)
    new.next_group = FAR                                   # the real one tells how much the others build
    held = {p.owner for p in g.sites.values() if p.holder == sid}
    last: dict[str, int] = {}                              # a seat may hold a part of a place it never explored: up to where?
    for s in g.sites.values():
        if s.parent and sid in (s.owner, s.holder):
            last[s.parent] = max(last.get(s.parent, 0), s.index)
    swarms, when = harvest.seen(ctx, sid, here), {}
    shown = foresight.stores_seen(ctx, sid) if foresight.data(ctx) else d["stores"]
    for i, s in list(new.sites.items()):
        known = sid in g.sites[s.parent or i].known_by
        if not s.parent:
            s.opened, s.known_by = known, [sid] if known else []
            if foresight.data(ctx) and known and i not in here:
                when[i] = foresight.memory(ctx, sid).get(i, {"round": 0})["round"]
        elif not known and s.index > last.get(s.parent, -1):
            del new.sites[i]
        elif sid in (s.owner, s.holder):
            s.paid, s.last_paid = ({k: v for k, v in x.items() if k == sid} for x in (s.paid, s.last_paid))
        elif not known:                                    # only a gap in the numbering
            s.clear()
            s.attrs = {}
        else:
            owner, looks = foresight.face(ctx, sid, g.sites[i])
            seen = {k: v for k, v in looks.items() if k in shown and v}
            if s.parent in when:
                owner, seen = foresight.remembered(ctx, sid, g.sites[i])
            if i in swarms and owner:
                seen[harvest.data(ctx)["store"]] = swarms[i]
            s.clear()
            s.owner, s.stores = owner, seen
    for i in habitat.unseen(ctx, sid, here):
        if sid not in (g.sites[i].owner, g.sites[i].holder):
            new.sites.pop(i, None)
    me, n = new.seat(sid), 0
    me.info = {k: v for k, v in me.info.items() if k in d["own"] or k in d["looks"]}
    for s in new.seats:
        if s is me:
            continue
        looks = _looks(d, s) if s.id in me.met else {}
        if s.id in me.met:
            s.name = next((looks[k] for k in d["known_as"] if k in looks), s.name)
        else:
            n += 1
            s.name, s.side, s.ai = f"{d['stranger']} {n}", s.id, None
        s.entry, s.info = None, looks
        if s.id not in held:                               # whoever holds a site can use what its owner knew
            s.mods = _traits(ctx, s) if s.id in me.met else []
        s.banked, s.points, s.standing, s.met, s.met_at = {}, {}, {}, [], {}
    new.requests = [r for r in new.requests if r.seat == sid]
    new.orders = {k: v for k, v in new.orders.items() if k == sid}
    new.work, new.marks = {"asked": True} if new.requests else {}, {}
    if "guards" in g.marks:                                # everybody hears of these
        new.marks["guards"] = {k: g.marks["guards"][k] for k in ("state", "site")}
    if "capitals" in g.marks:
        new.marks["capitals"] = capital.known(ctx, sid)
    if (mine := plagues.known(ctx, sid)) is not None:
        new.marks["plagues"] = mine
    if harvest.data(ctx):                                  # everybody sees when a star goes dim
        new.marks["swarms"] = harvest.complete(ctx)
    if foresight.data(ctx):
        new.marks["illusions"] = {"sites": {i: n for i, n in illusions.noted(ctx).items() if n["owner"] == sid}, "away": []}
        new.marks["seen"], new.marks["foretold"] = {sid: when}, foresight.foretold(ctx, sid)
    if buoys.data(ctx):
        new.marks["buoys"], new.marks["classes"] = buoys.known(ctx, sid), {sid: g.marks.get("classes", {}).get(sid, {})}
    if "passages" in g.marks:
        new.marks["passages"] = passages.known(ctx, sid)
    if shut := trade.known(ctx, sid):
        new.marks["closed"] = shut
    for x in new.groups.values():
        x.flags.pop("carries", None), x.flags.pop("strain", None)
    for s in new.sites.values():
        s.flags.pop("were", None)
        if s.holder != sid:
            if s.holder:
                s.flags.pop(buoys.STORE, None)
            s.flags.pop("watch", None)                     # (nor what is done about those who tell)
        s.flags.pop("bared", None)                         # (nor who has seen through a mask)
    for s in new.sites.values():                           # nobody is told that a sickness will come back, or that somebody made it
        s.flags.pop("due", None), s.flags.pop("strain_due", None)
        if made := s.flags.pop("strain", None):
            s.flags["sick"] = {"level": made["level"], "left": made["left"]}
    return new


def view(ctx, sid: str) -> dict:
    """What one seat knows, with what follows from it: where its groups will be, what its sites do next, what things cost."""
    from gamekit.engine import Context
    g, d, has = known_game(ctx, sid), ctx.pack.blocks["fog"], ctx.pack.blocks
    c, me = Context(ctx.pack, g, ctx.step), g.seat(sid)
    mine, others = [], []
    for i, x in sorted(g.groups.items()):
        if x.owner != sid:
            others.append({"owner": x.owner, "units": x.units, "pos": x.pos, "site": x.site} | x.flags)
        else:
            mine.append({"id": i, "name": x.name, "units": x.units, "pos": x.pos, "site": x.site, "goal": x.goal, "route": x.route, "left": x.left,
                         "merged": x.merged, "arrived": x.arrived, "standing": x.standing,
                         "stops": travel.stops(c, x, x.route) if x.route and "move_together" in has else []}
                        | {k: x.flags[k] for k in ("loads", "jump", "phantom") if k in x.flags} | ({"damage": n} if points.data(c) and (n := points.shown(c, x)) else {}) | trade.about(x) | ({"cloak": "on" if cloak.wanted(c, x) else "off"} if cloak.able(c, x) else {})
                        | buoys.about(c, x) | ({"signals": foresight.signals(c, x)} if foresight.knows_how(c, sid, "signals") else {}) | ({"course": x.standing.get("course", ""), "origin": x.standing.get("origin", "")} if foresight.knows_how(c, sid, "course") else {}))
    out = {"me": {"id": sid, "name": me.name, "entry": me.entry, "status": me.status, "mods": me.mods, "points": me.points, "banked": me.banked,
                  "standing": me.standing, "info": me.info},
           "seats": [_seat(d, me, s) | {"traits": _traits(ctx, s)} for s in g.seats], "mine": mine, "others": others,
           "sites": [{"id": s.id, "attrs": s.attrs, "known": s.opened, "parts": ps} for s in g.top_sites()
                     if (ps := [_part(c, sid, p) for p in g.parts(s) if s.opened or p.owner]) or s.opened]}
    if foresight.data(c):
        when = g.marks["seen"][sid]
        for s in out["sites"]:
            if s["id"] in when:
                s["seen"] = when[s["id"]]
        out["foresight"] = {"level": foresight.level(c, sid), "statistics": foresight.statistics(c, sid, when), "foretold": g.marks["foretold"]} | ({"illusions": made} if (made := illusions.summary(c, sid)) else {})
    if "move_together" in has:
        out["me"]["speed"] = c.value("group.speed", travel.rules(c)["speed"], sid)
    if "supply_range" in has:
        out["me"]["reach"] = supply.reach_of(c, sid)
    if "tally" in has:                                     # its own only; parts of a place it has not explored are not told by the points
        out["score"] = tally.score(c, sid)
    if "guards" in g.marks:
        out["guards"] = g.marks["guards"]
    if "passages" in g.marks:
        out["passages"] = {k: g.marks["passages"][k] for k in ("ways", "ruins", "shut")} | {"gates": passages.gates(c, sid)}
    if buoys.data(c):
        out["buoys"] = buoys.view(c, sid)
    if trade.data(c):
        out["markets"] = trade.rules_of(c, sid)
    if "swarms" in g.marks:
        out["swarms"] = g.marks["swarms"]
    if "plagues" in g.marks:
        p = g.marks["plagues"]
        out["plagues"] = {"hand": p["hands"][sid], "delay": p["delay"][sid], "chance": p["chance"], "delays": p["delays"]}
    if "capital" in c.pack.blocks:
        out["capital"] = capital.of(c, sid)
    if "produce" in has:
        out["upgrades"] = produce.outlook(c, sid)
        out["producing"] = produce.offers(c, sid)
        out["borrowed"] = sorted(produce.borrowed(c, sid) - set(me.mods))
    return out


def _seat(d: dict, me, s) -> dict:
    if s is me:
        looks = _looks(d, s)
        return {"id": s.id, "name": next((looks[k] for k in d["known_as"] if k in looks), s.name), "status": s.status, "met": True, "looks": looks, "ai": s.ai is not None}
    met = s.id in me.met
    return {"id": s.id, "name": s.name, "status": s.status, "met": met, "looks": s.info} | ({"ai": s.ai is not None, "met_at": me.met_at.get(s.id)} if met else {})


def _part(c, sid: str, p) -> dict:
    out = {"index": p.index, "attrs": p.attrs, "owner": p.owner, "stores": p.stores}
    if "land" in c.pack.blocks:
        out |= {"counts_as": sites.kind_for(c, sid, p), "capacity_for_you": sites.capacity(c, p, c.pack.blocks["upkeep"]["capacity"], sid)}
    if (m := trade.shown(c, sid, p)):
        out["market"] = m
    if sid not in (p.owner, p.holder):
        return out
    if w := terraform.progress(c, p):
        out["works"] = w
    if n := p.flags.get(harvest.FLAG):
        out["swarm_put"] = n
    out |= {"holder": p.holder, "held_since": p.held_since, "since": p.since, "paid": p.paid.get(sid, {}), "sick": p.flags.get("sick")}
    if (p.holder or p.owner) == sid and p.flags.get(buoys.STORE):
        out["buoys"] = p.flags[buoys.STORE]
    if w := foresight.winning(c, p):
        out["winning"] = w["left"]
    if p.owner == sid and p.flags.get("mask"):
        out["mask"] = p.flags["mask"]
    if "produce" in c.pack.blocks:
        out |= {"capacity": produce.capacity(c, p, c.pack.blocks["upkeep"]["capacity"]), "due": produce.is_due(c, p), "next": produce.next_due(c, p, c.game.round)}
    return out


def may_read(ctx, sid: str, e: dict) -> bool:
    """May this seat read the event? One that lists `seats` is for those; otherwise it is for its `seat`, or for its `owner`;
    one that names nobody is for all."""
    if "seats" in e:
        return sid in e["seats"]
    who = e.get("seat", e.get("owner"))
    return who is None or who == sid


def report(ctx, sid: str, events: list[dict]) -> list[dict]:
    """The events this seat may read, with no more about others' settled parts in them than it could see."""
    keep = ctx.pack.blocks["fog"]["stores"]
    out = []
    for e in events:
        if may_read(ctx, sid, e):
            if "unseen" in e:                              # (parts behind a mask, and whose they are)
                e = {k: v for k, v in e.items() if k != "unseen"} | {"settled": [x for x in e["settled"] if sid not in e["unseen"].get(x["part"], [])]}
                e["seats"] = sorted({sid, *(x["owner"] for x in e["settled"]), *e["units"]})
            if "settled" in e:
                e = {**e, "settled": [{**x, "stores": {k: v for k, v in x["stores"].items() if k in keep and v}} for x in e["settled"]]}
            out.append(e)
    return out
