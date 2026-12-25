"""Capture the Flag (planned item 6; R37)."""
from engine import ai, capital, combat, fleets, gamemap, orders, scoring, seats, setup, turn, view
from engine.state import NEUTRAL, Fleet, Settings

BASE = gamemap.load("original")


def game(n=2, **kw):
    seats_ = [setup.Seat(f"P{i}", user_id=f"u{i}") for i in range(n)]
    g = setup.create_game(Settings(capture_the_flag=True, **kw), seats_, seed="ctf", game_id="g")
    for p in g.players:
        if not p.opening_done:
            setup.apply_opening_purchase(g, p.id, {})
    return g, gamemap.for_game(g, BASE)


def cap_colony(g, pid):
    c = capital.of(g, pid)
    return g.systems[c["star"]].planets[c["planet"]].colony


def test_each_player_gets_a_capital_star_clear_of_the_others():
    g, M = game(4)
    assert len(M.stars) == len(BASE.stars) + 4
    for p in g.players:
        c = capital.of(g, p.id)
        col = cap_colony(g, p.id)
        assert col.owner == p.id and col.population == 20 and g.systems[c["star"]].planets[0].type == "terran"
        st = M.stars[c["star"]]
        others = [s for s in M.stars.values() if s.name != st.name]
        assert min(((s.pos[0] - st.pos[0]) ** 2 + (s.pos[1] - st.pos[1]) ** 2) ** 0.5 for s in others) >= 1.5
        assert not M.in_cloud(st.pos)
    v = view.player_view(g, M, "p1")
    assert v["me"]["capital"]["star"] == capital.of(g, "p1")["star"]
    assert any(s["name"] == capital.of(g, "p2")["star"] for s in view.static_map(M)["stars"])


def test_quick_start_home_colony_is_the_capital():
    g, M = game(scenario="space_gamer_2")
    assert len(M.stars) == len(BASE.stars)
    assert cap_colony(g, "p1").population == 40


def test_conquered_capital_eliminates_and_neutralizes_the_empire():
    g, M = game(3)
    cap_colony(g, "p2").conqueror = "p1"
    fl = [f for f in g.fleets.values() if f.owner == "p2"]
    ev = capital.end_of_turn(g)
    assert ev[0]["type"] == "player_eliminated" and ev[0]["why"] == "conquered" and ev[0]["by"] == "p1"
    assert g.player("p2").status == "eliminated" and cap_colony(g, "p2").owner == NEUTRAL
    assert fl and all(f.owner == NEUTRAL for f in fl)
    assert capital.last_standing(g) is None                      # p1 and p3 remain
    cap_colony(g, "p3").population = 0
    g.systems[capital.of(g, "p3")["star"]].planets[0].colony = None
    capital.end_of_turn(g)
    assert capital.last_standing(g) == ["p1"]
    ev = scoring.check_wins(g)
    assert ev and ev[0]["winners"] == ["p1"] and g.result["reached"] == {"p1": ["last_capital"]}


def test_moving_the_capital_blocks_other_fleets_and_the_carrier_can_land_it():
    g, M = game()
    cap = capital.of(g, "p1")
    star = M.stars[cap["star"]]
    g.fleets["t"] = Fleet("t", "p1", {"transport": 2}, star.pos, star.name)
    g.fleets["o"] = Fleet("o", "p1", {"scout": 1}, star.pos, star.name)
    assert capital.check_load(g, "p1", orders.LoadCapitalOrder("o"))                  # no transport
    os_ = orders.OrderSet([orders.LoadCapitalOrder("t"), orders.MoveOrder("o", "Canis")])
    errs = turn.validate_orders(g, M, "p1", os_)
    assert errs and errs[0][0] == 1 and "travelling" in errs[0][1]
    ev = capital.load(g, {"p1": orders.OrderSet([orders.LoadCapitalOrder("t")])})
    assert ev[0]["type"] == "capital_loaded" and capital.carrier(g, "p1") == "t"
    assert turn.validate_orders(g, M, "p1", orders.OrderSet([orders.SplitOrder("t", {"transport": 1}, "t2")]))
    assert turn.validate_orders(g, M, "p1", orders.OrderSet([orders.DebarkOrder("t", 1, 0)]))
    g.player("p1").techs.append("unlimited_ship_communication")
    assert capital.in_transit_block(g, "p1", ["o"]) is None
    ev = capital.land(g, {"p1": orders.OrderSet([orders.LandCapitalOrder("t", 0)])})    # back at its own colony
    assert ev[0]["type"] == "capital_landed" and capital.of(g, "p1") == {"star": cap["star"], "planet": 0, "home": cap["star"]}


