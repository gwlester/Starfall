"""Changing the optional rules of a game that has not started: who may, until when, and which go together."""
import pytest

from board import gamemap

from .api import Api

SEATS = [{"kind": "open"}, {"kind": "open"}, {"kind": "ai"}]


@pytest.fixture
def api():
    a = Api()
    for n in ("ann", "bob"):
        a.user(n)
    return a


def rules(api, gid):
    s = api.get(f"/api/games/{gid}", "ann")[1]["settings"]
    return s["optional_rules"], s["shared_research"]


def want(*ids, shared=True):
    return {"optional_rules": list(ids), "shared_research": shared}


@pytest.mark.parametrize("plays", [True, False])
def test_the_creator_changes_them_while_nobody_else_has_a_seat(api, plays):
    gid = api.game("ann", SEATS, creator_plays=plays, settings={"optional_rules": ["B_stronger_class2"], "disasters": "rare"})
    before = api.get(f"/api/games/{gid}", "ann")[1]["settings"]
    api.ok(f"/api/games/{gid}/rules", "ann", want("V_sensor_buoys", "L_trade", "L_trade", shared=False))
    after = api.get(f"/api/games/{gid}", "ann")[1]["settings"]
    assert rules(api, gid) == (["L_trade", "V_sensor_buoys"], False) and after == before | {"optional_rules": ["L_trade", "V_sensor_buoys"], "shared_research": False}
    api.ok(f"/api/games/{gid}/rules", "ann", want())
    assert rules(api, gid) == ([], True)


def test_the_game_starts_with_the_changed_rules(api):
    gid = api.game("ann", SEATS)
    api.ok(f"/api/games/{gid}/rules", "ann", want("V_sensor_buoys"))
    api.ok(f"/api/games/{gid}/start", "ann")
    assert rules(api, gid) == (["V_sensor_buoys"], True)
    api.refused(f"/api/games/{gid}/rules", "ann", want(), "has started")


def test_not_once_another_player_has_joined_but_again_when_they_left(api):
    gid = api.game("ann", SEATS, invited=["bob"])
    path = f"/api/games/{gid}/rules"
    api.ok(path, "ann", want("L_trade"))                   # (invited is not joined)
    api.ok(f"/api/games/{gid}/join", "bob", {"seat": 1})
    api.refused(path, "ann", want(), "another player has joined")
    api.ok(f"/api/games/{gid}/leave", "bob")
    api.ok(path, "ann", want())


def test_nobody_else_changes_them(api):
    gid = api.game("ann", SEATS)
    for who in ("bob", "boss"):
        assert api.refused(f"/api/games/{gid}/rules", who, want(), "only the creator") == 403
    assert api.refused("/api/games/abc/rules", "ann", want()) == 404


@pytest.mark.parametrize("settings,body,why", [
    ({}, want("Z_none"), "unknown"), ({}, {"optional_rules": "L_trade", "shared_research": True}, "unknown"), ({}, {"optional_rules": [3], "shared_research": True}, "unknown"), ({}, {}, "unknown"),
    ({}, want("A_groups_of_5"), "needs"), ({"win_conditions": ["secret_target"], "optional_rules": ["D_weaker_shields"]}, want(), "needs optional rule D"),
    ({"turns": None, "optional_rules": ["D_weaker_shields"]}, want(), "cannot decide")])
def test_rules_that_do_not_go_together_are_refused(api, settings, body, why):
    gid = api.game("ann", SEATS, settings=settings)
    before = rules(api, gid)
    api.refused(f"/api/games/{gid}/rules", "ann", body, why)
    assert rules(api, gid) == before


def test_guards_need_a_map_with_a_guarded_star(api):
    m = {k: v for k, v in gamemap.load_dict("original").items() if k != "guarded"} | {"id": "plain"}
    api.svc.store.put_map({"id": "plain", "owner": "ann", "name": "Plain", "author": "", "status": "public", "max_players": 4, "stars": 54, "description": "", "created": 1, "updated": 1, "note": None, "map": m})
    gid = api.game("ann", SEATS, settings={"map_id": "plain"})
    api.refused(f"/api/games/{gid}/rules", "ann", want("H2_draconis_guards"), "no guarded star")
