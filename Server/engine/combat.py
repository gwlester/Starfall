"""Ship combat (turn-resolution section 5)."""
from __future__ import annotations

from dataclasses import dataclass, field

import math

from . import advantages, movement, rules, space
from .gamemap import GameMap
from .movement import are_enemies
from .space import dist
from .orders import OrderSet, StandingOrder
from .rules import standard
from .state import NEUTRAL, Fleet, Game

WARSHIP_CLASS = {"corvette": 1, "cruiser": 2, "dreadnought": 3,
                 "patrol_boat": 1, "gunboat": 2, "monitor": 3}          # (the last three: expanded variant, immobile)
UNARMED = ("scout", "transport", "transport_cet")
SHIP_CLASS = {"scout": 0, "transport": 0, "transport_cet": 0, **WARSHIP_CLASS}
MAX_ROUNDS = 200
STALEMATE_ROUNDS = 3
TARGETING = ("spread", "strongest", "weakest")


# -- standing orders ---------------------------------------------------------------

FLEET_KEYS = ("targeting", "withdraw", "colony_attack")
DEFAULT = "default"          # in a fleet override: go back to the empire-wide order


def standing_of(game: Game, pid: str, fleet_id: str | None = None) -> dict:
    """The standing orders that apply to one fleet: the player's, with that fleet's overrides on top."""
    st = game.player(pid).standing
    f = game.fleets.get(fleet_id) if fleet_id else None
    return {**st, **f.standing} if f is not None and f.standing else st


def check_standing(so: StandingOrder) -> str | None:
    if so.fleet_id is not None:
        if so.destroy_factories is not None:
            return "destroying factories is an empire-wide order, not a fleet one"
        so = StandingOrder(**{k: (None if getattr(so, k) == DEFAULT else getattr(so, k)) for k in FLEET_KEYS})
    if so.targeting is not None and so.targeting not in TARGETING:
        return f"targeting must be one of {TARGETING}"
    if so.withdraw is not None:
        w = so.withdraw
        mode = w.get("mode")
        if mode not in ("never", "rounds", "ratio"):
            return "withdraw mode must be never, rounds or ratio"
        if mode == "rounds" and not (isinstance(w.get("n"), int) and w["n"] >= 1):
            return "withdraw after N rounds needs n >= 1"
        if mode == "ratio" and not (isinstance(w.get("ratio"), (int, float)) and w["ratio"] > 0):
            return "withdraw ratio must be positive"
    if so.colony_attack is not None:
        c = so.colony_attack
        if not isinstance(c.get("attack"), bool):
            return "colony_attack.attack must be true or false"
        if c.get("stop_after") is not None and not (isinstance(c["stop_after"], int) and c["stop_after"] >= 1):
            return "colony_attack.stop_after must be a whole number >= 1"
    return None


def apply_standing_orders(game: Game, order_sets: dict[str, OrderSet], late: bool = False) -> list[dict]:
    """Empire-wide orders and overrides for fleets that exist now. Called again (late=True) after movement, for
    overrides naming fleets this turn's splits and merges made."""
    events = []
    for pid in sorted(order_sets):
        for i, o in enumerate(order_sets[pid].orders):
            if not isinstance(o, StandingOrder):
                continue
            f = game.fleets.get(o.fleet_id) if o.fleet_id else None
            if late and (o.fleet_id is None or getattr(o, "_done", False)):
                continue
            if o.fleet_id is not None and (f is None or f.owner != pid):
                if late:
                    events.append({"type": "order_rejected", "player": pid, "index": i,
                                   "reason": f"standing order for fleet {o.fleet_id!r}: no such fleet of yours"})
                continue
            err = check_standing(o)
            if err:
                if not late:
                    events.append({"type": "order_rejected", "player": pid, "index": i, "reason": err})
                o._done = True
                continue
            o._done = True
            if f is not None:
                for key in FLEET_KEYS:
                    v = getattr(o, key)
                    if v == DEFAULT:
                        f.standing.pop(key, None)
                    elif v is not None:
                        f.standing[key] = v
                continue
            st = game.player(pid).standing
            for key in ("targeting", "withdraw", "colony_attack", "destroy_factories"):
                v = getattr(o, key)
                if v is not None:
                    st[key] = v
    return events


# -- hit chances -------------------------------------------------------------------------

_TABLE = None


