"""Housekeeping and the game engine: news, passes, time limits, an engine that is away, and games from before it."""
import json
import time
from pathlib import Path

import pytest

from app import auth, playing
from app.storage import ConflictError
from .api import Api
from .engine_here import edit, page

OLD = Path(__file__).parent / "data" / "games"


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    a = Api(dev=True)
    for n in ("ann", "bob", "cat"):
        a.user(n)
    return a


@pytest.fixture
def game(api):
    gid = api.game("ann", [{"kind": "open"}, {"kind": "open"}, {"kind": "ai"}], settings={"deadline_days": 1, "rejoin_limit": 1})
    api.ok(f"/api/games/{gid}/join", "bob", {"seat": 1})
    api.ok(f"/api/games/{gid}/start", "ann")
    return gid


def meta(api, gid):
    return api.svc.store.get_game(gid)["meta"]


def U(api, n):
    return api.svc.store.get_user(n)


def test_the_page_gets_a_pass_for_its_own_seat_only(api, game):
    mine, his = (api.get(f"/api/g/{game}/game", n)[1] for n in ("ann", "bob"))
    e = api.svc.engine
    assert e.answer("GET", f"/runs/{game}/view", None, mine["pass"])[1]["me"]["id"] == "p1"
    assert his["seat"] == "p2" and mine["pass"] != his["pass"]
    for call in (("GET", "/runs"), ("GET", f"/runs/{game}/events"), ("POST", f"/runs/{game}/do/sync"), ("POST", f"/runs/{game}/delete")):
        assert e.answer(*call, {}, mine["pass"])[0] == 403
    assert api.get(f"/api/g/{game}/game", "cat")[0] == 403
    assert "people" not in mine["game"]                                             # who is who stays secret until the end
    assert "bob" not in json.dumps(mine)
    text = json.dumps([api.svc.engine.runs.state(game), api.svc.engine.runs.head(game)])
    assert "ann" not in json.loads(text)[0]["seats"][0].values() and "bob" not in text                              # the engine knows no users


def test_only_the_engine_brings_news(api, game):
    for pass_ in ("", "x.y", api.get(f"/api/g/{game}/game", "ann")[1]["pass"], api.svc.engine._pass(who="housekeeping")):
        assert api.post("/api/engine/news", pass_ or None, {"id": game})[0] == 403
    assert api.post("/api/engine/news", api.svc.engine._pass(who="engine"), {"id": game}) == (200, {"ok": True})
    assert api.post("/api/engine/news", api.svc.engine._pass(who="engine"), {"id": "abcdef12"})[0] == 200           # deleted meanwhile
    assert api.post("/api/engine/news", api.svc.engine._pass(-5, who="engine"), {"id": game})[0] == 403             # an old one


def test_news_that_comes_late_or_twice_tells_nothing_twice(api, game):
    svc = api.svc
    for n in ("ann", "bob"):
        page(svc, U(api, n), game, "end_turn", tell=False)
    assert meta(api, game)["turn"] == 1                                              # not told yet
    out = api.get(f"/api/g/{game}/game?turn=2&phase=orders", "ann")[1]["game"]       # but the page knows
    assert out["turn"] == meta(api, game)["turn"] == 2
    lines = len(svc.store.list_chat(game))
    svc.engine.tell(svc)
    for _ in range(2):
        api.post("/api/engine/news", svc.engine._pass(who="engine"), {"id": game})
    assert len(svc.store.list_chat(game)) == lines
    assert sum(n["kind"] == "your_turn" for n in svc.store.list_notices("bob")) == 1


def test_two_at_once_tell_it_once(api, game, monkeypatch):
    svc, real = api.svc, api.svc.store.put_game
    api.svc.engine.do(game, "leave", seat="p2", how="kicked")
    left = [2]

    def busy(rec, expect_version=None):
        if left[0]:
            left[0] -= 1
            raise ConflictError("somebody else was quicker")
        return real(rec, expect_version)
    monkeypatch.setattr(svc.store, "put_game", busy)
    svc._update(game)
    assert [x["what"] for x in svc.store.list_chat(game)] == ["game_started", "player_left", "game_over"]
    left[0] = 99
    with pytest.raises(ConflictError):
        svc._update(game)


