"""Colony attacks, debarking and end-of-turn colony upkeep (turn-resolution sections 6-8)."""
from __future__ import annotations

from . import advantages, combat, rules
from .combat import Unit, WARSHIP_CLASS
from .gamemap import GameMap
from .orders import DebarkOrder, OrderSet
from .state import Colony, Game, Planet, StarSystem

QUALITY = ["terran", "sub_terran", "minimal_terran", "barren"]
WANTS = {"terran": {"terran"}, "sub_terran": {"terran", "sub_terran"},
         "any": set(QUALITY)}
BASE_CLASS = {"missile_base": 1, "adv_missile_base": 2}


# -- helpers -------------------------------------------------------------------------

def warships_in(game: Game, star: str, pid: str) -> int:
    return sum(n for f in game.fleets.values() if f.owner == pid and f.at == star
               for t, n in f.ships.items() if t in WARSHIP_CLASS)


def players_with_ships(game: Game, star: str) -> set[str]:
    return {f.owner for f in game.fleets.values() if f.at == star}


def is_besieged(game: Game, system: StarSystem, planet: Planet) -> bool:
    """An unconquered colony with an enemy warship at its star."""
    c = planet.colony
    if not c or c.conqueror:
        return False
    return any(warships_in(game, system.name, p.id) and p.id != c.owner for p in game.players)


def check_debark(game: Game, pid: str, o: DebarkOrder) -> str | None:
    """Static checks at submission time."""
    from . import capital
    f = game.fleets.get(o.fleet_id)
    if f is None or f.owner != pid:
        return f"no such fleet {o.fleet_id!r}"
    if capital.carrier(game, pid) == o.fleet_id:
        return "the fleet carrying your capital cannot land colonists"
    err = capital.in_transit_block(game, pid, [o.fleet_id])
    if err:
        return err
    if o.count < 1:
        return "count must be at least 1"
    if (o.planet is None) == (o.want is None):
        return "give either a planet or a want"
    if o.want is not None and o.want not in WANTS:
        return f"want must be one of {sorted(WANTS)}"
    if o.planet is not None and not isinstance(o.planet, int):
        return "planet must be a number"
    if rules.opt(game, "A_groups_of_5") and o.count % 5 and o.count < f.count("transport") + f.count("transport_cet"):
        return "colonists land in groups of 5 (or all of the fleet's transports)"
    return None


# -- debarking ----------------------------------------------------------------------------

def _pick_planet(game: Game, pid: str, system: StarSystem, o: DebarkOrder, cet_count: int, plain_count: int):
    """Choose the target planet for a debark order, or (None, reason)."""
    if system.planets is None or pid not in system.explored_by:
        return None, "planets of this star are not known to you"
    candidates = []
    for i, pl in enumerate(system.planets):
        if o.planet is not None and i != o.planet:
            continue
        c = pl.colony
        if c is not None and (c.owner != pid or c.conqueror is not None):
            continue                                    # enemy colony, or one of ours held by an enemy
        kind = advantages.settle_type(game, pid, pl.type)      # rule G: Alp count types one worse
        if kind is None:
            continue                                    # Alp never settle barren planets
        if kind == "barren" and cet_count < 1:
            continue                                    # only transports built after Controlled Environment
        if o.want is not None and pl.type not in WANTS[o.want]:
            continue
        candidates.append((i, pl))
    if not candidates:
        return None, "no suitable planet"
    candidates.sort(key=lambda ip: (QUALITY.index(ip[1].type), -ip[1].capacity, not ip[1].mineral_rich, ip[0]))
    return candidates[0], None


