"""Growth, income and spending at settled sites, each on its own cycle.

Data: people, every, growth {per {kind: divisor}, round}, income (terms), bonus {per, plus} or null, pay_cap (most points for upgrades,
for each person), pooled (payments for upgrades add up over all of a seat's sites), lots (people leave in lots of so many, or all), units (types for sale),
send_unit, install {item: {store or becomes {attribute: {from: to}}, cost, requires, max, per_person}}, upgrades {modifier: {level, track, cost, cost_with}}.
farms {attr, factor, per_head}: with a modifier that allows "farms.<value of attr>", room for people that is not used yields
factor for each (at most per_head for each who lives there; null: no such limit).
crowding {one_in}: people over the capacity stay alive, but earn nothing, and the site loses 1 for so many of them.
  With collapse {times, attr, left {value of attr: people}}: a site that still has so many times its capacity after it has produced keeps only those left.
Values modifiers may change: growth.per.<kind>, produce.send_unit, carrier.holds (people in each such unit), install.<item>.cost, install.<item>.per_person.
"""
from __future__ import annotations

from gamekit import values
from gamekit.state import Group, Site
from gamekit.blocks import Block, register
from . import buoys, foresight, harvest, holds, illusions, resistance
from .barrage import armed_at
from .sites import capacity, kind_for


def rules(ctx) -> dict:
    return ctx.pack.blocks["produce"]


# -- prices and amounts ----------------------------------------------------------------------------------

def unit_price(pack, t: str, n: int) -> int:
    u = pack.units[t]
    if "cost_pair" in u:
        return n // 2 * u["cost_pair"] + n % 2 * u["cost"]
    return n * u["cost"]


def upgrade_price(pack, items: dict, mods, m: str) -> int:
    have = values.owned(pack, mods)
    return min([items[m]["cost"]] + [c for k, c in items[m].get("cost_with", {}).items() if k in have])


def ready_for(items: dict, mods, m: str) -> bool:
    """Is this upgrade open? It needs one of the level below in its track."""
    it = items[m]
    return it["level"] <= 1 or any(o in items and items[o]["track"] == it["track"] and items[o]["level"] >= it["level"] - 1 for o in mods)


def is_open(ctx, sid: str, m: str, mods=None) -> bool:
    """`ready_for`, and all else it needs: the upgrades in `needs`, and for a project `against` a species, to have met it."""
    from . import plagues
    it, mods = rules(ctx)["upgrades"][m], ctx.game.seat(sid).mods if mods is None else mods
    return ready_for(rules(ctx)["upgrades"], mods, m) and all(n in mods for n in it.get("needs", [])) and ("against" not in it or it["against"] in plagues.met(ctx, sid))


def mine(ctx, sid: str, due: bool = False) -> list[Site]:
    """Sites this seat produces with: its own free ones and those it holds."""
    out = []
    for s in ctx.game.top_sites():
        for p in ctx.game.parts(s):
            if p.owner and ((p.owner == sid and p.holder is None) or p.holder == sid) and (not due or is_due(ctx, p)):
                out.append(p)
    return out


def is_due(ctx, p: Site, rnd: int | None = None) -> bool:
    n = ctx.game.round if rnd is None else rnd
    age = n - p.since
    return age > 0 and age % rules(ctx)["every"] == 0 and n < ctx.rounds


def next_due(ctx, p: Site, start: int) -> int | None:
    """The first round from `start` on at whose end this site produces."""
    return next((t for t in range(start, int(min(ctx.rounds, max(start, p.since) + rules(ctx)["every"] + 1))) if is_due(ctx, p, t)), None)


def growth(ctx, p: Site) -> int:
    r = rules(ctx)
    kind = kind_for(ctx, p.owner, p)
    per = ctx.value(f"growth.per.{kind}", r["growth"]["per"].get(kind), p.owner) if kind else None
    if not per or p.holder is not None:
        return 0
    n = p.store(r["people"])
    return (2 * n + per) // (2 * per) if r["growth"].get("round") == "nearest" else n // per


