"""Finding players, asking more of them than there are seats, copies of games, and templates."""
import pytest

from .api import Api

FOUR = [{"kind": "open"}] * 4


@pytest.fixture
def api():
    a = Api()
    for n in ("ann", "bob", "cat", "dan", "eve", "fay"):
        a.user(n)
    return a


def told(api, who, kind):
    return [n for n in api.svc.store.list_notices(who) if n["kind"] == kind]


def found(api, text, who="ann"):
    return [p["name"] for p in api.get(f"/api/players?q={text}", who)[1]["players"]]


def test_finding_players(api):
    for n, shown in (("star.one", "Zoe Quick"), ("star.two", "star two"), ("starling", "Quill")):
        api.user(n)
        api.change(n, display=shown)
    assert found(api, "star") == ["starling", "star.two", "star.one"] and found(api, "QUI") == ["starling", "star.one"]
    assert found(api, "st") == found(api, "tar") == [] and found(api, "ann") == []                     # too short; not the beginning; not yourself
    assert set(api.get("/api/players?q=star", "ann")[1]["players"][0]) == {"name", "display"}          # no address, no roles
    api.ok("/api/me/findable", "starling", {"on": False})
    assert found(api, "star") == ["star.two", "star.one"] and api.get("/api/me", "starling")[1]["user"]["findable"] is False
    api.ok("/api/me/findable", "starling", {"on": True})
    api.change("starling", disabled=True)
    assert "starling" not in found(api, "star")
    api.change("bob", roles=["join"])
    assert api.get("/api/players?q=star", "bob")[0] == 403 and api.get("/api/players?q=star")[0] == 401
    for i in range(12):
        api.user(f"many{i}")
    r = api.get("/api/players?q=many", "ann")[1]
    assert len(r["players"]) == 10 and r["more"]


def test_the_first_to_come_get_the_seats(api):
    gid = api.game("ann", [{"kind": "open"}] * 3, visibility="invite", invited=["Bob", "cat", "dan", "ann", "bob"])
    assert [len(told(api, w, "invited")) for w in ("ann", "bob", "cat", "dan", "eve")] == [0, 1, 1, 1, 0]
    at = lambda who: api.get(f"/api/games/{gid}", who)[1]                                              # noqa: E731
    assert [p["name"] for p in at("ann")["invited"]] == ["bob", "cat", "dan"] and at("bob")["asked"] and "invited" not in at("bob")
    assert gid in [g["id"] for g in api.get("/api/games", "dan")[1]["open"]] and gid not in [g["id"] for g in api.get("/api/games", "eve")[1]["open"]]
    api.refused(f"/api/games/{gid}/join", "eve", {"seat": 1}, "by invitation")
    api.ok(f"/api/games/{gid}/join", "dan", {"seat": 1})
    api.ok(f"/api/games/{gid}/join", "bob", {"seat": 2})
    assert not told(api, "dan", "invited")
    for seat in (1, 2):
        api.refused(f"/api/games/{gid}/join", "cat", {"seat": seat}, "not free")
    api.ok(f"/api/games/{gid}/start", "ann")
    assert not told(api, "cat", "invited") and "started without you" in told(api, "cat", "too_late")[0]["text"]
    assert not any(told(api, w, "too_late") for w in ("ann", "bob", "dan"))


