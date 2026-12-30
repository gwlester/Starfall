import json
import time
from pathlib import Path

import pytest

from .engine_here import edit, page  # noqa: F401
from app import auth
from app.service import Service
from app.storage import SqliteStorage

FIXTURES = Path(__file__).parent / "data" / "maps"


@pytest.fixture
def svc(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    s = Service(SqliteStorage(":memory:"))
    s.bootstrap("boss")
    return s


def player(svc, name):
    svc.signup(name, f"{name}@x.org", "password123")
    return svc.store.get_user(name)


def test_an_admin_makes_quick_games_on_built_in_and_generated_maps(svc):
    boss = svc.store.get_user("boss")
    rnd = json.loads((FIXTURES / "six-40-6.json").read_text())
    out = svc.admin_quick_games(boss, [{"players": 4, "map_id": "frontier"}, {"players": 6, "random_map": rnd},
                                       {"players": 8, "map_id": "real-forty"}])[1]
    assert out["ok"] and len(out["made"]) == 3
    ann = player(svc, "ann")
    open_ = svc.list_games(ann)[1]["open"]
    assert sorted(len(g["seats"]) for g in open_) == [4, 6, 8]
    g = next(g for g in open_ if len(g["seats"]) == 4)
    assert g["creator"] in ("starfall", "Sun Barons") and all(not s.get("user") for s in g["seats"])
    rec = svc.store.get_game(g["id"])
    assert rec["meta"]["quick"] and rec["meta"]["settings"]["deadline_days"] == 3 and rec["meta"]["settings"]["missed_turn"] == "skip"
    assert not svc.signin("starfall", "", local=True)[1]["ok"]


def test_quick_games_are_checked(svc):
    boss = svc.store.get_user("boss")
    assert svc.admin_quick_games(player(svc, "ann"), [{"players": 2}])[0] == 403
    assert not svc.admin_quick_games(boss, [])[1]["ok"]
    assert not svc.admin_quick_games(boss, [{"players": 2}] * 11)[1]["ok"]
    out = svc.admin_quick_games(boss, [{"players": 9, "map_id": "frontier"}, {"players": 6, "map_id": "frontier"}])[1]
    assert not out["ok"] and out["made"] == [] and len(out["errors"]) == 2      # 9 is too many; the original seats 4


def test_a_full_quick_game_starts_by_itself(svc):
    boss = svc.store.get_user("boss")
    gid = svc.admin_quick_games(boss, [{"players": 2, "map_id": "frontier"}])[1]["made"][0]
    ann, bob = player(svc, "ann"), player(svc, "bob")
    assert svc.join(ann, gid, 0, None)[1]["ok"]
    assert svc.store.get_game(gid)["meta"]["status"] == "lobby"
    assert svc.join(bob, gid, 1, None)[1]["ok"]
    assert svc.store.get_game(gid)["meta"]["status"] == "running"
    assert page(svc, ann, gid, "view", {})[0] == 200


def test_a_quick_game_never_starts_until_full(svc, overnight):
    boss = svc.store.get_user("boss")
    gid = svc.admin_quick_games(boss, [{"players": 4, "map_id": "frontier"}])[1]["made"][0]
    ann, bob = player(svc, "ann"), player(svc, "bob")
    svc.join(ann, gid, 0, None), svc.join(bob, gid, 1, None)
    overnight(svc, time.time() + 20 * 86400)
    assert svc.store.get_game(gid)["meta"]["status"] == "lobby"


def test_the_system_name_is_kept(svc):
    for name in ("Starfall", "SunBarons", "Sun-Barons"):
        assert "kept" in svc.signup(name, "s@x.org", "password123")[1]["errors"][0]


def test_the_system_user_takes_the_games_new_name(svc):
    svc.store.put_user(svc.system_user() | {"display": "Starfall"})
    assert svc.system_user()["display"] == "Sun Barons" == svc.store.get_user("starfall")["display"]


def test_a_creator_may_have_a_game_start_by_itself_when_full(svc):
    boss = svc.store.get_user("boss")
    ann = player(svc, "ann")
    body = {"name": "Auto", "seats": [{"kind": "open"}, {"kind": "open"}, {"kind": "ai"}], "auto_start": True,
            "settings": {"opening_purchase": False}}
    gid = svc.create_game(boss, body)[1]["id"]
    assert svc.get_lobby(ann, gid)[1]["auto_start"]
    assert svc.store.get_game(gid)["meta"]["status"] == "lobby"
    svc.join(ann, gid, 1, None)
    assert svc.store.get_game(gid)["meta"]["status"] == "running"
    plain = svc.create_game(boss, body | {"auto_start": False})[1]["id"]
    svc.join(ann, plain, 1, None)
    assert svc.store.get_game(plain)["meta"]["status"] == "lobby"


def test_an_admin_makes_real_time_quick_games(svc):
    boss = svc.store.get_user("boss")
    out = svc.admin_quick_games(boss, [{"players": 2, "map_id": "frontier"}], time_limit="m5")[1]
    m = svc.store.get_game(out["made"][0])["meta"]
    assert m["settings"]["deadline_minutes"] == 5 and m["settings"]["deadline_days"] is None
    assert m["name"] == "Quick real-time game for 2"
    assert svc.store.get_game(svc.admin_quick_games(boss, [{"players": 2, "map_id": "frontier"}], time_limit="d7")[1]["made"][0])["meta"]["settings"]["deadline_days"] == 7
    for bad in ("m16", "d0", "x3", "m"):
        assert not svc.admin_quick_games(boss, [{"players": 2, "map_id": "frontier"}], time_limit=bad)[1]["ok"]


def test_solo_quick_games_against_n_ais_start_when_their_one_player_joins(svc):
    boss = svc.store.get_user("boss")
    out = svc.admin_quick_games(boss, [{"ais": 3, "ai_level": "aggressive", "map_id": "frontier"},
                                       {"ais": 1, "ai_level": "random", "map_id": "frontier"}], "m5")[1]
    assert out["ok"] and len(out["made"]) == 2
    rec = svc.store.get_game(out["made"][0])
    m = rec["meta"]
    assert m["name"] == "Solo real-time game against 3 AIs" and m["quick"] and m["solo"]
    assert [s["kind"] for s in m["seats"]] == ["open", "ai", "ai", "ai"]
    assert {s.get("ai_level") for s in m["seats"][1:]} == {"aggressive"}
    assert svc.store.get_game(out["made"][1])["meta"]["name"] == "Solo real-time game against 1 AI"
    ann = player(svc, "ann")
    row = next(g for g in svc.list_games(ann)[1]["open"] if g["id"] == out["made"][0])
    assert row["solo"] and row["quick"]
    assert svc.join(ann, out["made"][0], 0, None)[1]["ok"]
    assert svc.store.get_game(out["made"][0])["meta"]["status"] == "running"        # full: started at once


def test_solo_quick_games_check_the_number_and_level_of_ais(svc):
    boss = svc.store.get_user("boss")
    errs = svc.admin_quick_games(boss, [{"ais": 0}, {"ais": 12}, {"ais": 2, "ai_level": "genius"},
                                        {"ais": 5, "map_id": "frontier"}])[1]["errors"]
    assert errs[0].startswith("game 1: 1 to 11 AIs") and errs[1].startswith("game 2:") and "genius" in errs[2]
    assert errs[3].startswith("game 4:")                                             # 6 players on a 4-entry map


def test_the_daily_run_makes_missing_games_again(svc, monkeypatch, overnight):
    """As on AWS. The ones that still wait stay, however old."""
    boss = svc.store.get_user("boss")
    keep = [{"players": 2, "time_limit": "d3", "games": 2}]
    assert svc.admin_quick_settings(boss, {"keep": keep})[1]["made"] == 2
    a, b = (r["id"] for r in svc.store.list_games())
    svc.store.delete_game(a)
    assert overnight(svc, time.time() + 40 * 86400)["games_expired"] == []
    left = {r["id"] for r in svc.store.list_games()}
    assert len(svc._open_games()) == len(left) == 2 and b in left and a not in left
    monkeypatch.setattr(svc, "keep_games_open", lambda **k: 1 / 0)                 # trouble there does not stop the rest
    assert overnight(svc, time.time())["games_expired"] == []
