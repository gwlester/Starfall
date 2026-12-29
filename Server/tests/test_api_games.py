"""The API's lobby and in-game calls: creating, joining, changing seats, playing a turn, and what is refused."""
import math

import pytest

from app import auth
from .api import Api
from .engine_here import edit
from .test_maps import made

AI2 = [{"kind": "open"}, {"kind": "ai"}]
OPEN3 = [{"kind": "open"}, {"kind": "open"}, {"kind": "ai"}]


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    a = Api(dev=True)
    for n in ("ann", "bob", "cat"):
        a.user(n)
    return a


# -- creating -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("change, says", [
    ({"seats": [{"kind": "open"}]}, "2 to 4 seats"),
    ({"seats": [{"kind": "open"}, {"kind": "robot"}, {"kind": "ai"}]}, "unknown kind"),
    ({"seats": [{"kind": "open"}, {"kind": "ai", "ai_level": "genius"}]}, "unknown AI level"),
    ({"seats": [{"kind": "open"}, {"kind": "invite", "invite": "nobody"}]}, "no user called"),
    ({"seats": [{"kind": "ai"}, {"kind": "ai"}]}, "leave an open seat"),
    ({"seats": [{"kind": "open", "entry": 1}, {"kind": "ai", "entry": 1}], "settings": {"side_choice": "creator"}}, "taken once"),
    ({"seats": [{"kind": "open"}, {"kind": "ai", "race": "alp"}, {"kind": "ai", "race": "alp"}]}, "each race"),
    ({"settings": {"turns": "ten"}}, "settings:"),
    ({"settings": {"turns": 43}}, "44 turns or more"),
    ({"settings": {"turns": 1000}}, "44 turns or more"),
    ({"settings": {"turns": None}}, "solo game with no turn limit needs"),
    ({"settings": {"turns": None, "win_conditions": ["last_human"]}}, "solo game with no turn limit needs"),
    ({"settings": {"disasters": "always"}}, "random disasters"),
    ({"settings": {"deadline_days": 99}}, "1 to 30 days"),
    ({"settings": {"missed_turn": "shout"}}, "missed time limit"),
    ({"settings": {"takeover_level": "genius"}}, "taking over"),
    ({"settings": {"rejoin_limit": 9}}, "0 to 5"),
    ({"settings": {"race_choice": "auction"}}, "pick, by_seat or random"),
    ({"settings": {"kicked_policy": "explode"}}, "kicked player"),
    ({"settings": {"map_id": "nowhere"}}, "map:"),
    ({"settings": {"random_map": {"stars": []}}}, "random map:"),
    ({"me": {"race": "klingon"}}, "unknown race"),
    ({"settings": {"optional_rules": ["H2_draconis_guards"], "map_id": "real-sun-55"}}, "map:"),
    ({"art_set": "theme:none"}, "look:"),
])
def test_games_that_cannot_be_made(api, change, says):
    assert api.refused("/api/games", "ann", {"name": "G", "creator_plays": True, "seats": AI2} | change, says) == 200
    assert api.svc.store.list_games() == []


def test_a_random_map_has_a_size_limit(api, monkeypatch):
    monkeypatch.setattr("app.service.RANDOM_MAP_STARS", (31, 260))
    api.refused("/api/games", "ann", {"seats": AI2, "settings": {"random_map": made("small-30-3")}}, "31 to 260 stars")


def test_who_may_create_and_join(api):
    api.change("bob", roles=[])
    assert api.post("/api/games", "bob", {"seats": AI2})[0] == 403
    gid = api.game("ann", OPEN3)
    assert api.post(f"/api/games/{gid}/join", "bob", {"seat": 1})[0] == 403


# -- before the start ----------------------------------------------------------------------------------------------------
def test_joining_a_seat(api):
    gid = api.game("ann", OPEN3)
    j = f"/api/games/{gid}/join"
    assert api.post("/api/games/abc/join", "bob", {"seat": 1})[0] == 404
    for seat in (9, -1, "x", None):
        api.refused(j, "bob", {"seat": seat}, "no such seat")
    api.ok(j, "bob", {"seat": 1})
    api.refused(j, "bob", {"seat": 1}, "already have a seat")
    api.refused(j, "cat", {"seat": 1})
    assert api.get(f"/api/games/{gid}", "bob")[0] == 200 and api.get("/api/games/abc", "bob")[0] == 404
    api.ok(f"/api/games/{gid}/leave", "bob")
    assert api.svc.store.get_game(gid)["meta"]["seats"][1]["user"] is None
    assert api.post("/api/games/abc/leave", "bob")[0] == 404
    api.ok(f"/api/games/{gid}/start", "ann")
    api.refused(f"/api/games/{gid}/leave", "ann", says="has started")
    api.refused(f"/api/games/{gid}/start", "ann", says="already started")
    assert api.post("/api/games/abc/start", "ann")[0] == 404


