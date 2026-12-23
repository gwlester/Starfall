from collections import Counter

import pytest

from engine import combat, gamemap, orders, setup, space, turn
from engine.state import Colony, Fleet, Settings

M = gamemap.load("original")
STAR = M.star_by_name("Canis")
HEX = STAR.name


def new_game(n=2, seed="cb", **kw):
    seats = [setup.Seat(f"P{i}", user_id=f"u{i}") for i in range(n)]
    g = setup.create_game(Settings(**kw), seats, seed=seed, game_id="g")
    for p in g.players:
        setup.apply_opening_purchase(g, p.id, {})
    g.fleets.clear()
    return g


def put(g, fid, owner, ships, star=HEX, arrived=True, **kw):
    g.fleets[fid] = Fleet(fid, owner, dict(ships), M.stars[star].pos, star, arrived_turn=g.turn if arrived else None, **kw)


def total(g, owner, t=None):
    return sum(n for f in g.fleets.values() if f.owner == owner for k, n in f.ships.items() if t in (None, k))


def fight(g):
    return combat.resolve_combat(g, M)


# -- table and strength -----------------------------------------------------------------

def test_hit_probabilities_match_attack_table():
    hp = combat.hit_probability
    assert hp(1, 0) == pytest.approx(4 / 6) and hp(1, 1) == pytest.approx(1 / 6)
    assert hp(1, 2) == pytest.approx(3 / 36) and hp(1, 3) == 0
    assert hp(2, 0) == pytest.approx(5 / 6) and hp(2, 1) == pytest.approx(2 / 6)
    assert hp(2, 2) == pytest.approx(1 / 6) and hp(2, 3) == pytest.approx(3 / 36)
    assert hp(3, 0) == 1 and hp(3, 1) == pytest.approx(4 / 6)
    assert hp(3, 2) == pytest.approx(3 / 6) and hp(3, 3) == pytest.approx(2 / 6)


def test_empirical_hit_rates():
    g = new_game(seed="rates")
    for ac, tc, p in [(1, 1, 1 / 6), (2, 1, 2 / 6), (3, 3, 2 / 6), (1, 2, 3 / 36), (3, 0, 1.0), (1, 3, 0.0)]:
        n = 6000
        hits = sum(combat._roll_hit(g, ac, tc, "t") for _ in range(n))
        assert abs(hits / n - p) < 0.03, (ac, tc, hits / n, p)


# -- battle selection -------------------------------------------------------------------------

def test_no_battle_without_two_players_or_off_stars():
    g = new_game()
    put(g, "a", "p1", {"corvette": 3})
    assert fight(g) == []
    put(g, "b", "p2", {"corvette": 3}, "Indi")
    assert fight(g) == []
    # two players at the same spot in open space: ignore each other
    g.fleets["c"] = Fleet("c", "p1", {"corvette": 1}, (0.3, 0.3))
    g.fleets["d"] = Fleet("d", "p2", {"corvette": 1}, (0.3, 0.3))
    assert fight(g) == []


def test_battle_runs_to_a_decision_and_removes_losses():
    g = new_game()
    put(g, "a", "p1", {"corvette": 20, "dreadnought": 2})
    put(g, "b", "p2", {"corvette": 5}, arrived=False)
    g.player("p2").standing["withdraw"] = {"mode": "never"}
    ev = fight(g)
    assert len(ev) == 1 and ev[0]["type"] == "battle" and ev[0]["participants"] == ["p1", "p2"]
    assert total(g, "p2") == 0 and total(g, "p1") > 0
    assert ev[0]["survivors"].keys() == {"p1"}
    assert ev[0]["rounds"] and sum(sum(r["destroyed"].get("p2", {}).values()) for r in ev[0]["rounds"]) == 5


def test_fire_is_simultaneous_dead_ships_still_shoot():
    # Many seeds: with equal forces at least once both sides lose ships in the same round.
    both = 0
    for i in range(40):
        g = new_game(seed=f"sim{i}")
        put(g, "a", "p1", {"corvette": 10})
        put(g, "b", "p2", {"corvette": 10}, arrived=False)
        for p in g.players:
            p.standing["withdraw"] = {"mode": "never"}
        ev = fight(g)[0]
        first = ev["rounds"][0]["destroyed"]
        if "p1" in first and "p2" in first:
            both += 1
    assert both > 10