def test_changing_who_is_invited(api):
    gid = api.game("ann", FOUR, visibility="invite", invited=["bob"])
    api.ok(f"/api/games/{gid}/invited", "ann", {"invited": ["cat", "dan"]})
    assert not told(api, "bob", "invited") and told(api, "cat", "invited")
    api.refused(f"/api/games/{gid}/join", "bob", {"seat": 1}, "by invitation")
    api.ok(f"/api/games/{gid}/join", "cat", {"seat": 1})
    api.ok(f"/api/games/{gid}/invited", "ann", {"invited": []})
    assert api.get(f"/api/games/{gid}", "ann")[1]["seats"][1]["user"] == "cat"                         # keeps the seat
    assert api.refused(f"/api/games/{gid}/invited", "cat", {"invited": ["eve"]}) == 403
    api.refused(f"/api/games/{gid}/invited", "ann", {"invited": ["nobody"]}, "no user called")
    api.refused(f"/api/games/{gid}/invited", "ann", {"invited": "bob"}, "a list")
    api.refused(f"/api/games/{gid}/invited", "ann", {"invited": [f"u{i}" for i in range(31)]}, "at most 30")
    api.refused("/api/games", "ann", {"seats": FOUR, "settings": {}, "invited": ["nobody"]}, "no user called")
    api.ok(f"/api/games/{gid}/invited", "ann", {"invited": ["dan"]})
    api.ok(f"/api/games/{gid}/delete", "ann")
    assert not told(api, "dan", "invited")
    gid = api.game("ann", FOUR, start=True)
    api.refused(f"/api/games/{gid}/invited", "ann", {"invited": ["bob"]}, "started")


def test_a_seat_kept_for_one_user_is_told_too(api):
    api.game("ann", [{"kind": "open"}, {"kind": "invite", "invite": "bob"}])
    assert "kept for you" in told(api, "bob", "invited")[0]["text"]


def test_who_closes_the_account_is_no_longer_invited(api):
    gid = api.game("ann", FOUR, visibility="invite", invited=["bob", "cat"])
    api.ok("/api/me/templates", "bob", {"name": "Mine", "form": {"seats": [], "settings": {}}})
    api.ok("/api/me/delete", "bob", {"password": "password123"})
    assert api.svc.store.get_game(gid)["meta"]["invited"] == ["cat"] and not api.svc.store.list_templates("bob")


def test_a_copy_has_what_the_game_was_created_with(api):
    seats = [{"kind": "open"}, {"kind": "open", "entry": 3}, {"kind": "invite", "invite": "cat"}, {"kind": "ai", "ai_level": "random", "race": "alp"}]
    gid = api.game("ann", seats, visibility="invite", invited=["bob", "dan"], description="Hello", settings={"turns": 60, "optional_rules": ["D_weaker_shields"], "deadline_days": 5})
    api.ok(f"/api/games/{gid}/join", "bob", {"seat": 1})
    for _ in range(2):                                                                                 # before the start and after it
        f = api.get(f"/api/games/{gid}/copy", "ann")[1]["form"]
        assert (f["name"], f["description"], f["visibility"], f["creator_plays"], f["random_stars"]) == ("G (copy)", "Hello", "invite", True, None)
        assert f["seats"] == [{"kind": "open"}, {"kind": "open", "entry": 3}, {"kind": "invite", "invite": "cat"}, {"kind": "ai", "ai_level": "random", "race": "alp"}]
        assert (f["settings"]["turns"], f["settings"]["optional_rules"], f["settings"]["deadline_days"], f["settings"]["map_id"]) == (60, ["D_weaker_shields"], 5, "frontier")
        assert [p["name"] for p in f["invited"]] == ["bob", "dan"]
        other = api.get(f"/api/games/{gid}/copy", "eve")[1]["form"]                                    # somebody else: the settings, not the people
        assert "invited" not in other and other["seats"][2] == {"kind": "open"} and "cat" not in str(other)
        if not api.svc.store.get_game(gid)["meta"].get("started"):
            api.ok(f"/api/games/{gid}/start", "ann")
    new = api.ok("/api/games", "ann", f | {"invited": [p["name"] for p in f["invited"]]})["id"]
    a, b = (api.svc.store.get_game(x)["meta"] for x in (gid, new))
    assert b["asked"] == a["asked"] and b["invited"] == ["bob", "dan"] and {**b["settings"], "entries": 0} == {**a["settings"], "entries": 0}
    assert api.get("/api/games/abcdef12/copy", "ann")[0] == 404


