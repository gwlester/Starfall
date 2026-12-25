"""Order validation and simultaneous movement in real distance (turn-resolution sections 2 and 3)."""
from __future__ import annotations

import copy

from . import fleets as fleetnames
from . import rules, space, travel
from .gamemap import GameMap, Star
from .orders import DissolveOrder, MergeOrder, MoveOrder, OrderSet, SplitOrder
from .space import EPS, Point, dist
from .state import NEUTRAL, Fleet, Game

TASK_FORCE_LIMIT = 15
BASE_RANGE = 8.0
ADVANCED_RANGE = 12.0
ENTER_COST = 1.0           # a fleet entering the map spends this much of its first move getting on
MAX_WAYPOINTS = 12


# -- small helpers -----------------------------------------------------------

def _techs(game: Game, pid: str) -> set[str]:
    return set(game.player(pid).techs)


def fleet_speed(game: Game, f: Fleet) -> int:
    """A fleet's speed: the owner's, plus 1 for a scouts-only fleet with Scout + 1 Speed (expanded variant)."""
    s = speed_of(game, f.owner)
    if f.ships and set(f.ships) == {"scout"} and "scout_speed_plus_1" in _techs(game, f.owner):
        s += 1
    return s


def immobile(f: Fleet) -> bool:
    """Does the fleet hold a ship without stardrive (expanded variant)? Such a fleet cannot move."""
    return any(f.ships.get(t) for t in rules.IMMOBILE)


def speed_of(game: Game, pid: str) -> int:
    return rules.ship_speed(_techs(game, pid))


def range_limit(game: Game, pid: str) -> float | None:
    if pid == NEUTRAL:
        return None                                       # neutral ships are not tied to command posts
    t = _techs(game, pid)
    if "unlimited_ship_range" in t:
        return ADVANCED_RANGE if rules.opt(game, "E_range_12") else None   # rule E: range 12 instead of unlimited
    return ADVANCED_RANGE if "advanced_ship_range" in t else BASE_RANGE


def has_free_orders(game: Game, pid: str) -> bool:
    return "unlimited_ship_communication" in _techs(game, pid)


def entry_point(game: Game, gmap: GameMap, pid: str) -> Point:
    return gmap.entries[game.player(pid).entry]


def range_sources(game: Game, gmap: GameMap, pid: str) -> list[Point]:
    """Places that supply command range: own colonies and the own entry point (hidden mode)."""
    srcs = {gmap.stars[system.name].pos for system, planet in game.colonies_of(pid) if planet.colony.conqueror is None}
    srcs.add(entry_point(game, gmap, pid))
    return sorted(srcs)


def in_range(game: Game, gmap: GameMap, pid: str, p: Point) -> bool:
    limit = range_limit(game, pid)
    if limit is None:
        return True
    return any(dist(src, p) <= limit + EPS for src in range_sources(game, gmap, pid))


def is_range_limited(fleet: Fleet) -> bool:
    """Scouts are never tied to command range; any other ship type in the fleet limits it."""
    return any(t != "scout" and n > 0 for t, n in fleet.ships.items())


def are_enemies(game: Game, a: str, b: str) -> bool:
    return a != b  # alliances arrive later


def fmt_point(p: Point) -> str:
    return "(" + ", ".join(f"{v:.1f}".replace("-", "\u2212") for v in p) + ")"


def start_of(game: Game, gmap: GameMap, f: Fleet) -> Point:
    """Where a fleet's next move begins (the entry point for a fleet still off the map)."""
    return f.pos if f.pos is not None else entry_point(game, gmap, f.owner)


def turn_stops(game: Game, gmap: GameMap, f: Fleet, route: list[Point] | None = None, max_turns: int = 80) -> list[Point]:
    """Where the fleet will be at the end of each coming turn if nothing interferes (for planning and display)."""
    speed = float(fleet_speed(game, f))
    pos = start_of(game, gmap, f)
    route = list(f.route if route is None else route)
    off_map = f.pos is None
    out: list[Point] = []
    for _ in range(max_turns):
        if off_map:
            route = route[1:] if route and dist(route[0], pos) <= EPS else route
            budget = speed - ENTER_COST
            off_map = False
        else:
            budget = speed
        if not route:
            if not out and budget < speed:
                out.append(pos)
            break
        plan = travel.plan_turn(gmap, pos, route, budget)
        pos, route = plan.points[-1], route[plan.consumed:]
        if route and plan.length <= EPS:
            break                                    # cannot move at all (should not happen)
        out.append(pos)
        if not route:
            break
    return out