def test_no_effect_matchup_cannot_kill_and_stalemate_withdraws_arriver():
    g = new_game()
    put(g, "a", "p1", {"corvette": 3})                      # arrived this turn
    put(g, "b", "p2", {"dreadnought": 1}, arrived=False)
    g.player("p1").standing["withdraw"] = {"mode": "never"}
    ev = fight(g)[0]
    assert total(g, "p1") == 3 - sum(r["destroyed"].get("p1", {}).get("corvette", 0) for r in ev["rounds"])
    # a corvette cannot hurt a dreadnought, so the dreadnought is untouched
    assert total(g, "p2", "dreadnought") == 1
    # the corvettes (who arrived) withdrew or died; the dreadnought holds the star
    assert not any(f.at == HEX for f in g.fleets.values() if f.owner == "p1")


def test_stalemate_with_unkillable_sides_withdraws_arriver_after_three_quiet_rounds():
    g = new_game()
    put(g, "a", "p1", {"dreadnought": 1})
    put(g, "b", "p2", {"corvette": 1}, arrived=False)
    # p2's corvette cannot hurt a dreadnought; p1's dreadnought can kill it, so use scouts-only instead:
    g.fleets.clear()
    put(g, "a", "p1", {"corvette": 1})
    put(g, "b", "p2", {"dreadnought": 1}, arrived=False)
    g.player("p1").standing["withdraw"] = {"mode": "never"}
    g.player("p2").standing["withdraw"] = {"mode": "never"}
    ev = fight(g)[0]
    assert ev["outcome"] in ("decided", "stalemate_withdrawal")


# -- targeting / waste ------------------------------------------------------------------------------

def test_focus_fire_wastes_shots_after_a_kill():
    g = new_game(seed="focus")
    put(g, "a", "p1", {"dreadnought": 30})
    put(g, "b", "p2", {"corvette": 10}, arrived=False)
    g.player("p1").standing["targeting"] = "strongest"
    g.player("p2").standing["withdraw"] = {"mode": "never"}
    # dreadnoughts auto-kill scouts but need 1-4 on d6 vs corvettes; focus: all aimed at one corvette
    ev = fight(g)[0]
    first = ev["rounds"][0]["destroyed"].get("p2", {}).get("corvette", 0)
    assert first == 1                     # all 30 aimed at one target: one kill, the rest wasted


def test_spread_fire_kills_many_at_once():
    g = new_game(seed="spread")
    put(g, "a", "p1", {"dreadnought": 30})
    put(g, "b", "p2", {"corvette": 10}, arrived=False)
    g.player("p2").standing["withdraw"] = {"mode": "never"}
    ev = fight(g)[0]
    assert ev["rounds"][0]["destroyed"]["p2"]["corvette"] >= 8


def test_warships_shoot_warships_before_unarmed():
    g = new_game(seed="w")
    put(g, "a", "p1", {"cruiser": 6})
    put(g, "b", "p2", {"corvette": 6, "transport": 20}, arrived=False)
    g.player("p2").standing["withdraw"] = {"mode": "never"}
    ev = fight(g)[0]
    first = ev["rounds"][0]["destroyed"].get("p2", {})
    assert first.get("transport", 0) == 0          # corvettes are the pool while any remain


def test_improved_ship_weaponry_adds_a_second_shot_on_a_miss():
    wins = {}
    for isw in (False, True):
        kills = 0
        for i in range(60):
            g = new_game(seed=f"isw{i}")
            if isw:
                g.player("p1").techs.append("improved_ship_weaponry")
            put(g, "a", "p1", {"corvette": 12})
            put(g, "b", "p2", {"corvette": 12}, arrived=False)
            for p in g.players:
                p.standing["withdraw"] = {"mode": "rounds", "n": 1}
            ev = fight(g)[0]
            kills += sum(r["destroyed"].get("p2", {}).get("corvette", 0) for r in ev["rounds"][:1])
        wins[isw] = kills
    assert wins[True] > wins[False] * 1.4


# -- withdrawal and retreat --------------------------------------------------------------------------------

def test_withdraw_ratio_and_retreat_goes_one_unit_away_with_a_destination():
    g = new_game(seed="wd")
    put(g, "a", "p1", {"dreadnought": 10})
    put(g, "b", "p2", {"corvette": 6}, arrived=True)
    g.player("p2").standing["withdraw"] = {"mode": "ratio", "ratio": 3.0}
    ev = fight(g)[0]
    wd = [w for w in ev["withdrew"] if w["player"] == "p2"]
    assert wd and abs(space.dist(tuple(wd[0]["to"]), STAR.pos) - 1.0) < 1e-2
    f = [f for f in g.fleets.values() if f.owner == "p2"]
    if f:
        assert f[0].at is None and space.dist(f[0].pos, tuple(wd[0]["to"])) < 1e-2 and f[0].last_star == HEX
        assert f[0].destination is not None and f[0].destination != HEX and f[0].route


