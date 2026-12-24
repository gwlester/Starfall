"""Real-time games: whoever is not on the site when the last seat is taken loses their seat."""
import time

import pytest

from app import auth, presence
from app.service import Service
from app.storage import SqliteStorage


@pytest.fixture
def svc(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    s = Service(SqliteStorage(":memory:"))
    s.bootstrap("boss")
    return s


def player(svc, name):
    svc.signup(name, f"{name}@x.org", "password123")
    return svc.store.get_user(name)


@pytest.fixture
def game(svc):
    boss = svc.store.get_user("boss")
    return svc.admin_quick_games(boss, [{"players": 3, "map_id": "original"}], time_limit="m5")[1]["made"][0]


def seats(svc, gid):
    return [s["user"] for s in svc.store.get_game(gid)["meta"]["seats"]]


def away(svc, *names):
    for n in names:
        svc.store.note_here(n, time.time() - presence.HERE_SECONDS - 5)


def test_the_last_seat_starts_a_real_time_game_when_everyone_is_there(svc, game):
    ann, bob, cat = (player(svc, n) for n in ("ann", "bob", "cat"))
    svc.join(ann, game, 0, None), svc.join(bob, game, 1, None)
    out = svc.here(ann)[1]
    assert out["started"] == [] and out["waiting"][0] | {"name": ""} == {"id": game, "name": "", "seats": 3, "taken": 2, "auto": True}
    away(svc, "bob")
    assert svc.get_lobby(ann, game)[1]["here"] == 1
    svc.here(bob)                                                         # back in time
    assert svc.get_lobby(ann, game)[1]["here"] == 2
    assert svc.join(cat, game, 2, None)[1] == {"ok": True, "away": 0}
    assert svc.store.get_game(game)["meta"]["status"] == "running"
    out = svc.here(ann)[1]
    assert out["waiting"] == [] and [g["id"] for g in out["started"]] == [game]
    assert "here" not in svc.get_lobby(ann, game)[1]


def test_who_is_away_loses_the_seat_and_the_game_waits(svc, game):
    ann, bob, cat, dan = (player(svc, n) for n in ("ann", "bob", "cat", "dan"))
    svc.join(ann, game, 0, 1, {"race": "alp"}), svc.join(bob, game, 1, None)
    away(svc, "ann")
    assert svc.join(cat, game, 2, None)[1] == {"ok": True, "away": 1}
    assert seats(svc, game) == [None, "bob", "cat"]
    m = svc.store.get_game(game)["meta"]
    assert m["status"] == "lobby" and m["seats"][0]["race"] is None and m["seats"][0]["entry"] is None
    assert any(n["kind"] == "seat_given_up" and "lost your seat" in n["text"] for n in svc.store.list_notices("ann"))
    assert not any(n["kind"] == "seat_given_up" for n in svc.store.list_notices("bob"))
    assert svc.join(dan, game, 0, 1, {"race": "alp"})[1]["ok"]            # race and entry point are free again
    assert svc.store.get_game(game)["meta"]["status"] == "running"


def test_other_games_do_not_ask_for_presence(svc):
    boss = svc.store.get_user("boss")
    gid = svc.admin_quick_games(boss, [{"players": 2, "map_id": "original"}])[1]["made"][0]
    ann, bob = player(svc, "ann"), player(svc, "bob")
    svc.join(ann, gid, 0, None)
    assert svc.here(ann)[1] == {"started": [], "waiting": []} and svc.store.last_here("ann") is None
    assert svc.join(bob, gid, 1, None)[1] == {"ok": True, "away": 0}
    assert svc.store.get_game(gid)["meta"]["status"] == "running"
    assert svc.here(None)[0] == 401