# -- reorganization ------------------------------------------------------------

def _apply_reorg(game: Game, pid: str, order) -> str | None:
    """Apply one split / merge / dissolve order to `game`. Returns an error message or None."""
    if isinstance(order, SplitOrder):
        f = game.fleets.get(order.fleet_id)
        if not f or f.owner != pid:
            return f"no such fleet {order.fleet_id!r}"
        if order.new_id in game.fleets:
            return f"fleet id {order.new_id!r} already exists"
        if not order.ships or any(n <= 0 for n in order.ships.values()):
            return "split needs positive ship counts"
        for t, n in order.ships.items():
            if f.ships.get(t, 0) < n:
                return f"fleet {f.id} has only {f.ships.get(t, 0)} {t}"
        if sum(order.ships.values()) == f.total():
            return "cannot split off every ship"
        if rules.opt(game, "A_groups_of_5"):                  # rule A option: transports move in groups of 5
            for t in ("transport", "transport_cet"):
                n = order.ships.get(t, 0)
                if n % 5 and n != f.ships.get(t, 0):
                    return "transports move in groups of 5"
        try:
            name = fleetnames.clean_name(order.name) if order.name else None
        except ValueError as e:
            return str(e)
        if name and fleetnames.name_taken(game, pid, name):
            return f"you already have a fleet called '{name}'"
        for t, n in order.ships.items():
            f.ships[t] -= n
            if f.ships[t] == 0:
                del f.ships[t]
        name = name or fleetnames.default_name(game, pid, order.ships)
        game.fleets[order.new_id] = Fleet(
            order.new_id, pid, dict(order.ships), f.pos, f.at, f.destination, list(f.route), f.last_star, False, f.arrived_turn,
            name, dict(f.standing), f.plague,                     # a split keeps the parent's standing overrides
        )
        return None
    if isinstance(order, MergeOrder):
        ids = order.fleet_ids
        if len(ids) < 2 or len(set(ids)) != len(ids):
            return "merge needs two or more different fleets"
        fleets = [game.fleets.get(i) for i in ids]
        if any(f is None or f.owner != pid for f in fleets):
            return "merge names a fleet you do not own"
        if len({(f.at, f.pos) for f in fleets}) != 1:
            return "fleets must be in the same place to merge"
        if order.new_id in game.fleets and order.new_id not in ids:
            return f"fleet id {order.new_id!r} already exists"
        n_tf = sum(1 for f in game.fleets.values() if f.owner == pid and f.is_task_force)
        n_tf -= sum(1 for f in fleets if f.is_task_force)
        if n_tf + 1 > TASK_FORCE_LIMIT:
            return f"at most {TASK_FORCE_LIMIT} task forces"
        ships: dict[str, int] = {}
        for f in fleets:
            for t, n in f.ships.items():
                ships[t] = ships.get(t, 0) + n
        base = fleets[0]
        try:
            name = fleetnames.clean_name(order.name) if order.name else None
        except ValueError as e:
            return str(e)
        for i in ids:
            del game.fleets[i]
        if name and fleetnames.name_taken(game, pid, name):
            return f"you already have a fleet called '{name}'"
        name = name or fleetnames.default_name(game, pid, ships, task_force=True)
        same = all(f.standing == base.standing for f in fleets)  # overrides survive a merge only if all agree
        game.fleets[order.new_id] = Fleet(order.new_id, pid, ships, base.pos, base.at, None, [], base.last_star, True,
                                          max((f.arrived_turn or 0) for f in fleets) or None, name,
                                          dict(base.standing) if same else {}, max(f.plague for f in fleets))
        return None
    if isinstance(order, DissolveOrder):
        f = game.fleets.get(order.fleet_id)
        if not f or f.owner != pid:
            return f"no such fleet {order.fleet_id!r}"
        if not f.is_task_force:
            return "only a task force can be dissolved"
        new_ids = {t: order.new_ids.get(t, f"{f.id}.{t}") for t in f.ships}
        if any(i in game.fleets and i != f.id for i in new_ids.values()) or len(set(new_ids.values())) != len(new_ids):
            return "new fleet ids clash with existing fleets"
        del game.fleets[f.id]
        for t, n in f.ships.items():
            game.fleets[new_ids[t]] = Fleet(new_ids[t], pid, {t: n}, f.pos, f.at, None, [], f.last_star, False, f.arrived_turn,
                                            fleetnames.default_name(game, pid, {t: n}), dict(f.standing), f.plague)
        return None
    return None


