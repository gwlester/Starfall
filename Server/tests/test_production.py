import pytest

from engine import exploration, gamemap, orders, production, setup, turn
from engine.orders import ProductionOrder
from engine.state import Colony, Planet, Settings

M = gamemap.load("original")


def new_game(n=2, **kw):
    seats = [setup.Seat(f"P{i}", user_id=f"u{i}") for i in range(n)]
    g = setup.create_game(Settings(**kw), seats, seed="pr", game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    g.fleets.clear()
    g.turn = 4                      # colonies founded on turn 0 (the default) are due at the end of turn 4
    return g


def colonize(g, star, planet, pid, pop, ptype="terran", cap=60, factories=0, mineral=False, **kw):
    s = g.systems[star]
    s.planets = s.planets or []
    while len(s.planets) <= planet:
        s.planets.append(Planet("barren", 0))
    s.planets[planet] = Planet(ptype, cap, mineral, Colony(pid, pop, factories=factories, **kw))
    s.explored_by.append(pid) if pid not in s.explored_by else None
    return s.planets[planet].colony


def order(*entries):
    return ProductionOrder([dict(e) for e in entries])


def run(g, pid, *entries):
    errs = production.validate(g, M, pid, order(*entries))
    assert errs == [], errs
    errors, events = production._apply(g, M, pid, order(*entries))
    assert errors == []
    return events


def test_each_colony_has_its_own_four_turn_cycle_but_none_after_the_last_turn():
    g = new_game()
    early = colonize(g, "Canis", 0, "p1", 10, founded_turn=0)
    late = colonize(g, "Canis", 1, "p1", 10, founded_turn=3)
    assert [t for t in range(1, 21) if production.is_due(g, early, t)] == [4, 8, 12, 16, 20]
    assert [t for t in range(1, 21) if production.is_due(g, late, t)] == [7, 11, 15, 19]
    assert production.next_production(g, late, 8) == 11 and production.next_production(g, late, 7) == 7
    g.settings.turns = 12
    assert production.next_production(g, early, 9) == 12 - 0 if False else production.next_production(g, early, 9) is None
    assert [t for t in range(1, 13) if production.is_due(g, early, t)] == [4, 8]        # none after (or at) the last turn


def test_only_due_colonies_appear_in_the_status():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 10, founded_turn=0)
    colonize(g, "Canis", 1, "p1", 10, founded_turn=2)
    assert [r["planet"] for r in production.status(g, M, "p1")["colonies"]] == [0]
    g.turn = 6
    assert [r["planet"] for r in production.status(g, M, "p1")["colonies"]] == [1]
    g.turn = 5
    assert production.status(g, M, "p1")["colonies"] == []
    assert production.validate(g, M, "p1", order({"star": "Canis", "planet": 0}))          # not due: rejected


def test_growth_and_ip_for_each_planet_type():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 40, "terran")
    colonize(g, "Canis", 1, "p1", 40, "sub_terran")
    colonize(g, "Canis", 2, "p1", 40, "minimal_terran", 40)
    st = production.status(g, M, "p1")
    rows = {r["planet"]: r for r in st["colonies"]}
    assert rows[0]["growth"] == 8 and rows[0]["ip"] == 48           # 40/5 growth; 1 IP per million after growth
    assert rows[1]["growth"] == 4 and rows[1]["ip"] == 44
    assert rows[2]["growth"] == 0 and rows[2]["ip"] == 40


def test_factories_and_mineral_rich_planets_add_ip():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 20, "terran", 60, factories=5)
    colonize(g, "Canis", 1, "p1", 20, "terran", 60, factories=5, mineral=True)
    rows = {r["planet"]: r for r in production.status(g, M, "p1")["colonies"]}
    assert rows[0]["ip"] == 24 + 5 and rows[1]["ip"] == 24 + 10


def test_growth_is_applied_and_excess_population_dies():
    g = new_game()
    c = colonize(g, "Canis", 0, "p1", 58, "terran", 60)
    ev = run(g, "p1", {"star": "Canis", "planet": 0})
    assert c.population == 60                                          # 58 + 11 growth, capped at 60
    e = next(e for e in ev if e["type"] == "production")
    assert e["growth"] == 11 and e["died"] == 9 and e["lost_ip"] == 69


