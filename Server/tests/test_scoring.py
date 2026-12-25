"""Scoring, ways to win, no turn limit, last human standing, admin end (ToDo rounds 30 and 31)."""
import pytest

from app import auth
from app.service import Service
from app.storage import SqliteStorage
from engine import gamemap, production, scoring, seats, setup, turn, view
from engine.state import Colony, Fleet, Planet, Settings

M = gamemap.load("original")


def game(n_humans=2, n_ai=1, **kw):
    s = [setup.Seat(f"H{i}", user_id=f"u{i}") for i in range(n_humans)] + \
        [setup.Seat(f"A{i}", ai_level="cautious") for i in range(n_ai)]
    g = setup.create_game(Settings(**kw), s, seed="sc", game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    return g


def star(g, name="Canis", planets=("terran", "sub_terran", "barren")):
    g.systems[name].planets = [Planet(t, 60) for t in planets]
    return g.systems[name]


def ship(g, owner, at, kind="corvette", n=1):
    fid = g.new_fleet_id(owner)
    g.fleets[fid] = Fleet(fid, owner, {kind: n}, M.star_by_name(at).pos, at)
    return fid


def test_control_rules_a_to_d():
    g = game()
    s = star(g)
    s.planets[0].colony = Colony("p1", 10)
    ship(g, "p2", "Canis", "dreadnought")
    assert scoring.controller(g, "Canis", 0) == ["p1"]                  # (a) even with enemy ships there
    s.planets[0].colony.conqueror = "p2"
    assert scoring.controller(g, "Canis", 0) == ["p2"]                  # (b) conquered, warship present
    g.fleets.clear()
    ship(g, "p2", "Canis", "scout")
    assert scoring.controller(g, "Canis", 0) == ["p1"]                  # (b) needs a warship
    for kind in ("patrol_boat", "gunboat", "monitor"):                  # those hold it too, so they score it too
        g.fleets.clear()
        ship(g, "p2", "Canis", kind)
        assert scoring.controller(g, "Canis", 0) == ["p2"]
    g.fleets.clear()
    ship(g, "p2", "Canis", "scout")
    s.planets[0].colony = None
    assert scoring.controller(g, "Canis", 1) == ["p2"]                  # (c) empty, any ship of theirs
    g.fleets.clear()
    s.planets[0].colony = Colony("p1", 10)
    assert scoring.controller(g, "Canis", 1) == ["p1"]                  # (d) colony elsewhere at the star
    ship(g, "p3", "Canis", "scout")
    assert scoring.controller(g, "Canis", 1) == ["p3"]                  # (d) fails with enemy ships; (c) for p3


def test_the_score_shown_does_not_tell_what_is_at_an_unexplored_star():
    g = game()
    s = star(g)                                                         # terran, sub-terran, barren
    g.fleets.clear()
    ship(g, "p1", "Canis")
    shown = lambda: view.player_view(g, M, "p1")["score"]               # noqa: E731
    assert "p1" not in s.explored_by and shown()["points"] == shown()["terran"] == shown()["sub_terran"] == 0
    assert scoring.score(g, "p1")["points"] == 4 == scoring.standings(g)[0]["points"]                   # it still counts
    s.planets[0].colony = Colony("p2", 10, conqueror="p1", conquered_turn=1)                            # taken without exploring:
    assert shown()["points"] == 3 and shown()["terran"] == 1                                            # that planet is known
    s.explored_by.append("p1")
    assert shown() == scoring.score(g, "p1") and shown()["points"] == 4


def test_points_and_standings_with_population_tiebreak():
    g = game()
    a = star(g, "Canis")
    a.planets[0].colony = Colony("p1", 30)                              # terran: 3
    b = star(g, "Lyrae", ("terran", "barren"))
    b.planets[0].colony = Colony("p2", 20)                              # terran: 3
    g.fleets.clear()
    sc = scoring.score(g, "p1")
    assert sc == {"points": 4, "terran": 1, "sub_terran": 1, "population": 30}   # + sub-terran by (d)
    b.planets[1].colony = None
    a.planets[1].colony = Colony("p3", 1)                               # p3 takes Canis's sub-terran
    rows = scoring.standings(g)
    assert [(r["player"], r["points"], r["place"]) for r in rows] == [("p1", 3, 1), ("p2", 3, 2), ("p3", 1, 3)]
    b.planets[0].colony.population = 30                                 # equal points and population: shared
    assert [r["place"] for r in scoring.standings(g)] == [1, 1, 3]


def test_removed_and_eliminated_score_zero_and_notes():
    g = game(kicked_policy="ai")
    star(g).planets[0].colony = Colony("p2", 10)
    seats.leave(g, "p2", "resigned")
    assert scoring.score(g, "p2")["points"] > 0 and scoring.note(g, "p2") == "AI since turn 1"
    g.player("p3").status = "eliminated"
    assert scoring.score(g, "p3")["points"] == 0 and scoring.note(g, "p3") == "eliminated"
    g2 = game(kicked_policy="remove")
    star(g2).planets[0].colony = Colony("p2", 10)
    seats.leave(g2, "p2", "kicked")
    assert scoring.score(g2, "p2")["points"] == 0 and scoring.note(g2, "p2") == "removed on turn 1"


def test_turn_limit_end_names_the_winner():
    g = game(turns=10)
    while g.phase != "finished":
        ev = turn.resolve_turn(g, M, {})
    over = ev[-1]
    assert over["type"] == "game_over" and over["reason"] == "turns" and over["turn"] == 10
    assert g.result["reason"] == "turns" and over["standings"]


def test_no_turn_limit_runs_on_and_production_never_stops():
    g = game(turns=None, win_conditions=["pop500"])
    c = Colony("p1", 10, founded_turn=1)
    assert production.next_production(g, c, 1000) is not None
    for _ in range(50):
        turn.resolve_turn(g, M, {})
    assert g.phase != "finished" and g.turn == 51


def test_ways_to_win_and_two_at_once():
    g = game(win_conditions=["terran10"])
    for i, name in enumerate(list(g.systems)[:10]):
        star(g, name, ("terran",)).planets[0].colony = Colony("p1", 5)
    g.fleets.clear()
    ev = scoring.check_wins(g)
    assert ev and ev[0]["winners"] == ["p1"] and ev[0]["reached"] == {"p1": ["terran10"]} and g.phase == "finished"

    g = game(win_conditions=["pop500", "terran10"])
    names = list(g.systems)
    star(g, names[0], ("terran",)).planets[0].colony = Colony("p1", 500)
    star(g, names[1], ("terran",)).planets[0].colony = Colony("p2", 500)
    star(g, names[2], ("sub_terran",)).planets[0].colony = Colony("p2", 10)    # p2: one more point
    g.fleets.clear()
    ev = scoring.check_wins(g)
    assert ev[0]["winners"] == ["p2"] and set(ev[0]["reached"]) == {"p1", "p2"}


def test_last_human_standing_wins_but_not_in_solo():
    g = game(n_humans=3)
    seats.leave(g, "p2", "resigned")
    assert seats.check_end(g) == []
    seats.leave(g, "p3", "resigned")
    ev = seats.check_end(g)
    assert ev[0]["reason"] == "last_human" and ev[0]["winners"] == ["p1"]
    solo = game(n_humans=1, n_ai=3)
    ev = seats.leave(solo, "p1", "resigned") and seats.check_end(solo)
    assert ev[0]["reason"] == "humans"


# -- service ---------------------------------------------------------------------------------------------

@pytest.fixture
def svc(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    s = Service(SqliteStorage(":memory:"))
    s.bootstrap("boss")
    return s


def U(svc, name):
    return svc.store.get_user(name)


def test_creating_a_game_with_no_turn_limit(svc):
    boss = U(svc, "boss")
    body = {"seats": [{"kind": "open"}, {"kind": "ai"}], "settings": {"turns": None, "opening_purchase": False}}
    assert "needs at least one way to win" in svc.create_game(boss, body)[1]["errors"][0]
    body["settings"]["win_conditions"] = ["bogus"]
    assert not svc.create_game(boss, body)[1]["ok"]
    body["settings"]["win_conditions"] = ["pop500", "terran10"]
    st, out = svc.create_game(boss, body)
    assert out["ok"]
    assert svc.start(boss, out["id"])[1]["ok"]
    v = svc.play(boss, out["id"], "view", {})[1]
    assert v["limits"]["turns"] is None and [w["id"] for w in v["limits"]["win_conditions"]] == ["pop500", "terran10"]
    assert v["score"]["points"] == 0 and v["result"] is None
    assert [w["id"] for w in svc.creation_options(boss)[1]["win_conditions"]] == ["terran10", "pop500", "guarded_system",
                                                                                  "secret_target"]


def test_admin_ends_a_running_game(svc):
    boss = U(svc, "boss")
    svc.signup("joe", "joe@x.org", "password123")
    st, out = svc.create_game(boss, {"name": "Long", "seats": [{"kind": "open"}, {"kind": "open"}, {"kind": "ai"}],
                                     "settings": {"opening_purchase": False}})
    gid = out["id"]
    svc.join(U(svc, "joe"), gid, 1, None)
    svc.start(boss, gid)
    assert svc.admin_games(U(svc, "joe"))[0] == 403
    assert svc.admin_end_game(U(svc, "joe"), gid)[0] == 403
    games = svc.admin_games(boss)[1]["games"]
    assert [g["name"] for g in games] == ["Long"] and games[0]["players"][2].startswith("AI")
    assert svc.admin_end_game(boss, gid)[1]["ok"]
    assert svc.store.get_game(gid)["meta"]["status"] == "finished"
    assert not svc.admin_end_game(boss, gid)[1]["ok"]
    assert svc.admin_games(boss)[1]["games"] == []
    v = svc.play(U(svc, "joe"), gid, "view", {})[1]
    assert v["result"]["reason"] == "admin" and len(v["result"]["table"]) == 3
    row = v["result"]["table"][0]
    assert {"name", "color", "user", "ai_level", "points", "population", "place", "winner"} <= set(row)
    msgs = svc.chat(U(svc, "joe"), gid, "chat", {}, {})[1]["messages"]
    assert msgs[-1]["text"].startswith("The game is over: an admin ended it")
    assert any(n["kind"] == "game_over" for n in svc.notices(U(svc, "joe"))[1]["notices"])


def test_a_sub_option_needs_its_rule(svc):
    boss = U(svc, "boss")
    body = {"seats": [{"kind": "open"}, {"kind": "ai"}], "settings": {"optional_rules": ["A_groups_of_5"]}}
    out = svc.create_game(boss, body)[1]
    assert not out["ok"] and any("needs A. Simple growth" in e for e in out["errors"])
    body["settings"]["optional_rules"] = ["A_simple_growth", "A_groups_of_5"]
    assert svc.create_game(boss, body)[1]["ok"]
