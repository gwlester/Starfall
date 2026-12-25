"""Optional rule G: racial advantages (ToDo round 32)."""
from engine import ai, colony, combat, gamemap, identity, orders, production, setup, view
from engine.state import Colony, Fleet, Planet, Settings

M = gamemap.load("original")
RACES = ["beavers", "bwbach", "alp", "badgers"]


def game(rule=True, races=RACES, humans=1):
    seats = [setup.Seat(f"P{i}", user_id=f"u{i}" if i < humans else None, ai_level=None if i < humans else "balanced",
                        race=r) for i, r in enumerate(races)]
    g = setup.create_game(Settings(optional_rules=["G_racial_advantages"] if rule else [], race_choice="pick"),
                          seats, seed="adv", game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    return g


def pid_of(g, race):
    return next(p.id for p in g.players if p.race == race)


def star_of_color(g, color):
    return next(s for s in g.systems.values() if s.color == color)


def test_off_by_default_and_humans_have_none():
    g = game(rule=False)
    assert all(p.advantage is None for p in g.players)
    assert "industrial_technology" not in g.player(pid_of(g, "beavers")).techs
    h = game(races=["human", "alp"])
    assert h.players[0].advantage is None and h.players[1].advantage == "alp"


def test_beavers_start_with_industry_and_pay_three_per_factory():
    g = game()
    b = pid_of(g, "beavers")
    assert "industrial_technology" in g.player(b).techs
    assert production.factory_cost({"industrial_technology"}, g, b) == 3
    assert production.factory_cost({"industrial_technology"}, g, pid_of(g, "alp")) == 4


def test_bwbach_capacity_by_star_color_belongs_to_the_owner():
    g = game()
    w, a = pid_of(g, "bwbach"), pid_of(g, "alp")
    red, yellow, blue = star_of_color(g, "red"), star_of_color(g, "yellow"), star_of_color(g, "blue")
    for s in (red, yellow, blue):
        s.planets = [Planet("terran", 40)]
    from engine import advantages
    assert advantages.capacity(g, red, red.planets[0], w) == 50
    assert advantages.capacity(g, yellow, yellow.planets[0], w) == 45
    assert advantages.capacity(g, blue, blue.planets[0], w) == 40
    assert advantages.capacity(g, red, red.planets[0], a) == 40
    red.planets[0].colony = Colony(w, 50)
    yellow.planets[0].colony = Colony(a, 50)
    colony.end_of_turn(g, M)
    assert red.planets[0].colony.population == 50 and yellow.planets[0].colony.population == 40
    red.explored_by.append(w)
    entry = next(s for s in view.player_view(g, M, w)["systems"] if s["name"] == red.name)["planets"][0]
    assert entry["capacity"] == 40 and entry["bonus"] == 10


def test_alp_growth_and_one_type_worse():
    g = game()
    a, b = pid_of(g, "alp"), pid_of(g, "beavers")
    assert production.growth_of(Planet("terran", 60), Colony(a, 20), g) == 5          # 20 // 4
    assert production.growth_of(Planet("terran", 60), Colony(b, 20), g) == 4          # 20 // 5
    assert production.growth_of(Planet("sub_terran", 60), Colony(a, 20), g) == 0
    assert production.growth_of(Planet("sub_terran", 60), Colony(b, 20), g) == 2
    s = star_of_color(g, "green")
    s.planets = [Planet("barren", 20), Planet("minimal_terran", 20)]
    s.explored_by.append(a)
    g.fleets.clear()
    g.fleets["t"] = Fleet("t", a, {"transport": 3}, M.star_by_name(s.name).pos, s.name)
    ev = colony.debark(g, M, {a: orders.OrderSet([orders.DebarkOrder("t", 1, planet=1)])})
    assert ev[0]["type"] == "debark_failed"                                            # minimal needs CET for Alp
    g.fleets["t"] = Fleet("t", a, {"transport_cet": 3}, M.star_by_name(s.name).pos, s.name)
    ev = colony.debark(g, M, {a: orders.OrderSet([orders.DebarkOrder("t", 1, planet=0)])})
    assert ev[0]["type"] == "debark_failed"                                            # barren: never
    ev = colony.debark(g, M, {a: orders.OrderSet([orders.DebarkOrder("t", 1, planet=1)])})
    assert ev[0]["type"] == "debarked"


def _always_hit(monkeypatch):
    monkeypatch.setattr(combat, "_roll_hit", lambda game, a, t, purpose: True)


def test_badgers_fire_first_in_battle(monkeypatch):
    _always_hit(monkeypatch)
    g = game()
    bad, alp = pid_of(g, "badgers"), pid_of(g, "alp")
    b = combat.Battle("X", sorted([bad, alp]))
    b.units = [combat.Unit("b1", bad, "fb", "corvette", 1), combat.Unit("a1", alp, "fa", "corvette", 1)]
    dead = combat._fire_round(g, b)
    assert list(dead) == [alp]                                                         # alp's corvette never fired
    g2 = game(rule=False)
    b2 = combat.Battle("X", sorted([bad, alp]))
    b2.units = [combat.Unit("b1", bad, "fb", "corvette", 1), combat.Unit("a1", alp, "fa", "corvette", 1)]
    assert set(combat._fire_round(g2, b2)) == {bad, alp}                               # simultaneous


def test_badgers_fire_first_against_colonies(monkeypatch):
    _always_hit(monkeypatch)
    g = game()
    bad, alp = pid_of(g, "badgers"), pid_of(g, "alp")
    sys_ = star_of_color(g, "orange")
    c = Colony(alp, 20, missile_bases=1)
    sys_.planets = [Planet("terran", 40, colony=c)]
    w = [combat.Unit("s1", bad, "f", "corvette", 1)]
    lost_ships, lost_bases = colony._colony_round(g, sys_, bad, alp, w, w, colony._base_units(c), 1)
    assert lost_bases and not lost_ships                                               # the base never fired
    c2 = Colony(bad, 20, missile_bases=1)
    sys_.planets = [Planet("terran", 40, colony=c2)]
    w = [combat.Unit("s1", alp, "f", "corvette", 1)]
    lost_ships, lost_bases = colony._colony_round(g, sys_, alp, bad, w, w, colony._base_units(c2), 1)
    assert lost_ships and not lost_bases                                               # Badger bases fire first


def test_advantages_show_for_you_and_for_players_you_have_met():
    g = game()
    me, other = g.players[0].id, g.players[1].id
    v = view.player_view(g, M, me)
    assert v["me"]["advantage"] == "beavers" and "Industrial" in v["me"]["advantage_text"]
    assert "advantage" not in next(p for p in v["players"] if p["id"] == other)
    g.players[0].met.append(other)
    assert next(p for p in identity.seen_by(g, me) if p["id"] == other)["advantage"] == "bwbach"


def test_ai_tuning():
    from engine import ai
    g = game(humans=0)
    assert ai.profile(g, pid_of(g, "beavers")).factory_share > ai.PROFILES["balanced"].factory_share
    assert ai.profile(g, pid_of(g, "badgers")).attack_at < ai.PROFILES["balanced"].attack_at
    s = star_of_color(g, "green")
    s.planets = [Planet("sub_terran", 40), Planet("barren", 30)]
    a = pid_of(g, "alp")
    s.explored_by.append(a)
    k = ai.Knowledge(g, M, a)
    assert [i for i, _ in k.colonizable(s.name, True)] == [0]                         # never barren for Alp


def test_every_computer_level_opens_with_the_technology_beavers_have():
    for level in ("cowardly", "cautious", "balanced", "aggressive"):
        g = setup.create_game(Settings(optional_rules=["G_racial_advantages"], race_choice="pick"),
                              [setup.Seat("B", ai_level=level, race="beavers"), setup.Seat("A", ai_level=level, race="alp")], seed="open", game_id="g")
        for p in g.players:
            setup.apply_opening_purchase(g, p.id, ai.opening_purchase(g, p.id))
        assert g.player("p1").opening_done
        if level == "balanced":
            assert g.player("p1").research_paid == {"speed_3": 12}


def test_nobody_has_a_technology_twice():
    g = setup.create_game(Settings(optional_rules=["G_racial_advantages"], race_choice="pick", scenario="space_gamer_2"),
                          [setup.Seat("B", user_id="u", race="beavers"), setup.Seat("A", ai_level="balanced", race="alp")], seed="x", game_id="g")
    assert all(len(p.techs) == len(set(p.techs)) for p in g.players)