# -- move validation -------------------------------------------------------------

def parse_destination(gmap: GameMap, dest) -> tuple[Point, Star | None]:
    """A destination is a star name or an [x, y] point (a point on a star is that star)."""
    if isinstance(dest, str):
        if dest not in gmap.stars:
            raise ValueError(f"no star called {dest!r}")
        return gmap.stars[dest].pos, gmap.stars[dest]
    try:
        x, y = float(dest[0]), float(dest[1])
    except (TypeError, ValueError, IndexError, KeyError):
        raise ValueError("destination must be a star name or [x, y]") from None
    p = (x, y)
    lo_x, lo_y, hi_x, hi_y = gmap.bounds
    if not (lo_x - 1 <= x <= hi_x + 1 and lo_y - 1 <= y <= hi_y + 1):
        raise ValueError("destination is off the map")
    star = gmap.star_near(p, 0.05)
    return (star.pos, star) if star else (p, None)


def default_route(gmap: GameMap, start: Point, dest: Point) -> list[Point]:
    """Shortest way from start to dest that does not cut through a cloud (the start point is not included)."""
    return gmap.obstacles.route(start, dest)[1:]


def _plan_move(game: Game, gmap: GameMap, pid: str, order: MoveOrder):
    """Check a move order and return (error, route, star). `route` lists the waypoints to visit, ending at the destination."""
    fleet = game.fleets.get(order.fleet_id)
    if fleet is None or fleet.owner != pid:
        return f"no such fleet {order.fleet_id!r}", None, None
    free = has_free_orders(game, pid)
    off_map = fleet.pos is None
    start = start_of(game, gmap, fleet)
    if order.destination is not None and immobile(fleet):
        return "patrol boats, gunboats and monitors cannot leave their star (split them off first)", None, None

    if not off_map and not free and fleet.destination is not None and fleet.at is None:
        return "fleet is in transit and cannot be redirected until it reaches a star", None, None
    if order.destination is None:
        return None, [], None
    try:
        dest, star = parse_destination(gmap, order.destination)
    except ValueError as e:
        return str(e), None, None
    if not free:
        if star is None:
            return "destination must be a star", None, None
        if not off_map and fleet.at is None:
            return "fleet must be at a star to receive orders", None, None
    if star is not None and fleet.last_star == star.name and not free:
        return "cannot return to the star just left", None, None
    if not off_map and dist(start, dest) <= EPS:
        return "already there", None, None

    if order.route:
        try:
            wps = [(float(r[0]), float(r[1])) for r in order.route]
        except (TypeError, ValueError, IndexError):
            return "route must be a list of [x, y] points", None, None
        if len(wps) > MAX_WAYPOINTS:
            return f"at most {MAX_WAYPOINTS} waypoints", None, None
        if dist(wps[-1], dest) > 0.05:
            return "route must end at the destination", None, None
        wps[-1] = dest
    else:
        wps = default_route(gmap, start, dest)
    route = ([start] if off_map else []) + wps          # an off-map fleet's route starts at the entry point

    if is_range_limited(fleet) and range_limit(game, pid) is not None:
        for p in turn_stops(game, gmap, fleet, route):
            if not in_range(game, gmap, pid, p):
                return f"move would end out of command range at {fmt_point(p)}", None, None
    return None, route, star