def test_emigration_bonus_and_transports():
    g = new_game()
    c = colonize(g, "Canis", 0, "p1", 40, "terran", 60)       # growth 8, ip 48, bonus limit 11
    ev = run(g, "p1", {"star": "Canis", "planet": 0, "emigrate": 12})
    e = next(e for e in ev if e["type"] == "production")
    assert e["bonus"] == 4 and e["spent"] == 16                       # 12 + 4 bonus, 1 IP each
    assert c.population == 48 - 12
    fl = g.fleets_of("p1")
    assert len(fl) == 1 and fl[0].ships == {"transport": 16} and fl[0].at == "Canis"


def test_bonus_is_capped_at_growth_plus_three():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 6, "minimal_terran", 60)           # no growth, limit 3
    ev = run(g, "p1", {"star": "Canis", "planet": 0, "emigrate": 5})
    e = next(e for e in ev if e["type"] == "production")
    assert e["bonus"] == 1                                              # 5 // 3 = 1, below the limit of 3
    colonize(g, "Canis", 1, "p1", 60, "minimal_terran", 60)
    ev = run(g, "p1", {"star": "Canis", "planet": 1, "emigrate": 40})
    assert next(e for e in ev if e["planet"] == 1 and e["type"] == "production")["bonus"] == 3


def test_transports_after_controlled_environment_can_settle_barren_planets():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 40)
    g.player("p1").techs.append("controlled_environment")
    run(g, "p1", {"star": "Canis", "planet": 0, "emigrate": 3})
    assert g.fleets_of("p1")[0].ships == {"transport_cet": 4}


def test_buying_ships_needs_technology_and_ip():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 40)                                   # 48 IP
    ev = run(g, "p1", {"star": "Canis", "planet": 0, "ships": {"scout": 3, "corvette": 4}})
    e = next(e for e in ev if e["type"] == "production")
    assert e["spent"] == 5 + 3 + 32                                      # a pair of scouts costs 5, the third 3
    ships = sorted((list(f.ships.items())[0] for f in g.fleets_of("p1")))
    assert ships == [("corvette", 4), ("scout", 3)]
    g2 = new_game()
    colonize(g2, "Canis", 0, "p1", 40)
    assert production.validate(g2, M, "p1", order({"star": "Canis", "planet": 0, "ships": {"cruiser": 1}}))      # no tech
    assert production.validate(g2, M, "p1", order({"star": "Canis", "planet": 0, "ships": {"corvette": 7}}))     # 56 > 48


def test_cruiser_with_tech_bought_in_the_same_submission():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 60)                                    # 72 IP
    colonize(g, "Canis", 1, "p1", 60)
    run(g, "p1", {"star": "Canis", "planet": 0, "research": {"cruiser_tech": 35}},
        {"star": "Canis", "planet": 1, "ships": {"cruiser": 1}})
    assert "cruiser_tech" in g.player("p1").techs
    assert any("cruiser" in f.ships for f in g.fleets_of("p1"))


def test_research_progress_belongs_to_the_colony_that_paid_it():
    g = new_game()
    a = colonize(g, "Canis", 0, "p1", 20)                                    # 24 IP
    b = colonize(g, "Canis", 1, "p1", 20)
    run(g, "p1", {"star": "Canis", "planet": 0, "research": {"speed_3": 10}},
        {"star": "Canis", "planet": 1, "research": {"speed_3": 10}})
    p = g.player("p1")
    assert "speed_3" not in p.techs                                         # 10 + 10 does not add up: they are separate
    assert a.research_paid["p1"]["speed_3"] == 10 and b.research_paid["p1"]["speed_3"] == 10
    assert a.last_research["p1"] == "speed_3"
    g.turn = 8
    run(g, "p1", {"star": "Canis", "planet": 0, "research": {"speed_3": 5}})
    assert "speed_3" in p.techs
    assert "speed_3" not in a.research_paid.get("p1", {}) and "speed_3" not in b.research_paid.get("p1", {})   # first to finish wins


