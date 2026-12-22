"""Order validation and simultaneous movement (turn-resolution sections 2 and 3)."""
from __future__ import annotations

import copy
from fractions import Fraction

from . import fleets as fleetnames
from . import hexgrid, pathfinding, rules
from .gamemap import GameMap
from .orders import DissolveOrder, MergeOrder, MoveOrder, OrderSet, SplitOrder
from .state import Fleet, Game

TASK_FORCE_LIMIT = 15
BASE_RANGE = 8
ADVANCED_RANGE = 12


# -- small helpers -----------------------------------------------------------

def _techs(game: Game, pid: str) -> set[str]:
    return set(game.player(pid).techs)


def speed_of(game: Game, pid: str) -> int:
    return rules.ship_speed(_techs(game, pid))


def range_limit(game: Game, pid: str) -> int | None:
    t = _techs(game, pid)
    if "unlimited_ship_range" in t:
        return None
    return ADVANCED_RANGE if "advanced_ship_range" in t else BASE_RANGE


def has_free_orders(game: Game, pid: str) -> bool:
    return "unlimited_ship_communication" in _techs(game, pid)


def range_sources(game: Game, gmap: GameMap, pid: str) -> list[hexgrid.Hex]:
    """Hexes that supply command range: own colonies and the own entry hex (hidden mode)."""
    srcs = {hexgrid.parse(system.hex) for system, planet in game.colonies_of(pid) if planet.colony.conqueror is None}
    srcs.add(gmap.entry_hexes[game.player(pid).entry])
    return sorted(srcs)


def in_range(game: Game, gmap: GameMap, pid: str, h: hexgrid.Hex) -> bool:
    limit = range_limit(game, pid)
    if limit is None:
        return True
    return any(hexgrid.distance(src, h) <= limit for src in range_sources(game, gmap, pid))


def is_range_limited(fleet: Fleet) -> bool:
    """Scouts are never tied to command range; any other ship type in the fleet limits it."""
    return any(t != "scout" and n > 0 for t, n in fleet.ships.items())


def entry_hex(game: Game, gmap: GameMap, pid: str) -> hexgrid.Hex:
    return gmap.entry_hexes[game.player(pid).entry]


def are_enemies(game: Game, a: str, b: str) -> bool:
    return a != b  # alliances arrive later


def steps_this_turn(start: hexgrid.Hex | None, steps: list[hexgrid.Hex], speed: int, clouds) -> int:
    """How many of the remaining `steps` a fleet takes this turn (cloud and speed rules)."""
    if not steps:
        return 0
    if start is not None and start in clouds and steps[0] in clouds:
        return 1                         # inside a cloud: one hex per turn
    for i, h in enumerate(steps[:speed]):
        if h in clouds:
            return 1 if i == 0 else i    # entering a cloud ends the move; otherwise wait next to it
    return min(len(steps), speed)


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
            order.new_id, pid, dict(order.ships), f.hex, f.destination, list(f.route), f.last_star, False, f.arrived_turn,
            name,
        )
        return None
    if isinstance(order, MergeOrder):
        ids = order.fleet_ids
        if len(ids) < 2 or len(set(ids)) != len(ids):
            return "merge needs two or more different fleets"
        fleets = [game.fleets.get(i) for i in ids]
        if any(f is None or f.owner != pid for f in fleets):
            return "merge names a fleet you do not own"
        if len({f.hex for f in fleets}) != 1:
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
        game.fleets[order.new_id] = Fleet(order.new_id, pid, ships, base.hex, None, [], base.last_star, True,
                                          max((f.arrived_turn or 0) for f in fleets) or None, name)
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
            game.fleets[new_ids[t]] = Fleet(new_ids[t], pid, {t: n}, f.hex, None, [], f.last_star, False, f.arrived_turn,
                                            fleetnames.default_name(game, pid, {t: n}))
        return None
    return None


# -- move validation -------------------------------------------------------------

def _plan_move(game: Game, gmap: GameMap, pid: str, order: MoveOrder):
    """Check a move order and return (error, steps). `steps` are the hexes to enter, in order."""
    fleet = game.fleets.get(order.fleet_id)
    if fleet is None or fleet.owner != pid:
        return f"no such fleet {order.fleet_id!r}", None
    free = has_free_orders(game, pid)
    off_map = fleet.hex is None
    start = entry_hex(game, gmap, pid) if off_map else hexgrid.parse(fleet.hex)

    if not off_map and not free and fleet.destination is not None and not gmap.is_star(start):
        return "fleet is in transit and cannot be redirected until it reaches a star", None
    if order.destination is None:
        return None, []
    try:
        dest = hexgrid.parse(order.destination)
    except ValueError as e:
        return str(e), None
    if not free:
        if not gmap.is_star(dest):
            return "destination must be a star", None
        if fleet.last_star and hexgrid.parse(fleet.last_star) == dest:
            return "cannot return to the star just left", None
        if not off_map and not gmap.is_star(start) and fleet.destination is None:
            return "fleet must be in a star hex to receive orders", None
    if not off_map and dest == start:
        return "already there", None

    # Route: full path including the starting point (the entry hex for off-map fleets).
    if order.route:
        try:
            route = [hexgrid.parse(r) for r in order.route]
        except ValueError as e:
            return str(e), None
        full = route if off_map else [start] + route
        if off_map and (not route or route[0] != start):
            return "off-map fleets must start their route at the entry hex", None
    else:
        full = pathfinding.default_route(gmap, start, dest)
        if full is None:
            return "no route to destination", None
    if full[0] != start or full[-1] != dest:
        return "route must start at the fleet and end at the destination", None
    if free:
        for a, b in zip(full, full[1:]):
            if hexgrid.distance(a, b) != 1:
                return "route is not contiguous", None
        if len(set(full)) != len(full):
            return "route repeats a hex", None
    elif not pathfinding.is_legal_route(gmap, full):
        return "route must be the shortest, detouring only around stars and clouds", None
    steps = full if off_map else full[1:]

    if is_range_limited(fleet) and range_limit(game, pid) is not None:
        speed = speed_of(game, pid)
        pos = None if off_map else start
        remaining = list(steps)
        while remaining:
            k = steps_this_turn(pos, remaining, speed, gmap.clouds)
            pos, remaining = remaining[k - 1], remaining[k:]
            if not in_range(game, gmap, pid, pos):
                return f"move would end out of command range at {hexgrid.label(pos)}", None
    return None, steps


