import pytest

from engine import colony, exploration, gamemap, orders, setup, turn, view
from engine.state import Colony, Fleet, Settings

M = gamemap.load("original")
STAR = M.star_by_name("Canis")
HEX = STAR.name


def new_game(n=2, seed="co", **kw):
    seats = [setup.Seat(f"P{i}", user_id=f"u{i}") for i in range(n)]
    g = setup.create_game(Settings(**kw), seats, seed=seed, game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    g.fleets.clear()
    return g


def system_with(g, planets, star="Canis", explored=("p1", "p2")):
    s = g.systems[star]
    from engine.state import Planet
    s.planets = [Planet(*p) for p in planets]
    s.explored_by = list(explored)
    return s


def put(g, fid, owner, ships, star=HEX, arrived=False):
    g.fleets[fid] = Fleet(fid, owner, dict(ships), M.stars[star].pos, star, arrived_turn=g.turn if arrived else None)


def os_(*o):
    return orders.OrderSet(list(o))


def deb(fid, count, planet=None, want=None):
    return orders.DebarkOrder(fid, count, planet, want)


# -- debarking ----------------------------------------------------------------------------

def test_debark_starts_a_colony_and_consumes_transports():
    g = new_game()
    s = system_with(g, [("terran", 60, False), ("barren", 10, False)])
    put(g, "t", "p1", {"transport": 10, "scout": 1})
    ev = colony.debark(g, M, {"p1": os_(deb("t", 7, planet=0))})
    assert ev[0]["type"] == "debarked" and ev[0]["new_colony"] and ev[0]["population"] == 7
    assert s.planets[0].colony.owner == "p1" and s.planets[0].colony.population == 7
    assert g.fleets["t"].ships == {"transport": 3, "scout": 1}


def test_debark_onto_own_colony_adds_population_and_empties_fleet():
    g = new_game()
    s = system_with(g, [("terran", 60, False)])
    s.planets[0].colony = Colony("p1", 10)
    put(g, "t", "p1", {"transport": 5})
    colony.debark(g, M, {"p1": os_(deb("t", 5, planet=0))})
    assert s.planets[0].colony.population == 15 and "t" not in g.fleets


def test_debark_cannot_land_on_enemy_colony_or_unknown_planets():
    g = new_game()
    s = system_with(g, [("terran", 60, False)], explored=("p2",))
    put(g, "t", "p1", {"transport": 5})
    ev = colony.debark(g, M, {"p1": os_(deb("t", 5, planet=0))})
    assert ev[0]["type"] == "debark_failed" and "not known" in ev[0]["reason"]
    s.explored_by.append("p1")
    s.planets[0].colony = Colony("p2", 3)
    ev = colony.debark(g, M, {"p1": os_(deb("t", 5, planet=0))})
    assert ev[0]["type"] == "debark_failed" and s.planets[0].colony.owner == "p2"
    assert g.fleets["t"].ships == {"transport": 5}


def test_barren_needs_cet_transports():
    g = new_game()
    s = system_with(g, [("barren", 20, False)])
    put(g, "t", "p1", {"transport": 5})
    assert colony.debark(g, M, {"p1": os_(deb("t", 5, planet=0))})[0]["type"] == "debark_failed"
    put(g, "c", "p1", {"transport": 4, "transport_cet": 3})
    ev = colony.debark(g, M, {"p1": os_(deb("c", 9, planet=0))})
    assert ev[0]["count"] == 3 and s.planets[0].colony.population == 3
    assert g.fleets["c"].ships == {"transport": 4}


def test_want_picks_best_matching_planet_after_exploration():
    g = new_game()
    s = system_with(g, [("minimal_terran", 40, False), ("sub_terran", 40, False), ("terran", 40, False),
                        ("terran", 60, False)])
    put(g, "t", "p1", {"transport": 30})
    ev = colony.debark(g, M, {"p1": os_(deb("t", 5, want="terran"))})
    assert ev[0]["planet"] == 3                              # biggest terran
    ev = colony.debark(g, M, {"p1": os_(deb("t", 5, want="sub_terran"))})
    assert ev[0]["planet"] == 3                              # same planet: it is ours, still the best
    s.planets[3].colony.owner = "p2"                         # now taken by someone else
    ev = colony.debark(g, M, {"p1": os_(deb("t", 5, want="sub_terran"))})
    assert ev[0]["planet"] == 2
    s.planets[2].colony = Colony("p2", 1)
    ev = colony.debark(g, M, {"p1": os_(deb("t", 5, want="terran"))})
    assert ev[0]["type"] == "debark_failed"
    ev = colony.debark(g, M, {"p1": os_(deb("t", 5, want="any"))})
    assert ev[0]["planet"] == 1 or ev[0]["planet"] == 0


def test_debark_order_validation():
    g = new_game()
    put(g, "t", "p1", {"transport": 5})
    assert colony.check_debark(g, "p1", deb("t", 2, planet=0)) is None
    assert colony.check_debark(g, "p1", deb("t", 0, planet=0))
    assert colony.check_debark(g, "p1", deb("t", 2))
    assert colony.check_debark(g, "p1", deb("t", 2, planet=0, want="any"))
    assert colony.check_debark(g, "p1", deb("t", 2, want="best"))
    assert colony.check_debark(g, "p2", deb("t", 2, planet=0))
    assert orders.parse([{"type": "debark", "fleet_id": "t", "count": 3, "want": "terran"}]).orders[0].want == "terran"


# -- colony attacks ----------------------------------------------------------------------------

def attack_setup(g, *, bases=0, adv=0, shield=False, pop=20, factories=5, owner="p2"):
    s = system_with(g, [("terran", 60, False)])
    s.planets[0].colony = Colony(owner, pop, factories=factories, missile_bases=bases, adv_missile_bases=adv, shield=shield)
    return s


def test_undefended_colony_falls_at_once():
    g = new_game()
    s = attack_setup(g)
    put(g, "a", "p1", {"corvette": 1})
    ev = colony.colony_attacks(g, M)
    assert ev[0]["outcome"] == "conquered" and s.planets[0].colony.conqueror == "p1"
    assert s.planets[0].colony.owner == "p2"


def test_no_attack_without_warships_or_when_shielded_or_standing_off():
    g = new_game()
    s = attack_setup(g)
    put(g, "a", "p1", {"scout": 3})
    assert colony.colony_attacks(g, M) == []
    g.fleets.clear()
    put(g, "a", "p1", {"dreadnought": 5})
    s.planets[0].colony.shield = True
    assert colony.colony_attacks(g, M)[0]["outcome"] == "shielded" and s.planets[0].colony.conqueror is None
    s.planets[0].colony.shield = False
    g.player("p1").standing["colony_attack"]["attack"] = False
    assert colony.colony_attacks(g, M) == []
    assert s.planets[0].colony.conqueror is None


def test_attack_needs_to_be_the_only_player_with_ships_in_the_hex():
    g = new_game()
    attack_setup(g)
    put(g, "a", "p1", {"dreadnought": 5})
    put(g, "d", "p2", {"scout": 1})
    assert colony.colony_attacks(g, M) == []


def test_bases_are_destroyed_then_colony_conquered():
    g = new_game(seed="cbase")
    s = attack_setup(g, bases=3, adv=1)
    put(g, "a", "p1", {"dreadnought": 8})
    ev = colony.colony_attacks(g, M)[0]
    assert ev["outcome"] == "conquered" and ev["rounds"]
    c = s.planets[0].colony
    assert c.missile_bases == 0 and c.adv_missile_bases == 0 and c.conqueror == "p1"
    assert sum(r["bases_lost"].get("missile_base", 0) for r in ev["rounds"]) == 3


def test_attackers_can_be_wiped_out_and_colony_holds():
    g = new_game(seed="chold")
    s = attack_setup(g, bases=0, adv=12)
    put(g, "a", "p1", {"corvette": 1})
    ev = colony.colony_attacks(g, M)[0]
    assert ev["outcome"] in ("repelled", "called_off") or "a" not in g.fleets
    assert s.planets[0].colony.conqueror is None
    assert s.planets[0].colony.adv_missile_bases >= 11 or "a" not in g.fleets


def test_stop_after_n_rounds_calls_off_the_attack():
    g = new_game(seed="stop")
    s = attack_setup(g, bases=30)
    put(g, "a", "p1", {"dreadnought": 3})
    g.player("p1").standing["colony_attack"] = {"attack": True, "stop_after": 1}
    ev = colony.colony_attacks(g, M)[0]
    assert ev["outcome"] == "called_off" and len(ev["rounds"]) == 1
    assert s.planets[0].colony.conqueror is None


def test_defender_destroys_factories_once_half_the_bases_are_gone():
    # The option is taken at the end of a round in which the colony is still standing.
    found = False
    for i in range(30):
        g = new_game(seed=f"fact{i}")
        s = attack_setup(g, bases=10, factories=9)
        g.player("p2").standing["destroy_factories"] = True
        put(g, "a", "p1", {"dreadnought": 5})
        ev = colony.colony_attacks(g, M)[0]
        lost_after_round_1 = sum(ev["rounds"][0]["bases_lost"].values()) if ev["rounds"] else 0
        if len(ev["rounds"]) >= 2 and 10 - lost_after_round_1 <= 5:
            assert s.planets[0].colony.factories == 0
            found = True
            break
    assert found
    # and the default is to leave them alone
    g = new_game(seed="fact-default")
    s = attack_setup(g, bases=10, factories=9)
    put(g, "a", "p1", {"dreadnought": 5})
    colony.colony_attacks(g, M)
    assert s.planets[0].colony.factories == 9


def test_multiple_colonies_attacked_largest_population_first():
    g = new_game(seed="multi")
    s = system_with(g, [("terran", 60, False), ("terran", 60, False)])
    s.planets[0].colony = Colony("p2", 5)
    s.planets[1].colony = Colony("p2", 30)
    put(g, "a", "p1", {"corvette": 2})
    ev = colony.colony_attacks(g, M)
    assert [e["planet"] for e in ev] == [1, 0]


# -- end of turn --------------------------------------------------------------------------------------

def test_end_of_turn_caps_population_and_removes_abandoned():
    g = new_game()
    s = system_with(g, [("terran", 20, False), ("terran", 20, False)])
    s.planets[0].colony = Colony("p1", 35)
    s.planets[1].colony = Colony("p1", 0, factories=4)
    ev = colony.end_of_turn(g, M)
    assert s.planets[0].colony.population == 20
    assert s.planets[1].colony is None
    assert {e["type"] for e in ev} == {"overpopulation", "colony_abandoned"}


def test_conquest_reverts_when_the_conqueror_leaves():
    g = new_game()
    s = attack_setup(g)
    s.planets[0].colony.conqueror = "p1"
    put(g, "a", "p1", {"corvette": 1})
    assert colony.end_of_turn(g, M) == []
    g.fleets.clear()
    ev = colony.end_of_turn(g, M)
    assert ev[0]["type"] == "colony_reverted" and s.planets[0].colony.conqueror is None


def test_third_player_takes_over_a_conquered_colony():
    g = new_game(n=3)
    s = attack_setup(g)
    s.planets[0].colony.conqueror = "p1"
    put(g, "x", "p3", {"corvette": 1})
    ev = colony.end_of_turn(g, M)
    assert ev[0]["type"] == "colony_conquered" and s.planets[0].colony.conqueror == "p3"
    assert s.planets[0].colony.conquered_turn == g.turn


def test_besieged_flag():
    g = new_game()
    s = attack_setup(g)
    assert not colony.is_besieged(g, s, s.planets[0])
    put(g, "a", "p1", {"corvette": 1})
    assert colony.is_besieged(g, s, s.planets[0])
    s.planets[0].colony.conqueror = "p1"
    assert not colony.is_besieged(g, s, s.planets[0])


# -- full turn ------------------------------------------------------------------------------------------

def test_turn_runner_conquers_then_lands_colonists_and_reports_privately():
    g = new_game(n=3, seed="full")
    s = system_with(g, [("terran", 60, False), ("terran", 40, False)], explored=("p1", "p2", "p3"))
    s.planets[0].colony = Colony("p2", 10)
    put(g, "w", "p1", {"corvette": 2})
    put(g, "t", "p1", {"transport": 6})
    ev = turn.resolve_turn(g, M, {"p1": os_(deb("t", 6, planet=1))})
    types = [e["type"] for e in ev]
    assert "colony_attack" in types and "debarked" in types
    assert s.planets[1].colony.owner == "p1" and s.planets[1].colony.population == 6
    assert s.planets[0].colony.conqueror == "p1"
    assert any(e["type"] == "colony_attack" for e in view.report_for(ev, "p2"))
    assert not any(e["type"] in ("colony_attack", "debarked") for e in view.report_for(ev, "p3"))


def test_players_view_shows_me_and_hides_players_not_met():
    g = new_game()
    v = view.player_view(g, M, "p1")
    me, other = v["players"]
    assert me["me"] and me["race"] in ("beavers", "bwbach", "alp", "badgers") and me["side_name"] != "Unknown 1"
    assert not other["met"] and other["side_name"] == "Unknown 1" and other["color"] == "#8a8f99" and other["race"] is None


# -- ravaging (rule 4.4.10) ----------------------------------------------------------------------

def held(g, pop=20, factories=4):
    s = system_with(g, [("terran", 60, False)])
    s.planets[0].colony = Colony(owner="p2", population=pop, factories=factories, conqueror="p1", conquered_turn=1)
    return s.planets[0]


def rav(n, planet=0, star=HEX):
    return orders.RavageOrder(star, planet, n)


def test_ravage_kills_up_to_the_warship_limit():
    g = new_game()
    pl = held(g)
    put(g, "w", "p1", {"corvette": 2, "cruiser": 1, "scout": 3})          # 2*1 + 1*3 = 5 million a turn; scouts do nothing
    ev = colony.ravage(g, {"p1": os_(rav(9))})
    assert ev[0]["type"] == "ravaged" and ev[0]["killed"] == 5 and ev[0]["asked"] == 9
    assert pl.colony.population == 15 and set(ev[0]["participants"]) == {"p1", "p2"}


def test_ravage_orders_at_one_star_share_the_limit_and_dreadnoughts_kill_five():
    g = new_game()
    s = system_with(g, [("terran", 60, False), ("sub_terran", 40, False)])
    for i in (0, 1):
        s.planets[i].colony = Colony(owner="p2", population=20, conqueror="p1", conquered_turn=1)
    put(g, "w", "p1", {"dreadnought": 1, "corvette": 1})                  # 6 a turn
    ev = colony.ravage(g, {"p1": os_(rav(4, 0), rav(4, 1))})
    assert [e["killed"] for e in ev] == [4, 2]


def test_ravage_to_zero_abandons_the_colony():
    g = new_game()
    pl = held(g, pop=3)
    put(g, "w", "p1", {"cruiser": 2})
    ev = colony.ravage(g, {"p1": os_(rav(10))})
    assert ev[0]["killed"] == 3 and pl.colony is None and ev[1]["type"] == "colony_abandoned"


def test_ravage_needs_a_held_colony_and_warships():
    g = new_game()
    pl = held(g)
    pl.colony.conqueror = None                                              # not (or no longer) conquered
    put(g, "w", "p1", {"corvette": 2})
    ev = colony.ravage(g, {"p1": os_(rav(2))})
    assert ev[0]["type"] == "ravage_failed" and pl.colony.population == 20
    pl.colony.conqueror = "p1"
    g.fleets.clear()
    put(g, "s", "p1", {"scout": 2})
    assert colony.ravage(g, {"p1": os_(rav(2))})[0]["type"] == "ravage_failed"


def test_ravage_checks_at_submission():
    g = new_game()
    held(g)
    assert colony.check_ravage(g, "p1", rav(0))
    assert colony.check_ravage(g, "p1", rav(2, planet=3))
    assert colony.check_ravage(g, "p2", rav(2)) == "that colony is held by someone else"
    assert colony.check_ravage(g, "p1", rav(2)) is None
    g.systems[HEX].planets[0].colony.conqueror = None
    assert colony.check_ravage(g, "p1", rav(2)) is None                     # may be conquered later this turn
    g.systems[HEX].planets[0].colony.owner = "p1"
    assert colony.check_ravage(g, "p1", rav(2)) == "you cannot ravage your own colony"


def test_ravage_runs_in_resolve_turn_and_shows_in_both_reports():
    g = new_game()
    pl = held(g)
    put(g, "w", "p1", {"corvette": 3})
    os1 = orders.parse([{"type": "ravage", "star": HEX, "planet": 0, "count": 2}])
    assert turn.validate_orders(g, M, "p1", os1) == []
    ev = turn.resolve_turn(g, M, {"p1": os1})
    assert pl.colony.population == 18
    for pid in ("p1", "p2"):
        assert any(e["type"] == "ravaged" for e in view.report_for(ev, pid))


def test_landing_order_may_name_a_fleet_split_off_in_the_same_orders():
    g = new_game()
    system_with(g, [("terran", 60, False)])
    put(g, "t", "p1", {"transport": 10, "corvette": 1})
    os1 = os_(orders.SplitOrder("t", {"transport": 4}, "t2"), deb("t2", 4, planet=0))
    assert turn.validate_orders(g, M, "p1", os1) == []


# -- conqueror destroys factories (rule 4.4.10) ---------------------------------------------------------------------

def test_conqueror_destroys_factories_up_to_all():
    g = new_game()
    pl = held(g, factories=4)
    ev = colony.destroy_factories(g, {"p1": os_(orders.DestroyFactoriesOrder(HEX, 0, 9))})
    assert ev[0]["type"] == "factories_destroyed" and ev[0]["destroyed"] == 4 and pl.colony.factories == 0
    assert set(ev[0]["participants"]) == {"p1", "p2"}


def test_destroy_factories_needs_a_held_colony():
    g = new_game()
    pl = held(g)
    o = orders.DestroyFactoriesOrder(HEX, 0, 2)
    assert colony.check_destroy_factories(g, "p2", o)            # the owner cannot (that is the standing order)
    assert colony.check_destroy_factories(g, "p1", orders.DestroyFactoriesOrder(HEX, 0, 0))
    assert colony.check_destroy_factories(g, "p1", o) is None
    ev = colony.destroy_factories(g, {"p2": os_(o)})
    assert ev[0]["type"] == "factories_failed" and pl.colony.factories == 4


def test_destroy_factories_round_trips_and_reports_to_both():
    from app.play import order_to_dict
    o = orders.parse([order_to_dict(orders.DestroyFactoriesOrder(HEX, 0, 2))]).orders[0]
    assert o == orders.DestroyFactoriesOrder(HEX, 0, 2)
    e = {"type": "factories_destroyed", "participants": ["p1", "p2"], "by": "p1", "owner": "p2", "star": HEX,
         "planet": 0, "destroyed": 2, "asked": 2, "factories": 2}
    assert view.report_for([e], "p2") and view.report_for([e], "p1")