def test_every_turn_has_its_full_time_and_a_late_limit_spares_the_next_turn(api, game, monkeypatch):
    svc, t = api.svc, time.time()
    assert 86390 < meta(api, game)["deadline"] - t <= 86400
    for n in ("ann", "bob"):
        page(svc, U(api, n), game, "end_turn", tell=False)
    monkeypatch.setattr(playing, "_now", lambda: t + 86401)                          # our timer goes off before the news comes
    assert svc.deadline_job(game)
    m = meta(api, game)
    assert m["turn"] == 2 and m["deadline"] == pytest.approx(t + 2 * 86400 + 1, abs=5)
    assert not any(s["left"] for s in svc.store.get_game(game)["body"]["table"]["seats"].values())                  # nobody is out
    assert not svc.deadline_job(game) and not svc.deadline_job("abcdef")


def test_an_opening_purchase_that_is_overdue(api, monkeypatch):
    svc = api.svc
    gid = api.game("ann", settings={"opening_purchase": True, "deadline_minutes": 1}, start=True)
    t = time.time() + 61
    monkeypatch.setattr(playing, "_now", lambda: t)
    assert svc.deadline_job(gid)
    m = meta(api, gid)
    assert (m["turn"], m["phase"], m["status"]) == (1, "orders", "running") and m["deadline"] == t + 60             # and a full turn after it


def test_when_the_engine_cannot_be_reached(api, game):
    svc = api.svc
    svc.engine.away = True
    assert api.get("/api/games", "ann")[0] == 200                                    # the lobby goes on
    assert api.get(f"/api/g/{game}/chat", "ann")[0] == 200
    assert api.post(f"/api/g/{game}/resign", "ann", {"confirm": True})[0] == 503
    assert api.post(f"/api/games/{game}/delete", "ann")[0] == 503 and svc.store.get_game(game)
    gid = api.game("ann", [{"kind": "open"}, {"kind": "open"}], auto_start=True)
    assert api.post(f"/api/games/{gid}/start", "ann")[0] == 503 and meta(api, gid)["status"] == "lobby"
    api.ok(f"/api/games/{gid}/join", "bob", {"seat": 1})                             # the last seat: it should start now
    assert meta(api, gid)["status"] == "lobby"
    svc.engine.away = False
    assert api.get(f"/api/games/{gid}", "bob")[1]["status"] == "running"             # and does when somebody looks
    api.ok(f"/api/games/{game}/delete", "ann")
    assert svc.engine.store.read("runs", game)[0] is None


