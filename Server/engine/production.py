"""The production phase (turn-resolution section 9): growth, industrial points, emigration, purchases, research.

Production happens after every 4th turn except the last. A player submits one `ProductionOrder`; the server checks it
and applies it. Everything here is deterministic (no dice).
"""
from __future__ import annotations

import copy

from . import colony as colonymod, fleets as fleetnames, rules
from .gamemap import GameMap
from .orders import ProductionOrder
from .state import Colony, Fleet, Game, Planet, StarSystem

PRODUCTION_EVERY = 4
SHIP_TYPES = ("scout", "corvette", "cruiser", "dreadnought")
INSTALLATIONS = ("factory", "missile_base", "advanced_missile_base", "planet_shield")
FACTORIES_PER_MILLION = {"industrial_technology": 1, "improved_industrial_technology": 2}


def production_due(game: Game) -> bool:
    done = game.turn - 1
    return done >= 1 and done % PRODUCTION_EVERY == 0 and done < game.settings.turns


def _first_production_after(turn: int) -> int:
    return -(-turn // PRODUCTION_EVERY) * PRODUCTION_EVERY      # the first multiple of 4 that is >= turn


def pays_ip(c: Colony, production_turn: int) -> bool:
    """A conquered colony yields nothing in the first production after its conquest."""
    if c.conqueror is None:
        return True
    return production_turn > _first_production_after(c.conquered_turn or 0)


def colony_rows(game: Game, pid: str) -> list[tuple[StarSystem, int, Planet, Colony]]:
    """Colonies this player produces with: their own, and conquered ones they hold."""
    out = []
    for system in sorted(game.systems.values(), key=lambda s: s.name):
        for i, pl in enumerate(system.planets or []):
            c = pl.colony
            if c and ((c.owner == pid and c.conqueror is None) or c.conqueror == pid):
                out.append((system, i, pl, c))
    return out


def growth_of(pl: Planet, c: Colony) -> int:
    if c.conqueror is not None:
        return 0
    per = rules.standard()["population"]["growth_per"].get(pl.type)
    return c.population // per if per else 0


def ip_of(pl: Planet, c: Colony, population: int) -> int:
    ind = rules.standard()["industry"]
    factory_ip = c.factories * ind["ip_per_factory"] * (ind["mineral_rich_multiplier"] if pl.mineral_rich else 1)
    return population * ind["ip_per_million"] + factory_ip


def factory_limit(techs: set[str], population: int) -> int | None:
    if "robotic_industry" in techs:
        return None
    if "industrial_technology" not in techs:
        return 0
    return population * (2 if "improved_industrial_technology" in techs else 1)


def factory_cost(techs: set[str]) -> int:
    f = rules.standard()["installations"]["factory"]
    return f["cost_with"]["robotic_industry"] if "robotic_industry" in techs else f["cost"]


def ship_cost(ship_type: str, n: int) -> int:
    st = rules.standard()["ship_types"][ship_type]
    if "cost_pair" in st:
        return (n // 2) * st["cost_pair"] + (n % 2) * st["cost"]
    return n * st["cost"]


def conquered_techs(game: Game, pid: str) -> set[str]:
    """Technology of the players whose colonies this player holds: those colonies can use it, and this player's research
    into it costs half."""
    out: set[str] = set()
    for _s, _i, _pl, c in colony_rows(game, pid):
        if c.conqueror == pid:
            out |= set(game.player(c.owner).techs)
    return out


def research_cost_for(game: Game, pid: str, items: dict, tech: str) -> int:
    owned = set(game.player(pid).techs)
    cost = rules.research_cost(items, owned, tech)
    return -(-cost // 2) if tech in conquered_techs(game, pid) else cost


def colony_techs(game: Game, pid: str, c: Colony) -> set[str]:
    """Technology usable for building at one colony: the player's own, plus the old owner's at a conquered colony."""
    t = set(game.player(pid).techs)
    if c.conqueror == pid:
        t |= set(game.player(c.owner).techs)
    return t


def research_available(game: Game, pid: str) -> list[dict]:
    """Techs the player may fund now, with the cost still to pay."""
    p = game.player(pid)
    items = rules.research_items(game.settings.expanded_tech)
    owned = set(p.techs)
    out = []
    for tid, it in items.items():
        if tid in owned or not _has_prereq(items, owned, it):
            continue
        cost = research_cost_for(game, pid, items, tid)
        out.append({"id": tid, "track": it["track"], "level": it["level"], "cost": cost,
                    "paid": p.research_paid.get(tid, 0), "effect": it.get("effect"),
                    "halved": tid in conquered_techs(game, pid)})
    return sorted(out, key=lambda r: (r["track"], r["level"], r["id"]))


def _has_prereq(items: dict, owned: set[str], it: dict) -> bool:
    return it["level"] <= 1 or any(o in items and items[o]["track"] == it["track"] and items[o]["level"] >= it["level"] - 1
                                   for o in owned)


def research_overview(game: Game, pid: str) -> dict:
    """Everything about a player's research, for the tracking panel."""
    p = game.player(pid)
    items = rules.research_items(game.settings.expanded_tech)
    owned = [{"id": t, "track": items[t]["track"], "level": items[t]["level"], "effect": items[t].get("effect")}
             for t in p.techs if t in items]
    owned.sort(key=lambda r: (r["track"], r["level"], r["id"]))
    avail = research_available(game, pid)
    locked = []
    for tid, it in items.items():
        if tid not in p.techs and not any(a["id"] == tid for a in avail):
            locked.append({"id": tid, "track": it["track"], "level": it["level"], "cost": it["cost"],
                           "needs": f"a level {it['level'] - 1} item in {it['track'].replace('_', ' ')}"})
    locked.sort(key=lambda r: (r["track"], r["level"], r["id"]))
    # every tech, grouped by track in level order, each with its own status
    by_id = {a["id"]: a for a in avail}
    tracks: dict[str, list[dict]] = {"ship_speed": [], "weapons": [], "technology": []}
    for tid, it in sorted(items.items(), key=lambda kv: (kv[1]["level"], kv[0])):
        row = {"id": tid, "level": it["level"], "effect": it.get("effect"), "base_cost": it["cost"], "paid": 0, "halved": False}
        if tid in p.techs:
            row.update(status="owned", cost=None)
        elif tid in by_id:
            a = by_id[tid]
            row.update(status="in_progress" if a["paid"] else "available", cost=a["cost"], paid=a["paid"], halved=a["halved"])
        else:
            row.update(status="locked", cost=it["cost"], needs=f"a level {it['level'] - 1} item in {it['track'].replace('_', ' ')}")
        tracks[it["track"]].append(row)
    return {"owned": owned, "in_progress": [a for a in avail if a["paid"]], "available": avail, "locked": locked,
            "tracks": tracks, "conquered_techs": sorted(conquered_techs(game, pid) - set(p.techs))}


# -- what a player is told before choosing ---------------------------------------------------------

def status(game: Game, gmap: GameMap, pid: str) -> dict:
    p = game.player(pid)
    techs = set(p.techs)
    ptn = game.turn - 1
    rows = []
    for system, idx, pl, c in colony_rows(game, pid):
        growth = growth_of(pl, c)
        pop = c.population + growth
        conquered = c.conqueror is not None
        besieged = colonymod.is_besieged(game, system, pl)
        pays = pays_ip(c, ptn)
        ctechs = colony_techs(game, pid, c)
        rows.append({
            "star": system.name, "planet": idx, "type": pl.type, "capacity": pl.capacity, "mineral_rich": pl.mineral_rich,
            "population": c.population, "growth": growth, "population_after_growth": pop,
            "factories": c.factories, "missile_bases": c.missile_bases, "adv_missile_bases": c.adv_missile_bases,
            "shield": c.shield, "conquered": conquered, "besieged": besieged,
            "ip": ip_of(pl, c, pop) if pays else 0, "pays_ip": pays,
            "bonus_limit": growth + 3 if not conquered else 0,
            "can_emigrate": not conquered,
            "ships": [t for t in SHIP_TYPES if not besieged and _ship_ok(t, ctechs)],
            "installations": [] if conquered else [t for t in INSTALLATIONS if _inst_ok(t, techs)],
            # everything the colony could ever build, so the screen can offer items whose tech this very plan completes
            "ship_options": [] if besieged else list(SHIP_TYPES),
            "installation_options": [] if conquered else list(INSTALLATIONS),
            "techs": sorted(ctechs),
            "factory_limit": factory_limit(techs, pop), "factory_cost": factory_cost(techs),
        })
    std = rules.standard()
    costs = {"ships": {t: {"cost": std["ship_types"][t]["cost"], "pair": std["ship_types"][t].get("cost_pair")} for t in SHIP_TYPES},
             "installations": {t: (factory_cost(techs) if t == "factory" else std["installations"][t]["cost"]) for t in INSTALLATIONS}}
    costs["requires"] = {"ships": {t: std["ship_types"][t]["requires"] for t in SHIP_TYPES},
                         "installations": {t: std["installations"][t]["requires"] for t in INSTALLATIONS}}
    return {"production_turn": ptn, "colonies": rows, "research": research_available(game, pid),
            "techs": sorted(techs), "costs": costs}


def _ship_ok(t: str, techs: set[str]) -> bool:
    req = rules.standard()["ship_types"][t]["requires"]
    return req is None or req in techs


def _inst_ok(t: str, techs: set[str]) -> bool:
    return rules.standard()["installations"][t]["requires"] in techs


# -- applying an order -----------------------------------------------------------------------

def _colony_key(order_entry: dict) -> tuple[str, int]:
    return order_entry.get("star"), order_entry.get("planet")


def _apply(game: Game, gmap: GameMap, pid: str, order: ProductionOrder) -> tuple[list[str], list[dict]]:
    """Apply a production order to `game` (callers pass a copy to merely check it). Returns (errors, events)."""
    errors: list[str] = []
    events: list[dict] = []
    p = game.player(pid)
    ptn = game.turn - 1
    rows = {(s.name, i): (s, pl, c) for s, i, pl, c in colony_rows(game, pid)}
    orders_by: dict[tuple, dict] = {}
    for entry in order.colonies:
        key = _colony_key(entry)
        if key not in rows:
            errors.append(f"you do not produce at {key[0]} planet {key[1]}")
        elif key in orders_by:
            errors.append(f"{key[0]} planet {key[1]} appears twice")
        else:
            orders_by[key] = entry
    if errors:
        return errors, events

    # 1. growth and 2. industrial points
    info: dict[tuple, dict] = {}
    for key, (s, pl, c) in rows.items():
        g = growth_of(pl, c)
        c.population += g
        pays = pays_ip(c, ptn)
        info[key] = {"growth": g, "ip": ip_of(pl, c, c.population) if pays else 0, "spent": 0,
                     "emigrated": 0, "bonus": 0, "built": {}, "installed": {}}

    # research first: a tech finished here can be used for this turn's purchases
    items = rules.research_items(game.settings.expanded_tech)
    funding: dict[str, list[tuple[tuple, int]]] = {}
    for key, entry in orders_by.items():
        for tech, ip in (entry.get("research") or {}).items():
            if not isinstance(ip, int) or ip < 0:
                errors.append(f"research amounts must be whole numbers, 0 or more ({tech})")
            elif tech not in items:
                errors.append(f"unknown research {tech!r}")
            elif ip:
                funding.setdefault(tech, []).append((key, ip))
    if errors:
        return errors, events
    for tech in sorted(funding, key=lambda t: (items[t]["level"], t)):
        owned = set(p.techs)
        it = items[tech]
        if tech in owned:
            errors.append(f"you already have {tech}")
            continue
        if not _has_prereq(items, owned, it):
            errors.append(f"{tech} needs a level {it['level'] - 1} item in the same track first")
            continue
        cost = research_cost_for(game, pid, items, tech)
        paid = p.research_paid.get(tech, 0)
        total = sum(ip for _, ip in funding[tech])
        if paid + total > cost:
            errors.append(f"{tech} needs only {cost - paid} more IP")
            continue
        for key, ip in funding[tech]:
            info[key]["spent"] += ip
        if paid + total >= cost:
            p.techs.append(tech)
            p.research_paid.pop(tech, None)
        else:
            p.research_paid[tech] = paid + total
        events.append({"type": "research", "player": pid, "tech": tech, "paid": paid + total, "cost": cost,
                       "acquired": paid + total >= cost})
    if funding and not errors:
        p.last_research = max(funding, key=lambda t: (sum(ip for _, ip in funding[t]), t))
    if errors:
        return errors, events
    techs = set(p.techs)

    # 3. emigration, 4. purchases
    new_fleets: list[tuple[str, dict]] = []
    for key, (s, pl, c) in rows.items():
        entry = orders_by.get(key, {})
        inf = info[key]
        label = f"{s.name} planet {key[1] + 1}"
        e = entry.get("emigrate", 0)
        if not isinstance(e, int) or e < 0:
            errors.append(f"{label}: emigrate must be a whole number, 0 or more")
            continue
        if e and c.conqueror is not None:
            errors.append(f"{label}: a conquered colony cannot send emigrants")
            continue
        if e > c.population:
            errors.append(f"{label}: only {c.population} million people to send")
            continue
        bonus = min(e // 3, inf["growth"] + 3) if e else 0
        transports = e + bonus
        inf["spent"] += transports
        inf["emigrated"], inf["bonus"] = e, bonus
        c.population -= e
        ships = entry.get("ships") or {}
        for t, n in sorted(ships.items()):
            if t not in SHIP_TYPES:
                errors.append(f"{label}: cannot build {t!r}")
            elif not isinstance(n, int) or n < 0:
                errors.append(f"{label}: ship counts must be whole numbers")
            elif n and colonymod.is_besieged(game, s, pl):
                errors.append(f"{label}: a besieged colony cannot build ships")
            elif n and not _ship_ok(t, colony_techs(game, pid, c)):
                errors.append(f"{label}: you do not have the technology for {t}")
            elif n:
                inf["spent"] += ship_cost(t, n)
                inf["built"][t] = n
        inst = entry.get("installations") or {}
        for t, n in sorted(inst.items()):
            if t not in INSTALLATIONS:
                errors.append(f"{label}: cannot build {t!r}")
            elif not isinstance(n, int) or n < 0:
                errors.append(f"{label}: installation counts must be whole numbers")
            elif not n:
                continue
            elif c.conqueror is not None:
                errors.append(f"{label}: a conquered colony cannot build installations")
            elif not _inst_ok(t, techs):
                errors.append(f"{label}: you do not have the technology for {t}")
            elif t == "planet_shield" and (n + (1 if c.shield else 0) > 1):
                errors.append(f"{label}: one planet shield per planet")
            else:
                cost = factory_cost(techs) if t == "factory" else rules.standard()["installations"][t]["cost"]
                if t == "factory":
                    lim = factory_limit(techs, c.population)
                    if lim is not None and c.factories + n > lim:
                        errors.append(f"{label}: at most {lim} factories at {c.population} million people")
                        continue
                inf["spent"] += cost * n
                inf["installed"][t] = n
        if inf["spent"] > inf["ip"]:
            errors.append(f"{label}: spends {inf['spent']} IP but makes only {inf['ip']}")
    if errors:
        return errors, events

    # apply the purchases
    cet = "controlled_environment" in techs
    for key, (s, pl, c) in rows.items():
        inf = info[key]
        star = gmap.stars[s.name]
        arrivals: dict[str, int] = {}
        total_transports = inf["emigrated"] + inf["bonus"]
        if total_transports:
            arrivals["transport_cet" if cet else "transport"] = total_transports
        arrivals.update(inf["built"])
        for t, n in sorted(arrivals.items()):
            fid = game.new_fleet_id(pid)
            game.fleets[fid] = Fleet(fid, pid, {t: n}, star.pos, s.name, name=fleetnames.default_name(game, pid, {t: n}))
        for t, n in inf["installed"].items():
            if t == "factory":
                c.factories += n
            elif t == "missile_base":
                c.missile_bases += n
            elif t == "advanced_missile_base":
                c.adv_missile_bases += n
            elif t == "planet_shield":
                c.shield = True
        died = max(0, c.population - pl.capacity) if c.conqueror is None else 0
        if died:
            c.population -= died
        abandoned = c.population <= 0
        events.append({"type": "production", "player": pid, "star": s.name, "planet": key[1], "growth": inf["growth"],
                       "ip": inf["ip"], "spent": inf["spent"], "emigrated": inf["emigrated"], "bonus": inf["bonus"],
                       "built": dict(arrivals), "installed": dict(inf["installed"]), "died": died,
                       "population": c.population, "lost_ip": inf["ip"] - inf["spent"]})
        if abandoned:
            pl.colony = None
            events.append({"type": "colony_abandoned", "participants": [pid], "star": s.name, "planet": key[1], "lost": 0})
    return errors, events


def validate(game: Game, gmap: GameMap, pid: str, order: ProductionOrder) -> list[str]:
    scratch = copy.deepcopy(game)
    errors, _ = _apply(scratch, gmap, pid, order)
    return errors


def default_order(game: Game, pid: str) -> ProductionOrder:
    """A missed submission: unspent IP goes to the research funded most recently, or is lost."""
    p = game.player(pid)
    items = rules.research_items(game.settings.expanded_tech)
    tech = p.last_research
    entries = []
    remaining = None
    if tech and tech in items and tech not in p.techs and _has_prereq(items, set(p.techs), items[tech]):
        remaining = research_cost_for(game, pid, items, tech) - p.research_paid.get(tech, 0)
    for s, i, pl, c in colony_rows(game, pid):
        entry = {"star": s.name, "planet": i}
        if remaining:
            ip = ip_of(pl, c, c.population + growth_of(pl, c)) if pays_ip(c, game.turn - 1) else 0
            give = min(ip, remaining)
            if give:
                entry["research"] = {tech: give}
                remaining -= give
        entries.append(entry)
    return ProductionOrder(entries)


def resolve(game: Game, gmap: GameMap, submissions: dict[str, ProductionOrder | None]) -> list[dict]:
    """Run the production phase for every active player."""
    events: list[dict] = []
    for p in game.players:
        if p.status != "active" and p.status != "kicked":
            continue
        order = submissions.get(p.id)
        if order is None or validate(game, gmap, p.id, order):
            order = default_order(game, p.id)
        errors, ev = _apply(game, gmap, p.id, order)
        if errors:                         # cannot happen for a default order; keep the game going if it does
            errors, ev = _apply(game, gmap, p.id, ProductionOrder([]))
        events += ev
    ptn = game.turn - 1
    for e in events:
        e["turn"] = ptn
    game.phase = "orders"
    return events
