"""How players have done: what counts, what does not, and who sees it."""
import json

import pytest

from app import records
from app.records import totals
from .api import Api
from .engine_here import edit

THREE, TWO, SOLO = [{"kind": "open"}] * 3, [{"kind": "open"}, {"kind": "open"}, {"kind": "ai"}], [{"kind": "open"}, {"kind": "ai"}]


@pytest.fixture
def api():
    a = Api()
    for n in ("ann", "bob", "cat"):
        a.user(n)
    return a


def begin(api, seats, *others, **settings):
    gid = api.game("ann", seats, settings=settings)
    for i, who in enumerate(others):
        api.ok(f"/api/games/{gid}/join", who, {"seat": i + 1})
    api.ok(f"/api/games/{gid}/start", "ann")
    return gid


def of(api, who, kind="people"):
    return api.get("/api/me/record", who)[1][kind]


def short(api, who, kind="people"):
    r = of(api, who, kind)
    return tuple(r[k] for k in ("games", "won", "lost", "resigned", "kicked"))


def test_leaving_counts_at_once_and_is_taken_back(api):
    gid = begin(api, THREE, "bob", "cat", rejoin_limit=1)
    assert [short(api, w) for w in ("ann", "bob", "cat")] == [(0, 0, 0, 0, 0)] * 3                    # nothing until something is decided
    api.ok(f"/api/g/{gid}/resign", "bob", {"confirm": True})
    assert short(api, "bob") == (1, 0, 1, 1, 0) and of(api, "bob")["average_points"] is None
    api.ok(f"/api/games/{gid}/readmit", "ann", {"player": "p2"})
    assert short(api, "bob") == (0, 0, 0, 0, 0)
    api.ok(f"/api/g/{gid}/resign", "bob", {"confirm": True})
    api.ok(f"/api/g/{gid}/resign", "cat", {"confirm": True})                                           # ann is the last human standing
    assert [short(api, w) for w in ("ann", "bob", "cat")] == [(1, 1, 0, 0, 0), (1, 0, 1, 1, 0), (1, 0, 1, 1, 0)]
    r = of(api, "ann")
    assert (r["finished"], r["average_place"], r["average_empires"]) == (1, 1, 3) and r["points"] == r["average_points"]
    api.ok(f"/api/games/{gid}/delete", "ann")
    assert short(api, "ann") == (1, 1, 0, 0, 0)                                                        # the game is gone, the record stays


def test_a_game_played_to_its_end(api):
    gid = begin(api, TWO, "bob")
    with edit(api.svc, gid) as g:
        g.round = 44
    for who in ("ann", "bob"):
        api.ok(f"/api/g/{gid}/end_turn", who)
    assert api.svc.store.get_game(gid)["meta"]["status"] == "finished"
    a, b = of(api, "ann"), of(api, "bob")
    assert a["games"] == b["games"] == a["finished"] == 1 and a["average_empires"] == 3 and all(1 <= r["average_place"] <= 3 for r in (a, b))
    assert a["won"] + b["won"] == 0 and of(api, "ann", "solo")["games"] == 0


def test_missing_the_time_limit(api):
    gid = begin(api, THREE, "bob", "cat", deadline_days=1)
    api.ok(f"/api/g/{gid}/end_turn", "ann")
    api.ok(f"/api/g/{gid}/end_turn", "cat")
    api.svc.check_deadlines(api.svc.store.get_game(gid)["meta"]["deadline"] + 1)
    kept = totals(api.svc.store.list_results("bob"))["people"]                                          # (the sessions are over by then)
    assert (kept["games"], kept["kicked"], kept["resigned"]) == (1, 1, 0) and not api.svc.store.list_results("ann")


def test_solo_games_are_apart(api):
    gid = begin(api, SOLO)
    api.ok(f"/api/g/{gid}/resign", "ann", {"confirm": True})
    assert short(api, "ann") == (0, 0, 0, 0, 0) and short(api, "ann", "solo") == (1, 0, 1, 1, 0)


