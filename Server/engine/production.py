"""Production (turn-resolution section 9): growth, industrial points, emigration, purchases, research.

Every colony has its own four-turn cycle, counted from the turn its colonists landed: a colony settled on turn 3
produces at the end of turns 7, 11, 15 ... (the home colonies of the quick start count as settled on turn 0, so they
produce after turns 4, 8 ...). Nothing is produced after the last turn. A player gives one `ProductionOrder` entry per
colony that is due; the server checks each entry and applies it at the end of the turn. Research progress belongs to
the colony that paid it; a tech is owned by the player as soon as one colony has paid its full cost, and then every
colony can use it. Everything here is deterministic (no dice).
"""
from __future__ import annotations

import copy

from . import advantages, colony as colonymod, fleets as fleetnames, rules, scoring
from .gamemap import GameMap
from .orders import ProductionOrder
from .state import Colony, Fleet, Game, Planet, StarSystem

PRODUCTION_EVERY = 4
SHIP_TYPES = ("scout", "corvette", "cruiser", "dreadnought")      # standard; ship_list(game) gives the game's
INSTALLATIONS = ("factory", "missile_base", "advanced_missile_base", "planet_shield")


def ship_list(game: Game | None) -> tuple[str, ...]:
    return tuple(t for t in rules.ship_types(game) if not t.startswith("transport"))


def installation_list(game: Game | None) -> tuple[str, ...]:
    return tuple(rules.installations(game))


def is_due(game: Game, c: Colony, turn: int | None = None) -> bool:
    """Does this colony produce at the end of `turn` (default: the current turn)?"""
    t = game.turn if turn is None else turn
    age = t - c.founded_turn
    return age > 0 and age % PRODUCTION_EVERY == 0 and scoring.before_end(game, t)


def next_production(game: Game, c: Colony, turn: int | None = None) -> int | None:
    """The first turn at or after `turn` (default: the current one) at whose end this colony produces."""
    t = game.turn if turn is None else turn
    while scoring.before_end(game, t):
        if is_due(game, c, t):
            return t
        t += 1
    return None


def pays_ip(c: Colony, turn: int) -> bool:
    """A conquered colony yields nothing in the first production after its conquest."""
    return c.conqueror is None or turn - PRODUCTION_EVERY >= (c.conquered_turn or 0)


def colony_rows(game: Game, pid: str, due_only: bool = False) -> list[tuple[StarSystem, int, Planet, Colony]]:
    """Colonies this player produces with: their own, and conquered ones they hold."""
    out = []
    for system in sorted(game.systems.values(), key=lambda s: s.name):
        for i, pl in enumerate(system.planets or []):
            c = pl.colony
            if c and ((c.owner == pid and c.conqueror is None) or c.conqueror == pid) and (not due_only or is_due(game, c)):
                out.append((system, i, pl, c))
    return out


def growth_of(pl: Planet, c: Colony, game: Game | None = None) -> int:
    if c.conqueror is not None:
        return 0
    per = advantages.growth_per(game, c.owner, pl.type)            # rule G: Alp grow differently
    if not per:
        return 0
    if rules.opt(game, "A_simple_growth"):                          # rule A: rounded to nearest
        return (2 * c.population + per) // (2 * per)
    return c.population // per


def ip_of(pl: Planet, c: Colony, population: int) -> int:
    ind = rules.standard()["industry"]
    factory_ip = c.factories * ind["ip_per_factory"] * (ind["mineral_rich_multiplier"] if pl.mineral_rich else 1)
    return population * ind["ip_per_million"] + factory_ip


def factory_limit(techs: set[str], population: int, game: Game | None = None) -> int | None:
    if "robotic_industry" in techs:
        return 4 * population if rules.opt(game, "C_robotic_cap") else None      # rule C: at most 4 per million
    if "industrial_technology" not in techs:
        return 0
    return population * (2 if "improved_industrial_technology" in techs else 1)


def factory_cost(techs: set[str], game: Game | None = None, pid: str | None = None) -> int:
    f = rules.standard()["installations"]["factory"]       # (the same in both variants)
    normal = f["cost_with"]["robotic_industry"] if "robotic_industry" in techs else f["cost"]
    return advantages.factory_cost(game, pid, normal)               # rule G: Beavers pay 3


