from engine import exploration, gamemap, movement, orders, setup, turn, view
from engine.state import Colony, Fleet, Planet, Settings

M = gamemap.load("original")


def game():
    g = setup.create_game(Settings(), [setup.Seat("A", user_id="a"), setup.Seat("B", user_id="b")], seed="v", game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    return g


def test_view_hides_enemy_and_unexplored():
    g = game()
    s = M.star_by_name("Canis")
    g.fleets["mine"] = Fleet("mine", "p1", {"scout": 1}, s.pos, s.name, arrived_turn=g.turn)
    g.fleets["theirs"] = Fleet("theirs", "p2", {"corvette": 1}, s.pos, s.name)
    g.fleets["far"] = Fleet("far", "p2", {"corvette": 9}, M.stars["Indi"].pos, "Indi")
    v = view.player_view(g, M, "p1")
    ids = {f["id"] for f in v["fleets"]}
    assert "mine" in ids and "theirs" not in ids and "far" not in ids
    assert any(f["owner"] == "p2" and f["id"] is None and f["at"] == s.name for f in v["fleets"])   # seen, but no id
    assert all(f["at"] == s.name or f["owner"] == "p1" for f in v["fleets"])
    assert v["systems"] == []
    v2 = view.player_view(g, M, "p2")
    assert not any(f["id"] == "mine" for f in v2["fleets"])


def test_view_shows_planets_after_exploring_and_hides_enemy_colony_details():
    g = game()
    s = M.star_by_name("Canis")
    g.fleets["m"] = Fleet("m", "p1", {"corvette": 1}, s.pos, s.name, arrived_turn=g.turn)
    g.systems["Canis"].planets = [Planet("terran", 40)]                    # rolled planets may be none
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
    g.fleets.clear()
    g.fleets["m"] = Fleet("m", "p1", {"corvette": 1}, (s.pos[0] + 1.0, s.pos[1]))
    g.fleets["far"] = Fleet("far", "p2", {"scout": 1}, (s.pos[0] + 20.0, s.pos[1] + 20.0))   # p2 stays in the game
    ev = turn.resolve_turn(g, M, {"p1": orders.OrderSet([orders.MoveOrder("m", "Canis")])})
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


def test_can_act_only_when_something_can_be_decided():
    from engine import movement
    g = game()
    g.fleets.clear()
    assert not turn.can_act(g, M, "p1")                         # no fleets, nothing to do
    g.fleets["w"] = Fleet("w", "p1", {"scout": 1})              # waiting to enter: can be ordered
    assert turn.can_act(g, M, "p1")
    s = M.stars["Canis"]
    g.fleets["w"] = Fleet("w", "p1", {"scout": 1}, (s.pos[0] + 1, s.pos[1]), None, "Canis", [s.pos])
    assert not turn.can_act(g, M, "p1")                         # travelling in open space
    g.player("p1").techs.append("unlimited_ship_communication")
    assert turn.can_act(g, M, "p1")                             # may redirect
    g.player("p1").techs.remove("unlimited_ship_communication")
    g.fleets["w"].at, g.fleets["w"].pos = "Canis", s.pos
    assert turn.can_act(g, M, "p1")                             # at a star
    g.player("p1").status = "removed"
    assert not turn.can_act(g, M, "p1")