def _spec(attacker_class: int, target_class: int, game: Game | None = None) -> str:
    global _TABLE
    if _TABLE is None:
        _TABLE = standard()["attack_table"]["table"]
    if attacker_class <= 0:
        return "none"                                   # (rule D can shift a corvette down to a scout)
    if attacker_class == 2 and target_class == 1 and rules.opt(game, "B_stronger_class2"):
        return "d6:3"                                   # rule B: class 2 hits class 1 on 1-3
    return _TABLE[str(attacker_class)][str(target_class)]


def hit_probability(attacker_class: int, target_class: int, game: Game | None = None) -> float:
    spec = _spec(attacker_class, target_class, game)
    if spec == "auto":
        return 1.0
    if spec == "none":
        return 0.0
    if spec == "2d6_10":
        return 3 / 36
    return int(spec.split(":")[1]) / 6


def shoot(game: Game, attacker_class: int, target_class: int, target_owner: str, isw: bool, purpose: str) -> bool:
    """One unit's barrage at one target: a second shot with Improved Ship Weaponry; against a target whose owner has
    Improved Defense (expanded variant) only one shot, and a shooter without Improved Ship Weaponry has its barrage
    prevented on 1-3 (50%)."""
    defended = "improved_defense" in game.player(target_owner).techs
    if defended and not isw and game.rng.roll(6, purpose + " (improved defense)") <= 3:
        return False
    hit = _roll_hit(game, attacker_class, target_class, purpose)
    if not hit and isw and not defended:
        hit = _roll_hit(game, attacker_class, target_class, purpose + " (second shot)")
    return hit


def _roll_hit(game: Game, attacker_class: int, target_class: int, purpose: str) -> bool:
    spec = _spec(attacker_class, target_class, game)
    if spec == "auto":
        return True
    if spec == "none":
        return False
    if spec == "2d6_10":
        a = game.rng.roll(6, purpose)
        b = game.rng.roll(6, purpose)
        return a + b == 10
    return game.rng.roll(6, purpose) <= int(spec.split(":")[1])


# -- battle model -------------------------------------------------------------------------

@dataclass(eq=False)
class Unit:
    id: str
    owner: str
    fleet_id: str
    type: str
    cls: int

    @property
    def armed(self) -> bool:
        return self.type in WARSHIP_CLASS


@dataclass
class Battle:
    star: str
    sides: list[str]
    arrived: set[str] = field(default_factory=set)
    units: list[Unit] = field(default_factory=list)
    rounds: int = 0
    quiet_rounds: int = 0
    log: list[dict] = field(default_factory=list)
    withdrew: list[dict] = field(default_factory=list)


def _units_of(game: Game, star: str, pid: str) -> list[Unit]:
    units = []
    for f in sorted(game.fleets.values(), key=lambda f: f.id):
        if f.owner == pid and f.at == star:
            for t in sorted(f.ships):
                for i in range(f.ships[t]):
                    units.append(Unit(f"{f.id}:{t}:{i}", pid, f.id, t, SHIP_CLASS[t]))
    return units


def _alive(b: Battle, pid: str) -> list[Unit]:
    return [u for u in b.units if u.owner == pid]


def _warships(b: Battle, pid: str) -> list[Unit]:
    return [u for u in b.units if u.owner == pid and u.armed]


def strength(b: Battle, pid: str) -> float:
    """Expected kills per round of `pid`'s warships against the enemy ships present."""
    enemies = [u for u in b.units if are_enemies_ids(pid, u.owner)]
    if not enemies:
        return 0.0
    total = 0.0
    for w in _warships(b, pid):
        total += sum(hit_probability(w.cls, e.cls) for e in enemies) / len(enemies)
    return total


def are_enemies_ids(a: str, b: str) -> bool:
    return a != b  # alliances arrive later


def find_battle_stars(game: Game, gmap: GameMap, skip: set[str] = frozenset()) -> list[str]:
    by_star: dict[str, set[str]] = {}
    for f in game.fleets.values():
        if f.at:
            by_star.setdefault(f.at, set()).add(f.owner)
    return sorted(h for h, owners in by_star.items() if len(owners) >= 2 and h not in skip)


# -- the battle itself -----------------------------------------------------------------------

