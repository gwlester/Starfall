import json
import time
from pathlib import Path

import pytest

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
    out = svc.admin_quick_games(boss, [{"players": 4, "map_id": "original"}, {"players": 6, "random_map": rnd},
                                       {"players": 8, "map_id": "real-forty"}])[1]
    assert out["ok"] and len(out["made"]) == 3
    ann = player(svc, "ann")
    open_ = svc.list_games(ann)[1]["open"]
    assert sorted(len(g["seats"]) for g in open_) == [4, 6, 8]
    g = next(g for g in open_ if len(g["seats"]) == 4)
    assert g["creator"] in ("starfall", "Starfall") and all(not s.get("user") for s in g["seats"])
    rec = svc.store.get_game(g["id"])
    assert rec["meta"]["quick"] and rec["meta"]["settings"]["deadline_days"] == 3 and rec["meta"]["settings"]["missed_turn"] == "skip"
    assert not svc.signin("starfall", "", local=True)[1]["ok"]


def test_quick_games_are_checked(svc):
    boss = svc.store.get_user("boss")
    assert svc.admin_quick_games(player(svc, "ann"), [{"players": 2}])[0] == 403
    assert not svc.admin_quick_games(boss, [])[1]["ok"]
    assert not svc.admin_quick_games(boss, [{"players": 2}] * 11)[1]["ok"]
    out = svc.admin_quick_games(boss, [{"players": 9, "map_id": "original"}, {"players": 6, "map_id": "original"}])[1]
    assert not out["ok"] and out["made"] == [] and len(out["errors"]) == 2      # 9 is too many; the original seats 4


def test_a_full_quick_game_starts_by_itself(svc):
    boss = svc.store.get_user("boss")
    gid = svc.admin_quick_games(boss, [{"players": 2, "map_id": "original"}])[1]["made"][0]
    ann, bob = player(svc, "ann"), player(svc, "bob")
    assert svc.join(ann, gid, 0, None)[1]["ok"]
    assert svc.store.get_game(gid)["meta"]["status"] == "lobby"
    assert svc.join(bob, gid, 1, None)[1]["ok"]
    assert svc.store.get_game(gid)["meta"]["status"] == "running"
    assert svc.play(ann, gid, "view", {})[0] == 200


def test_a_quick_game_waiting_a_week_with_two_players_starts_with_ai(svc):
    boss = svc.store.get_user("boss")
    a, b = svc.admin_quick_games(boss, [{"players": 4, "map_id": "original"}, {"players": 4, "map_id": "original"}])[1]["made"]
    ann, bob = player(svc, "ann"), player(svc, "bob")
    svc.join(ann, a, 0, None), svc.join(bob, a, 1, None), svc.join(ann, b, 0, None)
    assert svc.daily()["quick_started"] == []
    later = time.time() + 8 * 86400
    assert svc.daily(later)["quick_started"] == [a]
    m = svc.store.get_game(a)["meta"]
    assert m["status"] == "running" and sum(s["kind"] == "ai" for s in m["seats"]) == 2
    assert svc.store.get_game(b)["meta"]["status"] == "lobby"


def test_the_system_name_is_kept(svc):
    assert "kept" in svc.signup("Starfall", "s@x.org", "password123")[1]["errors"][0]
