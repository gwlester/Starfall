"""What the checks of maps, themes, set-ups, names and orders refuse, and the words players get."""
import copy
import json

import pytest

from app import digest, themecheck
from app.talk import disaster_text, game_over_text
from engine import advantages, gamemap, identity, mapcheck, orders, rules, setup
from engine.setup import Seat
from engine.state import Settings
from .test_maps import made
from .test_themes import theme


# -- maps -------------------------------------------------------------------------------------------------------------
def broken(**change):
    return copy.deepcopy(made("small-30-3")) | change


def errors(d):
    r = mapcheck.check(d)
    assert not r["ok"]
    return " | ".join(r["errors"])


@pytest.mark.parametrize("change, says", [
    ({"name": " "}, "needs a name"), ({"max_players": "three"}, "whole number"), ({"stars": "none"}, "stars: a list"),
    ({"stars": [{"name": "A", "x": 1, "y": 1, "type": "G"}] * (mapcheck.MAX_STARS + 1)}, "at most"),
    ({"stars": [{"name": "A", "x": "nan", "y": 1, "type": "G"}]}, "star 1: not a number"),
    ({"stars": [{"name": "A"}]}, "star 1"), ({"stars": ["A"]}, "needs name, x, y and type"),
    ({"clouds": [{"x": 1, "y": 1}]}, "needs x, y and r"), ({"clouds": [{"x": 1, "y": 1, "r": 99}]}, "0.3 to 20"),
    ({"clouds": [{"x": 1, "y": 1, "r": 1, "sides": 3}]}, "6 to 64"), ({"entries": [{"x": 1}]}, "entry 1: needs x and y"),
    ({"max_players": 99}, "max_players: 2 to"), ({"guarded": "Nowhere"}, "guarded star"), ({"home_stars": "x"}, "one home star per entry"),
])
def test_maps_that_are_refused(change, says):
    assert says in errors(broken(**change))


def test_a_file_that_is_no_map():
    assert "not a map" in errors([1, 2])


def test_entries_and_homes_that_do_not_work():
    m = broken()
    same = copy.deepcopy(m)
    same["entries"][1] = dict(same["entries"][0])
    assert "same place" in errors(same)
    far = copy.deepcopy(m)
    far["entries"][0] = {"x": -500, "y": -500}
    assert "no star within command range" in errors(far)
    cloudy = copy.deepcopy(m)
    cloudy["clouds"] = [dict(cloudy["entries"][0], r=0.5)]
    assert "entry 1 is inside a cloud" in errors(cloudy)
    twins = copy.deepcopy(m)
    twins["home_stars"][1] = twins["home_stars"][0]
    assert "share a home star" in errors(twins)
    two = {"name": "Two", "max_players": 2, "entries": [{"x": 0, "y": 0}, {"x": 3, "y": 0}], "home_stars": ["Aa1", "Bb1"],
           "stars": [{"name": "Aa1", "x": 0, "y": 1, "type": "G"}, {"name": "Bb1", "x": 3, "y": 1, "type": "G"}]}
    mapcheck.check(two)                                                        # too few stars for an outline: no crash


def test_map_files_that_cannot_be_loaded():
    m = made("small-30-3")
    star = m["stars"][0]
    for bad, says in ((m | {"format": 1}, "format 2"), (m | {"stars": [star | {"type": "Z"}]}, "bad star type"),
                      (m | {"stars": [star, star]}, "two stars called"), (m | {"stars": [star, star | {"name": "Other"}]}, "same place")):
        with pytest.raises(ValueError, match=says):
            gamemap.from_dict(bad)
    for mid in ("../secret", "a\\b", ".hidden"):
        with pytest.raises(ValueError, match="bad map id"):
            gamemap.load_dict(mid)


def test_the_original_map_is_what_its_hex_file_gives():
    src = json.loads((gamemap.DATA_DIR / "maps" / "source" / "original-hex.json").read_text())
    homes = rules.scenarios()["space_gamer_2"]["home_stars"]
    out = gamemap.from_hex_dict(src, homes, "Draconis")
    have = gamemap.load_dict("original")
    assert out["stars"] == have["stars"] and out["entries"] == have["entries"] and out["home_stars"] == have["home_stars"]


# -- themes ------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("change, says", [
    ({"ui": ["red"]}, "ui: an object"), ({"ui": {"bg": "reddish"}}, "ui.bg: a color"), ({"cloud": {"fill": "reddish"}}, "cloud.fill"),
    ({"pictures": ["x"]}, "pictures: an object"), ({"name": ""}, "needs a name"), ({"base": "x"}, "base:"), ({"font": "x"}, "font:"),
    ({"pictures": {"star": "  "}}, "empty"), ({"pictures": {"star": "x" * 3_000_000}}, "too big"),
    ({"route": {"width": "wide"}}, "a number from"), ({"route": {"dash": "often"}}, "dash lengths"),
])
def test_themes_that_are_refused(change, says):
    r = themecheck.check(theme(**change))
    assert not r["ok"] and says in " | ".join(r["errors"])


