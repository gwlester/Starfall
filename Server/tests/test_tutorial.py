"""Tutorial mode (ToDo 8): every account can practise; the server checks each step that changes the game."""
import pytest

from .engine_here import edit, page  # noqa: F401
from app import auth
from app.service import Service
from app.storage import SqliteStorage


@pytest.fixture
def svc(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    s = Service(SqliteStorage(":memory:"))
    s.bootstrap("boss")
    s.signup("joe", "joe@x.org", "password123")                     # join only
    return s


def play(svc, u, gid, action, body=None):
    return page(svc, u, gid, action, body or {})[1]


def step_id(svc, u, gid):
    t = play(svc, u, gid, "view")["game"]["tutorial"]
    return t["steps"][t["step"]]["id"] if t["step"] < len(t["steps"]) else None


def next_(svc, u, gid):
    return play(svc, u, gid, "tutorial_next", {"step": step_id(svc, u, gid)})


def test_the_whole_tutorial_with_the_server_checks(svc):
    joe = svc.store.get_user("joe")
    out = svc.start_tutorial(joe)[1]
    gid = out["id"]
    assert svc.start_tutorial(joe)[1]["id"] == gid                         # continue, not a second one
    v = play(svc, joe, gid, "view")
    assert v["turn"] == 1 and v["game"]["tutorial"]["step"] == 0 and v["game"]["deadline"] is None
    assert [g["tutorial"] for g in svc.list_games(joe)[1]["mine"]] == [True]
    boss = svc.store.get_user("boss")
    assert svc.list_games(boss)[1]["others"] == [] and svc.admin_games(boss)[1]["games"] == []    # private
    fl = {f["name"]: f["id"] for f in v["fleets"] if f["mine"]}

    assert all(next_(svc, joe, gid)["ok"] for _ in range(4))                    # welcome, map, home, select
    assert step_id(svc, joe, gid) == "split"
    assert not next_(svc, joe, gid)["ok"]                                 # not split yet
    assert not play(svc, joe, gid, "end_turn")["ok"]                      # End turn waits for the steps
    assert play(svc, joe, gid, "reorganize", {"orders": [{"type": "split", "fleet_id": fl["Scouts"], "ships": {"scout": 3}, "new_id": "p1-rx1"}]})["ok"]
    assert next_(svc, joe, gid)["ok"]

    moves = [{"type": "move", "fleet_id": fl["Scouts"], "destination": "Hamal"}]           # wrong star first
    play(svc, joe, gid, "orders", {"orders": moves})
    assert "Kruger" in next_(svc, joe, gid)["errors"][0]
    moves = [{"type": "move", "fleet_id": fl["Scouts"], "destination": "Kruger"}]
    assert play(svc, joe, gid, "orders", {"orders": moves})["ok"] and next_(svc, joe, gid)["ok"]
    moves.append({"type": "move", "fleet_id": "p1-rx1", "destination": "Hamal"})
    play(svc, joe, gid, "orders", {"orders": moves})
    assert next_(svc, joe, gid)["ok"]
    moves.append({"type": "move", "fleet_id": fl["Corvettes"], "destination": "Barnard"})
    play(svc, joe, gid, "orders", {"orders": moves})
    assert next_(svc, joe, gid)["ok"]
    play(svc, joe, gid, "orders", {"orders": moves[1:]})                  # oops: the Kruger order is gone again
    moves.append({"type": "move", "fleet_id": fl["Transports"], "destination": "Barnard"})
    play(svc, joe, gid, "orders", {"orders": moves[1:]})
    assert next_(svc, joe, gid)["ok"] and step_id(svc, joe, gid) == "end1"
    assert not next_(svc, joe, gid)["ok"]                                 # End turn is not "next"
    err = play(svc, joe, gid, "end_turn")
    assert not err["ok"] and "Kruger" in err["errors"][0]                 # the final word, at End turn
    play(svc, joe, gid, "orders", {"orders": moves})
    assert play(svc, joe, gid, "end_turn")["ok"]

    v = play(svc, joe, gid, "view")
    assert v["turn"] == 2 and step_id(svc, joe, gid) == "history"
    assert next_(svc, joe, gid)["ok"]
    bar = next(s for s in v["systems"] if s["name"] == "Barnard")
    assert [p["type"] for p in bar["planets"]] == ["terran"]             # fixed by the lesson: the same for everyone
    play(svc, joe, gid, "orders", {"orders": [{"type": "debark", "fleet_id": fl["Transports"], "count": 10, "planet": 0}]})
    assert next_(svc, joe, gid)["ok"] and play(svc, joe, gid, "end_turn")["ok"]
    assert next_(svc, joe, gid)["ok"] and play(svc, joe, gid, "end_turn")["ok"]            # stars, end3
    v = play(svc, joe, gid, "view")
    assert v["turn"] == 4 and step_id(svc, joe, gid) == "production"
    assert sorted(c["star"] for c in v["colonies"]) == ["Barnard", "Scorpii"]
    assert not next_(svc, joe, gid)["ok"]
    assert play(svc, joe, gid, "production", {"colonies": [{"star": "Scorpii", "planet": 2, "ships": {"corvette": 2}}]})["ok"]
    assert next_(svc, joe, gid)["ok"] and play(svc, joe, gid, "end_turn")["ok"]
    assert step_id(svc, joe, gid) == "done" and next_(svc, joe, gid)["ok"]
    assert step_id(svc, joe, gid) is None
    assert play(svc, joe, gid, "end_turn")["ok"]                          # free play afterwards

    again = svc.start_tutorial(joe, restart=True)[1]["id"]                # restart: a fresh game, the old one gone
    assert again != gid and svc.store.get_game(gid) is None
    assert play(svc, joe, again, "view")["turn"] == 1


def test_the_tutorial_ai_never_moves(svc):
    joe = svc.store.get_user("joe")
    gid = svc.start_tutorial(joe)[1]["id"]
    with edit(svc, gid) as g:
        before = {f.id: (f.pos, f.site) for f in g.groups_of("p2")}
    svc.engine.do(gid, "force")
    with edit(svc, gid) as g:
        assert g.round == 2 and {f.id: (f.pos, f.site) for f in g.groups_of("p2")} == before


def test_tutorial_needs_an_account_and_a_tutorial_game(svc):
    assert svc.start_tutorial(None)[0] == 401
    boss = svc.store.get_user("boss")
    from tests.test_service import make_game
    gid = make_game(svc, boss)
    svc.start(boss, gid)
    assert play(svc, boss, gid, "tutorial_next", {"step": "x"})["errors"] == ["this is not a tutorial game"]


def lesson_game(svc, name):
    joe = svc.store.get_user("joe")
    return joe, svc.start_tutorial(joe, lesson=name)[1]["id"]


def test_lessons_are_listed_with_each_users_games(svc):
    joe = svc.store.get_user("joe")
    ids = [x["id"] for x in svc.tutorials(joe)[1]["lessons"]]
    assert ids == ["basics", "battles", "research", "standing"]
    gid = svc.start_tutorial(joe, lesson="research")[1]["id"]
    rows = {x["id"]: x for x in svc.tutorials(joe)[1]["lessons"]}
    assert rows["research"]["game"] == gid and rows["basics"]["game"] is None and not rows["research"]["done"]
    assert svc.start_tutorial(joe, lesson="battles")[1]["id"] != gid                      # one game per lesson
    assert svc.start_tutorial(joe, lesson="nope")[1]["errors"] == ["no such lesson"]
    assert svc.tutorials(None)[0] == 401


def test_battles_lesson(svc):
    joe, gid = lesson_game(svc, "battles")
    v = play(svc, joe, gid, "view")
    assert v["game"]["tutorial"]["name"] == "Battles" and v["game"]["name"] == "Tutorial: Battles"
    fl = {f["name"]: f["id"] for f in v["fleets"] if f["mine"]}
    assert next_(svc, joe, gid)["ok"] and next_(svc, joe, gid)["ok"]                      # welcome, select
    assert "together" in next_(svc, joe, gid)["errors"][0]
    assert play(svc, joe, gid, "reorganize", {"orders": [{"type": "merge", "fleet_ids": [fl["Corvettes"], fl["Cruisers"]], "new_id": "p1-rm", "name": None}]})["ok"]
    assert next_(svc, joe, gid)["ok"]
    play(svc, joe, gid, "orders", {"orders": [{"type": "move", "fleet_id": fl["Scouts"], "destination": "Barnard"}]})
    assert not next_(svc, joe, gid)["ok"]                                                 # scouts are not the warships
    play(svc, joe, gid, "orders", {"orders": [{"type": "move", "fleet_id": "p1-rm", "destination": "Barnard"}]})
    assert next_(svc, joe, gid)["ok"] and play(svc, joe, gid, "end_turn")["ok"]
    with edit(svc, gid) as g:
        assert g.sites["Barnard/0"].holder == "p1"                                        # taken, as the lesson says
        assert not [f for f in g.groups_of("p2") if f.site == "Barnard"]
    for _ in range(4):
        assert next_(svc, joe, gid)["ok"]                                                 # report, hold, after, done
    assert step_id(svc, joe, gid) is None


def test_research_lesson(svc):
    joe, gid = lesson_game(svc, "research")
    v = play(svc, joe, gid, "view")
    assert v["turn"] == 4 and v["production"]["colonies"] and v["me"]["speed"] == 3        # begins at production
    assert next_(svc, joe, gid)["ok"] and next_(svc, joe, gid)["ok"]
    play(svc, joe, gid, "production", {"colonies": [{"star": "Scorpii", "planet": 2, "research": {"speed_4": 20}}]})
    assert "30 EDP into speed 4" in next_(svc, joe, gid)["errors"][0]
    play(svc, joe, gid, "production", {"colonies": [{"star": "Scorpii", "planet": 2, "research": {"speed_4": 30}, "ships": {"corvette": 2}}]})
    assert next_(svc, joe, gid)["ok"] and play(svc, joe, gid, "end_turn")["ok"]
    assert play(svc, joe, gid, "view")["me"]["speed"] == 4
    assert next_(svc, joe, gid)["ok"] and next_(svc, joe, gid)["ok"] and step_id(svc, joe, gid) is None


def test_standing_orders_lesson(svc):
    joe, gid = lesson_game(svc, "standing")
    fl = {f["name"]: f["id"] for f in play(svc, joe, gid, "view")["fleets"] if f["mine"]}
    assert next_(svc, joe, gid)["ok"] and next_(svc, joe, gid)["ok"]                      # welcome, open More
    play(svc, joe, gid, "orders", {"orders": [{"type": "standing", "withdraw": {"mode": "rounds", "n": 2}}]})
    assert not next_(svc, joe, gid)["ok"]                                                 # 2 rounds is not what was asked
    empire = {"type": "standing", "withdraw": {"mode": "rounds", "n": 1}}
    play(svc, joe, gid, "orders", {"orders": [empire]})
    assert next_(svc, joe, gid)["ok"] and next_(svc, joe, gid)["ok"]                      # empire, select
    play(svc, joe, gid, "orders", {"orders": [empire, {"type": "standing", "fleet_id": fl["Scouts"], "targeting": "weakest"}]})
    assert not next_(svc, joe, gid)["ok"]                                                 # the wrong fleet
    mine = [empire, {"type": "standing", "fleet_id": fl["Corvettes"], "targeting": "weakest"}]
    play(svc, joe, gid, "orders", {"orders": mine})
    assert next_(svc, joe, gid)["ok"]
    play(svc, joe, gid, "orders", {"orders": mine + [{"type": "move", "fleet_id": fl["Corvettes"], "destination": "Barnard"}]})
    assert next_(svc, joe, gid)["ok"] and play(svc, joe, gid, "end_turn")["ok"]
    with edit(svc, gid) as g:
        cor = g.groups[fl["Corvettes"]]
        assert cor.units == {"corvette": 5} and cor.site is None and cor.goal == "Scorpii"                       # one round (it costs one of six), then back
        assert sum(f.units.get("cruiser", 0) for f in g.groups_of("p2") if f.site == "Barnard") > 0              # the enemy holds it
    assert next_(svc, joe, gid)["ok"] and next_(svc, joe, gid)["ok"] and step_id(svc, joe, gid) is None