def test_a_copy_of_a_game_from_before(api):
    """Games that do not know what was asked for."""
    gid = api.game("ann", [{"kind": "open"}, {"kind": "open"}, {"kind": "ai", "ai_level": "cautious"}])
    api.ok(f"/api/games/{gid}/join", "bob", {"seat": 1})
    rec = api.svc.store.get_game(gid)
    del rec["meta"]["asked"], rec["meta"]["invited"]
    api.svc.store.put_game(rec)
    f = api.get(f"/api/games/{gid}/copy", "ann")[1]["form"]
    assert [s["kind"] for s in f["seats"]] == ["open", "open", "ai"] and f["seats"][2]["ai_level"] == "cautious" and [p["name"] for p in f["invited"]] == ["bob"]


def test_templates(api):
    form = {"description": "Hi", "seats": [{"kind": "open"}, {"kind": "invite", "invite": "bob"}], "settings": {"turns": 50, "random_map": {"stars": []}}, "random_stars": 60, "invited": ["cat"], "evil": 1}
    out = api.ok("/api/me/templates", "ann", {"name": " Long  game ", "form": form})
    assert out["templates"][0]["name"] == "Long game"
    kept = api.get("/api/me/templates", "ann")[1]["templates"][0]["form"]
    assert kept == {"description": "Hi", "seats": [{"kind": "open"}, {"kind": "open"}], "settings": {"turns": 50}, "random_stars": 60}
    out = api.ok("/api/me/templates", "ann", {"name": "long GAME", "form": form | {"description": "New"}})
    assert [(t["name"], t["form"]["description"]) for t in out["templates"]] == [("long GAME", "New")]    # replaced
    assert api.get("/api/me/templates", "bob")[1]["templates"] == [] and api.get("/api/me/templates")[0] == 401
    api.ok("/api/me/templates", "ann", {"name": "Other", "form": form})
    then = {t["name"]: t["time"] for t in api.get("/api/me/templates", "ann")[1]["templates"]}
    api.refused("/api/me/templates", "ann", {"name": "OTHER", "was": "long game"}, "already have a template called 'Other'")
    api.refused("/api/me/templates", "ann", {"name": "x", "was": "gone", "form": form}, "is gone")
    out = api.ok("/api/me/templates", "ann", {"name": "Longer", "was": "Long Game"})                   # only the name
    assert [(t["name"], t["form"]["description"], t["time"]) for t in out["templates"]] == [("Longer", "New", then["long GAME"]), ("Other", "Hi", then["Other"])]
    out = api.ok("/api/me/templates", "ann", {"name": "LONGER", "was": "Longer", "form": form | {"description": "Third"}})
    assert [(t["name"], t["form"]["description"]) for t in out["templates"]] == [("LONGER", "Third"), ("Other", "Hi")]
    out = api.ok("/api/me/templates", "ann", {"name": "Long game", "was": "longer", "form": form})
    assert [t["name"] for t in out["templates"]] == ["Long game", "Other"]
    api.ok("/api/me/templates/delete", "ann", {"name": "Other"})
    for name, bad, says in (("", form, "a name"), ("x", {}, "not a game"), ("x", None, "not a game"), ("x", form | {"seats": [1]}, "not a game"), ("x", form | {"description": "y" * 17000}, "too much")):
        api.refused("/api/me/templates", "ann", {"name": name, "form": bad}, says)
    for i in range(29):
        api.ok("/api/me/templates", "ann", {"name": f"t{i}", "form": form})
    api.refused("/api/me/templates", "ann", {"name": "one more", "form": form}, "at most 30")
    api.ok("/api/me/templates", "ann", {"name": "renamed", "was": "t0"})                               # also when it is full
    assert len(api.ok("/api/me/templates/delete", "ann", {"name": "Long game"})["templates"]) == 29


def test_a_quick_start_has_no_opening_purchase(api):
    of = lambda **s: api.svc.store.get_game(api.game("ann", FOUR, settings=s))["meta"]["settings"]["opening_purchase"]                               # noqa: E731
    assert of(opening_purchase=True) and not of(opening_purchase=True, scenario="space_gamer_2") and not of(opening_purchase=False)