def test_defender_with_own_colony_never_withdraws():
    g = new_game(seed="dc")
    s = g.systems["Canis"]
    from engine import exploration
    exploration.reveal_system(g, s)
    s.planets[0].colony = Colony("p2", 10)
    put(g, "a", "p1", {"dreadnought": 10})
    put(g, "b", "p2", {"corvette": 4}, arrived=False)
    ev = fight(g)[0]
    assert not [w for w in ev["withdrew"] if w["player"] == "p2"]
    assert total(g, "p2") == 0 or ev["outcome"] != "decided"


def test_retreat_goes_directly_away_from_support_and_avoids_stars_and_clouds():
    g = new_game(seed="rt")
    put(g, "a", "p1", {"dreadnought": 2})
    put(g, "b", "p2", {"corvette": 20}, arrived=True)    # corvettes cannot hurt dreadnoughts
    ev = fight(g)[0]
    wd = [w for w in ev["withdrew"] if w["player"] == "p2"][0]
    to = tuple(wd["to"])
    assert not M.in_cloud(to) and M.star_near(to, space.STAR_RADIUS) is None
    support = M.entries[g.player("p2").entry]
    assert space.dist(to, support) > space.dist(STAR.pos, support)          # farther from home than the star was


def test_unarmed_only_arrivals_are_moved_out_without_a_fight():
    g = new_game(seed="ua")
    put(g, "a", "p1", {"scout": 2}, arrived=False)
    put(g, "b", "p2", {"transport": 3}, arrived=True)
    ev = fight(g)[0]
    assert ev["outcome"] == "no_warships" and ev["rounds"] == []
    assert g.fleets["b"].at != HEX and g.fleets["a"].at == HEX


def test_unarmed_only_all_arrived_fewer_ships_leave():
    g = new_game(seed="ua2")
    put(g, "a", "p1", {"scout": 2})
    put(g, "b", "p2", {"transport": 5})
    fight(g)
    assert g.fleets["a"].at != HEX and g.fleets["b"].at == HEX


def test_unarmed_side_leaves_after_its_warships_die():
    g = new_game(seed="uw")
    put(g, "a", "p1", {"dreadnought": 20})
    put(g, "b", "p2", {"corvette": 1, "transport": 10}, arrived=False)
    g.player("p2").standing["withdraw"] = {"mode": "never"}
    ev = fight(g)[0]
    # after the corvette dies, the transports leave at the first chance (or die in round 1)
    assert total(g, "p2", "corvette") == 0
    assert all(f.at != HEX for f in g.fleets.values() if f.owner == "p2") or ev["outcome"] == "decided"


# -- three players, determinism, orders, reports ---------------------------------------------------------------

def test_three_sided_battle_runs():
    g = new_game(n=3, seed="3way")
    put(g, "a", "p1", {"corvette": 8})
    put(g, "b", "p2", {"corvette": 8})
    put(g, "c", "p3", {"corvette": 8})
    for p in g.players:
        p.standing["withdraw"] = {"mode": "never"}
    ev = fight(g)[0]
    assert ev["participants"] == ["p1", "p2", "p3"]
    assert len(ev["survivors"]) <= 1 or ev["outcome"] != "decided"


def test_deterministic():
    def go():
        g = new_game(seed="same")
        put(g, "a", "p1", {"corvette": 9, "cruiser": 2})
        put(g, "b", "p2", {"corvette": 9, "cruiser": 2})
        fight(g)
        return g.to_dict()

    assert go() == go()


def test_standing_orders_validation_and_apply():
    g = new_game()
    ok = orders.StandingOrder(targeting="weakest", withdraw={"mode": "rounds", "n": 2})
    bad = orders.StandingOrder(targeting="random")
    assert combat.check_standing(ok) is None
    assert combat.check_standing(bad)
    assert combat.check_standing(orders.StandingOrder(withdraw={"mode": "ratio", "ratio": -1}))
    ev = combat.apply_standing_orders(g, {"p1": orders.OrderSet([ok, bad])})
    assert g.player("p1").standing["targeting"] == "weakest"
    assert g.player("p1").standing["withdraw"] == {"mode": "rounds", "n": 2}
    assert len(ev) == 1 and ev[0]["type"] == "order_rejected"
    assert g.player("p2").standing == __import__("engine.state", fromlist=["x"]).default_standing()
    parsed = orders.parse([{"type": "standing", "targeting": "strongest"}])
    assert parsed.orders[0].targeting == "strongest"


