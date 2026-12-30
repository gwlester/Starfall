"""Patrol boats, gunboats and monitors, and the carriers that take patrol boats along (rule "carriers")."""
import pytest
from starfall import translate as tr
from starfall.blocks import barrage, boats, cloak, explore, fog, interdict, produce, travel
from starfall.plugin import PLUGIN
from test_passages import E, far_apart, game as plain, put, settle, step


def game(rules=("carriers",), n=7):
    g = plain(n, rules)
    g.groups.clear()
    return g


def go(g, orders, sid="p1"):
    c = step(g, "ask")
    bad = travel.apply_orders(c, sid, orders)
    return c, [why for _, why in bad]


def split(g, i, units, new="n1"):
    return go(g, [{"do": "split", "group": i, "units": units, "new_id": new}])


def fight(g, site):
    c = step(g, "battle_barrage")
    c.events = []
    barrage.battle(c, site)
    return c.events


# ---- who can build what ----
@pytest.mark.parametrize("rules", [(), ("expanded_technology",)])
def test_boats_come_with_the_warship_of_their_class(rules):
    g = game(rules)
    p = settle(g, far_apart(g)[0], "p1", factories=0)
    me, c = g.seat("p1"), step(g, "produce")

    def can(unit):
        return c.pack.units[unit].get("requires") in (None, *me.mods) and not produce.check_orders(c, "p1", [{"do": "produce", "sites": [{"site": p.parent, "part": p.index, "units": {unit: 1}}]}])
    free = not rules
    assert (can("patrol_boat"), can("gunboat"), can("monitor")) == (free, False, False)
    me.mods += ["corvette_tech"] * bool(rules) + ["cruiser_tech"]
    assert (can("patrol_boat"), can("gunboat"), can("monitor")) == (True, True, False)
    me.mods.append("dreadnought_tech")
    assert can("monitor")


def test_prices_and_room():
    u, d = E.pack.units, E.pack.rules["carriers"]["changes"]
    assert [u[t]["cost"] for t in ("patrol_boat", "gunboat", "monitor")] == [4, 10, 20]
    assert [(u[f"carrier_{i}"]["cost"], u[f"carrier_{i}"]["class"]) for i in (1, 2, 3, 4)] == [(12, 2), (24, 3), (36, 4), (48, 5)]
    assert boats.data(step(game(), "ask"))["holds"] == {"carrier_1": 10, "carrier_2": 20, "carrier_3": 30, "carrier_4": 40} and d
    assert not boats.data(step(game(()), "ask"))


# ---- on the way ----
@pytest.mark.parametrize("units,ok", [
    ({"patrol_boat": 1}, False), ({"carrier_1": 1, "patrol_boat": 10}, True), ({"carrier_1": 1, "patrol_boat": 11}, False), ({"carrier_1": 1, "carrier_4": 1, "patrol_boat": 50}, True),
    ({"carrier_2": 1, "gunboat": 1}, False), ({"carrier_4": 1, "monitor": 1}, False), ({"carrier_3": 1}, True), ({"cruiser": 3, "patrol_boat": 1}, False)])
def test_only_what_fits_aboard_leaves(units, ok):
    g = game()
    a, b = far_apart(g)
    put(g, "f1", "p1", units, a)
    near = min((s for s in g.top_sites() if s.id != a), key=lambda s: sum((x - y) ** 2 for x, y in zip(s.pos, g.sites[a].pos)))
    settle(g, a, "p1"), settle(g, near.id, "p1")
    _, bad = go(g, [{"do": "move", "group": "f1", "to": near.id}])
    assert (not bad) == ok, bad
    if not ok:
        assert ("split" in bad[0])


def test_guards_are_left_and_picked_up_but_only_at_a_star():
    g = game()
    a, _ = far_apart(g)
    put(g, "f1", "p1", {"carrier_1": 1, "patrol_boat": 9}, a)
    c, bad = split(g, "f1", {"patrol_boat": 4})
    assert not bad and g.groups["f1"].units == {"carrier_1": 1, "patrol_boat": 5}
    left = next(x for x in g.groups.values() if x.id != "f1")
    assert left.units == {"patrol_boat": 4}
    _, bad = go(g, [{"do": "merge", "groups": ["f1", left.id], "new_id": "n2"}])
    assert not bad and [x.units for x in g.groups.values()] == [{"carrier_1": 1, "patrol_boat": 9}]
    g = game()
    put(g, "f1", "p1", {"carrier_1": 1, "patrol_boat": 9}, (g.sites[a].pos[0] + 0.3, g.sites[a].pos[1]))
    _, bad = split(g, "f1", {"patrol_boat": 4})
    assert bad and g.groups["f1"].units == {"carrier_1": 1, "patrol_boat": 9}


# ---- what others see ----
def test_a_carrier_looks_like_a_dreadnought_until_it_has_launched():
    g = game()
    a, _ = far_apart(g)
    x = put(g, "f1", "p1", {"carrier_1": 1, "patrol_boat": 9, "corvette": 1}, a)
    settle(g, a, "p2")
    c = step(g, "ask")

    def seen():
        return next(y.units for y in fog.known_game(c, "p2").groups.values() if y.owner == "p1")
    assert seen() == {"dreadnought": 1, "corvette": 1}
    x.units["patrol_boat"] = 12                            # two do not fit aboard
    assert seen() == {"dreadnought": 1, "corvette": 1, "patrol_boat": 2}
    assert fog.known_game(c, "p1").groups["f1"].units == x.units
    boats.launch(c, [x])
    g.round += 1
    assert seen() == x.units
    g.round += 1
    assert seen() == {"dreadnought": 1, "corvette": 1, "patrol_boat": 2}


