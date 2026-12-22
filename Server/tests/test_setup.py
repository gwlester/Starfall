import json

import pytest

from engine import gamemap, rules, setup, space
from engine.state import Game, Settings


def seats(n, ai=0):
    out = [setup.Seat(f"Human{i}", user_id=f"u{i}") for i in range(n - ai)]
    out += [setup.Seat(f"AI{i}", ai_level="balanced") for i in range(ai)]
    return out


def make(n=4, **kw):
    return setup.create_game(Settings(**kw), seats(n), seed="test-seed", game_id="g1")


def test_standard_setup_four_players():
    g = make(4)
    assert [p.entry for p in g.players] == [1, 2, 3, 4]
    assert g.phase == "opening"
    assert sum(len(v) for v in g.decks.values()) == 78
    assert {c: len(v) for c, v in g.decks.items()} == {"blue": 11, "green": 12, "yellow": 20, "orange": 13, "red": 22}
    for p in g.players:
        assert p.opening_ip == 25 and not p.opening_done
        ships = {}
        for f in g.fleets_of(p.id):
            assert f.pos is None and f.at is None  # waiting to enter
            for t, n in f.ships.items():
                ships[t] = ships.get(t, 0) + n
        assert ships == {"scout": 4, "corvette": 4, "transport": 35}
    assert len(g.systems) == 54 and all(s.planets is None for s in g.systems.values())


def test_two_players_use_opposite_entries():
    g = make(2)
    assert [p.entry for p in g.players] == [1, 3]


def test_decks_are_shuffled_and_seed_deterministic():
    a, b = make(4), make(4)
    assert a.decks == b.decks
    c = setup.create_game(Settings(), seats(4), seed="another")
    assert c.decks != a.decks
    original_order = [x["id"] for x in rules.star_cards()["decks"]["yellow"]]
    assert a.decks["yellow"] != original_order and sorted(a.decks["yellow"]) == sorted(original_order)


def test_bad_settings_rejected():
    with pytest.raises(setup.SetupError):
        setup.create_game(Settings(), seats(1), seed="x")
    with pytest.raises(setup.SetupError):
        setup.create_game(Settings(entries=[1, 1, 2, 3]), seats(4), seed="x")
    with pytest.raises(setup.SetupError):
        setup.create_game(Settings(optional_rules=["Z_nope"]), seats(4), seed="x")
    with pytest.raises(setup.SetupError):
        setup.create_game(Settings(), [setup.Seat("x"), setup.Seat("y", user_id="u")], seed="x")


def test_random_ai_level_resolved():
    s = [setup.Seat("h", user_id="u"), setup.Seat("ai", ai_level="random")]
    g = setup.create_game(Settings(), s, seed="r")
    assert g.players[1].ai_level in ("cowardly", "cautious", "balanced", "aggressive")
    assert g.players[0].ai_level is None and not g.players[0].is_ai


def test_random_star_source_has_no_decks():
    g = make(4, star_source="random")
    assert g.decks == {}


def test_opening_purchase_over_budget_rejected_and_nothing_changes():
    g = make(2)
    before = g.to_dict()
    # 3 scouts (8) + corvette (8) + speed_3 (15) = 31 > 25
    with pytest.raises(setup.SetupError):
        setup.apply_opening_purchase(g, "p1", {"scouts": 3, "corvettes": 1, "research": {"speed_3": 15}})
    assert g.to_dict() == before


def test_opening_purchase_validation():
    g = make(2)
    with pytest.raises(setup.SetupError):  # over budget
        setup.apply_opening_purchase(g, "p1", {"corvettes": 4})
    with pytest.raises(setup.SetupError):  # not a level 1 item
        setup.apply_opening_purchase(g, "p1", {"research": {"dreadnought_tech": 25}})
    with pytest.raises(setup.SetupError):
        setup.apply_opening_purchase(g, "p1", {"scouts": -1})
    assert not g.player("p1").opening_done


def test_opening_purchase_applies():
    g = make(2)
    setup.apply_opening_purchase(g, "p1", {"scouts": 2, "corvettes": 1, "research": {"speed_3": 10}})
    p = g.player("p1")
    assert p.opening_done and p.opening_ip == 0
    ships = {}
    for f in g.fleets_of("p1"):
        for t, n in f.ships.items():
            ships[t] = ships.get(t, 0) + n
    assert ships == {"scout": 6, "corvette": 5, "transport": 35}
    assert p.research_paid == {"speed_3": 10} and "speed_3" not in p.techs  # 10 of 15 paid
    assert g.phase == "opening"          # p2 still to go
    setup.apply_opening_purchase(g, "p2", {"research": {"speed_3": 15}})
    assert "speed_3" in g.player("p2").techs and rules.ship_speed(g.player("p2").techs) == 3
    assert g.phase == "orders"
    with pytest.raises(setup.SetupError):
        setup.apply_opening_purchase(g, "p1", {})


def test_space_gamer_2_scenario():
    g = make(4, scenario="space_gamer_2")
    assert g.phase == "orders"
    homes = set()
    for p in g.players:
        cols = g.colonies_of(p.id)
        assert len(cols) == 1
        system, planet = cols[0]
        assert system.color == "yellow" and planet.type == "terran" and planet.capacity >= 60
        assert planet.colony.population == 40
        homes.add(system.name)
        assert set(p.techs) == {"industrial_technology", "speed_3"}
        ships = {}
        for f in g.fleets_of(p.id):
            ships.update(f.ships)
        assert ships == {"transport": 10, "scout": 6, "corvette": 6, "cruiser": 1}
        assert all(f.at == system.name for f in g.fleets_of(p.id))
    assert homes == {"Canis", "Bootis", "Ceti", "Scorpii"}
    # a home star near each entry
    for p in g.players:
        system = g.colonies_of(p.id)[0][0]
        m = gamemap.load("original")
        assert space.dist(m.entries[p.entry], m.stars[system.name].pos) < 9
    assert sum(len(v) for v in g.decks.values()) == 78 - 4


def test_racial_advantages_follow_the_race():
    g = make(4, optional_rules=["G_racial_advantages"], race_choice="by_seat")
    assert [p.advantage for p in g.players] == ["beavers", "bwbach", "alp", "badgers"]
    r = make(4, optional_rules=["G_racial_advantages"], race_choice="random")
    assert sorted(p.advantage for p in r.players) == sorted(["beavers", "bwbach", "alp", "badgers"])


def test_game_json_roundtrip():
    g = make(4, scenario="space_gamer_2")
    g.fleets["p1-f1"].destination = "L18"
    d = json.loads(json.dumps(g.to_dict()))
    g2 = Game.from_dict(d)
    assert g2.to_dict() == g.to_dict()
    assert g2.rng.roll(6) == g.rng.roll(6)