def debark(game: Game, gmap: GameMap, order_sets: dict[str, OrderSet]) -> list[dict]:
    events = []
    for pid in sorted(order_sets):
        for o in order_sets[pid].orders:
            if not isinstance(o, DebarkOrder):
                continue
            err = check_debark(game, pid, o)
            f = game.fleets.get(o.fleet_id)
            if err or f is None or f.at is None:
                events.append({"type": "debark_failed", "player": pid, "fleet": o.fleet_id,
                               "name": f.name if f else "", "reason": err or "fleet is not at a star"})
                continue
            system = game.system_at(f.at)
            if system is None:
                events.append({"type": "debark_failed", "player": pid, "fleet": f.id, "name": f.name, "reason": "not at a star"})
                continue
            fname = f.name
            cet, plain = f.count("transport_cet"), f.count("transport")
            pick, reason = _pick_planet(game, pid, system, o, cet, plain)
            if pick is None:
                events.append({"type": "debark_failed", "player": pid, "fleet": f.id, "name": f.name, "reason": reason})
                continue
            idx, planet = pick
            needs_cet = advantages.settle_type(game, pid, planet.type) == "barren"
            if needs_cet:
                available = cet
            else:
                available = cet + plain
            n = min(o.count, available)
            if n < 1:
                events.append({"type": "debark_failed", "player": pid, "fleet": f.id, "name": f.name, "reason": "no transports available"})
                continue
            # use plain transports first on ordinary planets, keep CET ones for barren ones
            use_plain = 0 if needs_cet else min(n, plain)
            use_cet = n - use_plain
            if use_plain:
                f.ships["transport"] -= use_plain
            if use_cet:
                f.ships["transport_cet"] -= use_cet
            for t in ("transport", "transport_cet"):
                if f.ships.get(t) == 0:
                    del f.ships[t]
            if not f.ships:
                del game.fleets[f.id]
            if planet.colony is None:
                planet.colony = Colony(owner=pid, population=n, founded_turn=game.turn)
                new = True
            else:
                planet.colony.population += n
                new = False
            events.append({"type": "debarked", "player": pid, "fleet": o.fleet_id, "name": fname, "star": system.name,
                           "planet": idx, "count": n, "new_colony": new, "population": planet.colony.population})
    return events


# -- colony attacks ---------------------------------------------------------------------------

def _attackable(game: Game, pid: str, planet: Planet) -> bool:
    c = planet.colony
    return bool(c) and c.owner != pid and c.conqueror != pid


def colony_attacks(game: Game, gmap: GameMap) -> list[dict]:
    events = []
    for system in sorted(game.systems.values(), key=lambda s: s.name):
        who = players_with_ships(game, system.name)
        if len(who) != 1 or not system.planets:
            continue
        pid = next(iter(who))
        if not warships_in(game, system.name, pid):
            continue
        standing = game.player(pid).standing["colony_attack"]
        targets = [(i, pl) for i, pl in enumerate(system.planets) if _attackable(game, pid, pl)]
        targets.sort(key=lambda ip: (-ip[1].colony.population, ip[0]))
        here = [f for f in game.fleets.values() if f.owner == pid and f.at == system.name]
        if not targets or not any(combat.standing_of(game, pid, f.id)["colony_attack"]["attack"] for f in here):
            continue
        for idx, pl in targets:
            if not warships_in(game, system.name, pid):
                break
            events.append(_attack(game, system, idx, pl, pid, standing))
    return events


def _base_units(colony: Colony) -> list[Unit]:
    units = []
    for i in range(colony.mega_missile_bases):          # expanded variant
        units.append(Unit(f"mega:{i}", colony.owner, "colony", "mega_missile_base", 3))
    for i in range(colony.adv_missile_bases):
        units.append(Unit(f"adv:{i}", colony.owner, "colony", "adv_missile_base", 2))
    for i in range(colony.missile_bases):
        units.append(Unit(f"msl:{i}", colony.owner, "colony", "missile_base", 1))
    return units