def _plan_targets(game: Game, b: Battle) -> dict[str, Unit]:
    """Pick a target for every warship (unit id -> target unit), per the owner's targeting order."""
    plan: dict[str, Unit] = {}
    rr: dict[tuple[str, int], int] = {}
    for pid in sorted(b.sides):
        enemies = [u for u in b.units if are_enemies_ids(pid, u.owner)]
        for w in sorted(_warships(b, pid), key=lambda u: u.id):
            mode = standing_of(game, pid, w.fleet_id).get("targeting", "spread")
            able = [e for e in enemies if hit_probability(w.cls, e.cls, game) > 0]
            armed_able = [e for e in able if e.armed]
            pool = armed_able or able
            if not pool:
                continue
            if mode == "strongest":
                pool = sorted(pool, key=lambda e: (-e.cls, e.id))
                plan[w.id] = pool[0]
            elif mode == "weakest":
                pool = sorted(pool, key=lambda e: (e.cls, e.id))
                plan[w.id] = pool[0]
            else:  # spread: round robin, strongest class first
                pool = sorted(pool, key=lambda e: (-e.cls, e.id))
                k = (pid, w.cls)
                plan[w.id] = pool[rr.get(k, 0) % len(pool)]
                rr[k] = rr.get(k, 0) + 1
    return plan


def _fire_round(game: Game, b: Battle) -> dict[str, list[Unit]]:
    """One barrage round. Returns the units destroyed, grouped by the owner that lost them."""
    plan = _plan_targets(game, b)
    killed_by_side: dict[str, set[str]] = {pid: set() for pid in b.sides}
    destroyed: dict[str, Unit] = {}
    # simultaneous fire, except that Badgers (rule G) fire first: what they destroy does not shoot back
    first = [pid for pid in sorted(b.sides) if advantages.fires_first(game, pid)]
    early: set[str] = set()                                    # units the Badgers destroyed before anyone else fired
    for pid in first + [p for p in sorted(b.sides) if p not in first]:
        if first and pid == next((p for p in sorted(b.sides) if p not in first), None):
            early = set(destroyed)
        isw = "improved_ship_weaponry" in game.player(pid).techs
        shooters = [w for w in _warships(b, pid) if w.id in plan and w.id not in early]
        shooters.sort(key=lambda w: (plan[w.id].id, w.id))     # grouped by target
        for w in shooters:
            t = plan[w.id]
            if t.id in killed_by_side[pid]:
                continue                                       # target already dead: shot lost
            purpose = f"combat {b.star} r{b.rounds + 1} {w.id}->{t.id}"
            hit = shoot(game, w.cls, t.cls, t.owner, isw, purpose)
            if hit:
                killed_by_side[pid].add(t.id)
                destroyed[t.id] = t
    out: dict[str, list[Unit]] = {}
    for u in destroyed.values():
        out.setdefault(u.owner, []).append(u)
    return out


def _remove_units(game: Game, b: Battle, dead: list[Unit]) -> None:
    gone = {u.id for u in dead}
    for u in dead:
        f = game.fleets[u.fleet_id]
        f.ships[u.type] -= 1
        if f.ships[u.type] == 0:
            del f.ships[u.type]
    for fid in {u.fleet_id for u in dead}:
        if not game.fleets[fid].ships:
            del game.fleets[fid]
    b.units = [u for u in b.units if u.id not in gone]


def _should_withdraw(game: Game, b: Battle, pid: str, has_colony: bool, fleet_id: str | None = None) -> bool:
    """Does this side (or, with fleet_id, this one fleet of it, by its own withdraw order) leave now?"""
    enemies_armed = any(u.armed for u in b.units if are_enemies_ids(pid, u.owner))
    if not enemies_armed:
        return False
    if not _warships(b, pid):
        return True                                            # unarmed side leaves at the first chance
    if has_colony and pid not in b.arrived:
        return False                                           # defending our own colony: never
    if any(u.type in rules.IMMOBILE for u in _alive(b, pid) if fleet_id is None or u.fleet_id == fleet_id):
        return False                                           # ships without stardrive cannot leave
    w = standing_of(game, pid, fleet_id).get("withdraw", {"mode": "ratio", "ratio": 3.0})
    if w["mode"] == "never":
        return False
    if w["mode"] == "rounds":
        return b.rounds >= w["n"]
    mine = strength(b, pid)
    theirs = sum(strength(b, e) for e in b.sides if are_enemies_ids(pid, e) and _alive(b, e))
    return theirs > 0 and (mine == 0 or theirs >= w["ratio"] * mine)


