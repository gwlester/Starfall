import copy

import pytest

from engine import gamemap, movement, orders, setup, space
from engine.state import Fleet, Settings
from tests.helpers import at_star, free_spot_near, in_space

M = gamemap.load("original")


def new_game(n=2, **kw):
    seats = [setup.Seat(f"P{i}", user_id=f"u{i}") for i in range(n)]
    g = setup.create_game(Settings(**kw), seats, seed="mv-seed", game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    return g


def mv(fid, dest, route=None):
    return orders.MoveOrder(fid, dest, route)


def os_(*o):
    return orders.OrderSet(list(o))


def run(g, **order_sets):
    return movement.resolve_movement(g, M, {k: v for k, v in order_sets.items()})


def free(g, *pids):
    for pid in pids:
        g.player(pid).techs.append("unlimited_ship_communication")


A, B = "Alcor", "Rastaban"          # 3.61 apart with a clear straight line between them
SPAN = space.dist(M.stars[A].pos, M.stars[B].pos)


# -- helpers --------------------------------------------------------------------

def test_range_limit_and_sources():
    g = new_game(2)
    p1 = g.player("p1")
    assert movement.range_limit(g, "p1") == 8
    p1.techs.append("advanced_ship_range")
    assert movement.range_limit(g, "p1") == 12
    p1.techs.append("unlimited_ship_range")
    assert movement.range_limit(g, "p1") is None
    assert movement.range_sources(g, M, "p2") == [M.entries[g.player("p2").entry]]


# -- validation -------------------------------------------------------------------

def test_valid_first_move_from_entry():
    g = new_game(2)
    g.fleets.clear()
    g.fleets["s"] = Fleet("s", "p1", {"scout": 1})
    ops = os_(mv("s", "Canis"))
    assert movement.validate_orders(g, M, "p1", ops) == []
    movement._run_orders(g, M, "p1", ops)
    f = g.fleets["s"]
    assert f.destination == "Canis" and f.route[0] == movement.entry_point(g, M, "p1") and f.route[-1] == M.stars["Canis"].pos


def test_destination_must_be_a_star_before_free_orders():
    g = new_game(2)
    g.fleets.clear()
    at_star(g, "s", "p1", {"scout": 1}, A)
    assert movement.validate_orders(g, M, "p1", os_(mv("s", [0.3, 0.2])))
    assert movement.validate_orders(g, M, "p1", os_(mv("s", "Nowhere")))
    free(g, "p1")
    assert movement.validate_orders(g, M, "p1", os_(mv("s", [0.3, 0.2]))) == []
    assert movement.validate_orders(g, M, "p1", os_(mv("s", [500, 0])))                # off the map


def test_a_point_on_a_star_is_that_star():
    g = new_game(2)
    g.fleets.clear()
    at_star(g, "s", "p1", {"scout": 1}, A)
    free(g, "p1")
    x, y = M.stars[B].pos
    movement._run_orders(g, M, "p1", os_(mv("s", [x + 0.01, y])))
    assert g.fleets["s"].destination == B


def test_cannot_move_foreign_or_unknown_fleet():
    g = new_game(2)
    g.fleets.clear()
    at_star(g, "s", "p1", {"scout": 1}, A)
    assert movement.validate_orders(g, M, "p2", os_(mv("s", B)))
    assert movement.validate_orders(g, M, "p1", os_(mv("zzz", B)))


def test_cannot_return_to_last_star():
    g = new_game(2)
    g.fleets.clear()
    at_star(g, "s", "p1", {"scout": 1}, B, last_star=A)
    assert movement.validate_orders(g, M, "p1", os_(mv("s", A)))
    g.fleets["s"].last_star = None
    assert movement.validate_orders(g, M, "p1", os_(mv("s", A))) == []


def test_in_transit_fleet_cannot_be_redirected():
    g = new_game(2)
    g.fleets.clear()
    p = M.stars[A].pos
    in_space(g, "s", "p1", {"scout": 1}, (p[0] + 1, p[1]), destination=B, route=[M.stars[B].pos])
    assert movement.validate_orders(g, M, "p1", os_(mv("s", "Canis")))
    free(g, "p1")
    assert movement.validate_orders(g, M, "p1", os_(mv("s", "Canis"))) == []


def test_explicit_route_must_end_at_destination_and_is_used():
    g = new_game(2)
    g.fleets.clear()
    at_star(g, "s", "p1", {"scout": 1}, A)
    mid = (M.stars[A].pos[0] + 1, M.stars[A].pos[1] + 2)
    assert movement.validate_orders(g, M, "p1", os_(mv("s", B, [list(mid)])))               # ends at the wrong place
    ops = os_(mv("s", B, [list(mid), list(M.stars[B].pos)]))
    assert movement.validate_orders(g, M, "p1", ops) == []
    movement._run_orders(g, M, "p1", ops)
    assert g.fleets["s"].route == [mid, M.stars[B].pos]


def test_out_of_range_move_rejected_but_scouts_may_go():
    g = new_game(2)
    g.fleets.clear()
    entry = movement.entry_point(g, M, "p1")
    near = min(M.stars.values(), key=lambda s: space.dist(s.pos, entry))
    far = max(M.stars.values(), key=lambda s: space.dist(s.pos, entry))
    assert space.dist(far.pos, entry) > 16
    at_star(g, "w", "p1", {"corvette": 2}, near.name)
    at_star(g, "s", "p1", {"scout": 1}, near.name)
    err = movement.validate_orders(g, M, "p1", os_(mv("w", far.name)))
    assert err and "command range" in err[0][1]
    assert movement.validate_orders(g, M, "p1", os_(mv("s", far.name))) == []
    free(g, "p1")
    assert movement.validate_orders(g, M, "p1", os_(mv("w", far.name)))      # communication does not lift the range limit
    g.player("p1").techs.append("unlimited_ship_range")
    assert movement.validate_orders(g, M, "p1", os_(mv("w", far.name))) == []


def test_split_merge_dissolve():
    g = new_game(2)
    g.fleets.clear()
    at_star(g, "a", "p1", {"scout": 3, "corvette": 2}, A)
    ops = os_(orders.SplitOrder("a", {"scout": 1}, "b"))
    assert movement.validate_orders(g, M, "p1", ops) == []
    movement._run_orders(g, M, "p1", ops)
    assert g.fleets["a"].ships == {"scout": 2, "corvette": 2} and g.fleets["b"].ships == {"scout": 1}
    movement._run_orders(g, M, "p1", os_(orders.MergeOrder(["a", "b"], "tf")))
    assert set(g.fleets) == {"tf"} and g.fleets["tf"].is_task_force
    assert g.fleets["tf"].ships == {"scout": 3, "corvette": 2}
    movement._run_orders(g, M, "p1", os_(orders.DissolveOrder("tf")))
    assert sorted(g.fleets) == ["tf.corvette", "tf.scout"] and not any(f.is_task_force for f in g.fleets.values())


def test_reorg_errors():
    g = new_game(2)
    g.fleets.clear()
    at_star(g, "a", "p1", {"scout": 1}, A)
    at_star(g, "b", "p1", {"scout": 1}, B)
    for bad in [
        orders.SplitOrder("a", {"scout": 1}, "c"),            # every ship
        orders.SplitOrder("a", {"corvette": 1}, "c"),          # not there
        orders.MergeOrder(["a", "b"], "t"),                    # different places
        orders.MergeOrder(["a"], "t"),
        orders.DissolveOrder("a"),                             # not a task force
    ]:
        assert movement.validate_orders(g, M, "p1", os_(bad)), bad


def test_task_force_limit():
    g = new_game(2)
    g.fleets.clear()
    for i in range(15):
        at_star(g, f"t{i}", "p1", {"scout": 1}, A, is_task_force=True)
    at_star(g, "x", "p1", {"scout": 1}, A)
    at_star(g, "y", "p1", {"scout": 1}, A)
    assert movement.validate_orders(g, M, "p1", os_(orders.MergeOrder(["x", "y"], "new")))


# -- resolution ----------------------------------------------------------------------

def test_speed_two_moves_two_units_and_persists():
    g = new_game(2)
    g.fleets.clear()
    at_star(g, "s", "p1", {"scout": 1}, A)
    run(g, p1=os_(mv("s", B)))
    f = g.fleets["s"]
    a, b = M.stars[A].pos, M.stars[B].pos
    assert f.at is None and abs(space.dist(f.pos, a) - 2.0) < 1e-6 and f.destination == B and f.route
    assert abs(space.dist(f.pos, b) - (SPAN - 2.0)) < 1e-6                  # straight line: on the way
    ev = run(g)
    assert f.at == B and f.pos == b and f.destination is None and f.route == []
    assert any(e["type"] == "arrived" and e["star"] == B for e in ev)


def test_first_turn_entry_costs_one_unit():
    g = new_game(2)
    g.fleets.clear()
    g.fleets["s"] = Fleet("s", "p1", {"scout": 1})
    run(g, p1=os_(mv("s", "Canis")))
    f = g.fleets["s"]
    assert abs(space.dist(f.pos, movement.entry_point(g, M, "p1")) - 1.0) < 1e-6 and f.at is None


def test_speed_research_changes_movement():
    g = new_game(2)
    g.fleets.clear()
    g.player("p1").techs.append("speed_3")
    at_star(g, "s", "p1", {"scout": 1}, A)
    run(g, p1=os_(mv("s", B)))
    assert abs(space.dist(g.fleets["s"].pos, M.stars[A].pos) - 3.0) < 1e-6


def test_turn_stops_lists_where_the_fleet_will_be_each_turn():
    g = new_game(2)
    g.fleets.clear()
    f = at_star(g, "s", "p1", {"scout": 1}, A)
    movement._run_orders(g, M, "p1", os_(mv("s", B)))
    stops = movement.turn_stops(g, M, f)
    assert len(stops) == 2 and stops[-1] == M.stars[B].pos and abs(space.dist(stops[0], M.stars[A].pos) - 2.0) < 1e-6


def test_fleet_crawls_into_a_cloud_and_arrives():
    g = new_game(2)
    g.fleets.clear()
    g.player("p1").techs.append("unlimited_ship_range")
    sirius = M.stars["Sirius"]
    assert M.in_cloud(sirius.pos)
    start = min((s for s in M.stars.values() if not M.in_cloud(s.pos)), key=lambda s: space.dist(s.pos, sirius.pos))
    f = at_star(g, "s", "p1", {"scout": 1}, start.name)
    run(g, p1=os_(mv("s", "Sirius")))
    inside_moves = []
    for _ in range(40):
        before = f.pos
        if not f.route:
            break
        run(g)
        if M.in_cloud(before) or (not M.in_cloud(before) and M.in_cloud(f.pos)):
            inside_moves.append(space.dist(before, f.pos))
    assert f.at == "Sirius"
    assert inside_moves and all(d <= space.CLOUD_SPEED + 1e-6 for d in inside_moves)


def _passing_triple():
    """Stars a, b, c with b close to the straight line a-c (and no cloud on it)."""
    names = sorted(M.stars)
    for a in names:
        for c in names:
            if a >= c:
                continue
            pa, pc = M.stars[a].pos, M.stars[c].pos
            if not (3 <= space.dist(pa, pc) <= 5) or M.obstacles.blocked(pa, pc) or M.in_cloud(pa) or M.in_cloud(pc):
                continue
            for b in names:
                if b in (a, c) or M.in_cloud(M.stars[b].pos):
                    continue
                pb = M.stars[b].pos
                dd = abs((pc[0] - pa[0]) * (pa[1] - pb[1]) - (pa[0] - pb[0]) * (pc[1] - pa[1])) / space.dist(pa, pc)
                along = ((pb[0] - pa[0]) * (pc[0] - pa[0]) + (pb[1] - pa[1]) * (pc[1] - pa[1])) / space.dist(pa, pc)
                if dd < 0.3 and 1.0 < along < space.dist(pa, pc) - 1.0:
                    return a, b, c
    raise AssertionError("no triple found")


def test_enemy_at_a_star_stops_a_passing_mover():
    a, b, c = _passing_triple()
    g = new_game(2)
    g.fleets.clear()
    at_star(g, "m", "p1", {"scout": 1}, a)
    at_star(g, "e", "p2", {"corvette": 1}, b)
    # make the move long enough to pass b in one turn
    g.player("p1").techs.append("unlimited_ship_range")
    for t in ("speed_3", "speed_4", "speed_5"):
        if t not in g.player("p1").techs:
            g.player("p1").techs.append(t)
    ev = run(g, p1=os_(mv("m", c)))
    assert g.fleets["m"].at == b and g.fleets["m"].destination == c and g.fleets["m"].route
    assert any(e["type"] == "stopped" and e["reason"] == "enemy" and e["star"] == b for e in ev)


def test_passing_through_an_empty_star_does_not_stop():
    a, b, c = _passing_triple()
    g = new_game(2)
    g.fleets.clear()
    for t in ("speed_3", "speed_4", "speed_5", "unlimited_ship_range"):
        g.player("p1").techs.append(t)
    at_star(g, "m", "p1", {"scout": 1}, a)
    ev = run(g, p1=os_(mv("m", c)))
    assert g.fleets["m"].at == c and not any(e["type"] == "stopped" for e in ev)


def test_enemy_arriving_after_the_pass_does_not_stop_the_mover():
    a, b, c = _passing_triple()
    g = new_game(2)
    g.fleets.clear()
    for t in ("speed_3", "speed_4", "speed_5", "unlimited_ship_range"):
        g.player("p1").techs.append(t)
    free(g, "p2")
    g.player("p2").techs.append("unlimited_ship_range")
    at_star(g, "m", "p1", {"scout": 1}, a)
    spot = free_spot_near(b, 1.6)
    in_space(g, "e", "p2", {"corvette": 1}, spot)
    # p2's ship is far enough that it reaches b's zone only after p1 has passed through it
    pb = M.stars[b].pos
    ev = run(g, p1=os_(mv("m", c)), p2=os_(mv("e", b)))
    assert g.fleets["m"].at == c
    assert g.fleets["e"].at == b


def test_simultaneous_arrival_stops_both_at_the_star():
    g = new_game(2)
    g.fleets.clear()
    free(g, "p1", "p2")
    target = B
    s1, s2 = free_spot_near(target, 1.5), None
    import math
    p = M.stars[target].pos
    for k in range(36):
        ang = math.radians(10 * k + 5)
        q = (p[0] + 1.5 * math.cos(ang), p[1] + 1.5 * math.sin(ang))
        if not M.in_cloud(q) and not M.star_near(q, 0.6) and space.dist(q, s1) > 2:
            s2 = q
            break
    in_space(g, "x", "p1", {"scout": 1}, s1)
    in_space(g, "y", "p2", {"scout": 1}, s2)
    run(g, p1=os_(mv("x", target)), p2=os_(mv("y", target)))
    assert g.fleets["x"].at == target and g.fleets["y"].at == target


def test_ships_ignore_each_other_outside_stars():
    g = new_game(2)
    g.fleets.clear()
    free(g, "p1", "p2")
    a, b = (-3.0, 0.3), (3.0, 0.3)
    far = M.star_near((0, 0), 5)
    for p in (a, b):
        assert not M.in_cloud(p)
    in_space(g, "x", "p1", {"scout": 1}, a)
    in_space(g, "y", "p2", {"scout": 1}, b)
    g.player("p1").techs.append("unlimited_ship_range")
    ev = run(g, p1=os_(mv("x", [3.0, 0.3])), p2=os_(mv("y", [-3.0, 0.3])))
    assert not any(e["type"] == "stopped" for e in ev)


def test_persisted_route_stops_when_it_would_leave_range():
    g = new_game(2)
    g.fleets.clear()
    entry = movement.entry_point(g, M, "p1")
    near = min(M.stars.values(), key=lambda s: space.dist(s.pos, entry))
    far = max(M.stars.values(), key=lambda s: space.dist(s.pos, entry))
    f = at_star(g, "w", "p1", {"corvette": 1}, near.name)
    f.destination, f.route = far.name, movement.default_route(M, near.pos, far.pos)
    for _ in range(12):
        ev = run(g)
        assert movement.in_range(g, M, "p1", f.pos)
    assert any(e["type"] == "stopped" and e["reason"] == "range" for e in ev) or movement.in_range(g, M, "p1", f.pos)
    assert space.dist(f.pos, far.pos) > 1


def test_arrival_clears_destination_and_marks_arrival_turn():
    g = new_game(2)
    g.fleets.clear()
    at_star(g, "s", "p1", {"scout": 1}, A)
    g.turn = 3
    run(g, p1=os_(mv("s", B)))
    while g.fleets["s"].destination:
        g.turn += 1
        run(g)
    assert g.fleets["s"].arrived_turn == g.turn and g.fleets["s"].at == B


def test_invalid_orders_rejected_at_resolution_without_effect():
    g = new_game(2)
    g.fleets.clear()
    at_star(g, "s", "p1", {"scout": 1}, A)
    ev = run(g, p1=os_(mv("s", [0.2, 0.2])))      # not a star, no free orders
    assert any(e["type"] == "order_rejected" for e in ev)
    assert g.fleets["s"].destination is None and g.fleets["s"].at == A


def test_resolution_is_deterministic_and_order_of_players_irrelevant():
    def build():
        g = new_game(2)
        g.fleets.clear()
        free(g, "p1", "p2")
        in_space(g, "m1", "p1", {"scout": 1}, free_spot_near(B, 1.2))
        at_star(g, "m2", "p2", {"scout": 1}, A)
        return g

    g1, g2 = build(), build()
    o1, o2 = os_(mv("m1", B)), os_(mv("m2", B))
    movement.resolve_movement(g1, M, {"p1": copy.deepcopy(o1), "p2": copy.deepcopy(o2)})
    movement.resolve_movement(g2, M, {"p2": copy.deepcopy(o2), "p1": copy.deepcopy(o1)})
    assert g1.to_dict() == g2.to_dict()