def test_what_a_theme_loses_is_said():
    assert "not a theme" in themecheck.check("x")["errors"][0]
    pic = '<svg viewBox="0 0 9 9" xmlns:o="urn:o" o:who="me" class="big"><o:thing/><title>t</title><circle r="3" opacity="%s"/></svg>' % ("1" * 500)
    r = themecheck.check(theme(cloud={"wobble": 1}, pictures={"star": pic, "ship_scout": None, "dragon": "x"}))
    text = " | ".join(r["warnings"])
    assert r["ok"], r["errors"]
    for says in ("cloud.wobble: not used", "picture star: removed", "too-long opacity", "picture dragon"):
        assert says in text, text
    assert "o:" not in r["theme"]["pictures"]["star"] and "ship_scout" not in r["theme"]["pictures"]


def test_a_picture_keeps_only_what_is_safe():
    pic = ('<svg viewBox="0 0 9 9" xmlns:xlink="http://www.w3.org/1999/xlink"><defs><linearGradient id="a"><stop offset="0" stop-color="#fff"/></linearGradient>'
           '<linearGradient id="b" xlink:href="#a"/><linearGradient id="c" href="http://x.org/#a"/>'
           '<filter id="f"><feTurbulence numOctaves="90" baseFrequency="0.1"/></filter></defs>'
           '<text font-family="Bad;font{}" x="1">Hi &lt;b&gt;<tspan>there</tspan> friend</text><circle r="3" fill="url(#b)"/></svg>')
    out, notes = themecheck.clean_svg(pic, "star", "p_")
    assert 'numOctaves="90"' not in out and "x.org" not in out and "font{}" not in out and "<b>" not in out
    assert "links" in notes


def test_all_pictures_together_have_a_limit(monkeypatch):
    monkeypatch.setattr(themecheck, "MAX_THEME", 10)
    assert "add up to" in themecheck.check(theme())["errors"][0]


# -- setting a game up ----------------------------------------------------------------------------------------------------
def new(seats=None, **settings):
    return setup.create_game(Settings(**settings), seats or [Seat("A", user_id="a"), Seat("B", ai_level="balanced")], seed="s")


@pytest.mark.parametrize("kw, says", [
    ({"scenario": "chess"}, "unknown scenario"), ({"optional_rules": ["Z"]}, "unknown optional rules"), ({"entries": [1, 1]}, "distinct"),
    ({"race_choice": "auction"}, "unknown race choice"), ({"seats": [Seat("A", user_id="a")]}, "2 to"),
    ({"seats": [Seat("A", user_id="a"), Seat("B", ai_level="genius")]}, "bad ai level"),
    ({"seats": [Seat("A", user_id="a"), Seat("B")]}, "neither human nor AI"),
    ({"seats": [Seat("A", user_id="a", race="klingon"), Seat("B", ai_level="balanced")]}, "unknown race"),
    ({"seats": [Seat("A", user_id="a", race="alp"), Seat("B", ai_level="balanced", race="alp")]}, "one player"),
])
def test_games_that_cannot_be_set_up(kw, says):
    with pytest.raises(setup.SetupError, match=says):
        new(**kw)


def test_entry_points_are_spread_out():
    for n_entries in range(2, 13):
        for n in range(2, n_entries + 1):
            got = setup.default_entries(n_entries, n)
            assert len(set(got)) == n and set(got) <= set(range(1, n_entries + 1))


def test_home_stars_must_exist_and_differ():
    m = gamemap.load("original")
    seats = [Seat("A", user_id="a"), Seat("B", ai_level="balanced")]
    for homes, says in (({}, "no home star"), ({e: "Ceti" for e in m.entries}, "share a home star")):
        bad = copy.copy(m)
        object.__setattr__(bad, "home_stars", homes)
        with pytest.raises(setup.SetupError, match=says):
            setup.create_game(Settings(scenario="space_gamer_2"), seats, seed="s", gmap=bad)


@pytest.mark.parametrize("buy, says", [
    ({"scouts": -1}, "negative"), ({"research": {"magic": 1}}, "unknown research"), ({"scouts": 50}, "only 25"),
])
def test_opening_purchases_that_are_refused(buy, says):
    g = new()
    with pytest.raises(setup.SetupError, match=says):
        setup.apply_opening_purchase(g, "p1", buy)
    assert not g.player("p1").opening_done


def test_an_opening_purchase_happens_once_and_pays_part_of_research():
    g = new()
    level1 = next(k for k, v in rules.game_research(g).items() if v["level"] == 1 and v["cost"] > 2 and k not in g.player("p1").techs)
    other = next(k for k, v in rules.game_research(g).items() if v["level"] == 1 and k not in (level1, *g.player("p1").techs))
    setup.apply_opening_purchase(g, "p1", {"research": {level1: 1, other: 0}})
    assert g.player("p1").research_paid == {level1: 1}
    with pytest.raises(setup.SetupError, match="already made"):
        setup.apply_opening_purchase(g, "p1", {})