def validate_orders(game: Game, gmap: GameMap, pid: str, order_set: OrderSet) -> list[tuple[int, str]]:
    """Dry-run an order set. Returns (index, message) for each rejected order; game is not changed."""
    scratch = copy.deepcopy(game)
    return _run_orders(scratch, gmap, pid, order_set)


def reorg_block(game: Game, pid: str, o) -> str | None:
    """Capture the Flag: may these fleets not be reorganized because a capital is travelling?"""
    from . import capital
    ids = list(o.fleet_ids) if isinstance(o, MergeOrder) else [o.fleet_id]
    return capital.in_transit_block(game, pid, ids) or (
        "the fleet carrying your capital cannot be reorganized" if capital.carrier(game, pid) in ids else None)


def _run_orders(game: Game, gmap: GameMap, pid: str, order_set: OrderSet) -> list[tuple[int, str]]:
    errors: list[tuple[int, str]] = []
    if game.player(pid).status != "active":
        return [(0, "player is not active")]
    from . import capital
    for i, o in enumerate(order_set.orders):
        if isinstance(o, (SplitOrder, MergeOrder, DissolveOrder)):
            err = reorg_block(game, pid, o) or _apply_reorg(game, pid, o)
            if err:
                errors.append((i, err))
    for i, o in enumerate(order_set.orders):
        if isinstance(o, MoveOrder):
            err = capital.in_transit_block(game, pid, [o.fleet_id])
            if err:
                errors.append((i, err))
                continue
            err, route, star = _plan_move(game, gmap, pid, o)
            if err:
                errors.append((i, err))
                continue
            f = game.fleets[o.fleet_id]
            if o.destination is None:
                f.destination, f.route = None, []
            else:
                f.destination, f.route = (star.name if star else None), list(route)
    return errors


# -- simultaneous resolution -------------------------------------------------------

class _Mover:
    """One fleet's plan for this turn."""
    __slots__ = ("fid", "speed", "points", "consumed", "entry", "stop_at", "stop_d", "stop_why")

    def __init__(self, fid, speed, points, consumed):
        self.fid, self.speed, self.points, self.consumed = fid, speed, points, consumed
        self.entry = []              # (distance along points, star name, is_destination)
        self.stop_at = None          # star name where it gets stopped
        self.stop_d = None
        self.stop_why = None


def _pos_at(m: _Mover, t: float) -> Point:
    d = m.speed * t
    if m.stop_d is not None:
        d = min(d, m.stop_d)
    return travel.position_at(m.points, d)