def test_a_start_that_failed_halfway_can_be_repeated(api, monkeypatch):
    svc, gid = api.svc, api.game("ann")
    real = svc.store.put_game
    monkeypatch.setattr(svc.store, "put_game", lambda *a, **k: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        svc.start(U(api, "ann"), gid)
    monkeypatch.setattr(svc.store, "put_game", real)
    assert svc.start(U(api, "ann"), gid)[1]["ok"] and api.get(f"/api/g/{gid}/view", "ann")[1]["turn"] == 1


def test_an_old_pass_stops_when_the_seat_changes_hands(api, game):
    svc, at = api.svc, f"/runs/{game}/ask/end_turn"
    old = api.get(f"/api/g/{game}/game", "bob")[1]["pass"]
    api.ok(f"/api/g/{game}/resign", "bob", {"confirm": True})
    assert svc.engine.answer("POST", at, {}, old)[0] == 403
    new = api.get(f"/api/g/{game}/game", "bob")[1]["pass"]
    assert svc.engine.answer("GET", f"/runs/{game}/view", None, new)[0] == 200                                      # still looks on
    assert not svc.engine.answer("POST", at, {}, new)[1].get("ok")


def test_labels_go_through_the_engine(api, game):
    svc = api.svc
    api.refused(f"/api/g/{game}/label", "ann", {"player": "p2", "name": "Rival"}, "not met")
    api.refused(f"/api/g/{game}/label", "ann", {"player": "p1", "name": "Me"}, "that is you")
    with edit(svc, game) as g:
        for a, b in (("p1", "p2"), ("p2", "p1")):
            g.seat(a).met.append(b)
            g.seat(a).met_at[b] = {"turn": 1, "site": "Phact"}
    api.refused(f"/api/g/{game}/label", "ann", {"player": "p2", "color": "red"}, "#rrggbb")
    api.ok(f"/api/g/{game}/label", "ann", {"player": "p2", "name": "Rival"})
    names = lambda n: [p["side_name"] for p in api.get(f"/api/g/{game}/view", n)[1]["players"]]                     # noqa: E731
    assert "Rival" in names("ann") and "Rival" not in names("bob")
    assert api.get(f"/api/g/{game}/chat", "ann")[1]["private_to"][0]["name"] == "Rival"


def techs(research):
    """What somebody knows and has paid, whatever path it is on."""
    return {t["id"]: (t["base_cost"], t["cost"], t["paid"], t["status"] == "owned") for rows in research["tracks"].values() for t in rows if t["id"] != "extended_ship_range"}


@pytest.mark.parametrize("name", ["running", "opening", "finished", "flag"])
def test_a_game_from_before_goes_on(api, name):
    """Records as the live server kept them (made with its last version)."""
    text = (OLD / f"{name}.json").read_text()
    limit = json.loads(text)["view"]["game"]["deadline"]
    svc, was = api.svc, json.loads(text.replace(json.dumps(limit), json.dumps(time.time() + 86400)) if limit else text)              # (the turn's time must not be over)
    rec = was["record"]
    svc.store.put_game({k: v for k, v in rec.items() if k != "version"})
    gid, who = rec["id"], was["user"]
    api.user(who)
    v = api.get(f"/api/g/{gid}/view", who)[1]
    for k, x in was["view"].items():
        if k == "research":                                                              # the paths have been split since; what is known and paid stays
            assert techs(v[k]) == techs(x) and v[k]["conquered_techs"] == x["conquered_techs"]
        elif k not in ("game", "result", "production"):
            assert v[k] == (x | {"name": v[k]["name"]} if k == "me" else x), k             # (the engine is told no user names)
    assert v["game"]["deadline"] == was["view"]["game"]["deadline"] and v["game"]["ready"] == was["view"]["game"]["ready"]
    assert api.get(f"/api/g/{gid}/report", who)[1] == was["report"]
    rec = svc.store.get_game(gid)
    assert set(rec["body"]) <= {"map", "theme", "table", "numbers"}
    assert not svc.store.list_chat(gid)                                              # nothing old is told again
    if name == "running":
        turn = rec["meta"]["turn"]
        for s in rec["meta"]["seats"]:
            if s.get("user"):
                if s["user"] != who:
                    api.user(s["user"])
                assert page(svc, U(api, s["user"]), gid, "end_turn")[1]["ok"]
        assert meta(api, gid)["turn"] > turn


def test_back_to_the_server_before_the_engine(api, game):
    """Games it began stand again as they were; games begun since are only named."""
    svc, was = api.svc, json.loads((OLD / "running.json").read_text())
    svc.store.put_game({k: v for k, v in was["record"].items() if k != "version"})
    gid = was["record"]["id"]
    api.user(was["user"])
    before = svc.store.get_game(gid)
    api.get(f"/api/g/{gid}/view", was["user"])                                       # the engine takes it over
    assert "state" not in svc.store.get_game(gid)["body"]
    assert svc.put_back_old() == {"back": [gid], "not_playable": [game]}
    now = svc.store.get_game(gid)
    assert now["body"] == before["body"] and now["meta"] | {"timer_at": 0} == before["meta"] | {"timer_at": 0}
    assert svc.put_back_old() == {"back": [], "not_playable": [game]}                # once is enough
    assert api.get(f"/api/g/{gid}/view", was["user"])[0] == 200                      # and the engine can take it over again
    svc.store.delete_game(gid)
    assert svc.store.old_game(gid) is None