def test_choosing_a_race_and_an_entry_point(api):
    gid = api.game("ann", OPEN3, settings={"side_choice": "pick"})
    me = f"/api/games/{gid}/identity"
    api.refused(f"/api/games/{gid}/join", "bob", {"seat": 1, "entry": 77}, "side is taken")
    api.ok(f"/api/games/{gid}/join", "bob", {"seat": 1, "entry": 2})
    api.refused(me, "ann", {"entry": 2}, "entry point is taken")
    api.refused(me, "ann", {"entry": 1, "identity": {"race": "klingon"}}, "unknown race")
    api.refused(me, "ann", {"identity": {"race": "human", "name": "Unknown one", "color": "#123456"}}, "Unknown")
    api.refused(me, "cat", {"entry": 3}, "your own seat")
    assert api.post("/api/games/abc/identity", "ann", {})[0] == 404
    api.ok(me, "ann", {"entry": 1, "identity": {"race": "human", "name": "Terra"}})
    api.ok(me, "bob", {"entry": 2, "identity": {"race": "alp"}})
    api.refused(me, "ann", {"entry": 1, "identity": {"race": "alp"}}, "race is taken")
    seat = api.svc.store.get_game(gid)["meta"]["seats"][0]
    assert (seat["race"], seat["human_name"], seat["entry"]) == ("human", "Terra", 1)
    api.ok(me, "ann", {"entry": 1, "identity": {"race": ""}})                       # no preference again
    assert api.svc.store.get_game(gid)["meta"]["seats"][0]["race"] is None
    api.ok(f"/api/games/{gid}/leave", "bob")
    assert api.svc.store.get_game(gid)["meta"]["seats"][1]["entry"] is None


def test_races_given_out_at_the_start_cannot_be_chosen(api):
    gid = api.game("ann", settings={"race_choice": "random", "side_choice": "random"})
    api.ok(f"/api/games/{gid}/identity", "ann", {"identity": {"race": "alp"}})
    assert api.svc.store.get_game(gid)["meta"]["seats"][0]["race"] is None
    api.ok(f"/api/games/{gid}/start", "ann")
    with edit(api.svc, gid) as g:
        assert all(s.info["race"] for s in g.seats) and len({s.entry for s in g.seats}) == 2


def test_the_invitation_link(api):
    gid = api.game("ann", OPEN3, visibility="invite")
    code = f"/api/games/{gid}/code"
    assert api.post("/api/games/abc/code", "ann", {"action": "new"})[0] == 404
    assert api.post(code, "bob", {"action": "new"})[0] == 403
    api.refused(code, "ann", {"action": "shout"}, "new or off")
    c = api.ok(code, "ann", {"action": "new"})["invite_code"]
    api.ok(f"/api/games/{gid}/join", "bob", {"seat": 1, "code": c})
    assert api.ok(code, "ann", {"action": "off"})["invite_code"] is None
    public = api.game("ann", OPEN3)
    api.refused(f"/api/games/{public}/code", "ann", {"action": "new"}, "invitation-only")


def test_deleting_a_game(api):
    gid = api.game("ann")
    assert api.post("/api/games/abc/delete", "ann")[0] == 404
    assert api.post(f"/api/games/{gid}/delete", "bob")[0] == 403
    api.ok(f"/api/games/{gid}/delete", "ann")
    assert api.svc.store.get_game(gid) is None


# -- playing ---------------------------------------------------------------------------------------------------------------
@pytest.fixture
def game(api):
    """A started game of ann (p1), bob (p2) and an AI, all at their home stars."""
    gid = api.game("ann", OPEN3, settings={"scenario": "space_gamer_2"})
    api.ok(f"/api/games/{gid}/join", "bob", {"seat": 1})
    api.ok(f"/api/games/{gid}/start", "ann")
    return gid