def _attack(game: Game, system: StarSystem, idx: int, planet: Planet, pid: str, standing: dict) -> dict:
    c = planet.colony
    owner = c.owner
    ev = {"type": "colony_attack", "participants": [pid, owner], "star": system.name,
          "planet": idx, "attacker": pid, "owner": owner, "rounds": [], "outcome": None}
    weak_shield = c.shield and rules.opt(game, "D_weaker_shields")
    if c.shield and not weak_shield:
        ev["outcome"] = "shielded"
        return ev
    shift = 1 if weak_shield else 0          # rule D: the shield moves attacking ships one row down the attack table
    bases = _base_units(c)
    if not bases:
        # undefended (or conquered, which cannot hold bases): falls at once; under rule D the shield falls with it
        c.shield = False
        c.conqueror, c.conquered_turn = pid, game.turn
        ev["outcome"] = "conquered"
        return ev

    initial = len(bases)
    ev["initial_bases"] = initial
    rounds = 0
    while True:
        attackers = []
        for f in sorted(game.fleets.values(), key=lambda f: f.id):
            if f.owner == pid and f.at == system.name:
                for t in sorted(f.ships):
                    for i in range(f.ships[t]):
                        attackers.append(Unit(f"{f.id}:{t}:{i}", pid, f.id, t, max(0, combat.SHIP_CLASS[t] - shift)
                                              if t in combat.WARSHIP_CLASS else combat.SHIP_CLASS[t]))
        armed = [u for u in attackers if u.armed]
        if not armed:
            ev["outcome"] = "repelled"
            break
        warships = [u for u in armed if _fleet_attacks(game, pid, u.fleet_id, standing, rounds)]
        if not warships:                         # every attacking fleet has had its rounds (or holds back)
            ev["outcome"] = "called_off"
            break
        dead_attackers, dead_bases = _colony_round(game, system, pid, owner, warships, attackers, bases, rounds + 1)
        rounds += 1
        # remove casualties
        for u in dead_attackers:
            f = game.fleets[u.fleet_id]
            f.ships[u.type] -= 1
            if f.ships[u.type] == 0:
                del f.ships[u.type]
            if not f.ships:
                del game.fleets[u.fleet_id]
        gone = {u.id for u in dead_bases}
        bases = [u for u in bases if u.id not in gone]
        c.adv_missile_bases = sum(1 for u in bases if u.type == "adv_missile_base")
        c.mega_missile_bases = sum(1 for u in bases if u.type == "mega_missile_base")
        c.missile_bases = sum(1 for u in bases if u.type == "missile_base")
        ev["rounds"].append({"round": rounds, "attackers_lost": _tally(dead_attackers), "bases_lost": _tally(dead_bases)})
        if game.player(owner).standing.get("destroy_factories") and bases and len(bases) * 2 <= initial:
            c.factories = 0
        if not bases:
            if weak_shield:
                c.shield = False                 # rule D: the shield falls once every base is destroyed
                ev["shield_destroyed"] = True
            if warships_in(game, system.name, pid):
                c.conqueror, c.conquered_turn = pid, game.turn
                ev["outcome"] = "conquered"
            else:
                ev["outcome"] = "repelled"
            break
        if rounds >= combat.MAX_ROUNDS:
            ev["outcome"] = "round_limit"
            break
    return ev


def _fleet_attacks(game: Game, pid: str, fleet_id: str, standing: dict, rounds: int) -> bool:
    """Does this fleet's warships fire in the next colony-attack round? Its own colony_attack override, else `standing`
    (the empire's): attack at all, and stop after N rounds."""
    f = game.fleets.get(fleet_id)
    ca = f.standing.get("colony_attack", standing) if f is not None else standing
    stop = ca.get("stop_after")
    return bool(ca.get("attack", True)) and (stop is None or rounds < stop)


def _tally(units: list[Unit]) -> dict[str, int]:
    out: dict[str, int] = {}
    for u in units:
        out[u.type] = out.get(u.type, 0) + 1
    return out


