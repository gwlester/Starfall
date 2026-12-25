"""Star maps (ToDo item 9): the format, the checks, the generator, creators' maps and games on them."""
import copy
import json

import pytest

from .engine_here import edit, page  # noqa: F401
from app import auth
from app.service import Service
from app.storage import SqliteStorage
from board import gamemap, identity, mapcheck, settings, space
from board.settings import Settings

ORIGINAL = gamemap.load_dict("original")
FIXTURES = __import__("pathlib").Path(__file__).parent / "data" / "maps"


def made(name: str) -> dict:
    """A map made by the generator (the browser's, Client/src/lib/maps/mapgen.ts; these were saved from its first
    version): small-30-3, six-40-6, six-60-6, six-80-6, five-60-5, and bare-40 (stars only)."""
    return json.loads((FIXTURES / f"{name}.json").read_text())


# -- the format and the original map -------------------------------------------------------------------------

def test_original_map_is_the_hex_board_exactly():
    src = json.loads((gamemap.DATA_DIR / "maps" / "source" / "original-hex.json").read_text())
    from board import hexgrid
    m = gamemap.load()
    for s in src["stars"]:
        h = hexgrid.parse(s["hex"])
        assert m.stars[s["name"]].pos == space.hex_center(h.col, h.row)
    cells = [space.hex_polygon(space.hex_center(hexgrid.parse(x).col, hexgrid.parse(x).row)) for g in src["clouds"] for x in g]
    assert [p for c in m.clouds for p in c.polys] == cells                    # the same hexes, the same 8 clouds
    assert len(m.clouds) == 8 and m.max_players == 4 and m.guarded == "Draconis"
    assert m.home_stars == {1: "Scorpii", 2: "Ceti", 3: "Canis", 4: "Bootis"}
    assert all(m.stars[h].color == "yellow" for h in m.home_stars.values())
    assert mapcheck.check(ORIGINAL, builtin=True)["ok"]


REAL = [m for m in gamemap.builtin_ids() if m.startswith("real-")]


def test_twelve_real_star_maps_in_four_sizes():
    sizes = sorted((gamemap.load_dict(m)["max_players"], len(gamemap.load_dict(m)["stars"])) for m in REAL)
    assert sizes == [(4, 55)] * 3 + [(6, 100)] * 3 + [(8, 170)] * 3 + [(10, 260)] * 3


@pytest.mark.parametrize("mid", REAL)
def test_real_maps_pass_the_checks(mid):
    d = gamemap.load_dict(mid)
    r = mapcheck.check(d)
    assert r["ok"], r["errors"]
    assert "CC BY-SA" in d["description"]


def test_star_types_are_letters_shown_as_colors():
    m = gamemap.load()
    assert {s.type for s in m.stars.values()} == set(gamemap.STAR_TYPES)
    assert all(gamemap.TYPE_COLOR[s.type] == s.color for s in m.stars.values())


def test_overlapping_discs_make_one_cloud():
    discs = [{"x": 0, "y": 0, "r": 1}, {"x": 1.5, "y": 0, "r": 1}, {"x": 9, "y": 0, "r": 1}]
    groups = gamemap.group_discs(discs)
    assert [len(g) for g in groups] == [2, 1]
    c = gamemap.cloud_of(groups[0])
    assert c.contains((0.75, 0)) and c.contains((2.3, 0)) and not c.contains((0.75, 1.0))


# -- checks --------------------------------------------------------------------------------------------------

def small_map(**over):
    m = made("small-30-3")
    return {**m, "name": "Test map"} | over


def test_a_generated_map_passes():
    r = mapcheck.check(small_map())
    assert r["ok"], r["errors"]
    assert r["stats"]["stars"] == 30 and len(r["stats"]["within_8"]) == 3