def test_only_calls_that_exist_in_games_that_exist(api, game):
    for path in ("/api/g/abc/view", "/api/g/abc/chat", "/api/games/abc/map"):
        assert api.get(path, "ann")[0] == 404
    assert api.post(f"/api/g/{game}/dance", "ann")[0] == 404 and api.get(f"/api/g/{game}/dance", "ann")[0] == 404
    user = api.svc.store.get_user("ann")
    status, out = api.svc.play(user, game, "view", {})                               # a page that was open before the engine came
    assert status == 404 and "Reload" in out["error"]
    assert api.post(f"/api/g/{game}/force_turn", "bob")[0] == 403                  # only the creator, on a dev server
    assert api.get(f"/api/g/{game}/view", "cat")[0] == 403


def test_the_route_preview(api, game):
    v = api.get(f"/api/g/{game}/view", "ann")[1]
    fleet = next(f["id"] for f in v["fleets"] if f.get("owner") in (None, "p1", v["me"]) and f["id"].startswith("p1") or f.get("mine"))
    f = next(x for x in v["fleets"] if x["id"] == fleet)
    stars = {s["name"]: s["pos"] for s in api.get(f"/api/g/{game}/map", "ann")[1]["stars"]}
    near, pos = min(((n, p) for n, p in stars.items() if n != f["at"]), key=lambda s: math.dist(s[1], stars[f["at"]]))
    out = api.get(f"/api/g/{game}/route?fleet={fleet}&to={near}", "ann")[1]
    assert out["turns"] == len(out["stops"]) >= 1 and out["length"] > 0
    there = api.get(f"/api/g/{game}/route?fleet={fleet}&to={pos[0]},{pos[1]}", "ann")[1]
    assert there["length"] == pytest.approx(out["length"], abs=0.1)
    assert api.get(f"/api/g/{game}/route?fleet={fleet}&to=a,b", "ann")[1] == {"error": "bad destination"}
    assert api.get(f"/api/g/{game}/route?fleet={fleet}&to=Nowhere", "ann")[1]["error"]
    assert api.get(f"/api/g/{game}/route?fleet=p2-1&to={near}", "ann")[1]["error"]
    assert game and api.get(f"/api/g/{game}/report", "ann")[1]["turns"] is not None


def test_orders_that_are_refused(api, game):
    o = f"/api/g/{game}/orders"
    api.refused(o, "ann", {"orders": [{"type": "teleport"}]}, "unknown type")
    api.refused(o, "ann", {"orders": [{"type": "move"}]}, "malformed")
    api.refused(o, "ann", {"orders": [{"type": "production", "colonies": []}]}, "/production")
    out = api.post(o, "ann", {"orders": [{"type": "move", "fleet_id": "p2-1", "dest": "Sol"}]})[1]
    assert not out["ok"] and out["errors"]
    api.refused(f"/api/g/{game}/production", "ann", {"colonies": []}, "none of your colonies")
    api.refused(f"/api/g/{game}/opening", "ann", {"buy": {}}, "opening purchase is over")
    api.refused(f"/api/g/{game}/reorganize", "ann", {"orders": [{"type": "teleport"}]}, "unknown type")


def test_renaming_a_fleet(api, game):
    fleets = lambda: {f["id"]: f for f in api.get(f"/api/g/{game}/view", "ann")[1]["fleets"] if f["mine"]}         # noqa: E731
    fid = next(iter(fleets()))
    assert api.ok(f"/api/g/{game}/rename", "ann", {"fleet_id": fid, "name": "Vanguard"})["name"] == "Vanguard"
    assert fleets()[fid]["name"] == "Vanguard"
    assert not api.post(f"/api/g/{game}/rename", "bob", {"fleet_id": fid, "name": "Mine now"})[1]["ok"]


def test_the_chat_refuses(api, game):
    c = f"/api/g/{game}/"
    assert api.post(c + "chat_delete", "ann", {"id": 999})[0] == 404
    api.refused(c + "chat_mute", "ann", {"player": "p1"}, "no such player")
    api.refused(c + "chat_mute", "ann", {"player": "p9"}, "no such player")
    api.ok(c + "chat_mute", "ann", {"player": "p2", "on": True})
    api.ok(c + "chat_mute", "ann", {"player": "p2", "on": False})


def test_an_admin_reads_the_chat_with_real_names(api, game):
    api.ok(f"/api/g/{game}/chat_post", "ann", {"text": "Hello all"})
    out = api.get(f"/api/g/{game}/chat", "boss")[1]
    assert any("Hello all" in str(x) for x in out.get("messages", out.get("chat", [])))


