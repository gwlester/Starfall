import pytest

from engine import colony, exploration, gamemap, hexgrid, orders, setup, turn, view
from engine.state import Colony, Fleet, Settings

L = hexgrid.label
M = gamemap.load("original")
STAR = M.star_by_name("Canis")
HEX = L(STAR.hex)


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


def put(g, fid, owner, ships, hex_label=HEX, arrived=False):
    g.fleets[fid] = Fleet(fid, owner, dict(ships), hex_label, arrived_turn=g.turn if arrived else None)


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


def test_players_view_shows_sides():
    g = new_game()
    v = view.player_view(g, M, "p1")
    assert v["players"][0]["side"] == "beavers" and v["players"][1]["side"] == "alp"   # entries 1 and 3
    assert v["players"][0]["color"] == "#a0693a"
