import pytest

from engine import gamemap, identity, orders, setup, turn, view
from engine.state import Colony, Fleet, Game, Planet, Settings

M = gamemap.load("original")


def game(picks, mode="pick", n=None, rules_=()):
    seats = [setup.Seat(f"P{i}", user_id=f"u{i}", race=pk.get("race"), human_name=pk.get("name"),
                        human_color=pk.get("color")) for i, pk in enumerate(picks)]
    g = setup.create_game(Settings(race_choice=mode, optional_rules=list(rules_)), seats, seed="id", game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    return g


def test_picked_races_and_humans():
    g = game([{"race": "alp"}, {"race": "human", "name": "Terrans", "color": "#b48cff"}, {}],
             rules_=["G_racial_advantages"])
    a, h, r = g.players
    assert a.race == "alp" and a.advantage == "alp"
    assert h.race is None and h.title == "Terrans" and h.color == "#b48cff" and h.advantage is None
    assert r.race in ("beavers", "bwbach", "badgers")                   # no preference: a free race


def test_human_defaults_and_name_and_color_rules():
    g = game([{"race": "human"}, {"race": "human"}])
    assert [p.title for p in g.players] == ["Humans 1", "Humans 2"]
    assert g.players[0].color != g.players[1].color
    races = identity.races()
    bad = [{"name": "Alp", "color": "#123456"}, {"name": "Unknown 3", "color": "#123456"}, {"name": "Ok", "color": "red"},
           {"name": "Ok", "color": races["badgers"]["color"]}, {"name": "Ok", "color": "#8a8f98"}, {"name": "x" * 30, "color": "#b48cff"}]
    for b in bad:
        with pytest.raises(setup.SetupError):
            game([{"race": "human", **b}, {}])
    with pytest.raises(setup.SetupError):                                   # two players with nearly the same color
        game([{"race": "human", "name": "A", "color": "#b48cff"}, {"race": "human", "name": "B", "color": "#b58dfe"}])
    with pytest.raises(setup.SetupError):
        game([{"race": "alp"}, {"race": "alp"}])


def test_by_seat_and_random_modes_ignore_picks():
    g = game([{"race": "human"}, {"race": "human"}], mode="by_seat")
    assert [p.race for p in g.players] == ["beavers", "alp"]                 # entries 1 and 3
    g = game([{}, {}, {}], mode="random")
    assert len({p.race for p in g.players}) == 3 and None not in {p.race for p in g.players}


def test_meeting_at_a_star_reveals_name_and_color_and_private_labels():
    g = game([{"race": "alp"}, {"race": "human", "name": "Terrans", "color": "#b48cff"}])
    g.fleets.clear()
    v = view.player_view(g, M, "p1")
    assert v["players"][1]["side_name"] == "Unknown 1"
    star = M.stars["Canis"]
    g.fleets["a"] = Fleet("a", "p1", {"corvette": 1}, star.pos, "Canis")
    g.fleets["b"] = Fleet("b", "p2", {"scout": 1}, star.pos, "Canis")
    ev = identity.update_contacts(g, [])
    assert {(e["player"], e["other"]) for e in ev} == {("p1", "p2"), ("p2", "p1")}
    assert identity.update_contacts(g, []) == []                              # only once
    p2 = view.player_view(g, M, "p1")["players"][1]
    assert p2["met"] and p2["side_name"] == "Terrans" and p2["color"] == "#b48cff" and p2["human"]
    assert (p2["met_turn"], p2["met_star"]) == (g.turn, "Canis")                 # where and when, for the Players panel
    assert Game.from_dict(g.to_dict()).player("p1").met_at == {"p2": {"turn": g.turn, "star": "Canis"}}
    assert identity.set_label(g, "p1", "p2", "Pink folk", "#ff00ff") is None
    p2 = view.player_view(g, M, "p1")["players"][1]
    assert p2["side_name"] == "Pink folk" and p2["color"] == "#ff00ff" and p2["real_name"] == "Terrans"
    assert view.player_view(g, M, "p2")["players"][1]["side_name"] == "Terrans"   # p2 never sees p1's label
    assert identity.set_label(g, "p1", "p2", None, None) is None and not g.player("p1").labels


def test_labels_only_for_met_players_and_contact_from_events():
    g = game([{}, {}, {}])
    assert identity.set_label(g, "p1", "p2", "X", None) == "you have not met that player yet"
    identity.update_contacts(g, [{"type": "sighting", "player": "p3", "fleet_owner": "p1", "star": "Canis"}])
    assert "p1" in g.player("p3").met and "p3" in g.player("p1").met and "p2" not in g.player("p1").met


def test_contact_from_a_colony_and_in_the_report():
    g = game([{}, {}])
    g.fleets.clear()
    s = g.systems["Canis"]
    s.planets = [Planet("terran", 60, False, Colony(owner="p2", population=10))]
    s.explored_by = ["p2"]
    g.fleets["a"] = Fleet("a", "p1", {"corvette": 1}, M.stars["Canis"].pos, "Canis")
    ev = turn.resolve_turn(g, M, {})
    assert any(e["type"] == "contact" for e in view.report_for(ev, "p1"))
    assert g.player("p1").met == ["p2"]