def test_readmitting(api, game):
    assert api.post("/api/games/abc/readmit", "ann", {"player": "p2"})[0] == 404
    assert api.post(f"/api/games/{game}/readmit", "ann", {"player": "p9"})[0] == 404
    api.refused(f"/api/games/{game}/readmit", "bob", {"player": "p1"})


def test_ending_a_running_game(api, game):
    assert api.post("/api/admin/games/abc/end", "boss")[0] == 404
    api.ok(f"/api/admin/games/{game}/end", "boss")
    assert api.svc.store.get_game(game)["meta"]["status"] == "finished"


def test_admins_see_the_games_not_started(api, game):
    mine, quick = api.game("ann"), api.svc.admin_quick_games(api.svc.store.get_user("boss"), [{"players": 2}], "d3")[1]["made"][0]
    out = api.get("/api/admin/games", "boss")[1]
    assert [g["id"] for g in out["games"]] == [game] and [g["id"] for g in out["waiting"]] == [mine, quick]
    g, q = out["waiting"]
    m = api.svc.store.get_game(mine)["meta"]
    assert (g["quick"], q["quick"], q["players"], q["free"]) == (False, True, [], 2) and g["delete_at"] > g["created"]
    assert len(g["players"]) + g["ais"] + g["free"] == len(m["seats"])
    assert api.get("/api/admin/games", "ann")[0] == 403
    api.ok(f"/api/games/{mine}/delete", "boss")
    assert [g["id"] for g in api.get("/api/admin/games", "boss")[1]["waiting"]] == [quick]


def test_the_opening_purchase(api):
    gid = api.game("ann", settings={"opening_purchase": True}, start=True)
    assert api.svc.store.get_game(gid)["meta"]["phase"] == "opening"
    b = f"/api/g/{gid}/opening"
    api.refused(b, "ann", {"buy": {"scouts": -1}}, "0 or more")
    api.refused(b, "ann", {"buy": {"scouts": 99}}, "only 25 available")
    api.refused(b, "ann", {"buy": {"research": {"magic": 3}}}, "unknown 'magic'")
    api.ok(b, "ann", {"buy": {"scouts": 2}})
    assert api.svc.store.get_game(gid)["meta"]["phase"] == "orders"


def test_the_lesson_moves_on_one_step_at_a_time(api):
    gid = api.ok("/api/tutorial", "ann", {})["id"]
    n = f"/api/g/{gid}/tutorial_next"
    first = api.svc.store.get_game(gid)["meta"]["tutorial"]["step"]
    out = api.post(n, "ann", {"step": "not-this-one"})[1]
    assert not out["ok"] and "moved on" in out["errors"][0] and out["step"] == first
    rec = api.svc.store.get_game(gid)
    rec["meta"]["tutorial"]["step"] = 999
    api.svc.store.put_game(rec)
    assert api.ok(n, "ann", {"step": "x"})["step"] == 999                            # finished already
    api.refused(f"/api/g/{api.game('ann', start=True)}/tutorial_next", "ann", {"step": "x"}, "not a tutorial")


def test_colonies_share_research_unless_the_creator_says_no(api):
    """New games have the rule; one from before it, whose settings do not name it, has not."""
    from board.settings import Settings
    for given, on in (({}, True), ({"shared_research": True}, True), ({"shared_research": False}, False)):
        gid = api.ok("/api/games", "ann", {"name": "R", "seats": [{"kind": "open"}, {"kind": "ai"}], "settings": given | {"scenario": "space_gamer_2"}})["id"]
        api.ok(f"/api/games/{gid}/start", "ann")
        assert api.get(f"/api/g/{gid}/view", "ann")[1]["production"]["shared_research"] is on          # as the rules engine has it
        assert api.svc.store.get_game(gid)["meta"]["settings"]["shared_research"] is on
    assert Settings.from_dict({"turns": 44}).shared_research is False


def test_the_last_human_standing_wins_a_game_with_no_turn_limit(api):
    gid = api.game("ann", OPEN3, settings={"turns": None, "optional_rules": ["D_weaker_shields"]})
    wins = lambda: api.svc.store.get_game(gid)["meta"]["settings"]["win_conditions"]                                                             # noqa: E731
    assert wins() == ["last_human"]
    api.refused(f"/api/games/{gid}/start", "ann", {}, "would never end")            # nobody has joined: it would be a solo game
    api.ok(f"/api/games/{gid}/join", "bob", {"seat": 1})
    api.ok(f"/api/games/{gid}/start", "ann", {})
    assert wins() == ["last_human"]
    api.ok(f"/api/g/{gid}/resign", "bob", {"confirm": True})
    assert api.svc.store.get_game(gid)["meta"]["status"] == "finished"