def validate_orders(game: Game, gmap: GameMap, pid: str, order_set: OrderSet) -> list[tuple[int, str]]:
    """Dry-run an order set. Returns (index, message) for each rejected order; game is not changed."""
    scratch = copy.deepcopy(game)
    return _run_orders(scratch, gmap, pid, order_set)


def _run_orders(game: Game, gmap: GameMap, pid: str, order_set: OrderSet) -> list[tuple[int, str]]:
    errors: list[tuple[int, str]] = []
    if game.player(pid).status != "active":
        return [(0, "player is not active")]
    for i, o in enumerate(order_set.orders):
        if isinstance(o, (SplitOrder, MergeOrder, DissolveOrder)):
            err = _apply_reorg(game, pid, o)
            if err:
                errors.append((i, err))
    for i, o in enumerate(order_set.orders):
        if isinstance(o, MoveOrder):
            err, steps = _plan_move(game, gmap, pid, o)
            if err:
                errors.append((i, err))
                continue
            f = game.fleets[o.fleet_id]
            if o.destination is None:
                f.destination, f.route = None, []
            else:
                f.destination, f.route = o.destination, [hexgrid.label(h) for h in steps]
    return errors


# -- simultaneous resolution -------------------------------------------------------

def resolve_movement(game: Game, gmap: GameMap, order_sets: dict[str, OrderSet]) -> list[dict]:
    """Apply everyone's orders and move all fleets for this turn. Returns events."""
    events: list[dict] = []
    for pid in sorted(order_sets):
        errors = _run_orders(game, gmap, pid, order_sets[pid])
        for idx, msg in errors:
            events.append({"type": "order_rejected", "player": pid, "index": idx, "reason": msg})

    # Plan: each fleet's steps this turn.
    plans: dict[str, list[hexgrid.Hex]] = {}
    start_range_ok = {}
    for fid, f in sorted(game.fleets.items()):
        if game.player(f.owner).status in ("removed",):
            continue
        steps = [hexgrid.parse(h) for h in f.route]
        if not steps:
            continue
        start = None if f.hex is None else hexgrid.parse(f.hex)
        k = steps_this_turn(start, steps, speed_of(game, f.owner), gmap.clouds)
        path = steps[:k]
        # Persisted routes may lead out of range (e.g. after a colony was lost): stop earlier.
        if is_range_limited(f) and range_limit(game, f.owner) is not None:
            while path and not in_range(game, gmap, f.owner, path[-1]):
                path.pop()
                events.append({"type": "stopped", "fleet": fid, "name": f.name, "owner": f.owner, "reason": "range"})
        if path:
            plans[fid] = path

    # Execute by time. A fleet with speed s takes its j-th step at time j/s.
    stopped: set[str] = set()
    times = sorted({Fraction(j, speed_of(game, game.fleets[fid].owner))
                    for fid, p in plans.items() for j in range(1, len(p) + 1)})
    taken = {fid: 0 for fid in plans}
    moved_this_turn: set[str] = set()
    for t in times:
        steppers = []
        for fid, path in plans.items():
            if fid in stopped or taken[fid] >= len(path):
                continue
            s = speed_of(game, game.fleets[fid].owner)
            if Fraction(taken[fid] + 1, s) == t:
                steppers.append(fid)
        for fid in steppers:
            f = game.fleets[fid]
            if f.hex is not None and gmap.is_star(hexgrid.parse(f.hex)):
                f.last_star = f.hex
            nxt = plans[fid][taken[fid]]
            events.append({"type": "move", "fleet": fid, "name": f.name, "owner": f.owner, "from": f.hex, "to": hexgrid.label(nxt)})
            f.hex = hexgrid.label(nxt)
            f.route = f.route[1:]
            taken[fid] += 1
            moved_this_turn.add(fid)
        for fid in steppers:
            f = game.fleets[fid]
            h = hexgrid.parse(f.hex)
            if not gmap.is_star(h):
                continue
            if any(o.id != fid and o.hex == f.hex and are_enemies(game, f.owner, o.owner) for o in game.fleets.values()):
                if taken[fid] < len(plans[fid]) or f.route:
                    events.append({"type": "stopped", "fleet": fid, "name": f.name, "owner": f.owner, "hex": f.hex, "reason": "enemy"})
                stopped.add(fid)

    for fid in moved_this_turn:
        f = game.fleets[fid]
        f.arrived_turn = game.turn
        if not f.route and f.destination is not None and f.hex == f.destination:
            events.append({"type": "arrived", "fleet": fid, "name": f.name, "owner": f.owner, "hex": f.hex})
            f.destination = None
    return events