def test_a_deep_scan_sees_through_it():
    g = game(("carriers", "cloaking"))
    a, _ = far_apart(g)
    x = put(g, "f1", "p1", {"carrier_2": 1, "patrol_boat": 5}, a)
    settle(g, a, "p2")
    c = step(g, "ask")
    assert cloak.look(c, "p2", x)["units"] == {"dreadnought": 1}
    g.seat("p2").mods.append("deep_scan")
    assert cloak.look(c, "p2", x)["units"] == {"carrier_2": 1, "patrol_boat": 5}


# ---- fighting ----
def test_a_carrier_harms_nobody_and_corvettes_cannot_harm_a_big_one():
    g = game()
    a, _ = far_apart(g)
    put(g, "f1", "p1", {"carrier_3": 1}, a)
    put(g, "f2", "p2", {"corvette": 5}, a)
    c = step(g, "ask")
    assert not barrage.armed_at(c, a, "p1") and not any(u.armed for u in barrage.units_at(c, a, "p1"))
    fight(g, a)
    assert g.groups["f2"].units == {"corvette": 5} and any(x.count("carrier_3") for x in g.groups.values())


def test_boats_launch_and_fight_and_a_lost_carrier_strands_them():
    won = 0
    for n in range(1, 9):
        g = game(n=n)
        a, b = far_apart(g)
        x = put(g, "f1", "p1", {"carrier_1": 1, "patrol_boat": 10}, a)
        put(g, "f2", "p2", {"corvette": 1}, a)
        ev = fight(g, a)
        assert next(e for e in ev if e["type"] == "battle")
        won += not any(y.owner == "p2" and y.site == a for y in g.groups.values())
        assert x.id not in g.groups or not x.count("carrier_1") or x.flags["launched"] == g.round
    assert won >= 7                                        # ten boats against one corvette
    g = game()
    a, b = far_apart(g)
    put(g, "f1", "p1", {"patrol_boat": 5}, a)
    assert go(g, [{"do": "move", "group": "f1", "to": b}])[1]


def test_the_boats_screen_their_carrier():
    for n in range(1, 13):
        g = game(n=n)
        a, _ = far_apart(g)
        for s in ("p1", "p2"):
            g.seat(s).standing |= {"withdraw": {"mode": "never"}}
        put(g, "f1", "p1", {"carrier_1": 1, "patrol_boat": 10, "corvette": 5, "cruiser": 1}, a)
        put(g, "f2", "p2", {"corvette": 6, "cruiser": 1}, a)
        rounds = next(e for e in fight(g, a) if e["type"] == "battle")["rounds"]
        assert not any("carrier_1" in r["destroyed"].get("p1", {}) for r in rounds)                   # (they are stronger: never without boats)
    g = game()
    a, _ = far_apart(g)
    put(g, "f1", "p1", {"carrier_1": 1, "patrol_boat": 1}, a)
    put(g, "f2", "p2", {"dreadnought": 3}, a)
    rounds = next(e for e in fight(g, a) if e["type"] == "battle")["rounds"]
    assert "carrier_1" in rounds[0]["destroyed"]["p1"]                                                 # one boat does not keep 66 shots busy


def test_when_the_carrier_retreats_its_boats_stay():
    g = game()
    a, b = far_apart(g)
    settle(g, b, "p1")
    x = put(g, "f1", "p1", {"carrier_1": 1, "patrol_boat": 6, "corvette": 1}, a)
    go_, rest = boats.leave_behind(step(g, "ask"), x)
    assert go_ and x.units == {"carrier_1": 1, "corvette": 1} and rest.units == {"patrol_boat": 6} and rest.site == a and rest.id in g.groups
    y = put(g, "f9", "p1", {"patrol_boat": 2}, a)
    assert boats.leave_behind(step(g, "ask"), y) == (False, None) and y.units == {"patrol_boat": 2}


def test_boats_and_carriers_are_no_interdictors():
    g = game(("carriers", "interdiction"))
    a, _ = far_apart(g)
    g.seat("p2").mods += ["gravity_wells", "interdictors"]
    x = put(g, "f1", "p2", {"carrier_4": 1, "patrol_boat": 5}, a)
    assert not interdict.wells(step(g, "move_together"), "p1")
    x.units["monitor"] = 1
    assert not interdict.wells(step(g, "move_together"), "p1")
    x.units["cruiser"] = 1
    assert interdict.wells(step(g, "move_together"), "p1")


# ---- whole games ----
@pytest.mark.parametrize("rules", [("carriers",), ("expanded_technology", "carriers", "harvesting")])
def test_the_settler_is_never_refused(rules):
    g = E.new_game("standard", [{"entry": i} for i in (1, 2, 3, 4)], seed="b" * 32, options={"rules": list(rules), "rounds": 60})
    ways = {s.id: PLUGIN.ai[k](E, s.id, None)[0] for s, k in zip(g.seats, ("balanced", "aggressive", "balanced", "aggressive"))}
    for s in g.seats:                                      # (they would come to it late)
        s.mods += ["carrier_1_tech", "corvette_tech"]
    E.run(g)
    boats_made = 0
    while g.stage != "finished" and g.round < 60:
        if not g.requests:
            E.run(g)
            continue
        q = g.requests[0]
        g, _ = E.submit(g, q.seat, ways[q.seat](g, q), q.id)
        c = step(g, "ask")
        boats_made = max(boats_made, sum(x.count("patrol_boat") for x in g.groups.values()))
        assert not [x.name for x in g.groups.values() if not x.site and boats.stuck(c, x.units)]            # nothing without engines hangs between the stars
    assert g.round > 50 and boats_made > 3


def test_the_words_of_the_pages():
    assert tr.RULES["U_carriers"] == "carriers"
