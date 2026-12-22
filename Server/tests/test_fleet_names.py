import pytest

from engine import fleets, gamemap, hexgrid, movement, orders, setup, turn
from engine.state import Fleet, Settings

M = gamemap.load("original")


def new_game():
    g = setup.create_game(Settings(), [setup.Seat("A", user_id="a"), setup.Seat("B", user_id="b")], seed="n", game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {"scouts": 2})
    return g


def test_start_fleets_get_default_names():
    g = new_game()
    names = sorted(f.name for f in g.fleets_of("p1"))
    assert names == ["Corvettes", "Scouts", "Transports"]
    assert sorted(f.name for f in g.fleets_of("p2")) == names      # per player, not global


def test_rename_validation():
    g = new_game()
    fid = next(f.id for f in g.fleets_of("p1") if f.name == "Scouts")
    assert fleets.rename_fleet(g, "p1", fid, "  The   Explorers ") == "The Explorers"
    with pytest.raises(ValueError):
        fleets.rename_fleet(g, "p1", fid, "")
    with pytest.raises(ValueError):
        fleets.rename_fleet(g, "p1", fid, "x" * 31)
    with pytest.raises(ValueError):
        fleets.rename_fleet(g, "p1", fid, "bad\x07name")
    other = next(f.id for f in g.fleets_of("p1") if f.name == "Corvettes")
    with pytest.raises(ValueError):
        fleets.rename_fleet(g, "p1", other, "the explorers")        # taken, case-insensitive
    assert fleets.rename_fleet(g, "p1", fid, "The Explorers") == "The Explorers"   # same fleet, same name: fine
    with pytest.raises(ValueError):
        fleets.rename_fleet(g, "p2", fid, "Mine now")                 # not yours
    assert fleets.rename_fleet(g, "p2", next(f.id for f in g.fleets_of("p2")), "The Explorers")   # other player may reuse


def test_split_merge_dissolve_names():
    g = new_game()
    g.fleets.clear()
    g.fleets["a"] = Fleet("a", "p1", {"scout": 3, "corvette": 2}, "L10", name="Alpha")
    ops = orders.OrderSet([orders.SplitOrder("a", {"scout": 1}, "b", "Scout Pair")])
    assert movement.validate_orders(g, M, "p1", ops) == []
    movement._run_orders(g, M, "p1", ops)
    assert g.fleets["b"].name == "Scout Pair"
    movement._run_orders(g, M, "p1", orders.OrderSet([orders.SplitOrder("a", {"scout": 1}, "c")]))
    assert g.fleets["c"].name == "Scouts"
    errs = movement.validate_orders(g, M, "p1", orders.OrderSet([orders.SplitOrder("a", {"scout": 1}, "d", "alpha")]))
    assert errs and "already" in errs[0][1]
    movement._run_orders(g, M, "p1", orders.OrderSet([orders.MergeOrder(["a", "b"], "tf")]))
    assert g.fleets["tf"].name == "Task Force" and g.fleets["tf"].is_task_force
    movement._run_orders(g, M, "p1", orders.OrderSet([orders.DissolveOrder("tf")]))
    assert {f.name for f in g.fleets.values()} >= {"Corvettes", "Scouts 2"}


def test_events_carry_fleet_names_and_old_fleets_get_names():
    g = new_game()
    g.fleets.clear()
    s = M.star_by_name("Canis")
    ring = hexgrid.neighbors(s.hex)
    g.player("p1").techs += ["unlimited_ship_communication"]
    g.fleets["m"] = Fleet("m", "p1", {"scout": 1}, hexgrid.label(ring[0]))       # no name set
    ev = turn.resolve_turn(g, M, {"p1": orders.OrderSet([orders.MoveOrder("m", hexgrid.label(s.hex))])})
    assert g.fleets["m"].name == "Scouts"
    assert all(e.get("name") == "Scouts" for e in ev if e["type"] in ("move", "arrived"))


def test_validate_orders_checks_debark_and_standing():
    g = new_game()
    g.fleets["t"] = Fleet("t", "p1", {"transport": 3}, "L10", name="T")
    ok = orders.OrderSet([orders.DebarkOrder("t", 2, want="terran")])
    assert turn.validate_orders(g, M, "p1", ok) == []
    bad = orders.OrderSet([orders.DebarkOrder("t", 0, planet=0), orders.StandingOrder(targeting="nope")])
    errs = turn.validate_orders(g, M, "p1", bad)
    assert [i for i, _ in errs] == [0, 1]


def test_reorganize_now_all_or_nothing():
    g = new_game()
    before = {k: dict(f.ships) for k, f in g.fleets.items()}
    ok = orders.OrderSet([orders.SplitOrder("p1-f1", {"scout": 1}, "x1", "Lone")])
    f1 = g.fleets["p1-f1"]
    if f1.total() < 2:
        pytest.skip("starting fleet too small")
    assert fleets.reorganize_now(g, "p1", ok) == []
    assert g.fleets["x1"].name == "Lone"
    bad = orders.OrderSet([orders.SplitOrder("p1-f1", {"scout": 1}, "x2"), orders.MoveOrder("p1-f1", "L10")])
    snapshot = {k: dict(f.ships) for k, f in g.fleets.items()}
    assert fleets.reorganize_now(g, "p1", bad)
    assert {k: dict(f.ships) for k, f in g.fleets.items()} == snapshot
