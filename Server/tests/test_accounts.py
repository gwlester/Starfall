import json
import time
from pathlib import Path

import pytest

from .engine_here import edit, page  # noqa: F401
from app import auth
from app.accounts import FORMER, INACTIVE_DAYS
from app.service import FINISHED_DAYS, LOBBY_DAYS, Service
from app.storage import SqliteStorage

FIXTURES = Path(__file__).parent / "data" / "maps"


@pytest.fixture
def svc(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    s = Service(SqliteStorage(":memory:"))
    s.bootstrap("boss")
    return s


def user(svc, name, roles=("join", "creator")):
    svc.signup(name, f"{name}@x.org", "password123")
    u = svc.store.get_user(name)
    u["roles"] = list(roles)
    svc.store.put_user(u)
    return u


def game(svc, creator, seats=3, **kw):
    body = {"name": "G", "seats": [{"kind": "open"}] * seats + [{"kind": "ai", "ai_level": "cowardly"}],
            "settings": {"opening_purchase": False}} | kw
    out = svc.create_game(creator, body)[1]
    assert out["ok"], out
    return out["id"]


def test_delete_my_account_needs_the_password(svc):
    ann = user(svc, "ann")
    token = svc.signin("ann", "password123", local=False)[1]["token"]
    assert not svc.delete_account(ann, "wrong")[1]["ok"] and svc.store.get_user("ann")
    assert svc.delete_account(ann, "password123")[1]["ok"]
    assert svc.store.get_user("ann") is None and svc.session_user(token) is None
    assert not svc.signin("ann", "password123", local=False)[1]["ok"]
    assert svc.signup("ann", "ann@x.org", "password123")[1]["ok"]                     # the name is free again


def test_what_goes_and_what_stays(svc):
    ann, bob, cy = user(svc, "ann"), user(svc, "bob"), user(svc, "cyd")
    mine = game(svc, ann)                                                          # her unstarted game: goes, bob is told
    svc.join(bob, mine, 1, None)
    theirs = game(svc, bob)                                                        # bob's unstarted game: her seat is freed
    svc.join(ann, theirs, 1, None)
    running = game(svc, bob)                                                       # running: her seat is given up
    svc.join(ann, running, 1, None), svc.join(cy, running, 2, None)
    assert svc.start(bob, running)[1]["ok"]
    svc.chat(ann, running, "chat_post", {"text": "hello"})
    lesson = svc.start_tutorial(ann)[1]["id"]
    m = json.loads((FIXTURES / "six-40-6.json").read_text())
    pub = svc.map_save(ann, {"map": m | {"name": "Ann's public"}})[1]["id"]
    priv = svc.map_save(ann, {"map": m | {"name": "Ann's private"}})[1]["id"]
    rec = svc.store.get_map(pub)
    rec["status"] = "public"
    svc.store.put_map(rec)

    svc.delete_user("ann", "test")
    assert svc.store.get_game(mine) is None and svc.store.get_game(lesson) is None
    assert any("was deleted" in n["text"] for n in svc.store.list_notices("bob"))
    assert all(s.get("user") != "ann" for s in svc.store.get_game(theirs)["meta"]["seats"])
    r = svc.store.get_game(running)
    assert [s["user"] for s in r["meta"]["seats"]][:3] == ["bob", FORMER, "cyd"]
    v = page(svc, bob, running, "view", {})[1]
    assert v["game"]["status"] == "running"
    m, seats = svc.store.get_game(running)["meta"], svc.store.get_game(running)["body"]["table"]["seats"]
    p = seats[svc._pid_of(m, FORMER)]
    assert p["left"] == "resigned" and svc.display_of(svc._user_of(m, "p2")) == "former player"
    assert [x["user"] for x in svc.store.list_chat(running) if x["kind"] == "comment"] == [FORMER]
    assert svc.store.get_map(priv) is None
    kept = svc.store.get_map(pub)
    assert kept["owner"] is None and kept["author"] == "former player"
    assert svc.display_of(FORMER) == "former player"


def test_accounts_unused_for_six_months_are_deleted_but_not_admins_or_the_first(svc, overnight):
    user(svc, "ann"), user(svc, "old")
    adm = user(svc, "adm", roles=("join", "admin"))
    later = time.time() + (INACTIVE_DAYS + 1) * 86400
    u = svc.store.get_user("ann")
    u["last_seen"] = later - 86400                                                # signed in recently
    svc.store.put_user(u)
    svc.system_user()
    out = overnight(svc, later)
    assert out["accounts_deleted"] == ["old"]
    assert all(svc.store.get_user(n) for n in ("ann", "adm", "boss", "starfall")) and adm


def test_unstarted_games_go_after_30_days_daily_and_lists_skip_them_before(svc, overnight):
    boss = svc.store.get_user("boss")
    gid = game(svc, boss)
    later = time.time() + (LOBBY_DAYS + 1) * 86400
    svc.check_deadlines(later)
    assert svc.store.get_game(gid)                                                  # no longer the 5-second check
    import app.service as sm
    real = sm._now
    sm._now = lambda: later
    try:
        assert svc.list_games(boss)[1]["mine"] == []                                # hidden at once
    finally:
        sm._now = real
    assert overnight(svc, later)["games_expired"] == [gid] and svc.store.get_game(gid) is None


def test_starfalls_own_games_wait_as_long_as_it_takes(svc, overnight):
    boss = svc.store.get_user("boss")
    gid = svc.admin_quick_games(boss, [{"players": 2}])[1]["made"][0]
    assert next(g for g in svc.admin_games(boss)[1]["waiting"] if g["id"] == gid)["delete_at"] is None
    assert overnight(svc, time.time() + 400 * 86400)["games_expired"] == [] and svc.store.get_game(gid)


def test_finished_games_go_90_days_after_they_end(svc, overnight):
    boss = svc.store.get_user("boss")
    gid = game(svc, boss, seats=1)
    assert svc.start(boss, gid)[1]["ok"]
    assert svc.admin_end_game(boss, gid)[1]["ok"]
    m = svc.store.get_game(gid)["meta"]
    assert m["status"] == "finished" and m["finished"] <= time.time()
    summary = next(g for g in svc.list_games(boss)[1]["mine"] if g["id"] == gid)
    assert summary["delete_at"] == m["finished"] + FINISHED_DAYS * 86400               # shown on the game's page
    assert overnight(svc, m["finished"] + (FINISHED_DAYS - 1) * 86400)["games_expired"] == []
    assert svc.store.get_game(gid)
    assert overnight(svc, m["finished"] + (FINISHED_DAYS + 1) * 86400)["games_expired"] == [gid]
    assert svc.store.get_game(gid) is None


def test_games_in_play_and_lessons_have_no_clean_up_date(svc, overnight):
    boss = svc.store.get_user("boss")
    gid = game(svc, boss, seats=1)
    svc.start(boss, gid)
    assert next(g for g in svc.list_games(boss)[1]["mine"] if g["id"] == gid)["delete_at"] is None
    tid = svc.start_tutorial(boss)[1]["id"]
    rec = svc.store.get_game(tid)
    rec["meta"] |= {"status": "finished", "finished": 0}
    svc.store.put_game(rec)
    assert tid not in overnight(svc, time.time())["games_expired"] and svc.store.get_game(tid)
