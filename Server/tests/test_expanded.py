"""Expanded technology variant (ToDo R33-4)."""
import pytest

from engine import colony, combat, gamemap, movement, orders, production, rules, setup
from engine.state import Colony, Fleet, Planet, Settings

M = gamemap.load("original")


def game(expanded=True):
    seats = [setup.Seat("A", user_id="a"), setup.Seat("B", user_id="b")]
    g = setup.create_game(Settings(expanded_tech=expanded), seats, seed="ex", game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    return g


def due_colony(g, owner="p1", ptype="sub_terran", pop=40):
    s = next(iter(g.systems.values()))
    s.planets = [Planet(ptype, 80, colony=Colony(owner, pop, founded_turn=g.turn - 4, factories=40))]
    s.explored_by.append(owner)
    return s, s.planets[0]


def test_tables_switch_with_the_variant():
    std, ex = game(False), game()
    assert "patrol_boat" not in production.ship_list(std) and "patrol_boat" in production.ship_list(ex)
    assert rules.ship_types(std)["corvette"]["requires"] is None
    assert rules.ship_types(ex)["corvette"]["requires"] == "corvette_tech"
    assert {"mega_missile_base", "climate_control"} <= set(production.installation_list(ex))
    assert "mega_missile_base" not in production.installation_list(std)


def test_corvettes_need_research_also_in_the_opening():
    g = game()
    with pytest.raises(setup.SetupError):
        g.player("p1").opening_done = False
        setup.apply_opening_purchase(g, "p1", {"corvettes": 1})


def test_building_immobile_ships_and_mega_bases_and_climate_control():
    g = game()
    s, pl = due_colony(g)
    g.turn = pl.colony.founded_turn + 4
    g.player("p1").techs += ["patrol_boat_tech", "mega_missile_base_tech", "planet_climate_control"]
    row = production.status(g, M, "p1")["colonies"][0]
    assert "patrol_boat" in row["ships"] and "corvette" not in row["ships"]
    assert {"mega_missile_base", "climate_control"} <= set(row["installations"])
    o = orders.ProductionOrder([{"star": s.name, "planet": 0, "ships": {"patrol_boat": 1},
                                 "installations": {"mega_missile_base": 1, "climate_control": 1}}])
    assert not production.validate(g, M, "p1", o)
    production._apply(g, M, "p1", o)
    assert pl.colony.mega_missile_bases == 1 and pl.type == "terran"
    pb = next(f for f in g.fleets.values() if f.owner == "p1" and "patrol_boat" in f.ships)
    err, _, _ = movement._plan_move(g, M, "p1", orders.MoveOrder(pb.id, "Canis"))
    assert "cannot leave" in err
    assert colony._base_units(pl.colony)[0].cls == 3


def test_scout_speed_plus_one():
    g = game()
    f = Fleet("s", "p1", {"scout": 2}, (0.0, 0.0))
    base = movement.fleet_speed(g, f)
    g.player("p1").techs.append("scout_speed_plus_1")
    assert movement.fleet_speed(g, f) == base + 1
    f.ships["corvette"] = 1
    assert movement.fleet_speed(g, f) == base


def test_improved_defense(monkeypatch):
    g = game()
    g.player("p2").techs.append("improved_defense")
    rolls = iter([1])                                   # the 50% roll prevents the barrage
    monkeypatch.setattr(g.rng, "roll", lambda n, purpose: next(rolls))
    assert combat.shoot(g, 3, 0, "p2", False, "x") is False
    calls = []
    monkeypatch.setattr(combat, "_roll_hit", lambda game, a, t, purpose: calls.append(purpose) or False)
    assert combat.shoot(g, 3, 1, "p2", True, "y") is False and calls == ["y"]   # ISW: one shot only


def test_immobile_ships_never_withdraw():
    g = game()
    b = combat.Battle("X", ["p1", "p2"], arrived={"p1", "p2"})
    b.units = [combat.Unit("a", "p1", "f", "patrol_boat", 1), combat.Unit("e", "p2", "g", "dreadnought", 3),
               combat.Unit("e2", "p2", "g", "dreadnought", 3)]
    assert combat._should_withdraw(g, b, "p1", False) is False