def _colony_round(game, system, pid, owner, warships, attackers, bases, rnd):
    """One simultaneous barrage between the attacking warships and the colony's bases."""
    # attackers aim at bases (each by its own fleet's targeting order)
    plan: dict[str, Unit] = {}
    rr = 0
    for w in sorted(warships, key=lambda u: u.id):
        able = [b for b in bases if combat.hit_probability(w.cls, b.cls, game) > 0]
        if not able:
            continue
        mode = combat.standing_of(game, pid, w.fleet_id).get("targeting", "spread")
        if mode == "strongest":
            plan[w.id] = sorted(able, key=lambda b: (-b.cls, b.id))[0]
        elif mode == "weakest":
            plan[w.id] = sorted(able, key=lambda b: (b.cls, b.id))[0]
        else:
            pool = sorted(able, key=lambda b: (-b.cls, b.id))
            plan[w.id] = pool[rr % len(pool)]
            rr += 1
    # bases aim at attacking ships: warships first, spread
    base_plan: dict[str, Unit] = {}
    rr = 0
    for b in sorted(bases, key=lambda u: u.id):
        able = [a for a in attackers if combat.hit_probability(b.cls, a.cls, game) > 0]
        armed = [a for a in able if a.armed]
        pool = sorted(armed or able, key=lambda a: (-a.cls, a.id))
        if pool:
            base_plan[b.id] = pool[rr % len(pool)]
            rr += 1
    isw = "improved_ship_weaponry" in game.player(pid).techs
    killed_bases, killed_ships = {}, {}
    purpose = f"colony {system.name} r{rnd}"

    def ships_fire():
        done = set()
        for w in sorted(warships, key=lambda u: (plan[u.id].id if u.id in plan else "", u.id)):
            if w.id not in plan or w.id in killed_ships:
                continue                                # (a ship the Badgers' bases destroyed first does not fire)
            t = plan[w.id]
            if t.id in done:
                continue
            hit = combat.shoot(game, w.cls, t.cls, owner, isw, f"{purpose} {w.id}->{t.id}")
            if hit:
                killed_bases[t.id] = t
                done.add(t.id)

    def bases_fire():
        done = set()
        for b in sorted(bases, key=lambda u: (base_plan[u.id].id if u.id in base_plan else "", u.id)):
            if b.id not in base_plan or b.id in killed_bases:
                continue                                # (a base the Badgers destroyed first does not fire)
            t = base_plan[b.id]
            if t.id in done:
                continue
            if combat.shoot(game, b.cls, t.cls, pid, False, f"{purpose} {b.id}->{t.id}"):
                killed_ships[t.id] = t
                done.add(t.id)

    # simultaneous unless one side are Badgers (rule G), who fire first
    if advantages.fires_first(game, owner) and not advantages.fires_first(game, pid):
        bases_fire()
        ships_fire()
    elif advantages.fires_first(game, pid):
        ships_fire()
        bases_fire()
    else:
        ships_fire()
        killed = dict(killed_bases)
        killed_bases.clear()                            # simultaneous: every base still fires this round
        bases_fire()
        killed_bases.update(killed)
    return list(killed_ships.values()), list(killed_bases.values())


# -- ravaging (rule 4.4.10) -----------------------------------------------------------------------

RAVAGE_RATE = {"corvette": 1, "cruiser": 3, "dreadnought": 5, "patrol_boat": 1, "gunboat": 3, "monitor": 5}


def ravage_limit(game: Game, star: str, pid: str) -> int:
    """How many million people this player's warships at `star` can kill this turn."""
    return sum(RAVAGE_RATE.get(t, 0) * n for f in game.fleets.values() if f.owner == pid and f.at == star
               for t, n in f.ships.items())


def check_ravage(game: Game, pid: str, o) -> str | None:
    """Checks at submission time. The colony may still be under attack (conquest is checked when the order runs)."""
    if o.count < 1:
        return "ravage needs a count of at least 1 million"
    system = game.systems.get(o.star)
    if system is None or pid not in system.explored_by or not system.planets:
        return f"you know no planets at {o.star}"
    if not (0 <= o.planet < len(system.planets)) or system.planets[o.planet].colony is None:
        return f"there is no colony at {o.star} planet {o.planet + 1}"
    c = system.planets[o.planet].colony
    what = "ravage" if type(o).__name__ == "RavageOrder" else "destroy the factories of"
    if c.owner == pid and c.conqueror is None:
        return f"you cannot {what} your own colony"
    if c.conqueror not in (None, pid):
        return f"that colony is held by someone else"
    return None


def check_destroy_factories(game: Game, pid: str, o) -> str | None:
    if o.count < 1:
        return "destroying factories needs a count of at least 1"
    return check_ravage(game, pid, o) if o.count >= 1 else None


