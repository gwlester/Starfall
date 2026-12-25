import time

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
    return s


def guest(svc, addr="10.0.0.1"):
    out = svc.start_guest(addr)[1]
    assert out["ok"] and out["user"]["guest"] and out["user"]["roles"] == []
    return out["token"], svc.session_user(out["token"])


def test_a_guest_can_play_a_lesson_and_nothing_else(svc):
    token, g = guest(svc)
    assert g["name"].startswith("guest-") and not svc.signin(g["name"], "", local=True)[1]["ok"]
    gid = svc.start_tutorial(g)[1]["id"]
    assert page(svc, g, gid, "view", {})[0] == 200
    assert svc.tutorials(g)[1]["lessons"][0]["game"] == gid
    assert svc.list_games(g)[1]["open"] == [] and svc.list_games(g)[1]["others"] == []
    assert not svc.create_game(g, {"seats": [{"kind": "open"}, {"kind": "ai"}]})[1].get("ok")
    may = svc.guest_may
    assert may("GET", "/api/tutorials") and may("POST", "/api/tutorial") and may("POST", f"/api/g/{gid}/end_turn")
    assert not may("POST", "/api/games") and not may("GET", "/api/maps") and not may("POST", "/api/themes")
    assert may("GET", f"/api/g/{gid}/chat") and not may("POST", f"/api/g/{gid}/chat_post") and not may("POST", "/api/feedback") and not may("POST", "/api/me/password")
    boss = svc.store.get_user("boss")
    other = svc.start_tutorial(boss)[1]["id"]
    assert page(svc, g, other, "view", {})[0] == 403                 # only their own lessons


def test_guest_sessions_last_a_week_after_the_last_action(svc):
    token, g = guest(svc)
    s = svc.store.get_session(token)
    assert s["guest"] and s["expires"] - time.time() > (auth.GUEST_DAYS - 0.1) * 86400


def test_guests_are_limited_per_address(svc):
    for _ in range(5):
        guest(svc, "10.0.0.9")
    st, out = svc.start_guest("10.0.0.9")
    assert st == 429 and not out["ok"]
    assert svc.start_guest("10.0.0.10")[1]["ok"]


def test_names_starting_with_guest_are_kept(svc):
    assert "guest" in svc.signup("guest-abc", "a@x.org", "password123")[1]["errors"][0]


def test_a_guest_who_registers_keeps_their_lessons(svc):
    token, g = guest(svc)
    gid = svc.start_tutorial(g)[1]["id"]
    out = svc.signup("newbie", "n@x.org", "password123", guest=g)[1]
    assert out["ok"]
    assert svc.store.get_user(g["name"]) is None and svc.session_user(token) is None
    u = svc.store.get_user("newbie")
    assert svc.tutorials(u)[1]["lessons"][0]["game"] == gid
    v = page(svc, u, gid, "view", {})[1]
    assert v["game"]["tutorial"]["step"] == 0
    assert svc.start_tutorial(u)[1]["id"] == gid                    # continue, not a new one


def test_unused_guests_are_deleted_with_their_lessons(svc):
    token, g = guest(svc)
    gid = svc.start_tutorial(g)[1]["id"]
    _, keep = guest(svc)
    assert svc.clean_guests() == []                                  # live sessions: kept
    later = time.time() + (auth.GUEST_DAYS + 1) * 86400
    s = svc.store.get_session(token)
    s["expires"] = time.time() - 1
    svc.store.put_session(s)
    assert svc.clean_guests(time.time() + 120) == [g["name"]]
    assert svc.store.get_game(gid) is None and svc.store.get_user(keep["name"])
    assert svc.clean_guests(later) == [keep["name"]]
    assert svc.admin_users(svc.store.get_user("boss"))[1]["guests"] == 0
