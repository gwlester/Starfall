"""Optional rules A-F (ToDo round 33)."""
import pytest

from engine import ai, colony, combat, gamemap, movement, orders, production, setup
from engine.state import Colony, Fleet, Planet, Settings

M = gamemap.load("original")


def game(*rules, **kw):
    seats = [setup.Seat("A", user_id="a"), setup.Seat("B", user_id="b")]
    g = setup.create_game(Settings(optional_rules=list(rules), **kw), seats, seed="opt", game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    return g


def colony_at(g, owner="p1", ptype="terran", pop=20, color=None, **kw):
    s = next(x for x in g.systems.values() if color is None or x.color == color)
    s.planets = [Planet(ptype, 80, colony=Colony(owner, pop, founded_turn=g.turn - 4, **kw))]
    s.explored_by.append(owner)
    return s, s.planets[0]


def test_a_growth_rounds_to_nearest_and_no_emigration_bonus():
    plain, a = game(), game("A_simple_growth")
    assert production.growth_of(Planet("terran", 80), Colony("p1", 23), plain) == 4      # 23 // 5
    assert production.growth_of(Planet("terran", 80), Colony("p1", 23), a) == 5          # 4.6 -> 5
    assert production.growth_of(Planet("sub_terran", 80), Colony("p1", 24), a) == 2      # 2.4 -> 2
    for g in (plain, a):
        s, pl = colony_at(g, pop=40)
        g.turn = pl.colony.founded_turn + 4
        row = production.status(g, M, "p1")["colonies"][0]
        assert (row["bonus_limit"] == 0) == (g is a)


def test_a_groups_of_five():
    g = game("A_simple_growth", "A_groups_of_5")
    s, pl = colony_at(g, pop=40)
    g.turn = pl.colony.founded_turn + 4
    bad = orders.ProductionOrder([{"star": s.name, "planet": 0, "emigrate": 7}])
    good = orders.ProductionOrder([{"star": s.name, "planet": 0, "emigrate": 5}])
    assert any("groups of 5" in e for e in production.validate(g, M, "p1", bad))
    assert not production.validate(g, M, "p1", good)
    g.fleets["t"] = Fleet("t", "p1", {"transport": 12}, M.star_by_name(s.name).pos, s.name)
    assert movement._apply_reorg(g, "p1", orders.SplitOrder("t", {"transport": 7}, "t2")) == "transports move in groups of 5"
    assert movement._apply_reorg(g, "p1", orders.SplitOrder("t", {"transport": 5}, "t2")) is None
    assert colony.check_debark(g, "p1", orders.DebarkOrder("t", 3, planet=0))
    assert colony.check_debark(g, "p1", orders.DebarkOrder("t", 5, planet=0)) is None
    assert colony.check_debark(g, "p1", orders.DebarkOrder("t", 7, planet=0)) is None      # all of the fleet's 7


def test_b_class_two_hits_class_one_on_three():
    assert combat.hit_probability(2, 1, game()) == pytest.approx(2 / 6)
    assert combat.hit_probability(2, 1, game("B_stronger_class2")) == pytest.approx(3 / 6)
    assert combat.hit_probability(3, 1, game("B_stronger_class2")) == pytest.approx(4 / 6)


def test_c_robotic_cap():
    techs = {"industrial_technology", "robotic_industry"}
    assert production.factory_limit(techs, 10, game()) is None
    assert production.factory_limit(techs, 10, game("C_robotic_cap")) == 40


def test_e_range_twelve():
    g, e = game(), game("E_range_12")
    for x in (g, e):
        x.player("p1").techs.append("unlimited_ship_range")
    assert movement.range_limit(g, "p1") is None and movement.range_limit(e, "p1") == 12.0


def test_f_research_cap():
    g = game("F_research_cap")
    s, pl = colony_at(g, pop=10, factories=0)
    g.turn = pl.colony.founded_turn + 4
    row = production.status(g, M, "p1")["colonies"][0]
    cap = row["research_cap"]
    assert cap == row["population_after_growth"]
    over = orders.ProductionOrder([{"star": s.name, "planet": 0, "research": {"speed_3": cap + 1}}])
    assert any("limited to" in e for e in production.validate(g, M, "p1", over))


def _always_hit(monkeypatch):
    monkeypatch.setattr(combat, "_roll_hit", lambda game, a, t, purpose: True)


def test_d_weaker_shields(monkeypatch):
    _always_hit(monkeypatch)
    plain = game()
    s, pl = colony_at(plain, owner="p2", shield=True, missile_bases=1)
    plain.fleets["w"] = Fleet("w", "p1", {"cruiser": 2}, M.star_by_name(s.name).pos, s.name)
    assert colony._attack(plain, s, 0, pl, "p1", plain.player("p1").standing["colony_attack"])["outcome"] == "shielded"

    d = game("D_weaker_shields")
    s, pl = colony_at(d, owner="p2", shield=True, missile_bases=1)
    d.fleets["w"] = Fleet("w", "p1", {"cruiser": 2}, M.star_by_name(s.name).pos, s.name)
    ev = colony._attack(d, s, 0, pl, "p1", d.player("p1").standing["colony_attack"])
    assert ev["outcome"] == "conquered" and ev["shield_destroyed"] and not pl.colony.shield

    d2 = game("D_weaker_shields")
    s, pl = colony_at(d2, owner="p2", shield=True, missile_bases=1)
    d2.fleets["c"] = Fleet("c", "p1", {"corvette": 3}, M.star_by_name(s.name).pos, s.name)
    ev = colony._attack(d2, s, 0, pl, "p1", d2.player("p1").standing["colony_attack"])
    assert ev["outcome"] != "conquered" and pl.colony.shield          # corvettes become scouts: cannot hurt the bases


def test_ai_keeps_groups_of_five():
    g = game("A_simple_growth", "A_groups_of_5")
    for p in g.players:
        p.ai_level = "balanced"
    os_ = ai.decide(g, M, "p1")
    for o in os_.orders:
        if isinstance(o, orders.SplitOrder):
            for t in ("transport", "transport_cet"):
                assert o.ships.get(t, 0) % 5 == 0