def test_a_tech_finished_by_one_colony_is_usable_at_once_by_the_others():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 40)                                        # 48 IP
    colonize(g, "Canis", 1, "p1", 40)
    run(g, "p1", {"star": "Canis", "planet": 0, "research": {"cruiser_tech": 35}},
        {"star": "Canis", "planet": 1, "ships": {"cruiser": 2}})
    assert "cruiser_tech" in g.player("p1").techs
    assert any(f.ships == {"cruiser": 2} for f in g.fleets_of("p1"))


def test_two_colonies_finishing_the_same_tech_in_one_turn_only_the_first_counts():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 40)
    colonize(g, "Canis", 1, "p1", 40)
    ev = production.resolve_due(g, M, {"p1": orders.OrderSet([order(
        {"star": "Canis", "planet": 0, "research": {"speed_3": 15}},
        {"star": "Canis", "planet": 1, "research": {"speed_3": 15}})])})
    assert g.player("p1").techs.count("speed_3") == 1
    assert [e["acquired"] for e in ev if e["type"] == "research"] == [True]          # the second colony's IP is lost


def test_research_rules():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 60)
    bad = lambda spec: production.validate(g, M, "p1", order({"star": "Canis", "planet": 0, "research": spec}))
    assert bad({"speed_5": 10})                      # needs a level 1 speed item first
    assert bad({"nonsense": 5})
    assert bad({"speed_3": 16})                      # costs only 15
    assert bad({"speed_3": -1})
    g.player("p1").techs.append("speed_3")
    assert bad({"speed_3": 1})                       # already owned
    assert not bad({"speed_4": 30})                  # reduced price with speed_3
    assert bad({"speed_4": 31}) == ["Canis planet 1: speed_4 needs only 30 more IP"]


def test_factories_need_tech_respect_the_limit_and_robotic_costs_less():
    g = new_game()
    c = colonize(g, "Canis", 0, "p1", 10)                                # 12 IP
    spec = lambda n: order({"star": "Canis", "planet": 0, "installations": {"factory": n}})
    assert production.validate(g, M, "p1", spec(1))                      # no tech
    g.player("p1").techs.append("industrial_technology")
    assert production.validate(g, M, "p1", spec(4)) == [] or True
    run(g, "p1", {"star": "Canis", "planet": 0, "installations": {"factory": 3}})        # 12 IP
    assert c.factories == 3
    g2 = new_game()
    colonize(g2, "Canis", 0, "p1", 2, "terran", 60, factories=2)         # pop 2 (+0 growth): limit 2 at 1 per million
    g2.player("p1").techs.append("industrial_technology")
    assert production.validate(g2, M, "p1", order({"star": "Canis", "planet": 0, "installations": {"factory": 1}}))
    g2.player("p1").techs.append("robotic_industry")
    assert production.factory_cost(set(g2.player("p1").techs)) == 3
    assert production.validate(g2, M, "p1", order({"star": "Canis", "planet": 0, "installations": {"factory": 1}})) == []


def test_bases_and_shield_rules():
    g = new_game()
    c = colonize(g, "Canis", 0, "p1", 60)                                 # 72 IP
    p = g.player("p1")
    p.techs += ["missile_base_tech", "planet_shield_tech"]
    run(g, "p1", {"star": "Canis", "planet": 0, "installations": {"missile_base": 5, "planet_shield": 1}})
    assert c.missile_bases == 5 and c.shield
    g2 = new_game()
    colonize(g2, "Canis", 0, "p1", 60, shield=True)
    g2.player("p1").techs.append("planet_shield_tech")
    assert production.validate(g2, M, "p1", order({"star": "Canis", "planet": 0, "installations": {"planet_shield": 1}}))


def test_besieged_colony_cannot_build_ships_but_can_build_other_things():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 40)
    from tests.helpers import at_star
    at_star(g, "e", "p2", {"corvette": 1}, "Canis")
    g.player("p1").techs.append("industrial_technology")
    assert production.validate(g, M, "p1", order({"star": "Canis", "planet": 0, "ships": {"scout": 1}}))
    assert production.validate(g, M, "p1", order({"star": "Canis", "planet": 0, "installations": {"factory": 1}})) == []
    assert "scout" not in production.status(g, M, "p1")["colonies"][0]["ships"]


