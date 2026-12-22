from engine import ai, gamemap, seats, setup, turn, view
from engine.state import Colony, Fleet, Planet, Settings

M = gamemap.load("original")


def game(n_humans=2, n_ai=1, **kw):
    s = [setup.Seat(f"H{i}", user_id=f"u{i}") for i in range(n_humans)] + \
        [setup.Seat(f"A{i}", ai_level="cautious") for i in range(n_ai)]
    g = setup.create_game(Settings(**kw), s, seed="se", game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    return g


def test_ai_takeover_plays_on_with_the_chosen_level():
    g = game(3, 0, kicked_policy="ai", takeover_level="aggressive")
    ev = seats.leave(g, "p2", "kicked")
    p = g.player("p2")
    assert p.is_ai and p.ai_level == "aggressive" and p.status == "active" and p.left == "kicked"
    assert ev[0]["type"] == "player_left" and ev[0]["participants"] == ["p2"]          # nobody had met them
    assert [h.id for h in seats.humans(g)] == ["p1", "p3"]
    s = {}
    ai.fill_orders(g, M, s)
    assert "p2" in s and s["p2"].orders                                                # the AI gives its orders
    assert seats.leave(g, "p2", "kicked") == []                                        # only once


def test_freeze_and_remove():
    g = game(3, 0, kicked_policy="freeze")
    seats.leave(g, "p1", "resigned")
    assert g.player("p1").status == "kicked" and g.fleets_of("p1") and not g.player("p1").is_ai
    s = {}
    ai.fill_orders(g, M, s)
    assert "p1" not in s
    g = game(3, 0, kicked_policy="remove")
    sysm = g.systems["Canis"]
    sysm.planets = [Planet("terran", 60, False, Colony(owner="p1", population=10)),
                    Planet("terran", 60, False, Colony(owner="p2", population=10, conqueror="p1", conquered_turn=1))]
    seats.leave(g, "p1", "kicked")
    assert not g.fleets_of("p1") and sysm.planets[0].colony is None and sysm.planets[1].colony.conqueror is None


def test_those_who_met_them_are_told():
    g = game(3, 0)
    g.player("p3").met.append("p2")
    g.player("p2").met.append("p3")
    ev = seats.leave(g, "p2", "resigned")
    assert ev[0]["participants"] == ["p2", "p3"]
    assert view.report_for(ev, "p3") and not view.report_for(ev, "p1")


def test_rejoin_limits():
    g = game(3, 0, kicked_policy="ai", rejoin_limit=1)
    assert seats.can_rejoin(g, "p1") == "that player has not left"
    seats.leave(g, "p1", "kicked")
    err, ev = seats.rejoin(g, "p1")
    p = g.player("p1")
    assert err is None and not p.is_ai and not p.left and p.rejoins_used == 1 and ev[0]["type"] == "player_back"
    seats.leave(g, "p1", "kicked")
    assert seats.rejoin(g, "p1")[0] == "no rejoins left"
    g = game(3, 0, kicked_policy="remove", rejoin_limit=3)
    seats.leave(g, "p1", "kicked")
    assert seats.can_rejoin(g, "p1") == "the empire was removed"
    g = game(3, 0)
    seats.leave(g, "p1", "kicked")
    assert seats.can_rejoin(g, "p1") == "this game allows no rejoining"


def test_game_ends_for_lack_of_humans():
    g = game(3, 1)
    seats.leave(g, "p1", "kicked")
    assert seats.check_end(g) == [] and g.phase != "finished"
    seats.leave(g, "p2", "resigned")
    ev = seats.check_end(g)
    assert g.phase == "finished" and ev[0]["humans_left"] == ["p3"]
    solo = game(1, 2)
    assert seats.check_end(solo) == []
    seats.leave(solo, "p1", "resigned")
    assert seats.check_end(solo) and solo.phase == "finished"