def _own_colony_here(game: Game, star: str, pid: str) -> bool:
    s = game.system_at(star)
    return any(p.colony and p.colony.owner == pid and p.colony.conqueror is None for p in (s.planets or []))


def _withdraw_order(game: Game, b: Battle) -> list[str]:
    """Sides in the order they decide: arrivals first, fewer warships first, ties by a logged roll."""
    live = [p for p in b.sides if _alive(b, p)]
    keyed = []
    for p in live:
        keyed.append((0 if p in b.arrived else 1, len(_warships(b, p)),
                      game.rng.roll(1000, f"withdraw order tie {b.star}"), p))
    return [k[3] for k in sorted(keyed)]


def resolve_battle(game: Game, gmap: GameMap, star: str) -> dict:
    sides = sorted({f.owner for f in game.fleets.values() if f.at == star})
    b = Battle(star, sides)
    b.arrived = {f.owner for f in game.fleets.values() if f.at == star and f.arrived_turn == game.turn}
    for pid in sides:
        b.units += _units_of(game, star, pid)
    start = {pid: _count(b, pid) for pid in sides}

    # 5.1: nobody has warships -> no battle; arrivals leave.
    if not any(u.armed for u in b.units):
        leavers = _no_warship_leavers(game, b)
        for pid in leavers:
            b.withdrew.append(_retreat(game, gmap, b, pid))
        return _battle_event(game, b, start, "no_warships")

    outcome = "decided"
    while True:
        if b.rounds >= MAX_ROUNDS:
            outcome = "round_limit"
            break
        dead_by_owner = _fire_round(game, b)
        b.rounds += 1
        dead = [u for us in dead_by_owner.values() for u in us]
        b.log.append({"round": b.rounds, "destroyed": {o: _count_units(us) for o, us in dead_by_owner.items()}})
        _remove_units(game, b, dead)
        b.quiet_rounds = 0 if dead else b.quiet_rounds + 1

        live = [p for p in b.sides if _alive(b, p)]
        if len(live) <= 1:
            break
        if not any(u.armed for u in b.units):
            # only unarmed ships left everywhere: arrivals withdraw
            for pid in _no_warship_leavers(game, b):
                b.withdrew.append(_retreat(game, gmap, b, pid))
            outcome = "no_warships_left"
            break
        for pid in _withdraw_order(game, b):
            if not _alive(b, pid) or len([p for p in b.sides if _alive(b, p)]) <= 1:
                continue
            colony_here = _own_colony_here(game, star, pid)
            ids = sorted({u.fleet_id for u in _alive(b, pid)})
            if not any(game.fleets[i].standing.get("withdraw") for i in ids if i in game.fleets):
                if _should_withdraw(game, b, pid, colony_here):            # one order for the whole side
                    b.withdrew.append(_retreat(game, gmap, b, pid))
                continue
            leaving = {i for i in ids if _should_withdraw(game, b, pid, colony_here, i)}   # per-fleet overrides
            if leaving:
                b.withdrew.append(_retreat(game, gmap, b, pid, leaving))
        live = [p for p in b.sides if _alive(b, p)]
        if len(live) <= 1:
            break
        if b.quiet_rounds >= STALEMATE_ROUNDS:
            cands = [p for p in live if p in b.arrived]
            if not cands:
                outcome = "stalemate"
                break
            loser = min(cands, key=lambda p: (len(_warships(b, p)), game.rng.roll(1000, "stalemate tie"), p))
            b.withdrew.append(_retreat(game, gmap, b, loser))
            b.quiet_rounds = 0
            outcome = "stalemate_withdrawal"
    return _battle_event(game, b, start, outcome)


def _no_warship_leavers(game: Game, b: Battle) -> list[str]:
    live = [p for p in b.sides if _alive(b, p)]
    arrivals = [p for p in live if p in b.arrived]
    if len(arrivals) == len(live):          # everyone arrived: fewer ships leaves; a tie, all leave
        counts = {p: len(_alive(b, p)) for p in live}
        fewest = min(counts.values())
        losers = [p for p in live if counts[p] == fewest]
        return losers if len(losers) < len(live) or len(live) == 1 else live
    return arrivals


def _count(b: Battle, pid: str) -> dict[str, int]:
    return _count_units(_alive(b, pid))


def _count_units(units: list[Unit]) -> dict[str, int]:
    out: dict[str, int] = {}
    for u in units:
        out[u.type] = out.get(u.type, 0) + 1
    return out