def extra(r: dict, sent: int, grown: int) -> int:
    """Those who come along for nothing but their fare when people are sent away."""
    return min(sent // r["bonus"]["per"], grown + r["bonus"]["plus"]) if sent and r["bonus"] else 0


def food(ctx, p: Site, people: int) -> int:
    """What the room nobody lives in yields, where the owner's modifiers allow "farms.<kind>"."""
    r = rules(ctx).get("farms")
    if not r or not ctx.allowed(f"farms.{p.attrs[r['attr']]}", p.owner):
        return 0
    n = int(r["factor"] * max(0, capacity(ctx, p, "capacity", p.owner) - people) + 1e-9)
    return n if r.get("per_head") is None else min(n, int(r["per_head"] * people))


def crowded(ctx, p: Site, people: int) -> int:
    """What a site loses because more people live there than it has room for ("crowding"; without it, they die)."""
    c = rules(ctx).get("crowding")
    return max(0, people - capacity(ctx, p, "capacity", p.owner)) // c["one_in"] if c else 0


def collapse(ctx, p: Site) -> dict | None:
    """{at: with how many people a site collapses, to: how many are left then}, where the rules have it. Held sites collapse too, by the room their owner has made."""
    c = (rules(ctx).get("crowding") or {}).get("collapse")
    return {"at": c["times"] * capacity(ctx, p, "capacity", p.owner), "to": c["left"].get(p.attrs[c["attr"]], 0)} if c else None


def income_of(ctx, p: Site, people: int) -> int:
    r = rules(ctx)
    if not pays(ctx, p):
        return 0
    earn = min(people, capacity(ctx, p, "capacity", p.owner)) if r.get("crowding") else people       # those without room earn nothing
    return max(0, values.amount(r["income"], {**p.stores, r["people"]: earn}, p.attrs) + food(ctx, p, people) - crowded(ctx, p, people)) + harvest.earned(ctx, p) + harvest.back(ctx, p)


def fits(it: dict, p: Site) -> bool:
    """Can this be put here at all? (What changes a part does nothing for the best kind.)"""
    return all(p.attrs[a] in to for a, to in it.get("becomes", {}).items()) and not ("becomes" in it and p.flags.get("works"))    # (terraforming goes on here)


def pay_cap(r: dict, people: int) -> int | None:
    return people * r["pay_cap"] if r.get("pay_cap") else None


def pays(ctx, p: Site) -> bool:
    return foresight.winning(ctx, p) is None and (p.holder is None or ctx.game.round - rules(ctx)["every"] >= (p.held_since or 0))


def borrowed(ctx, sid: str) -> set[str]:
    """Upgrades of the seats whose sites this seat holds."""
    return {m for p in mine(ctx, sid) if p.holder == sid for m in ctx.game.seat(p.owner).mods if m in rules(ctx)["upgrades"]}


def price_for(ctx, sid: str, m: str) -> int:
    items = rules(ctx)["upgrades"]
    c = upgrade_price(ctx.pack, items, ctx.game.seat(sid).mods, m)
    return -(-c // 2) if m in borrowed(ctx, sid) else c


def paid(ctx, sid: str, p: Site, m: str) -> int:
    return p.paid.get(sid, {}).get(m, 0) + ctx.game.seat(sid).banked.get(m, 0)


def outlook(ctx, sid: str) -> dict:
    """Where a seat stands with every upgrade: {modifier: {track, level, status, base_cost, cost, paid (at the site that has
    paid most), halved, sites: what each has paid}}. Status: owned, open or locked."""
    items, seat, out = rules(ctx)["upgrades"], ctx.game.seat(sid), {}
    sites, lent = mine(ctx, sid), borrowed(ctx, sid)
    for m, it in items.items():
        row = {"track": it["track"], "level": it["level"], "base_cost": it["cost"], "cost": it["cost"], "paid": 0, "halved": False, "sites": [],
               "text": ctx.pack.modifiers.get(m, {}).get("text")}
        if m in seat.mods:
            row |= {"status": "owned", "cost": None}
        elif is_open(ctx, sid, m):
            row |= {"status": "open", "cost": price_for(ctx, sid, m), "halved": m in lent,
                    "paid": max([paid(ctx, sid, p, m) for p in sites] or [seat.banked.get(m, 0)]),
                    "sites": [{"site": p.parent, "part": p.index, "paid": paid(ctx, sid, p, m)} for p in sites if p.paid.get(sid, {}).get(m)]}
        else:
            row["status"] = "locked"
            if more := [n for n in it.get("needs", []) if n not in seat.mods]:
                row["needs"] = more
        if "against" in it:
            row["against"] = it["against"]
        out[m] = row
    return out


def offers(ctx, sid: str) -> list[dict]:
    """The sites that produce this round, with everything a player needs to choose."""
    r, seat, out = rules(ctx), ctx.game.seat(sid), []
    for p in mine(ctx, sid, due=True):
        grown, held = growth(ctx, p), p.holder is not None
        people, usable = p.store(r["people"]) + grown, set(seat.mods) | (set(ctx.game.seat(p.owner).mods) if held else set())
        besieged = not held and any(x.id != p.owner and armed_at(ctx, p.parent, x.id) for x in ctx.game.seats)
        free = lambda it, mods: it.get("requires") in (None, *mods)                                     # noqa: E731
        most = {}
        for t, it in r["install"].items():
            if "per_person" in it:
                per = ctx.value(f"install.{t}.per_person", it["per_person"], sid)
                most[t] = None if per is None else per * people if free(it, seat.mods) else 0
        from . import terraform
        out.append({"site": p.parent, "part": p.index, "attrs": p.attrs, "stores": p.stores, "capacity": capacity(ctx, p, "capacity", sid), "growth": grown, "people": people,
                    "held": held, "besieged": besieged, "pays": pays(ctx, p), "income": income_of(ctx, p, people),
                    "bonus_limit": 0 if held or not r["bonus"] else grown + r["bonus"]["plus"], "pay_cap": pay_cap(r, people), "lots": r.get("lots", 1), "usable": sorted(m for m in usable if m in r["upgrades"]),
                    "units": [] if besieged else [t for t in r["units"] if free(ctx.pack.units[t], usable)],
                    "install": [] if held else [t for t, it in r["install"].items() if free(it, seat.mods) and fits(it, p)], "most": most,
                    "costs": {t: ctx.value(f"install.{t}.cost", it["cost"], sid) for t, it in r["install"].items()},
                    "upgrades": {m: {"cost": price_for(ctx, sid, m), "paid": paid(ctx, sid, p, m)} for m in r["upgrades"] if m not in seat.mods and is_open(ctx, sid, m)}})
        more = {"traded": sum(p.store(k) for k in r.get("once", [])), "terraform": terraform.offer(ctx, sid, p) if terraform.data(ctx) else None, "swarm": harvest.offer(ctx, sid, p),
                "mask": foresight.mask_offer(ctx, sid, p), "illusions": illusions.offer(ctx, sid, p), "buoys": buoys.offer(ctx, sid, p), "watch": resistance.quiet(ctx, sid, p), "winning": (foresight.winning(ctx, p) or {}).get("left")}
        if pays(ctx, p):
            more |= {"food": food(ctx, p, people), "crowded": crowded(ctx, p, people), "harvest": harvest.earned(ctx, p), "back": harvest.back(ctx, p)}
        more["collapse"] = collapse(ctx, p)
        out[-1] |= {k: v for k, v in more.items() if v}
    return out


# -- one site ---------------------------------------------------------------------------------------------

def produce(ctx, sid: str, p: Site, e: dict, had: set[str] | None = None) -> list[str]:
    """Grow, earn and spend at one site as the entry says. Returns problems; if there are any, the caller must throw
    this game state away. `had`: the upgrades owned before any of this round's production (default: now)."""
    g, r, seat = ctx.game, rules(ctx), ctx.game.seat(sid)
    items, bad = r["upgrades"], []
    people = r["people"]
    grown = growth(ctx, p)
    p.stores[people] = p.store(people) + grown
    income = income_of(ctx, p, p.store(people))
    spent, had = 0, set(seat.mods) if had is None else had
    pay, best, best_n = e.get("pay") or {}, None, 0
    for m in sorted(pay, key=lambda m: (items[m]["level"] if m in items else 0, m)):
        n = pay[m]
        if not isinstance(n, int) or n < 0:
            bad.append(f"payments must be whole numbers, 0 or more ({m})")
        elif m not in items:
            bad.append(f"unknown {m!r}")
        elif not n:
            continue
        elif m in seat.mods:
            if m in had or r.get("pooled"):
                bad.append(f"you already have {m}")
        elif not ready_for(items, seat.mods, m):
            bad.append(f"{m} needs a level {items[m]['level'] - 1} item in the same track first")
        elif not is_open(ctx, sid, m):
            bad.append(next((f"{m} needs {x} first" for x in items[m].get("needs", []) if x not in seat.mods), f"{m}: you have not met them"))
        else:
            cost, before = price_for(ctx, sid, m), paid(ctx, sid, p, m)
            if before + n > cost:
                bad.append(f"{m} needs only {cost - before} more")
                continue
            spent += n
            if n > best_n:
                best, best_n = m, n
            got = before + n >= cost
            if got:
                seat.mods.append(m)
                seat.banked.pop(m, None)
                for q in g.sites.values():                  # the first site to finish wins; the others lose their progress
                    q.paid.get(sid, {}).pop(m, None)
            elif r.get("pooled"):
                seat.banked[m] = seat.banked.get(m, 0) + n
            else:
                p.paid.setdefault(sid, {})[m] = p.paid.get(sid, {}).get(m, 0) + n
            ctx.emit("upgrade", seat=sid, site=p.parent, part=p.index, item=m, paid=before + n, cost=cost, acquired=got)
    if e.get("delays"):
        from . import plagues
        bad += plagues.pick_delays(ctx, sid, e["delays"])
    cap, asked = pay_cap(r, p.store(people)), sum(n for n in pay.values() if isinstance(n, int) and n > 0)
    if cap is not None and asked > cap:
        bad.append(f"at most {cap} may go into upgrades here")
    if best:
        p.last_paid[sid] = best
    if bad:
        return bad
    usable = set(seat.mods) | (set(g.seat(p.owner).mods) if p.holder == sid else set())
    send = e.get("send", 0)
    if not isinstance(send, int) or send < 0:
        return ["send must be a whole number, 0 or more"]
    if send and p.holder is not None:
        return ["a captured site sends nobody"]
    if send > p.store(people):
        return [f"only {p.store(people)} to send"]
    if r.get("lots") and send % r["lots"] and send != p.store(people):
        return [f"people leave in groups of {r['lots']} (or all of them)"]
    bonus = extra(r, send, grown)
    aboard = holds.fill(send + bonus, holds.size(ctx, sid))              # (in ships as good as the seat can build them now)
    spent += len(aboard)
    p.stores[people] -= send
    besieged = p.holder is None and any(x.id != p.owner and armed_at(ctx, p.parent, x.id) for x in g.seats)
    built, installed = {}, {}
    for t, n in sorted((e.get("units") or {}).items()):
        if t not in r["units"]:
            bad.append(f"cannot build {t!r}")
        elif not isinstance(n, int) or n < 0:
            bad.append("counts must be whole numbers")
        elif n and besieged:
            bad.append("a besieged site cannot build units")
        elif n and ctx.pack.units[t].get("requires") not in (None, *usable):
            bad.append(f"you cannot build {t} yet")
        elif n:
            spent += unit_price(ctx.pack, t, n)
            built[t] = n
    for t, n in sorted((e.get("install") or {}).items()):
        it = r["install"].get(t)
        if it is None:
            bad.append(f"cannot build {t!r}")
        elif not isinstance(n, int) or n < 0:
            bad.append("counts must be whole numbers")
        elif not n:
            continue
        elif p.holder is not None:
            bad.append("nothing can be installed at a captured site")
        elif it.get("requires") not in (None, *seat.mods):
            bad.append(f"you cannot build {t} yet")
        elif not fits(it, p):
            bad.append(f"{t} is not possible while the planet is terraformed" if p.flags.get("works") and "becomes" in it else f"{t} does nothing here")
        elif "becomes" in it and e.get("terraform"):
            bad.append(f"{t} and terraforming cannot both change the planet at once")
        elif it.get("max") and n + (p.store(it["store"]) if "store" in it else 0) > it["max"]:
            bad.append(f"at most {it['max']} {t}")
        else:
            if "per_person" in it:
                per = ctx.value(f"install.{t}.per_person", it["per_person"], sid)
                if per is not None and p.store(it["store"]) + n > per * p.store(people):
                    bad.append(f"at most {per * p.store(people)} {t}")
                    continue
            spent += ctx.value(f"install.{t}.cost", it["cost"], sid) * n
            installed[t] = n
    works = e.get("terraform") or 0
    if works:
        from . import terraform
        if why := terraform.wrong(ctx, sid, p, works):
            bad.append(why)
        else:
            spent += works
    swarm, back = e.get("swarm") or 0, harvest.back(ctx, p)
    if swarm:
        if why := harvest.wrong(ctx, sid, p, swarm):
            bad.append(why)
        else:
            spent += swarm
    ghosts = e.get("illusions") or []
    if ghosts:
        if why := illusions.wrong(ctx, sid, p, ghosts):
            bad.append(why)
        else:
            spent += illusions.data(ctx)["cost"] * len(ghosts)
    more, watch = e.get("buoys") or {}, e.get("watch") or 0
    if more:
        if why := "there are no buoys in this game" if not buoys.data(ctx) else buoys.wrong(ctx, sid, p, more):
            bad.append(why)
        else:
            spent += buoys.price(ctx, more)
    if watch:
        if why := resistance.wrong(ctx, sid, p, watch):
            bad.append(why)
        else:
            spent += watch
    face, worn = e.get("mask"), p.flags.get("mask")
    if face is not None:
        if why := foresight.wrong_mask(ctx, sid, p, face):
            bad.append(why)
        worn = None if face == "none" else face
    upkeep = foresight.data(ctx)["masks"]["cost"] if worn and p.holder is None and foresight.data(ctx) else 0
    fell = upkeep and face is None and spent + upkeep > income               # (nobody said that it is to stay)
    if fell:
        worn = None
    elif upkeep:
        spent += upkeep
    if spent > income:
        bad.append(f"spends {spent} but makes only {income}")
    if bad:
        return bad
    from .travel import default_name
    arrivals = {ctx.value("produce.send_unit", r["send_unit"], sid): len(aboard)} if aboard else {}
    arrivals.update(built)
    for t, n in sorted(arrivals.items()):
        gid = g.new_group_id(sid)
        x = g.groups[gid] = Group(gid, sid, {t: n}, ctx.map.pos[p.parent], p.parent, name=default_name(ctx, sid, {t: n}))
        if t not in built:
            holds.put(x, t, aboard)
    if ghosts:
        illusions.make(ctx, sid, p, ghosts)
    if worn:
        p.flags["mask"] = worn
    elif p.flags.pop("mask", None):
        p.flags.pop("bared", None)
        if fell:
            ctx.emit("mask_fell", seat=sid, site=p.parent, part=p.index)
    if more:
        have = p.flags.get(buoys.STORE, {})
        buoys.put(p.flags, {k: have.get(k, 0) + more.get(k, 0) for k in {*have, *more}})
    if resistance.data(ctx):
        p.flags.pop("watch", None)
        if watch:
            p.flags["watch"] = watch
        resistance.made(ctx, p, sid, pay, built)
    if works:
        terraform.put(ctx, sid, p, works)
    if back:
        p.flags.pop(harvest.FLAG, None)
    if swarm:
        harvest.put(ctx, sid, p, swarm)
    if pays(ctx, p):
        for k in r.get("once", []):                        # income that was only waiting here
            p.stores.pop(k, None)
    for t, n in installed.items():
        it = r["install"][t]
        if "store" in it:
            p.stores[it["store"]] = p.store(it["store"]) + n
        p.attrs.update({a: to[p.attrs[a]] for a, to in it.get("becomes", {}).items()})
    died = max(0, p.store(people) - capacity(ctx, p, "capacity")) if p.holder is None and not r.get("crowding") else 0
    fall = collapse(ctx, p)
    if fell := bool(fall) and p.store(people) >= max(1, fall["at"]):
        died = max(0, p.store(people) - fall["to"])
    p.stores[people] -= died
    ctx.emit("production", seat=sid, site=p.parent, part=p.index, growth=grown, income=income, spent=spent, sent=send, bonus=bonus,
             built=arrivals, installed=installed, died=died, people=p.store(people), wasted=income - spent, next=next_due(ctx, p, g.round + 1), **({"mask": worn, "mask_cost": upkeep} if worn else {}), **({"illusions": len(ghosts)} if ghosts else {}), **({"buoys": sum(more.values())} if more else {}), **({"watch": watch} if watch else {}), **({"collapsed": True} if fell else {}))
    if fell and p.owner != sid:                            # (its owner hears of it too)
        ctx.emit("overcrowded", seats=[p.owner], site=p.parent, part=p.index, lost=died)
    if p.store(people) <= 0:
        ctx.emit("abandoned", seats=[sid], site=p.parent, part=p.index, lost=0)
        p.clear()
    return []


def fallback(ctx, sid: str, p: Site) -> dict:
    """Without a valid entry, a site's income goes on paying for what it paid for last."""
    items, m = rules(ctx)["upgrades"], p.last_paid.get(sid)
    if not m or m in ctx.game.seat(sid).mods or not is_open(ctx, sid, m) or not pays(ctx, p):
        return {}
    r = rules(ctx)
    income = income_of(ctx, p, p.store(r["people"]) + growth(ctx, p))
    if p.flags.get("mask") and foresight.data(ctx):        # (a mask stays as long as it can be paid for)
        income = max(0, income - foresight.data(ctx)["masks"]["cost"])
    n = min(income, price_for(ctx, sid, m) - paid(ctx, sid, p, m), income if (cap := pay_cap(r, p.store(r["people"]) + growth(ctx, p))) is None else cap)
    return {"pay": {m: n}} if n > 0 else {}


def _entries(actions: list[dict]) -> dict:
    a = next((a for a in actions if a["do"] == "produce"), None)
    return {(e["site"], e["part"]): e for e in (a["sites"] if a else [])}


def _trial(ctx):
    from gamekit.engine import Context
    return Context(ctx.pack, ctx.game.copy(), ctx.step)


def check_orders(ctx, sid: str, actions: list[dict]) -> list[tuple[int, str]]:
    """All of a seat's entries in one go (`ctx` is already a trial copy)."""
    i = next((i for i, a in enumerate(actions) if a["do"] == "produce"), None)
    if i is None:
        return []
    want, bad, had = _entries(actions), [], set(ctx.game.seat(sid).mods)
    for p in mine(ctx, sid, due=True):
        e = want.pop((p.parent, p.index), {})
        bad += [(i, f"{p.parent} {p.index + 1}: {x}") for x in produce(ctx, sid, p, e, had)]
    return bad + [(i, f"{s} {k} does not produce this round") for s, k in want]


@register("produce")
class Produce(Block):
    needs = ("people", "every", "growth", "income", "bonus", "units", "send_unit", "install", "upgrades")

    def run(self, ctx) -> bool:
        for seat in ctx.game.seats:
            if seat.status not in ("active", "frozen"):
                continue
            want = _entries(ctx.game.orders.get(seat.id, []))
            for pid in [p.id for p in mine(ctx, seat.id, due=True)]:
                p = ctx.game.sites[pid]
                e = want.get((p.parent, p.index)) or fallback(ctx, seat.id, p)
                t = _trial(ctx)
                if produce(t, seat.id, t.game.sites[pid], e):
                    e = fallback(ctx, seat.id, p)
                bad = produce(ctx, seat.id, p, e)
                assert not bad, bad
        return True