# -- who players are ---------------------------------------------------------------------------------------------------------
def test_races_by_seat_at_random_and_shared():
    six = gamemap.from_dict(made("six-60-6"))
    seats = [Seat(f"P{i}", user_id=f"u{i}") for i in range(6)]
    n = len(identity.races())
    for mode in ("by_seat", "random", "pick"):
        own = [p.race for p in setup.create_game(Settings(race_choice=mode), seats, seed="s", gmap=six).players]
        assert len([r for r in own if r]) == n and own.count(None) == 6 - n         # the rest are Humans
        shared = setup.create_game(Settings(race_choice=mode, shared_races=True), seats, seed="s", gmap=six).players
        assert all(p.race for p in shared)
        assert len({identity.real(p)["name"] for p in shared}) == 6                  # yet each has a name of their own


def test_your_own_name_for_a_player():
    g = new()
    assert identity.set_label(g, "p1", "p1", "Me", None) == "that is you"
    assert "not met" in identity.set_label(g, "p1", "p2", "Them", None)
    g.player("p1").met.append("p2")
    assert "characters" in identity.set_label(g, "p1", "p2", "x" * 99, None)
    assert "punctuation" in identity.set_label(g, "p1", "p2", "a\tb", None)
    assert "#rrggbb" in identity.set_label(g, "p1", "p2", None, "red")
    assert "gray" in identity.set_label(g, "p1", "p2", None, identity.GRAY)
    assert identity.set_label(g, "p1", "p2", "Rival", "#AA0000") is None
    assert g.player("p1").labels["p2"] == {"name": "Rival", "color": "#aa0000"}
    assert identity.set_label(g, "p1", "p2", None, None) is None and "p2" not in g.player("p1").labels


def test_a_humans_name_and_color():
    race = next(iter(identity.races().values()))
    for name, color, names, says in (("Terra", "#123456", ["TERRA"], "another player"), ("Terra", "red", [], "#rrggbb"), ("Terra", race["color"], [], "race's color"),
                                     (race["name"], "#123456", [], "race's name"), ("Unknown 1", "#123456", [], "not met"), ("Terra", identity.GRAY, [], "gray")):
        assert says in identity.check_human(name, color, [], names)
    taken = list(identity.HUMAN_PALETTE)
    assert identity.free_human_color(taken) == identity.HUMAN_PALETTE[0]               # none left: the first again
    assert identity.free_human_color(taken[:1]) != taken[0]


# -- orders ---------------------------------------------------------------------------------------------------------------------
def test_reading_orders():
    out = orders.parse([{"type": "dissolve", "fleet_id": "p1-1"}, {"type": "skip_explore", "stars": ["Sol"]},
                        {"type": "load_capital", "fleet_id": "p1-1"}, {"type": "land_capital", "fleet_id": "p1-1", "planet": "2"}]).orders
    assert [type(o).__name__ for o in out] == ["DissolveOrder", "SkipExploreOrder", "LoadCapitalOrder", "LandCapitalOrder"] and out[3].planet == 2
    for bad, says in (({"type": "teleport"}, "unknown type"), ({"type": "dissolve"}, "malformed"), ("move", "malformed"),
                      ({"type": "land_capital", "fleet_id": "x", "planet": "two"}, "malformed")):
        with pytest.raises(orders.OrderParseError, match=says):
            orders.parse([bad])


# -- the words players get -------------------------------------------------------------------------------------------------------
def test_disaster_announcements():
    at = {"star": "Ceti", "planet": 0}
    assert disaster_text(at | {"kind": "plague", "level": 2, "turns": 3, "how": "ships"}) == "a level 2 plague brought by ships at Ceti planet 1; it lasts 3 turn(s)."
    assert "broke out" in disaster_text(at | {"kind": "plague", "level": 1, "turns": 1})
    assert disaster_text({"star": "Ceti", "kind": "flare"}) == "a massive solar flare struck Ceti."
    assert disaster_text(at | {"kind": "meteor", "killed": 5}) == "a meteor impact at Ceti planet 1 killed 5 million."
    assert disaster_text(at | {"kind": "asteroid"}).startswith("an asteroid impact at Ceti planet 1 killed 0")
    assert disaster_text(at | {"kind": "asteroid", "stopped_by": "warships"}).startswith("an asteroid impact")
    assert disaster_text(at | {"kind": "meteor", "stopped_by": "warships"}).endswith("stopped by the warships.")


def test_how_a_game_ended():
    assert game_over_text("turns", 44, ["Alp"]).endswith("(44) has been played; Alp won")
    assert game_over_text(None, 3, ["Alp", "Badgers"]).endswith("Alp and Badgers share the win")
    assert game_over_text("admin", 3).endswith("nobody won")


def test_smtp_on_the_all_tls_port(monkeypatch):
    sent = []

    class Smtp:
        def __init__(self, host, port, timeout, context):
            sent.append((host, port))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def send_message(self, m):
            sent.append(m["To"])
    monkeypatch.setattr(digest.smtplib, "SMTP_SSL", Smtp)
    digest.SmtpMailer("h", "465", "", "", "me@x.org").send(["a@x.org"], "S", "T")
    assert sent == [("h", 465), "a@x.org"]


def test_advantages_are_named():
    assert advantages.of(new(), "p1") is None