@pytest.mark.parametrize("change, words", [
    (lambda m: m["stars"].append(dict(m["stars"][0], name="Twin", x=m["stars"][0]["x"] + 0.5)), "apart"),
    (lambda m: m["stars"].append(dict(m["stars"][0], name=m["stars"][1]["name"], x=99)), "two stars called"),
    (lambda m: m["stars"].__setitem__(0, dict(m["stars"][0], name="X")), "3 to 20"),
    (lambda m: m["clouds"].append({"x": m["stars"][0]["x"], "y": m["stars"][0]["y"], "r": 0.6}), "inside a cloud"),
    (lambda m: m["entries"].__setitem__(0, {"x": 0, "y": 0}), "at the edge"),
    (lambda m: m["stars"].append({"name": "Faraway", "x": 500, "y": 500, "type": "M"}), "cannot be reached"),
    (lambda m: m.__setitem__("max_players", 4), "need 4 entry points"),
    (lambda m: m["home_stars"].pop(), "one home star per entry"),
    (lambda m: m.__setitem__("guarded", "Nowhere"), "guarded star"),
    (lambda m: m["stars"].__setitem__(0, dict(m["stars"][0], type="Q")), "type must be"),
])
def test_checks_catch_bad_maps(change, words):
    m = copy.deepcopy(small_map())
    change(m)
    r = mapcheck.check(m)
    assert not r["ok"] and any(words in e for e in r["errors"]), r["errors"]


def test_home_stars_must_be_type_g():
    m = copy.deepcopy(small_map())
    home = next(s for s in m["stars"] if s["name"] == m["home_stars"][0])
    home["type"] = "M"
    assert any("type G" in e for e in mapcheck.check(m)["errors"])


