import copy

import pytest

from engine import gamemap, hexgrid, movement, orders, setup
from engine.state import Fleet, Settings

H = hexgrid.parse
L = hexgrid.label
M = gamemap.load("original")


def new_game(n=2, **kw):
    seats = [setup.Seat(f"P{i}", user_id=f"u{i}") for i in range(n)]
    g = setup.create_game(Settings(**kw), seats, seed="mv-seed", game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    return g


def put(g, fid, owner, ships, hex_label, **kw):
    g.fleets[fid] = Fleet(fid, owner, ships, hex_label, **kw)
    return g.fleets[fid]


def clear_fleets(g):
    g.fleets.clear()


def mv(fid, dest, route=None):
    return orders.MoveOrder(fid, dest, route)


def os_(*o):
    return orders.OrderSet(list(o))


# -- helpers --------------------------------------------------------------------

def test_steps_this_turn_rules():
    clouds = {H("B2"), H("B3")}
    r = lambda *labels: [H(x) for x in labels]
    assert movement.steps_this_turn(H("A1"), r("A2", "A3", "A4"), 2, clouds) == 2
    assert movement.steps_this_turn(H("A1"), r("A2"), 2, clouds) == 1
    assert movement.steps_this_turn(H("A1"), r("A2", "A3", "A4"), 5, clouds) == 3
    # next step is a cloud, started adjacent: enter it and stop
    assert movement.steps_this_turn(H("A1"), r("B2", "B4"), 3, clouds) == 1
    # cloud ahead but not adjacent: stop next to it
    assert movement.steps_this_turn(H("A1"), r("A2", "B2", "B4"), 3, clouds) == 1
    assert movement.steps_this_turn(H("A1"), r("A2", "A3", "B2"), 5, clouds) == 2
    # starting inside a cloud and moving to another cloud hex: one hex
    assert movement.steps_this_turn(H("B2"), r("B3", "B4"), 5, clouds) == 1
    # leaving a cloud at full speed
    assert movement.steps_this_turn(H("B2"), r("A2", "A3", "A4"), 3, clouds) == 3
    assert movement.steps_this_turn(None, [], 2, clouds) == 0


def test_range_limit_and_sources():
    g = new_game(2)
    p1 = g.player("p1")
    assert movement.range_limit(g, "p1") == 8
    p1.techs.append("advanced_ship_range")
    assert movement.range_limit(g, "p1") == 12
    p1.techs.append("unlimited_ship_range")
    assert movement.range_limit(g, "p1") is None
    assert movement.range_sources(g, M, "p2") == [M.entry_hexes[3]]


# -- validation -------------------------------------------------------------------

def test_valid_first_move_from_entry():
    g = new_game(2)
    clear_fleets(g)
    put(g, "a", "p1", {"scout": 2}, None)
    entry = M.entry_hexes[1]
    star = min(M.stars.values(), key=lambda s: hexgrid.distance(entry, s.hex))
    errs = movement.validate_orders(g, M, "p1", os_(mv("a", L(star.hex))))
    assert errs == []


def test_destination_must_be_a_star_before_free_orders():
    g = new_game(2)
    clear_fleets(g)
    put(g, "a", "p1", {"scout": 1}, None)
    errs = movement.validate_orders(g, M, "p1", os_(mv("a", "A21")))
    assert errs and "star" in errs[0][1]
    g.player("p1").techs.append("unlimited_ship_communication")
    assert movement.validate_orders(g, M, "p1", os_(mv("a", "C20"))) == []


def test_cannot_move_foreign_or_unknown_fleet():
    g = new_game(2)
    errs = movement.validate_orders(g, M, "p1", os_(mv("nope", "L18")))
    assert errs
    some_p2 = next(iter(g.fleets_of("p2"))).id
    assert movement.validate_orders(g, M, "p1", os_(mv(some_p2, "L18")))


def test_cannot_return_to_last_star():
    g = new_game(2)
    clear_fleets(g)
    star = M.star_by_name("Mirfak")
    other = M.star_by_name("Kochab")
    put(g, "a", "p1", {"scout": 1}, L(other.hex), last_star=L(star.hex))
    errs = movement.validate_orders(g, M, "p1", os_(mv("a", L(star.hex))))
    assert errs and "just left" in errs[0][1]


def test_in_transit_fleet_cannot_be_redirected():
    g = new_game(2)
    clear_fleets(g)
    put(g, "a", "p1", {"scout": 1}, "H5", destination=L(M.star_by_name("Mirfak").hex), route=["I5"])
    errs = movement.validate_orders(g, M, "p1", os_(mv("a", L(M.star_by_name("Canis").hex))))
    assert errs and "in transit" in errs[0][1]
    g.player("p1").techs.append("unlimited_ship_communication")
    assert movement.validate_orders(g, M, "p1", os_(mv("a", L(M.star_by_name("Canis").hex)))) == []


def test_nonshortest_route_rejected():
    g = new_game(2)
    clear_fleets(g)
    star = M.star_by_name("Canis")  # G5
    other = M.star_by_name("Indi")  # D4
    put(g, "a", "p1", {"scout": 1}, L(other.hex))
    # build a clearly longer, contiguous detour
    side = next(n for n in hexgrid.neighbors(other.hex)
                if hexgrid.distance(n, star.hex) >= hexgrid.distance(other.hex, star.hex))
    longer = movement.pathfinding.shortest_path(side, star.hex)
    route = [L(h) for h in longer]
    errs = movement.validate_orders(g, M, "p1", os_(mv("a", L(star.hex), [L(side)] + route[1:])))
    assert errs and "shortest" in errs[0][1]


def test_out_of_range_move_rejected_but_scouts_may_go():
    g = new_game(2)
    clear_fleets(g)
    # P1 enters at FF20; Altair... far away stars beyond 8 hexes from FF20 and no colonies.
    far = max(M.stars.values(), key=lambda s: hexgrid.distance(M.entry_hexes[1], s.hex))
    assert hexgrid.distance(M.entry_hexes[1], far.hex) > 8
    put(g, "w", "p1", {"corvette": 1}, None)
    put(g, "s", "p1", {"scout": 1}, None)
    e1 = movement.validate_orders(g, M, "p1", os_(mv("w", L(far.hex))))
    assert e1 and "range" in e1[0][1]
    assert movement.validate_orders(g, M, "p1", os_(mv("s", L(far.hex)))) == []
    g.player("p1").techs.append("unlimited_ship_range")
    assert movement.validate_orders(g, M, "p1", os_(mv("w", L(far.hex)))) == []


# -- reorganization ----------------------------------------------------------------

def test_split_merge_dissolve():
    g = new_game(2)
    clear_fleets(g)
    put(g, "a", "p1", {"scout": 3, "corvette": 2}, "L10")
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
    clear_fleets(g)
    put(g, "a", "p1", {"scout": 1}, "L10")
    put(g, "b", "p1", {"scout": 1}, "L11")
    for bad in [
        orders.SplitOrder("a", {"scout": 1}, "c"),            # every ship
        orders.SplitOrder("a", {"corvette": 1}, "c"),          # not there
        orders.MergeOrder(["a", "b"], "t"),                    # different hexes
        orders.MergeOrder(["a"], "t"),
        orders.DissolveOrder("a"),                             # not a task force
    ]:
        assert movement.validate_orders(g, M, "p1", os_(bad)), bad


def test_task_force_limit():
    g = new_game(2)
    clear_fleets(g)
    for i in range(15):
        put(g, f"t{i}", "p1", {"scout": 1}, "L10", is_task_force=True)
    put(g, "x", "p1", {"scout": 1}, "L10")
    put(g, "y", "p1", {"scout": 1}, "L10")
    assert movement.validate_orders(g, M, "p1", os_(orders.MergeOrder(["x", "y"], "new")))


# -- resolution ----------------------------------------------------------------------

def run(g, **order_sets):
    return movement.resolve_movement(g, M, {k: v for k, v in order_sets.items()})


def test_speed_two_moves_two_hexes_and_persists():
    g = new_game(2)
    clear_fleets(g)
    a, b = H("D4"), H("G5")  # Indi -> Canis
    d = hexgrid.distance(a, b)
    put(g, "s", "p1", {"scout": 1}, L(a))
    run(g, p1=os_(mv("s", L(b))))
    f = g.fleets["s"]
    assert hexgrid.distance(H(f.hex), a) == 2 and f.destination == L(b)
    turns = 1
    while f.destination:
        g.turn += 1
        run(g)
        turns += 1
    assert f.hex == L(b) and turns == -(-d // 2)
    assert f.last_star == L(a)


def test_first_turn_entry_counts_as_a_step():
    g = new_game(2)
    clear_fleets(g)
    entry = M.entry_hexes[1]
    star = min(M.stars.values(), key=lambda s: hexgrid.distance(entry, s.hex))
    put(g, "s", "p1", {"scout": 1}, None)
    run(g, p1=os_(mv("s", L(star.hex))))
    f = g.fleets["s"]
    # speed 2: entry hex is step 1, one more hex of travel
    assert f.hex is not None
    assert hexgrid.distance(H(f.hex), entry) == 1


def test_speed_research_changes_movement():
    g = new_game(2)
    clear_fleets(g)
    g.player("p1").techs.append("speed_4")
    a, b = H("D4"), H("G5")
    put(g, "s", "p1", {"scout": 1}, L(a))
    run(g, p1=os_(mv("s", L(b))))
    assert hexgrid.distance(H(g.fleets["s"].hex), a) == min(4, hexgrid.distance(a, b))


def test_cloud_entry_ends_move_and_waiting_next_to_cloud():
    g = new_game(2)
    clear_fleets(g)
    g.player("p1").techs += ["speed_5", "unlimited_ship_range", "unlimited_ship_communication"]
    cloud = H("K7")
    assert cloud in M.clouds
    # a start three hexes away whose straight path has two plain hexes before the cloud hex
    for start in hexgrid.all_hexes():
        if hexgrid.distance(start, cloud) != 3 or start in M.clouds:
            continue
        path = movement.pathfinding.shortest_path(start, cloud)
        if not any(h in M.clouds for h in path[:3]):
            break
    put(g, "s", "p1", {"scout": 1}, L(start))
    run(g, p1=os_(mv("s", L(cloud), [L(h) for h in path[1:]])))
    # speed 5 could reach the cloud, but must wait on the hex next to it
    assert g.fleets["s"].hex == L(path[2])
    g.turn += 1
    run(g)
    # next turn the fleet starts adjacent, enters the cloud and its move ends
    assert g.fleets["s"].hex == L(cloud)
    assert g.fleets["s"].destination is None


def test_enemy_fleet_stops_a_mover_in_star_hex():
    g = new_game(2)
    clear_fleets(g)
    star = M.star_by_name("Canis")
    a = hexgrid.neighbors(star.hex)[0]
    far = [h for h in hexgrid.neighbors(star.hex) if h != a][0]
    put(g, "enemy", "p2", {"corvette": 1}, L(star.hex))
    put(g, "mover", "p1", {"scout": 1}, L(far), destination=None)
    g.player("p1").techs += ["speed_8"]
    # a destination beyond the star: moving through it must stop at the star
    g.player("p1").techs.append("unlimited_ship_communication")
    route = movement.pathfinding.shortest_path(far, star.hex)
    ext = [h for h in hexgrid.neighbors(star.hex) if hexgrid.distance(h, far) == 2][0]
    full = route + [ext]
    ev = run(g, p1=os_(mv("mover", L(ext), [L(h) for h in full[1:]])))
    assert g.fleets["mover"].hex == L(star.hex)
    assert any(e["type"] == "stopped" and e["reason"] == "enemy" for e in ev)
    assert g.fleets["mover"].route == [L(ext)]  # rest of the journey is kept


def test_passing_through_empty_star_does_not_stop():
    g = new_game(2)
    clear_fleets(g)
    star = M.star_by_name("Canis")
    near = [h for h in hexgrid.neighbors(star.hex)]
    a = near[0]
    b = max(near, key=lambda h: hexgrid.distance(a, h))
    g.player("p1").techs += ["speed_8", "unlimited_ship_communication"]
    put(g, "mover", "p1", {"scout": 1}, L(a))
    through = [star.hex, b]
    run(g, p1=os_(mv("mover", L(b), [L(h) for h in through])))
    assert g.fleets["mover"].hex == L(b)
    assert g.fleets["mover"].last_star == L(star.hex)


def test_simultaneous_arrival_stops_both():
    g = new_game(2)
    clear_fleets(g)
    star = M.star_by_name("Canis")
    ring = hexgrid.neighbors(star.hex)
    a, b = ring[0], ring[3]
    g.player("p1").techs += ["unlimited_ship_communication", "speed_8"]
    g.player("p2").techs += ["unlimited_ship_communication", "speed_8"]
    put(g, "m1", "p1", {"scout": 1}, L(a))
    put(g, "m2", "p2", {"scout": 1}, L(b))
    ext1 = [h for h in hexgrid.neighbors(a) if hexgrid.distance(h, star.hex) == 2][0]
    ext2 = [h for h in hexgrid.neighbors(b) if hexgrid.distance(h, star.hex) == 2][0]
    ev = run(g,
             p1=os_(mv("m1", L(ext2), [L(star.hex), L(b), L(ext2)])),
             p2=os_(mv("m2", L(ext1), [L(star.hex), L(a), L(ext1)])))
    assert g.fleets["m1"].hex == L(star.hex) and g.fleets["m2"].hex == L(star.hex)
    assert sum(1 for e in ev if e["type"] == "stopped" and e["reason"] == "enemy") == 2


def test_ships_ignore_each_other_outside_stars():
    g = new_game(2)
    clear_fleets(g)
    g.player("p1").techs += ["unlimited_ship_communication", "speed_8"]
    g.player("p2").techs += ["unlimited_ship_communication", "speed_8"]
    cell = next(h for h in hexgrid.all_hexes() if not M.is_star(h) and h not in M.clouds and h.col == 10 and h.row == 12)
    put(g, "blocker2", "p2", {"corvette": 1}, L(cell))
    path_hexes = [hexgrid.neighbors(cell)[0], cell, hexgrid.neighbors(cell)[3]]
    put(g, "mover", "p1", {"scout": 1}, L(path_hexes[0]))
    run(g, p1=os_(mv("mover", L(path_hexes[2]), [L(h) for h in path_hexes[1:]])))
    assert g.fleets["mover"].hex == L(path_hexes[2])


def test_persisted_route_stops_when_it_would_leave_range():
    g = new_game(2)
    clear_fleets(g)
    src = M.entry_hexes[1]
    edge = next(h for h in hexgrid.all_hexes() if hexgrid.distance(src, h) == 8)
    out = next(n for n in hexgrid.neighbors(edge) if hexgrid.distance(src, n) == 9)
    put(g, "w", "p1", {"corvette": 1}, L(edge), destination=L(out), route=[L(out)])
    ev = run(g)
    assert g.fleets["w"].hex == L(edge)
    assert any(e.get("reason") == "range" for e in ev)


def test_arrival_clears_destination_and_marks_arrival_turn():
    g = new_game(2)
    clear_fleets(g)
    a = H("D4")
    b = next(n for n in hexgrid.neighbors(a))
    star = M.star_by_name("Indi")
    assert star.hex == a
    other = M.star_by_name("Canis")
    put(g, "s", "p1", {"scout": 1}, L(a))
    g.turn = 3
    run(g, p1=os_(mv("s", L(other.hex))))
    while g.fleets["s"].destination:
        g.turn += 1
        run(g)
    assert g.fleets["s"].arrived_turn == g.turn and g.fleets["s"].hex == L(other.hex)


def test_invalid_orders_rejected_at_resolution_without_effect():
    g = new_game(2)
    clear_fleets(g)
    put(g, "s", "p1", {"scout": 1}, L(M.star_by_name("Indi").hex))
    ev = run(g, p1=os_(mv("s", "A1")))  # not a star
    assert any(e["type"] == "order_rejected" for e in ev)
    assert g.fleets["s"].destination is None and g.fleets["s"].hex == L(M.star_by_name("Indi").hex)


def test_resolution_is_deterministic_and_order_of_players_irrelevant():
    def build():
        g = new_game(2)
        clear_fleets(g)
        star = M.star_by_name("Canis")
        ring = hexgrid.neighbors(star.hex)
        g.player("p1").techs += ["unlimited_ship_communication"]
        g.player("p2").techs += ["unlimited_ship_communication"]
        put(g, "m1", "p1", {"scout": 1}, L(ring[0]))
        put(g, "m2", "p2", {"scout": 1}, L(ring[3]))
        return g, star, ring

    g1, star, ring = build()
    g2, _, _ = build()
    o1 = os_(mv("m1", L(star.hex)))
    o2 = os_(mv("m2", L(star.hex)))
    movement.resolve_movement(g1, M, {"p1": copy.deepcopy(o1), "p2": copy.deepcopy(o2)})
    movement.resolve_movement(g2, M, {"p2": copy.deepcopy(o2), "p1": copy.deepcopy(o1)})
    assert g1.to_dict() == g2.to_dict()