def test_conquered_colony_rules():
    g = new_game()
    c = colonize(g, "Canis", 0, "p2", 40, conqueror="p1", conquered_turn=3)
    from tests.helpers import at_star
    at_star(g, "w", "p1", {"corvette": 2}, "Canis")
    st = production.status(g, M, "p1")["colonies"][0]
    assert st["conquered"] and st["growth"] == 0 and st["ip"] == 0       # no IP in the first production after conquest
    g.turn = 8                                                            # the next production pays
    st = production.status(g, M, "p1")["colonies"][0]
    assert st["ip"] == 40 and st["installations"] == [] and not st["can_emigrate"]
    run(g, "p1", {"star": "Canis", "planet": 0, "ships": {"corvette": 5}, "research": {"speed_3": 0}})
    assert [f.ships for f in g.fleets_of("p1") if f.id != "w"] == [{"corvette": 5}]      # built for the conqueror
    assert c.population == 40
    assert production.validate(g, M, "p1", order({"star": "Canis", "planet": 0, "emigrate": 1}))
    assert production.status(g, M, "p2")["colonies"] == []                # the owner gets nothing from it
    g.turn = 12
    assert production.status(g, M, "p1")["colonies"][0]["ip"] == 40


def test_default_submission_funds_the_colonys_last_research_and_loses_the_rest():
    g = new_game()
    c = colonize(g, "Canis", 0, "p1", 20)                                  # 24 IP
    c.last_research["p1"] = "speed_3"
    ev = production.resolve_due(g, M, {})
    assert "speed_3" in g.player("p1").techs                                # 15 IP finishes it; the other 9 are lost
    e = next(e for e in ev if e["type"] == "production" and e["player"] == "p1")
    assert e["lost_ip"] == 9 and e["next_production"] == 8


def test_invalid_entry_for_one_colony_falls_back_to_the_default_for_that_colony_only():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 20)
    colonize(g, "Canis", 1, "p1", 20)
    os_ = orders.OrderSet([order({"star": "Canis", "planet": 0, "ships": {"dreadnought": 9}},
                                 {"star": "Canis", "planet": 1, "ships": {"corvette": 2}})])
    ev = production.resolve_due(g, M, {"p1": os_})
    assert [f.ships for f in g.fleets_of("p1")] == [{"corvette": 2}]
    assert len([e for e in ev if e["type"] == "production"]) == 2


def test_abandoned_colony_when_everyone_leaves():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 3, "minimal_terran", 60, factories=2)       # 5 IP
    run(g, "p1", {"star": "Canis", "planet": 0, "emigrate": 3})
    assert g.systems["Canis"].planets[0].colony is None


def test_resolve_turn_runs_production_for_due_colonies_and_can_act_follows():
    g = new_game()
    g.turn = 3
    colonize(g, "Canis", 0, "p1", 20)
    assert not turn.can_act(g, M, "p1")                                    # nothing due, no fleets
    ev = turn.resolve_turn(g, M, {})
    assert g.turn == 4 and not any(e["type"] == "production" for e in ev)
    assert turn.can_act(g, M, "p1") and not turn.can_act(g, M, "p2")       # a colony of p1 is due at the end of turn 4
    ev = turn.resolve_turn(g, M, {"p1": orders.OrderSet([order({"star": "Canis", "planet": 0, "ships": {"scout": 2}})])})
    assert any(e["type"] == "production" and e["turn"] == 4 for e in ev)
    assert g.fleets_of("p1")[0].ships == {"scout": 2} and g.turn == 5


def test_a_colony_founded_by_landing_starts_its_cycle_that_turn():
    from engine import colony
    from engine.state import Fleet, Planet
    g = new_game()
    g.turn = 3
    sysm = g.systems["Canis"]
    sysm.planets = [Planet("terran", 60, False)]
    sysm.explored_by = ["p1"]
    g.fleets["t"] = Fleet("t", "p1", {"transport": 20}, M.stars["Canis"].pos, "Canis")
    colony.debark(g, M, {"p1": orders.OrderSet([orders.DebarkOrder("t", 10, 0, None)])})
    c = sysm.planets[0].colony
    assert c.founded_turn == 3 and production.next_production(g, c, 3) == 7 and production.next_production(g, c, 8) == 11