def ship_cost(ship_type: str, n: int, game: Game | None = None) -> int:
    st = rules.ship_types(game)[ship_type]
    if "cost_pair" in st:
        return (n // 2) * st["cost_pair"] + (n % 2) * st["cost"]
    return n * st["cost"]


# -- technology ------------------------------------------------------------------------------------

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


def paid_at(game: Game, pid: str, c: Colony | None, tech: str) -> int:
    """IP already paid toward a tech: this colony's own progress plus any banked progress from the opening purchase."""
    own = c.research_paid.get(pid, {}).get(tech, 0) if c else 0
    return own + game.player(pid).research_paid.get(tech, 0)


def _has_prereq(items: dict, owned: set[str], it: dict) -> bool:
    return it["level"] <= 1 or any(o in items and items[o]["track"] == it["track"] and items[o]["level"] >= it["level"] - 1
                                   for o in owned)


def research_available(game: Game, pid: str, c: Colony | None = None) -> list[dict]:
    """Techs the player may fund now, with the cost and the progress (at colony `c`, or the best of all colonies)."""
    p = game.player(pid)
    items = rules.game_research(game)
    owned = set(p.techs)
    cols = [x[3] for x in colony_rows(game, pid)]
    out = []
    for tid, it in items.items():
        if tid in owned or not _has_prereq(items, owned, it):
            continue
        cost = research_cost_for(game, pid, items, tid)
        paid = paid_at(game, pid, c, tid) if c else max([paid_at(game, pid, x, tid) for x in cols] or [paid_at(game, pid, None, tid)])
        out.append({"id": tid, "track": it["track"], "level": it["level"], "cost": cost, "paid": paid,
                    "effect": it.get("effect"), "halved": tid in conquered_techs(game, pid)})
    return sorted(out, key=lambda r: (r["track"], r["level"], r["id"]))


def research_overview(game: Game, pid: str) -> dict:
    """Everything about a player's research, for the tracking panel."""
    p = game.player(pid)
    items = rules.game_research(game)
    owned = [{"id": t, "track": items[t]["track"], "level": items[t]["level"], "effect": items[t].get("effect")}
             for t in p.techs if t in items]
    owned.sort(key=lambda r: (r["track"], r["level"], r["id"]))
    avail = research_available(game, pid)
    by_id = {a["id"]: a for a in avail}
    rows = colony_rows(game, pid)
    tracks: dict[str, list[dict]] = {"ship_speed": [], "weapons": [], "technology": []}
    if any(it["track"] == "medicine" for it in items.values()):
        tracks["medicine"] = []
    for tid, it in sorted(items.items(), key=lambda kv: (kv[1]["level"], kv[0])):
        row = {"id": tid, "level": it["level"], "effect": it.get("effect"), "base_cost": it["cost"], "paid": 0,
               "halved": False, "by_colony": []}
        if tid in p.techs:
            row.update(status="owned", cost=None)
        elif tid in by_id:
            a = by_id[tid]
            by_col = [{"star": s.name, "planet": i, "paid": paid_at(game, pid, c, tid)} for s, i, _pl, c in rows
                      if c.research_paid.get(pid, {}).get(tid)]
            row.update(status="in_progress" if a["paid"] else "available", cost=a["cost"], paid=a["paid"],
                       halved=a["halved"], by_colony=by_col)
        else:
            row.update(status="locked", cost=it["cost"], needs=f"a level {it['level'] - 1} item in {it['track'].replace('_', ' ')}")
        tracks[it["track"]].append(row)
    return {"owned": owned, "in_progress": [a for a in avail if a["paid"]], "available": avail, "tracks": tracks,
            "conquered_techs": sorted(conquered_techs(game, pid) - set(p.techs))}


# -- what a player is told before choosing -----------------------------------------------------------

def _ship_ok(t: str, techs: set[str], game: Game | None = None) -> bool:
    req = rules.ship_types(game)[t]["requires"]
    return req is None or req in techs


def _inst_ok(t: str, techs: set[str], game: Game | None = None) -> bool:
    return rules.installations(game)[t]["requires"] in techs


def status(game: Game, gmap: GameMap, pid: str) -> dict:
    """The colonies that produce at the end of this turn, with everything needed to choose."""
    p = game.player(pid)
    techs = set(p.techs)
    turn = game.turn
    rows = []
    for system, idx, pl, c in colony_rows(game, pid, due_only=True):
        growth = growth_of(pl, c, game)
        pop = c.population + growth
        conquered = c.conqueror is not None
        besieged = colonymod.is_besieged(game, system, pl)
        pays = pays_ip(c, turn)
        ctechs = colony_techs(game, pid, c)
        rows.append({
            "star": system.name, "planet": idx, "type": pl.type, "capacity": advantages.capacity(game, system, pl, pid),
            "mineral_rich": pl.mineral_rich,
            "population": c.population, "growth": growth, "population_after_growth": pop,
            "factories": c.factories, "missile_bases": c.missile_bases, "adv_missile_bases": c.adv_missile_bases,
            "shield": c.shield, "conquered": conquered, "besieged": besieged,
            "ip": ip_of(pl, c, pop) if pays else 0, "pays_ip": pays,
            "bonus_limit": growth + 3 if not conquered and not rules.opt(game, "A_simple_growth") else 0,
            "research_cap": pop if rules.opt(game, "F_research_cap") else None,
            "emigrate_step": 5 if rules.opt(game, "A_groups_of_5") else 1,
            "can_emigrate": not conquered,
            "ships": [t for t in ship_list(game) if not besieged and _ship_ok(t, ctechs, game)],
            "installations": [] if conquered else [t for t in installation_list(game) if _inst_ok(t, techs, game)
                                                   and not (t == "climate_control" and pl.type == "terran")],
            # everything the colony could ever build, so the screen can offer items whose tech this very plan completes
            "ship_options": [] if besieged else list(ship_list(game)),
            "installation_options": [] if conquered else list(installation_list(game)),
            "techs": sorted(ctechs),
            "research": research_available(game, pid, c),
            "factory_limit": factory_limit(techs, pop, game), "factory_cost": factory_cost(techs, game, pid),
        })
    sh, ins = rules.ship_types(game), rules.installations(game)
    costs = {"ships": {t: {"cost": sh[t]["cost"], "pair": sh[t].get("cost_pair"), "mobile": sh[t].get("mobile", True)}
                       for t in ship_list(game)},
             "installations": {t: (factory_cost(techs, game, pid) if t == "factory" else ins[t]["cost"])
                               for t in installation_list(game)}}
    costs["requires"] = {"ships": {t: sh[t]["requires"] for t in ship_list(game)},
                         "installations": {t: ins[t]["requires"] for t in installation_list(game)}}
    return {"production_turn": turn, "colonies": rows, "techs": sorted(techs), "costs": costs}


# -- applying an order -----------------------------------------------------------------------

def _colony_key(order_entry: dict) -> tuple[str, int]:
    return order_entry.get("star"), order_entry.get("planet")


def _apply(game: Game, gmap: GameMap, pid: str, order: ProductionOrder, only: set | None = None) -> tuple[list[str], list[dict]]:
    """Apply a production order to `game` (callers pass a copy to merely check it). Returns (errors, events).

    Colonies are processed one after another in a fixed order (star name, planet), each completely, so a tech that one
    colony finishes can be used by the colonies after it. `only` limits the work to some colonies.
    """
    errors: list[str] = []
    events: list[dict] = []
    p = game.player(pid)
    items = rules.game_research(game)
    rows = {(s.name, i): (s, pl, c) for s, i, pl, c in colony_rows(game, pid, due_only=True)
            if only is None or (s.name, i) in only}
    orders_by: dict[tuple, dict] = {}
    for entry in order.colonies:
        key = _colony_key(entry)
        if key not in rows:
            errors.append(f"{key[0]} planet {key[1] + 1 if isinstance(key[1], int) else key[1]} does not produce this turn")
        elif key in orders_by:
            errors.append(f"{key[0]} planet {key[1] + 1} appears twice")
        else:
            orders_by[key] = entry
    if errors:
        return errors, events
    owned_at_start = set(p.techs)

    for key in sorted(rows):
        s, pl, c = rows[key]
        entry = orders_by.get(key, {})
        label = f"{s.name} planet {key[1] + 1}"
        errs_before = len(errors)
        # 1. growth, 2. industrial points
        growth = growth_of(pl, c, game)
        c.population += growth
        ip = ip_of(pl, c, c.population) if pays_ip(c, game.turn) else 0
        spent = 0

        # research: a tech finished here can be used for this colony's purchases (and by the colonies after it)
        funding = entry.get("research") or {}
        best, best_ip = None, 0
        for tech in sorted(funding, key=lambda t: (items[t]["level"] if t in items else 0, t)):
            amount = funding[tech]
            if not isinstance(amount, int) or amount < 0:
                errors.append(f"{label}: research amounts must be whole numbers, 0 or more ({tech})")
                continue
            if tech not in items:
                errors.append(f"{label}: unknown research {tech!r}")
                continue
            if not amount:
                continue
            if tech in p.techs:
                if tech in owned_at_start:
                    errors.append(f"{label}: you already have {tech}")
                continue                       # another colony finished it first this turn: the IP is simply lost
            if not _has_prereq(items, set(p.techs), items[tech]):
                errors.append(f"{label}: {tech} needs a level {items[tech]['level'] - 1} item in the same track first")
                continue
            cost = research_cost_for(game, pid, items, tech)
            paid = paid_at(game, pid, c, tech)
            if paid + amount > cost:
                errors.append(f"{label}: {tech} needs only {cost - paid} more IP")
                continue
            spent += amount
            if amount > best_ip:
                best, best_ip = tech, amount
            if paid + amount >= cost:
                p.techs.append(tech)
                p.research_paid.pop(tech, None)
                for other in game.systems.values():           # the first colony to finish wins; others lose their progress
                    for opl in other.planets or []:
                        if opl.colony:
                            opl.colony.research_paid.get(pid, {}).pop(tech, None)
                events.append({"type": "research", "player": pid, "star": s.name, "planet": key[1], "tech": tech,
                               "paid": paid + amount, "cost": cost, "acquired": True})
            else:
                c.research_paid.setdefault(pid, {})[tech] = c.research_paid.get(pid, {}).get(tech, 0) + amount
                events.append({"type": "research", "player": pid, "star": s.name, "planet": key[1], "tech": tech,
                               "paid": paid + amount, "cost": cost, "acquired": False})
        if rules.opt(game, "F_research_cap"):                       # rule F: at most 1 IP per million people
            total = sum(v for v in funding.values() if isinstance(v, int) and v > 0)
            if total > c.population:
                errors.append(f"{label}: research is limited to {c.population} IP here (1 per million people)")
        if best:
            c.last_research[pid] = best
        if len(errors) > errs_before:
            continue
        techs = set(p.techs)
        ctechs = colony_techs(game, pid, c)

        # 3. emigration, 4. purchases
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
        if e and rules.opt(game, "A_groups_of_5") and e % 5 and e != c.population:
            errors.append(f"{label}: emigrants go in groups of 5 (or the whole colony)")
            continue
        bonus = 0 if rules.opt(game, "A_simple_growth") else (min(e // 3, growth + 3) if e else 0)   # rule A: no bonus
        spent += e + bonus
        c.population -= e
        built: dict[str, int] = {}
        installed: dict[str, int] = {}
        for t, n in sorted((entry.get("ships") or {}).items()):
            if t not in ship_list(game):
                errors.append(f"{label}: cannot build {t!r}")
            elif not isinstance(n, int) or n < 0:
                errors.append(f"{label}: ship counts must be whole numbers")
            elif n and colonymod.is_besieged(game, s, pl):
                errors.append(f"{label}: a besieged colony cannot build ships")
            elif n and not _ship_ok(t, ctechs, game):
                errors.append(f"{label}: you do not have the technology for {t}")
            elif n:
                spent += ship_cost(t, n, game)
                built[t] = n
        for t, n in sorted((entry.get("installations") or {}).items()):
            if t not in installation_list(game):
                errors.append(f"{label}: cannot build {t!r}")
            elif not isinstance(n, int) or n < 0:
                errors.append(f"{label}: installation counts must be whole numbers")
            elif not n:
                continue
            elif c.conqueror is not None:
                errors.append(f"{label}: a conquered colony cannot build installations")
            elif not _inst_ok(t, techs, game):
                errors.append(f"{label}: you do not have the technology for {t}")
            elif t == "planet_shield" and (n + (1 if c.shield else 0) > 1):
                errors.append(f"{label}: one planet shield per planet")
            elif t == "climate_control" and (n > 1 or pl.type == "terran"):
                errors.append(f"{label}: climate control improves a planet one class per production (not terran)")
            else:
                if t == "factory":
                    lim = factory_limit(techs, c.population, game)
                    if lim is not None and c.factories + n > lim:
                        errors.append(f"{label}: at most {lim} factories at {c.population} million people")
                        continue
                spent += (factory_cost(techs, game, pid) if t == "factory" else rules.installations(game)[t]["cost"]) * n
                installed[t] = n
        if spent > ip:
            errors.append(f"{label}: spends {spent} IP but makes only {ip}")
        if len(errors) > errs_before:
            continue

        # apply the purchases
        star = gmap.stars[s.name]
        arrivals: dict[str, int] = {}
        if e + bonus:
            arrivals["transport_cet" if "controlled_environment" in techs else "transport"] = e + bonus
        arrivals.update(built)
        for t, n in sorted(arrivals.items()):
            fid = game.new_fleet_id(pid)
            game.fleets[fid] = Fleet(fid, pid, {t: n}, star.pos, s.name, name=fleetnames.default_name(game, pid, {t: n}))
        for t, n in installed.items():
            if t == "factory":
                c.factories += n
            elif t == "missile_base":
                c.missile_bases += n
            elif t == "advanced_missile_base":
                c.adv_missile_bases += n
            elif t == "planet_shield":
                c.shield = True
            elif t == "mega_missile_base":
                c.mega_missile_bases += n
            elif t == "climate_control":                # expanded: the planet becomes the next better class
                better = {"barren": "minimal_terran", "minimal_terran": "sub_terran", "sub_terran": "terran"}
                pl.type = better.get(pl.type, pl.type)
        died = max(0, c.population - advantages.capacity(game, s, pl, c.owner)) if c.conqueror is None else 0
        if died:
            c.population -= died
        events.append({"type": "production", "player": pid, "star": s.name, "planet": key[1], "growth": growth,
                       "ip": ip, "spent": spent, "emigrated": e, "bonus": bonus, "built": dict(arrivals),
                       "installed": dict(installed), "died": died, "population": c.population, "lost_ip": ip - spent,
                       "next_production": next_production(game, c, game.turn + 1)})
        if c.population <= 0:
            pl.colony = None
            events.append({"type": "colony_abandoned", "participants": [pid], "star": s.name, "planet": key[1], "lost": 0})
    return errors, events


def validate(game: Game, gmap: GameMap, pid: str, order: ProductionOrder) -> list[str]:
    scratch = copy.deepcopy(game)
    errors, _ = _apply(scratch, gmap, pid, order)
    return errors


def default_entry(game: Game, pid: str, system: StarSystem, idx: int, pl: Planet, c: Colony) -> dict:
    """A missed submission for one colony: its IP goes to the research it funded most recently, or is lost."""
    p = game.player(pid)
    items = rules.game_research(game)
    entry = {"star": system.name, "planet": idx}
    tech = c.last_research.get(pid)
    if tech and tech in items and tech not in p.techs and _has_prereq(items, set(p.techs), items[tech]):
        remaining = research_cost_for(game, pid, items, tech) - paid_at(game, pid, c, tech)
        ip = ip_of(pl, c, c.population + growth_of(pl, c, game)) if pays_ip(c, game.turn) else 0
        give = min(ip, remaining, c.population + growth_of(pl, c, game) if rules.opt(game, "F_research_cap") else ip)
        if give > 0:
            entry["research"] = {tech: give}
    return entry


def resolve_due(game: Game, gmap: GameMap, order_sets: dict) -> list[dict]:
    """Run production for every colony that is due at the end of this turn. Each colony uses the player's entry for
    it if that is valid, and otherwise the default."""
    events: list[dict] = []
    for p in game.players:
        if p.status not in ("active", "kicked"):
            continue
        prod = next((o for o in (order_sets.get(p.id).orders if order_sets.get(p.id) else []) if isinstance(o, ProductionOrder)), None)
        entries = {_colony_key(e): e for e in (prod.colonies if prod else [])}
        for key in [(s.name, i) for s, i, _pl, _c in colony_rows(game, p.id, due_only=True)]:
            s, pl = game.systems[key[0]], game.systems[key[0]].planets[key[1]]
            entry = entries.get(key) or default_entry(game, p.id, s, key[1], pl, pl.colony)
            scratch = copy.deepcopy(game)
            if _apply(scratch, gmap, p.id, ProductionOrder([entry]), only={key})[0]:
                entry = default_entry(game, p.id, s, key[1], pl, pl.colony)
            errors, ev = _apply(game, gmap, p.id, ProductionOrder([entry]), only={key})
            if errors:                         # cannot happen for a default entry; keep the game going if it does
                errors, ev = _apply(game, gmap, p.id, ProductionOrder([{"star": key[0], "planet": key[1]}]), only={key})
            events += ev
    return events