def resolve_movement(game: Game, gmap: GameMap, order_sets: dict[str, OrderSet]) -> list[dict]:
    """Apply everyone's orders and move all fleets for this turn. Returns events."""
    events: list[dict] = []
    for pid in sorted(order_sets):
        errors = _run_orders(game, gmap, pid, order_sets[pid])
        for idx, msg in errors:
            events.append({"type": "order_rejected", "player": pid, "index": idx, "reason": msg})

    movers: dict[str, _Mover] = {}
    for fid, f in sorted(game.fleets.items()):
        if game.player(f.owner).status in ("removed",) or not f.route:
            continue
        speed = float(fleet_speed(game, f))
        start, route = start_of(game, gmap, f), list(f.route)
        budget = speed
        if f.pos is None:                                   # getting onto the map costs part of the move
            route = route[1:] if route and dist(route[0], start) <= EPS else route
            budget -= ENTER_COST
        plan = travel.plan_turn(gmap, start, route, budget)
        points = plan.points
        # A persisted route may now lead out of command range (e.g. after a colony was lost): stop earlier.
        if is_range_limited(f) and range_limit(game, f.owner) is not None and not in_range(game, gmap, f.owner, points[-1]):
            total = space.path_length(points)
            d = total
            while d > 0 and not in_range(game, gmap, f.owner, travel.position_at(points, d)):
                d -= 0.05
            d = max(d, 0.0)
            points = _truncate(points, d)
            events.append({"type": "stopped", "fleet": fid, "name": f.name, "owner": f.owner, "reason": "range"})
        m = _Mover(fid, speed, points, plan.consumed)
        # Which star zones does the travel enter, and where?
        dest_star = f.destination if (f.destination and route and dist(route[-1], gmap.stars[f.destination].pos) <= EPS) else None
        for star in gmap.stars.values():
            if f.at == star.name:
                continue
            d = travel.zone_entry(points, star.pos)
            if d is not None:
                m.entry.append((d, star.name, star.name == dest_star))
        movers[fid] = m

    # Execute by time: a fleet with speed s is d/s of the way through the turn after travelling distance d.
    pending = sorted(((d / m.speed, fid, name, is_dest) for fid, m in movers.items() for d, name, is_dest in m.entry))
    i = 0
    while i < len(pending):
        t = pending[i][0]
        group = []
        while i < len(pending) and pending[i][0] <= t + 1e-9:
            group.append(pending[i])
            i += 1
        decided = []
        for _, fid, name, is_dest in group:
            m = movers[fid]
            if m.stop_at is not None:
                continue
            if is_dest:
                decided.append((fid, name, "arrived"))
                continue
            f = game.fleets[fid]
            if _enemy_present(game, gmap, movers, f, gmap.stars[name], t):
                decided.append((fid, name, "enemy"))
        for fid, name, why in decided:
            m = movers[fid]
            if m.stop_at is None:
                m.stop_at = name
                m.stop_d = next(d for d, n, _ in m.entry if n == name)
                m.stop_why = why
                if why == "enemy":
                    events.append({"type": "stopped", "fleet": fid, "name": game.fleets[fid].name,
                                   "owner": game.fleets[fid].owner, "star": name, "reason": "enemy"})

    for fid, m in movers.items():
        f = game.fleets[fid]
        old = f.pos
        if f.at is not None:
            f.last_star = f.at
        if m.stop_at is not None:
            star = gmap.stars[m.stop_at]
            end = star.pos
            consumed_d = m.stop_d
            f.route = [] if m.stop_why == "arrived" else _remaining_route(f.route, m.points, consumed_d, from_offmap=old is None)
            f.pos, f.at = end, star.name
            if f.destination == star.name and not f.route:
                f.destination = None
                events.append({"type": "arrived", "fleet": fid, "name": f.name, "owner": f.owner, "star": star.name})
            elif f.destination == star.name:
                f.destination = None
            f.arrived_turn = game.turn
        else:
            end = m.points[-1]
            f.route = _remaining_route(f.route, m.points, space.path_length(m.points), from_offmap=old is None)
            f.pos, f.at = end, None
            f.arrived_turn = game.turn
        events.append({"type": "move", "fleet": fid, "name": f.name, "owner": f.owner,
                       "from": list(old) if old else None, "to": list(f.pos), "at": f.at})
    return events


def _truncate(points: list[Point], d: float) -> list[Point]:
    out = [points[0]]
    left = d
    for a, b in zip(points, points[1:]):
        seg = dist(a, b)
        if left >= seg - EPS:
            out.append(b)
            left -= seg
        else:
            if left > EPS:
                out.append(space.lerp(a, b, left / seg))
            break
    return out


def _remaining_route(route: list[Point], points: list[Point], d: float, from_offmap: bool) -> list[Point]:
    """The waypoints not yet reached after travelling distance d along `points` (which started at the fleet)."""
    rest = list(route[1:] if from_offmap and route else route)
    # Walk the original route from the start and drop the waypoints within distance d.
    cum = 0.0
    prev = points[0]
    out = []
    for wp in rest:
        cum += dist(prev, wp)
        prev = wp
        if cum > d + 1e-7:
            out.append(wp)
    return out


def _enemy_present(game: Game, gmap: GameMap, movers: dict[str, _Mover], f: Fleet, star: Star, t: float) -> bool:
    for o in game.fleets.values():
        if o.id == f.id or not are_enemies(game, f.owner, o.owner):
            continue
        m = movers.get(o.id)
        if m is not None:
            p = _pos_at(m, t)
        elif o.pos is not None:
            p = o.pos
        else:
            continue
        if dist(p, star.pos) <= space.STAR_RADIUS + 1e-7:
            return True
    return False
