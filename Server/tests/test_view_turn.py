from engine import exploration, gamemap, hexgrid, movement, orders, setup, turn, view
from engine.state import Colony, Fleet, Settings

M = gamemap.load("original")
L = hexgrid.label


def game():
    g = setup.create_game(Settings(), [setup.Seat("A", user_id="a"), setup.Seat("B", user_id="b")], seed="v", game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    return g


def test_view_hides_enemy_and_unexplored():
    g = game()
    s = M.star_by_name("Canis")
    g.fleets["mine"] = Fleet("mine", "p1", {"scout": 1}, L(s.hex), arrived_turn=g.turn)
    g.fleets["theirs"] = Fleet("theirs", "p2", {"corvette": 1}, L(s.hex))
    g.fleets["far"] = Fleet("far", "p2", {"corvette": 9}, "A10")
    v = view.player_view(g, M, "p1")
    ids = {f["id"] for f in v["fleets"]}
    assert "mine" in ids and "theirs" not in ids and "far" not in ids
    assert any(f["owner"] == "p2" and f["id"] is None and f["hex"] == L(s.hex) for f in v["fleets"])   # seen, but no id
    assert all(f["hex"] == L(s.hex) or f["owner"] == "p1" for f in v["fleets"])
    assert v["systems"] == []
    v2 = view.player_view(g, M, "p2")
    assert not any(f["id"] == "mine" for f in v2["fleets"])


def test_view_shows_planets_after_exploring_and_hides_enemy_colony_details():
    g = game()
    s = M.star_by_name("Canis")
    g.fleets["m"] = Fleet("m", "p1", {"corvette": 1}, L(s.hex), arrived_turn=g.turn)
    exploration.explore(g, M)
    g.systems["Canis"].planets[0].colony = Colony("p2", 20, factories=7, shield=True)
    v = view.player_view(g, M, "p1")
    pl = v["systems"][0]["planets"][0]
    assert pl["colony"] == {"owner": "p2", "shield": True}
    g.systems["Canis"].planets[0].colony = Colony("p1", 20, factories=7)
    assert view.player_view(g, M, "p1")["systems"][0]["planets"][0]["colony"]["factories"] == 7
    # the other player has not explored it
    assert view.player_view(g, M, "p2")["systems"] == []


def test_resolve_turn_runs_phases_and_reports_are_private():
    g = game()
    s = M.star_by_name("Canis")
    g.player("p1").techs += ["unlimited_ship_communication", "unlimited_ship_range", "speed_8"]
    ring = hexgrid.neighbors(s.hex)
    g.fleets.clear()
    g.fleets["m"] = Fleet("m", "p1", {"corvette": 1}, L(ring[0]))
    ev = turn.resolve_turn(g, M, {"p1": orders.OrderSet([orders.MoveOrder("m", L(s.hex))])})
    assert g.turn == 2
    mine = view.report_for(ev, "p1")
    theirs = view.report_for(ev, "p2")
    assert {e["type"] for e in mine} >= {"move", "arrived", "explored", "turn_end"}
    assert {e["type"] for e in theirs} == {"turn_end"}
    assert view.player_view(g, M, "p1")["systems"][0]["name"] == "Canis"


def test_game_finishes_after_last_turn():
    g = game()
    g.settings.turns = 2
    turn.resolve_turn(g, M, {})
    assert g.phase == "opening" or g.phase == "orders"
    turn.resolve_turn(g, M, {})
    assert g.phase == "finished"