def test_a_solo_game_has_no_last_human(api):
    gid = api.game("ann", OPEN3, settings={"turns": None, "win_conditions": ["terran10", "last_human"]})
    assert api.svc.store.get_game(gid)["meta"]["settings"]["win_conditions"] == ["last_human", "terran10"]
    api.ok(f"/api/games/{gid}/start", "ann", {})
    assert api.svc.store.get_game(gid)["meta"]["settings"]["win_conditions"] == ["terran10"]


def test_how_many_terran_planets_win_depends_on_the_map(api):
    from board import rules
    assert [round(rules.terran_odds()[t], 2) for t in "BFGKM"] == [0, 0.23, 0.73, 0.17, 0.08]
    o = api.get("/api/options", "ann")[1]
    goal = {m["id"]: m["terran_goal"] for m in o["maps"]}
    assert (goal["original"], goal["real-orion"], goal["real-beehive"], goal["real-47-tucanae"]) == (10, 6, 17, 31) and round(54 * o["random_map"]["terran_goal_per_star"]) == 10
    settings = lambda gid: api.svc.store.get_game(gid)["meta"]["settings"]                                  # noqa: E731
    gid = api.game("ann", OPEN3, settings={"map_id": "real-orion", "win_conditions": ["terran10"], "terran_goal": 1})
    assert settings(gid)["terran_goal"] == 6                # (never what the page says)
    assert settings(api.game("ann", OPEN3))["terran_goal"] is None
    api.ok(f"/api/games/{gid}/start", "ann", {})
    assert {"id": "terran10", "name": "Control 6 terran planets"} in api.get(f"/api/g/{gid}/view", "ann")[1]["limits"]["win_conditions"]
    assert "terran_goal" not in api.get(f"/api/games/{gid}/copy", "ann")[1]["form"]["settings"]


def test_a_map_saved_before_has_its_number_too(api):
    from board import gamemap
    m = gamemap.load_dict("original") | {"id": "mold"}
    api.svc.store.put_map({"id": "mold", "owner": "ann", "name": "Old", "author": "", "status": "private", "max_players": 4, "stars": 54, "description": "", "created": 1, "updated": 1, "note": None, "map": m})
    assert next(x for x in api.get("/api/options", "ann")[1]["maps"] if x["id"] == "mold")["terran_goal"] == 10


def test_terraforming_goes_with_expanded_technology(api):
    gid = api.game("ann", AI2, settings={"expanded_tech": True, "optional_rules": ["K_terraforming"]})
    api.ok(f"/api/games/{gid}/start", "ann", {})


D = ["D_weaker_shields"]


@pytest.mark.parametrize("seats, settings, says", [
    (OPEN3, {}, "last human standing cannot decide"), (OPEN3, {"optional_rules": D}, None), (OPEN3, {"win_conditions": ["terran10"]}, None), (OPEN3, {"win_conditions": ["guarded_system"]}, None),
    (OPEN3, {"win_conditions": ["last_human"]}, "last human standing cannot decide"), (OPEN3, {"turns": 44}, None), (OPEN3, {"turns": 44, "capture_the_flag": True}, None),
    (OPEN3, {"capture_the_flag": True}, "Capture the Flag and last human standing cannot decide"), (OPEN3, {"capture_the_flag": True, "optional_rules": D}, None),
    (OPEN3, {"capture_the_flag": True, "win_conditions": ["pop500"]}, None), (OPEN3, {"win_conditions": ["secret_target"], "optional_rules": D}, None),
    (AI2, {"capture_the_flag": True}, "Capture the Flag cannot decide"), (AI2, {"capture_the_flag": True, "optional_rules": D}, None), (AI2, {"optional_rules": D}, "a solo game"), (AI2, {"win_conditions": ["pop500"]}, None),
])
def test_shields_must_not_make_a_game_endless(api, seats, settings, says):
    body = {"name": "G", "creator_plays": True, "seats": seats, "settings": {"turns": None} | settings}
    if says:
        api.refused("/api/games", "ann", body, says)
    else:
        api.ok("/api/games", "ann", body)