def test_losing_the_carrier_eliminates():
    g, M = game()
    star = M.stars[capital.of(g, "p1")["star"]]
    g.fleets["t"] = Fleet("t", "p1", {"transport": 1}, star.pos, star.name)
    capital.load(g, {"p1": orders.OrderSet([orders.LoadCapitalOrder("t")])})
    del g.fleets["t"]
    ev = capital.end_of_turn(g)
    assert ev[0]["why"] == "carrier_destroyed" and g.player("p1").status == "eliminated"


def test_no_last_human_win_in_capture_the_flag():
    g, M = game()
    g.player("p2").left = "resigned"
    assert seats.check_end(g) == []


def test_ai_game_runs_and_ends():
    seats_ = [setup.Seat(f"A{i}", ai_level=l) for i, l in enumerate(["aggressive", "aggressive", "balanced"])]
    g = setup.create_game(Settings(capture_the_flag=True, turns=None), seats_, seed="ctf-ai", game_id="c")
    M = gamemap.for_game(g, BASE)
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, ai.opening_purchase(g, p.id))
    g.phase = "orders"
    while g.phase != "finished" and g.turn < 120:
        os_ = {}
        ai.fill_orders(g, M, os_)
        turn.resolve_turn(g, M, os_)
        for p in g.players:
            view.player_view(g, M, p.id)
    assert g.phase == "finished" and g.result["reason"] == "victory" and g.result["reached"]


def test_the_carrier_cannot_be_reorganized_away_at_once():
    g, M = game()
    star = M.stars[capital.of(g, "p1")["star"]]
    g.fleets["t"] = Fleet("t", "p1", {"transport": 2}, star.pos, star.name, name="T")
    g.fleets["o"] = Fleet("o", "p1", {"scout": 2}, star.pos, star.name, name="O")
    capital.load(g, {"p1": orders.OrderSet([orders.LoadCapitalOrder("t")])})
    for o in (orders.MergeOrder(["t", "o"], "n"), orders.SplitOrder("t", {"transport": 1}, "n"), orders.SplitOrder("o", {"scout": 1}, "n")):
        assert fleets.reorganize_now(g, "p1", orders.OrderSet([o])), o
    assert {"t", "o"} <= set(g.fleets) and capital.end_of_turn(g) == []


def test_unarmed_ships_of_a_fallen_empire_can_retreat_without_neutral_colonies():
    g, M = game()
    star = M.stars["Canis"]
    g.fleets.clear()
    g.fleets["n"] = Fleet("n", NEUTRAL, {"scout": 2, "transport": 3}, star.pos, "Canis", name="N")
    g.fleets["c"] = Fleet("c", "p1", {"corvette": 1}, star.pos, "Canis", name="C")
    combat.resolve_combat(g, M, {})
    assert "n" not in g.fleets or g.fleets["n"].at != "Canis"


def test_computer_players_do_not_know_where_a_capital_went(monkeypatch):
    """Two games that differ only in where the enemy's capital stands now: the same orders."""
    out = []
    for where in (0, 1):
        g, M = game()
        g.player("p1").ai_level = "aggressive"
        g.player("p1").techs.append("unlimited_ship_range")
        here = M.stars["Canis"]
        g.fleets["w"] = Fleet("w", "p1", {"dreadnought": 6}, here.pos, "Canis", name="W")
        guard = M.stars[capital.of(g, "p1")["star"]]
        g.fleets["v"] = Fleet("v", "p1", {"corvette": 1}, guard.pos, guard.name, name="V")
        home = capital.of(g, "p2")["star"]
        far = sorted(s.name for s in g.systems.values() if s.planets is None)[where * 5]
        capital.capitals(g)["p2"] = {"star": far, "planet": 0, "home": home}
        out.append([o for o in ai.decide(g, M, "p1").orders if isinstance(o, orders.MoveOrder)])
    assert out[0] == out[1] and any(o.fleet_id == "w" and o.destination == home for o in out[0])