def _battle_event(game: Game, b: Battle, start: dict, outcome: str) -> dict:
    return {
        "type": "battle", "star": b.star, "participants": list(b.sides),
        "arrived": sorted(b.arrived), "start": start, "rounds": b.log, "outcome": outcome,
        "withdrew": b.withdrew,
        "survivors": {p: _count(b, p) for p in b.sides if _alive(b, p)},
    }


# -- retreat ---------------------------------------------------------------------------------------

RETREAT_DISTANCE = 1.0


def _support_points(game: Game, gmap: GameMap, pid: str, here: space.Point) -> list[space.Point]:
    """Where a side retreats from: its colonies, else its entry point. Neutrals (a fallen empire's ships) have no entry point."""
    srcs = [gmap.stars[s.name].pos for s, pl in game.colonies_of(pid) if pl.colony.conqueror is None]
    return srcs or [here if pid == NEUTRAL else gmap.entries[game.player(pid).entry]]


def _retreat_point(game: Game, gmap: GameMap, here: space.Point, support: list[space.Point]) -> space.Point:
    """One unit from the star, directly away from the nearest supply (the original lets the opponent choose, so it is
    the worst direction for the retreater); nudged aside in 30 degree steps if that spot is a cloud or another star."""
    goal = min(support, key=lambda s: dist(here, s))
    base = math.atan2(here[1] - goal[1], here[0] - goal[0]) if dist(here, goal) > 1e-9 else 0.0
    lo_x, lo_y, hi_x, hi_y = gmap.bounds
    for step in range(0, 7):
        for sign in ((1,) if step == 0 else (1, -1)):
            ang = base + sign * math.radians(30 * step)
            p = (here[0] + RETREAT_DISTANCE * math.cos(ang), here[1] + RETREAT_DISTANCE * math.sin(ang))
            if not (lo_x - 1 <= p[0] <= hi_x + 1 and lo_y - 1 <= p[1] <= hi_y + 1):
                continue
            if gmap.in_cloud(p) or gmap.star_near(p, space.STAR_RADIUS + 0.01):
                continue
            return p
    return (here[0] + RETREAT_DISTANCE * math.cos(base), here[1] + RETREAT_DISTANCE * math.sin(base))


def _retreat(game: Game, gmap: GameMap, b: Battle, pid: str, only: set | None = None) -> dict:
    here = gmap.stars[b.star].pos
    dest = _retreat_point(game, gmap, here, _support_points(game, gmap, pid, here))
    moved = []
    for f in sorted(game.fleets.values(), key=lambda f: f.id):
        if f.owner == pid and f.at == b.star and (only is None or f.id in only):
            f.pos, f.at = dest, None
            f.arrived_turn = game.turn
            f.last_star = b.star
            _give_retreat_destination(game, gmap, f, b.star)
            moved.append(f.id)
    b.units = [u for u in b.units if u.owner != pid or (only is not None and u.fleet_id not in only)]
    return {"player": pid, "to": [round(dest[0], 3), round(dest[1], 3)], "fleets": moved,
            "names": [game.fleets[i].name for i in moved]}


def _give_retreat_destination(game: Game, gmap: GameMap, f: Fleet, left: str) -> None:
    """After a retreat, head for the nearest own colony (else the nearest star) other than the one just left."""
    f.destination, f.route = None, []
    own = [s.name for s, pl in game.colonies_of(f.owner) if pl.colony.conqueror is None and s.name != left]
    stars = [n for n in gmap.stars if n != left]
    for pool in (own, stars):
        if not pool:
            continue
        goal = min(pool, key=lambda n: (dist(f.pos, gmap.stars[n].pos), n))
        route = movement.default_route(gmap, f.pos, gmap.stars[goal].pos)
        if route:
            f.destination, f.route = goal, list(route)
            return


def resolve_combat(game: Game, gmap: GameMap, order_sets: dict[str, OrderSet] | None = None) -> list[dict]:
    """Fight every battle this turn, stars in name order."""
    events: list[dict] = []
    fought: set[str] = set()
    for _ in range(3):
        todo = find_battle_stars(game, gmap, fought)
        if not todo:
            break
        for h in todo:
            if len({f.owner for f in game.fleets.values() if f.at == h}) < 2:
                continue
            events.append(resolve_battle(game, gmap, h))
            fought.add(h)
    return events