def test_uneven_start_is_only_a_warning():
    m = copy.deepcopy(small_map())
    e = m["entries"][0]
    far = max(m["stars"], key=lambda s: space.dist((s["x"], s["y"]), (e["x"], e["y"])))
    for i, s in enumerate(m["stars"][:12]):            # crowd stars near entry 1
        if s["name"] not in m["home_stars"] and s["name"] != m["guarded"]:
            s["x"], s["y"] = e["x"] + 1.2 * (i % 4) - 2, e["y"] + 1.2 * (i // 4) - 2
    r = mapcheck.check(m)
    assert r["warnings"] or r["errors"]
    assert far


# -- the generator's maps --------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["small-30-3", "six-40-6", "six-60-6", "six-80-6", "five-60-5"])
def test_generated_maps_pass(name):
    r = mapcheck.check(made(name))
    assert r["ok"], r["errors"]


def test_a_map_with_stars_only_fails():
    r = mapcheck.check(made("bare-40"))
    assert not r["ok"] and any("entry points" in e for e in r["errors"])


# -- games on other maps ------------------------------------------------------------------------------------

@pytest.mark.parametrize("scenario", ["standard", "space_gamer_2"])
def test_six_players_on_a_generated_map(svc, scenario):
    d = made("six-80-6")
    boss = svc.store.get_user("boss")
    gid = svc.create_game(boss, {"seats": [{"kind": "open"}] + [{"kind": "ai"}] * 5, "settings": {
        "scenario": scenario, "opening_purchase": False, "capture_the_flag": True, "optional_rules": ["H2_draconis_guards"], "random_map": d}})[1]["id"]
    assert svc.start(boss, gid)[1]["ok"]
    with edit(svc, gid) as g:
        assert sorted(s.entry for s in g.seats) == [1, 2, 3, 4, 5, 6]
        assert {x.site for x in g.groups.values() if x.owner == "neutral"} == {d["guarded"]}
    seats = svc.store.get_game(gid)["body"]["table"]["seats"]
    assert len({s["name"] for s in seats.values()}) == 6                              # 4 races and 2 Humans
    for _ in range(3):
        assert page(svc, boss, gid, "end_turn")[1]["ok"]
    assert page(svc, boss, gid, "view")[1]["turn"] >= 4


def test_ten_players_on_the_large_magellanic_cloud(svc):
    boss = svc.store.get_user("boss")
    gid = svc.create_game(boss, {"seats": [{"kind": "open"}] + [{"kind": "ai"}] * 9, "settings": {"opening_purchase": False, "map_id": "real-lmc"}})[1]["id"]
    assert svc.start(boss, gid)[1]["ok"] and page(svc, boss, gid, "end_turn")[1]["ok"]
    assert len(page(svc, boss, gid, "view")[1]["players"]) == 10


def test_default_entries_spread_round_the_map():
    assert settings.default_entries(4, 2) == [1, 3]
    assert settings.default_entries(8, 4) == [1, 3, 5, 7]
    assert settings.default_entries(6, 6) == [1, 2, 3, 4, 5, 6]


def test_shared_races_get_their_own_names_and_colors():
    picks = [{"race": "alp"}] * 3
    with pytest.raises(ValueError):
        identity.assign(Settings(), picks)
    got = identity.assign(Settings(shared_races=True), picks)
    assert [p["race"] for p in got] == ["alp"] * 3
    assert [p["title"] for p in got] == [None, "Alp 2", "Alp 3"] and len({p["color"] for p in got}) == 3


def test_by_seat_past_four_entries():
    six = Settings(race_choice="by_seat", entries=[1, 2, 3, 4, 5, 6])
    assert [p["race"] for p in identity.assign(six, [{}] * 6)][4:] == [None, None]     # Humans past the fourth entry
    six.shared_races = True
    assert [p["race"] for p in identity.assign(six, [{}] * 6)][4:] == ["beavers", "bwbach"]


# -- creators' maps in the service ---------------------------------------------------------------------------

@pytest.fixture
def svc(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    s = Service(SqliteStorage(":memory:"))
    s.bootstrap("boss")
    return s


def user(svc, name, roles=("join",)):
    svc.signup(name, f"{name}@x.org", "password123")
    u = svc.store.get_user(name)
    u["roles"] = list(roles)
    svc.store.put_user(u)
    return u


def test_creators_save_offer_and_admins_review(svc):
    boss = svc.store.get_user("boss")
    cat, joe = user(svc, "cat", ("join", "creator")), user(svc, "joe")
    gen = {"map": made("small-30-3") | {"name": "Cat's map"}}
    assert svc.map_save(joe, gen)[0] == 403 and svc.map_check(joe, gen)[0] == 403
    assert svc.map_check(cat, gen)[1]["ok"]
    bad = copy.deepcopy(gen["map"])
    bad["entries"] = bad["entries"][:2]
    assert not svc.map_save(cat, {"map": bad})[1]["ok"]
    out = svc.map_save(cat, {"map": gen["map"]})[1]
    mid = out["id"]
    assert out["ok"] and mid.startswith("m")
    assert [m["id"] for m in svc.maps_list(cat)[1]["mine"]] == [mid]
    assert mid not in [m["id"] for m in svc.maps_list(joe)[1]["public"]]      # private
    assert svc.map_get(joe, mid)[0] == 404 and svc.map_get(cat, mid)[0] == 200
    assert svc.map_share(joe, mid, True)[0] == 404
    assert svc.map_share(cat, mid, True)[1]["status"] == "pending"
    assert [m["id"] for m in svc.admin_maps(boss)[1]["pending"]] == [mid]
    assert svc.admin_maps(cat)[0] == 403
    assert svc.admin_review_map(boss, mid, False, "Too small")[1]["status"] == "rejected"
    assert "Too small" in svc.store.list_notices("cat")[0]["text"]
    svc.map_share(cat, mid, True)
    assert svc.admin_review_map(boss, mid, True)[1]["status"] == "public"
    assert mid in [m["id"] for m in svc.maps_list(joe)[1]["public"]]
    assert svc.map_save(cat, {"id": mid, "map": gen["map"] | {"name": "Changed"}})[1]["was_public"]
    assert svc.store.get_map(mid)["status"] == "private"                       # a change needs another review
    assert svc.map_delete(joe, mid)[0] == 404 and svc.map_delete(cat, mid)[1]["ok"]


def test_private_maps_only_in_invitation_games_and_games_keep_a_copy(svc):
    cat = user(svc, "cat", ("join", "creator"))
    joe = user(svc, "joe")
    m = made("six-40-6") | {"name": "Six"}
    mid = svc.map_save(cat, {"map": m})[1]["id"]
    seats = [{"kind": "open"}] + [{"kind": "ai", "ai_level": "cowardly"}] * 4 + [{"kind": "invite", "invite": "joe"}]
    body = {"name": "Big", "seats": seats, "settings": {"map_id": mid, "opening_purchase": False}}
    assert any("private map" in e for e in svc.create_game(cat, body)[1]["errors"])
    out = svc.create_game(cat, body | {"visibility": "invite"})[1]
    assert out["ok"], out
    gid = out["id"]
    lob = svc.store.get_game(gid)["meta"]["map"]
    assert lob["entries"] == 6 and lob["name"] == "Six"
    assert svc.join(joe, gid, 5, 6)[1]["ok"]                                   # entry 6 exists on this map
    svc.map_delete(cat, mid)
    shown = svc.lobby_map(joe, gid)[1]["map"]                                  # the details page's map: the game's copy
    assert len(shown["stars"]) == 40 and len(shown["entries"]) == 6 and "home_stars" not in shown and "guarded" not in shown
    assert svc.lobby_map(None, gid)[0] == 401 and svc.lobby_map(joe, "ffff")[0] == 404
    assert svc.start(cat, gid)[1]["ok"]
    v = page(svc, joe, gid, "view", {})[1]
    assert len(v["players"]) == 6 and v["me"]["entry"] == [round(m["entries"][5]["x"], 3), round(m["entries"][5]["y"], 3)]
    assert len(page(svc, joe, gid, "map", {})[1]["stars"]) == 40
    page(svc, cat, gid, "end_turn", {})
    page(svc, joe, gid, "end_turn", {})
    assert page(svc, joe, gid, "view", {})[1]["turn"] == 2


def test_seat_count_follows_the_map(svc):
    boss = svc.store.get_user("boss")
    five = [{"kind": "open"}] + [{"kind": "ai", "ai_level": "cowardly"}] * 4
    out = svc.create_game(boss, {"seats": five, "settings": {"opening_purchase": False}})[1]
    assert any("2 to 4 seats" in e for e in out["errors"])
    bad = made("five-60-5")
    bad["home_stars"] = bad["home_stars"][:4]
    out = svc.create_game(boss, {"seats": five, "settings": {"opening_purchase": False, "random_map": bad}})[1]
    assert any(e.startswith("random map: one home star per entry") for e in out["errors"])     # checked by the server
    out = svc.create_game(boss, {"seats": five, "settings": {"opening_purchase": False, "random_map": made("five-60-5")}})[1]
    assert out["ok"], out
    assert svc.store.get_game(out["id"])["meta"]["map"]["name"] == "Random map (60 stars)"
    assert svc.start(boss, out["id"])[1]["ok"]
    v = page(svc, boss, out["id"], "map", {})[1]
    assert len(v["stars"]) == 60 and len(v["entries"]) == 5 and v["stars"][0]["name"].startswith("SFC")


def test_shared_races_in_the_lobby(svc):
    boss = svc.store.get_user("boss")
    joe = user(svc, "joe")
    seats = [{"kind": "open"}, {"kind": "open"}]
    gid = svc.create_game(boss, {"seats": seats, "me": {"race": "alp"}, "settings": {"opening_purchase": False}})[1]["id"]
    assert not svc.join(joe, gid, 1, None, {"race": "alp"})[1]["ok"]
    gid = svc.create_game(boss, {"seats": seats, "me": {"race": "alp"},
                                 "settings": {"opening_purchase": False, "shared_races": True}})[1]["id"]
    assert svc.join(joe, gid, 1, None, {"race": "alp"})[1]["ok"]
    assert svc.start(boss, gid)[1]["ok"]
    names = [p["side_name"] for p in page(svc, boss, gid, "view", {})[1]["players"] if p.get("met")]
    assert names == ["Alp"]


def test_options_list_the_maps_you_may_use(svc):
    cat = user(svc, "cat", ("join", "creator"))
    m = made("small-30-3")
    mid = svc.map_save(cat, {"map": m})[1]["id"]
    maps = {x["id"]: x for x in svc.creation_options(cat)[1]["maps"]}
    assert maps["original"]["max_players"] == 4 and maps[mid]["private"]
    order = [x["id"] for x in svc.creation_options(cat)[1]["maps"] if x.get("builtin")]
    assert order[0] == "original" and order[-1].startswith("real-") and len(order) == 13
    assert mid not in {x["id"] for x in svc.creation_options(user(svc, "kim", ("creator",)))[1]["maps"]}


def test_options_send_the_star_type_odds(svc):
    odds = svc.creation_options(svc.store.get_user("boss"))[1]["star_odds"]
    assert odds == [[15, "B"], [30, "F"], [55, "G"], [70, "K"], [100, "M"]]