def destroy_factories(game: Game, order_sets: dict[str, OrderSet]) -> list[dict]:
    """The holder of a conquered colony destroys some or all of its factories (rule 4.4.10). Runs at the end of the
    turn, after colony attacks, so a colony conquered this turn qualifies."""
    from .orders import DestroyFactoriesOrder
    events = []
    for pid in sorted(order_sets):
        for o in order_sets[pid].orders:
            if not isinstance(o, DestroyFactoriesOrder):
                continue
            system = game.systems.get(o.star)
            pl = system.planets[o.planet] if system and system.planets and 0 <= o.planet < len(system.planets) else None
            c = pl.colony if pl else None
            if c is None or c.conqueror != pid:
                events.append({"type": "factories_failed", "player": pid, "star": o.star, "planet": o.planet,
                               "reason": "you do not hold that colony as conqueror"})
                continue
            n = max(0, min(o.count, c.factories))
            c.factories -= n
            events.append({"type": "factories_destroyed", "participants": [pid, c.owner], "by": pid, "owner": c.owner,
                           "star": o.star, "planet": o.planet, "destroyed": n, "asked": o.count, "factories": c.factories})
    return events


def ravage(game: Game, order_sets: dict[str, OrderSet]) -> list[dict]:
    """Run ravage orders after colony attacks, so a colony conquered this turn can be ravaged at once. Orders for the
    same star share the player's limit, in the order given."""
    from .orders import RavageOrder
    events = []
    for pid in sorted(order_sets):
        used: dict[str, int] = {}
        for o in order_sets[pid].orders:
            if not isinstance(o, RavageOrder):
                continue
            system = game.systems.get(o.star)
            pl = system.planets[o.planet] if system and system.planets and 0 <= o.planet < len(system.planets) else None
            c = pl.colony if pl else None
            if c is None or c.conqueror != pid:
                events.append({"type": "ravage_failed", "player": pid, "star": o.star, "planet": o.planet,
                               "reason": "you do not hold that colony as conqueror"})
                continue
            left = ravage_limit(game, o.star, pid) - used.get(o.star, 0)
            killed = max(0, min(o.count, left, c.population))
            if not killed:
                events.append({"type": "ravage_failed", "player": pid, "star": o.star, "planet": o.planet,
                               "reason": "no warships left there to do it"})
                continue
            used[o.star] = used.get(o.star, 0) + killed
            c.population -= killed
            events.append({"type": "ravaged", "participants": [pid, c.owner], "by": pid, "owner": c.owner, "star": o.star,
                           "planet": o.planet, "killed": killed, "asked": o.count, "population": c.population})
            if c.population <= 0:
                pl.colony = None
                events.append({"type": "colony_abandoned", "participants": [pid, c.owner], "star": o.star, "planet": o.planet})
    return events


# -- end of turn ---------------------------------------------------------------------------------------

def end_of_turn(game: Game, gmap: GameMap) -> list[dict]:
    events = []
    for system in sorted(game.systems.values(), key=lambda s: s.name):
        for idx, pl in enumerate(system.planets or []):
            c = pl.colony
            if c is None:
                continue
            # conquest upkeep
            if c.conqueror is not None and not warships_in(game, system.name, c.conqueror):
                owner_ships = warships_in(game, system.name, c.owner)
                rivals = [p.id for p in game.players
                          if p.id not in (c.owner, c.conqueror) and warships_in(game, system.name, p.id)]
                if not owner_ships and len(rivals) == 1:
                    c.conqueror, c.conquered_turn = rivals[0], game.turn
                    events.append({"type": "colony_conquered", "participants": [c.owner, rivals[0]], "star": system.name,
                                   "planet": idx, "by": rivals[0]})
                else:
                    c.conqueror, c.conquered_turn = None, None
                    events.append({"type": "colony_reverted", "participants": [c.owner], "star": system.name, "planet": idx})
            # capacity
            cap = advantages.capacity(game, system, pl, c.owner)      # rule G: Bwbach hold more
            if c.population > cap:
                lost = c.population - cap
                c.population = cap
                events.append({"type": "overpopulation", "participants": [c.owner], "star": system.name,
                               "planet": idx, "lost": lost})
            # abandoned
            if c.population <= 0:
                pl.colony = None
                events.append({"type": "colony_abandoned", "participants": [c.owner], "star": system.name, "planet": idx})
    return events