def test_what_does_not_count(api):
    gid = begin(api, TWO, "bob")
    api.ok(f"/api/admin/games/{gid}/end", "boss")
    assert short(api, "ann")[0] == short(api, "bob")[0] == 0
    gid = begin(api, THREE, "bob", "cat")
    api.ok(f"/api/g/{gid}/resign", "bob", {"confirm": True})
    api.ok(f"/api/games/{gid}/delete", "ann")                                                          # deleted before its end
    assert short(api, "bob")[0] == 0
    lesson = api.ok("/api/tutorial", "ann", {})["id"]
    api.post(f"/api/g/{lesson}/resign", "ann", {"confirm": True})
    assert short(api, "ann", "solo")[0] == short(api, "ann")[0] == 0


def test_others_see_a_little_of_it_before_the_start_only(api):
    gid = begin(api, TWO, "bob")
    api.ok(f"/api/g/{gid}/resign", "bob", {"confirm": True})
    gid = api.game("ann", THREE)
    api.ok(f"/api/games/{gid}/join", "bob", {"seat": 1})
    seen = api.get(f"/api/games/{gid}", "cat")[1]["records"]
    assert {int(k): v for k, v in seen.items()} == {0: {"games": 1, "won": 1, "resigned": 0, "kicked": 0}, 1: {"games": 1, "won": 0, "resigned": 1, "kicked": 0}}
    api.ok(f"/api/games/{gid}/start", "ann")
    assert "records" not in api.get(f"/api/games/{gid}", "cat")[1]
    assert api.get("/api/me/record")[0] == 401


def test_the_record_goes_with_the_account(api):
    gid = begin(api, THREE, "bob", "cat")
    api.ok(f"/api/g/{gid}/resign", "bob", {"confirm": True})
    api.ok("/api/me/delete", "bob", {"password": "password123"})
    api.ok("/api/me/delete", "cat", {"password": "password123"})                                       # leaves the game: no record for nobody
    assert all(api.svc.store.list_results(x) == [] for x in ("bob", "cat", "former player")) and api.svc.store.list_results("ann")


def test_the_averages():
    done = lambda **k: {"kind": "people", "how": "lost", "points": 0, "place": 2, "of": 4} | k                                                     # noqa: E731
    r = totals([done(points=10), done(how="won", points=25, place=1, of=2), {"kind": "people", "how": "resigned"}])["people"]
    assert r == {"games": 3, "lost": 2, "won": 1, "resigned": 1, "kicked": 0, "finished": 2, "points": 35, "average_points": 17.5, "average_place": 1.5, "average_empires": 3.0}


def test_the_computer_players_by_level_and_race(api):
    seats = [{"kind": "open"}, {"kind": "ai", "ai_level": "aggressive", "race": "alp"}, {"kind": "ai", "ai_level": "cautious", "race": "badgers"}]
    for end in (True, False):
        gid = begin(api, seats)
        with edit(api.svc, gid) as g:
            g.round = 44
        if end:
            api.ok(f"/api/g/{gid}/end_turn", "ann")
        else:
            api.ok(f"/api/admin/games/{gid}/end", "boss")                                              # does not count
    st, out = api.get("/api/admin/ai_record", "boss")
    rows = {(r["level"], r["race"]): r for r in out["rows"]}
    assert st == 200 and out["games"] == 1 and len(rows) == 20
    assert {k for k, r in rows.items() if r["played"]} == {("aggressive", "alp"), ("cautious", "badgers")}
    assert all(r["played"]["games"] == 1 and r["played"]["of"] == 3 for r in rows.values() if r["played"])
    assert api.get("/api/admin/ai_record", "ann")[0] == 403


def test_the_test_games_of_computer_players(api, tmp_path, monkeypatch):
    """The file is not in the repository: without it the page has people's games alone."""
    monkeypatch.setattr(records, "TESTS", tmp_path / "t.json")
    st, out = api.get("/api/admin/ai_record", "boss")
    assert st == 200 and out["tests"] == {"games": 0} and not any(r["tests"] for r in out["rows"])
    one = {"games": 4, "won": 1, "points": 40, "place": 9, "of": 16}
    records.TESTS.write_text(json.dumps({"games": 1, "turns": 44, "empires": 4, "rows": {"cautious/human": one}}))
    out = api.get("/api/admin/ai_record", "boss")[1]
    assert out["tests"] == {"games": 1, "turns": 44, "empires": 4} and [r["tests"] for r in out["rows"] if r["tests"]] == [one]