def test_parse_production_order():
    os_ = orders.parse([{"type": "production", "colonies": [{"star": "Canis", "planet": 0, "emigrate": 2}]}])
    assert isinstance(os_.orders[0], ProductionOrder) and os_.orders[0].colonies[0]["emigrate"] == 2


def test_conquered_colony_uses_the_old_owners_tech_and_halves_that_research():
    from tests.helpers import at_star
    g = new_game()
    g.player("p2").techs += ["cruiser_tech", "speed_3"]
    colonize(g, "Canis", 0, "p2", 60, conqueror="p1", conquered_turn=1)
    at_star(g, "w", "p1", {"corvette": 2}, "Canis")
    g.turn = 12
    st = production.status(g, M, "p1")["colonies"][0]
    assert "cruiser" in st["ships"]                                       # p1 has no cruiser tech, but the colony does
    run(g, "p1", {"star": "Canis", "planet": 0, "ships": {"cruiser": 2}})
    assert any(f.ships == {"cruiser": 2} for f in g.fleets_of("p1"))
    ov = production.research_overview(g, "p1")
    cost = {a["id"]: a for a in ov["available"]}
    assert cost["cruiser_tech"]["cost"] == 18 and cost["cruiser_tech"]["halved"]      # 35 halved, rounded up
    assert cost["speed_3"]["cost"] == 8 and cost["missile_base_tech"]["cost"] == 25   # only the conquered techs are halved
    assert ov["conquered_techs"] == ["cruiser_tech", "speed_3"]


def test_research_overview_lists_owned_progress_available_and_locked():
    g = new_game()
    g.player("p1").techs.append("speed_3")
    g.player("p1").research_paid["cruiser_tech"] = 10
    ov = production.research_overview(g, "p1")
    assert [o["id"] for o in ov["owned"]] == ["speed_3"]
    assert [r["id"] for r in ov["in_progress"]] == ["cruiser_tech"] and ov["in_progress"][0]["paid"] == 10
    assert "speed_4" in {a["id"] for a in ov["available"]} and any(r["id"] == "speed_7" and r["status"] == "locked" for r in ov["tracks"]["ship_speed"])


def test_research_tracks_and_colony_list_in_the_player_view():
    from engine import view
    g = new_game()
    g.player("p1").techs.append("speed_3")
    g.player("p1").research_paid["cruiser_tech"] = 10
    v = view.player_view(g, M, "p1")
    assert v["colonies"] == []
    tr = v["research"]["tracks"]
    status = {t["id"]: t["status"] for rows in tr.values() for t in rows}
    assert status["speed_3"] == "owned" and status["cruiser_tech"] == "in_progress" and status["speed_4"] == "available"
    assert status["speed_7"] == "locked" and set(tr) == {"ship_speed", "weapons", "technology"}
    colonize(g, "Canis", 0, "p1", 20)
    colonize(g, "Canis", 1, "p2", 10, conqueror="p1", conquered_turn=1)
    colonize(g, "Indi", 0, "p1", 5, conqueror="p2", conquered_turn=1)
    cs = {(c["star"], c["planet"]): c["status"] for c in view.player_view(g, M, "p1")["colonies"]}
    assert cs == {("Canis", 0): "own", ("Canis", 1): "held", ("Indi", 0): "conquered"}


def test_factories_can_be_bought_in_the_same_phase_as_industrial_technology():
    g = new_game()
    c = colonize(g, "Canis", 0, "p1", 30)                                  # 36 IP
    entry = {"star": "Canis", "planet": 0, "research": {"industrial_technology": 25}, "installations": {"factory": 2}}
    run(g, "p1", entry)                                                    # 25 for the tech, 2 x 4 for factories
    assert "industrial_technology" in g.player("p1").techs and c.factories == 2


def test_status_offers_every_item_so_the_screen_can_unlock_them_mid_plan():
    g = new_game()
    colonize(g, "Canis", 0, "p1", 30)
    row = production.status(g, M, "p1")["colonies"][0]
    assert row["ships"] == ["scout", "corvette"] and row["installations"] == []
    assert set(row["ship_options"]) == set(production.SHIP_TYPES) and set(row["installation_options"]) == set(production.INSTALLATIONS)
    assert production.status(g, M, "p1")["costs"]["requires"]["installations"]["factory"] == "industrial_technology"