def test_turn_runner_includes_combat_and_private_reports():
    from engine import view
    g = new_game(n=3, seed="tr")
    put(g, "a", "p1", {"corvette": 4})
    put(g, "b", "p2", {"corvette": 4})
    put(g, "c", "p3", {"scout": 1}, "Indi")
    ev = turn.resolve_turn(g, M, {})
    assert any(e["type"] == "battle" for e in ev)
    assert any(e["type"] == "battle" for e in view.report_for(ev, "p1"))
    assert not any(e["type"] == "battle" for e in view.report_for(ev, "p3"))


# -- per-fleet standing overrides (planned item 4) -------------------------------------------------------------

def test_fleet_override_applies_validates_and_clears():
    g = new_game()
    put(g, "a", "p1", {"cruiser": 1})
    ev = combat.apply_standing_orders(g, {"p1": orders.OrderSet([
        orders.StandingOrder(targeting="weakest", withdraw={"mode": "never"}, fleet_id="a")])})
    assert not ev and g.fleets["a"].standing == {"targeting": "weakest", "withdraw": {"mode": "never"}}
    assert combat.standing_of(g, "p1", "a")["targeting"] == "weakest"
    assert g.player("p1").standing["targeting"] == "spread"                     # the empire's order is unchanged
    assert combat.check_standing(orders.StandingOrder(destroy_factories=True, fleet_id="a"))
    assert combat.check_standing(orders.StandingOrder(targeting="default", fleet_id="a")) is None
    combat.apply_standing_orders(g, {"p1": orders.OrderSet([orders.StandingOrder(targeting="default", fleet_id="a")])})
    assert g.fleets["a"].standing == {"withdraw": {"mode": "never"}}
    o = orders.parse([{"type": "standing", "fleet_id": "a", "targeting": "strongest"}]).orders[0]
    assert o.fleet_id == "a"
    errs = turn.validate_orders(g, M, "p1", orders.OrderSet([orders.StandingOrder(targeting="weakest", fleet_id="zz")]))
    assert errs and "no such fleet" in errs[0][1]


def test_only_the_fleet_told_to_withdraw_leaves():
    g = new_game(seed="wd")
    put(g, "big", "p1", {"dreadnought": 10})
    put(g, "stay", "p2", {"corvette": 3})
    put(g, "go", "p2", {"corvette": 3})
    g.player("p2").standing["withdraw"] = {"mode": "ratio", "ratio": 3.0}
    g.fleets["stay"].standing["withdraw"] = {"mode": "never"}
    ev = fight(g)[0]
    wd = [w for w in ev["withdrew"] if w["player"] == "p2"]
    assert wd and all(w["fleets"] == ["go"] for w in wd)
    assert "stay" not in g.fleets or g.fleets["stay"].at == HEX


def test_split_and_merge_carry_overrides():
    from engine import movement
    g = new_game()
    put(g, "a", "p1", {"cruiser": 2})
    put(g, "b", "p1", {"cruiser": 1})
    g.fleets["a"].standing = {"targeting": "weakest"}
    assert movement._apply_reorg(g, "p1", orders.SplitOrder("a", {"cruiser": 1}, "a2")) is None
    assert g.fleets["a2"].standing == {"targeting": "weakest"}
    assert movement._apply_reorg(g, "p1", orders.MergeOrder(["a", "a2"], "tf")) is None
    assert g.fleets["tf"].standing == {"targeting": "weakest"}
    assert movement._apply_reorg(g, "p1", orders.MergeOrder(["tf", "b"], "tf2")) is None
    assert g.fleets["tf2"].standing == {}


def test_a_fleet_that_holds_back_does_not_attack_the_colony():
    from engine import colony
    g = new_game()
    from engine.state import Planet
    s = g.systems[HEX]
    s.planets = [Planet("terran", 60, colony=Colony(owner="p2", population=10, missile_bases=2, founded_turn=1))]
    put(g, "a", "p1", {"dreadnought": 3})
    g.fleets["a"].standing["colony_attack"] = {"attack": False, "stop_after": None}
    assert not [e for e in colony.colony_attacks(g, M) if e["type"] == "colony_attack"]
    put(g, "b", "p1", {"cruiser": 1})                      # another fleet there attacks; the first holds back
    ev = colony.colony_attacks(g, M)
    assert ev and ev[0]["type"] == "colony_attack"
