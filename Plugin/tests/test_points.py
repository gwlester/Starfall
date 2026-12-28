"""Starfall's battles by points: its numbers, damage that stays, repairs, orders. How such a fight works is tested in the game engine."""
import pytest
from gamekit.blocks import points as pt
from starfall import translate as tr
from starfall.blocks import barrage, boats, fog, guard, holds, mishaps, travel
from test_passages import E, far_apart, game as plain, put, settle, step

NEVER = {"withdraw": {"mode": "never"}}


def game(rules=("carriers",), n=7):
    g = plain(n, rules)
    g.groups.clear()
    return g


def fight(g, site):
    c = step(g, "battle_barrage")
    c.events = []
    barrage.battle(c, site)
    return next(e for e in c.events if e["type"] == "battle")


def wins(n, mine, foes, orders=None):
    """How often the first side destroys all of the second."""
    k = 0
    for i in range(1, n + 1):
        g = game(n=i)
        a, _ = far_apart(g)
        put(g, "f1", "p1", dict(mine), a), put(g, "f2", "p2", dict(foes), a)
        for s in ("p1", "p2"):
            g.seat(s).standing |= NEVER
        g.seat("p1").standing |= orders or {}
        fight(g, a)
        k += "f2" not in g.groups and "f1" in g.groups
    return k / n


def test_the_numbers():
    c = step(game(), "battle_barrage")
    want = {"corvette": (3, 1, 0, 2), "patrol_boat": (3, 1, 0, 2), "cruiser": (10, 3, 0, 3), "gunboat": (10, 3, 0, 3), "dreadnought": (22, 10, 0, 4), "monitor": (22, 10, 0, 4),
            "carrier_1": (0, 3, 10, 3), "carrier_2": (0, 10, 22, 4), "carrier_3": (0, 15, 33, 4), "carrier_4": (0, 20, 44, 4), "scout": (0, 0, 1, 1), "transport": (0, 0, 1, 3)}
    assert {t: pt.row(c, t, E.pack.units[t]["class"]) for t in want} == want
    assert [pt.row(c, t, k) for t, k in (("missile_base", 1), ("adv_missile_base", 2), ("mega_missile_base", 3))] == [(3, 1, 0, 4), (10, 3, 0, 4), (22, 10, 0, 4)]


@pytest.mark.parametrize("mine,foes,low,high", [
    ({"corvette": 3}, {"dreadnought": 1}, 0, 0.02), ({"corvette": 7}, {"dreadnought": 1}, 0.1, 0.5), ({"patrol_boat": 10}, {"dreadnought": 1}, 0.97, 1),
    ({"cruiser": 2}, {"dreadnought": 1}, 0, 0.15), ({"cruiser": 3}, {"dreadnought": 1}, 0.85, 1), ({"corvette": 4}, {"cruiser": 1}, 0.75, 1)])
def test_who_beats_whom(mine, foes, low, high):
    assert low <= wins(120, mine, foes) <= high


def test_bad_orders_lose_battles():
    even = {"corvette": 5, "cruiser": 5}
    assert 0.3 < wins(80, even, even) < 0.65
    assert wins(40, even, even, {"offense": "divide"}) < 0.05
    assert wins(40, {"dreadnought": 1}, {"corvette": 6}) > 0.8 > 0.2 > wins(40, {"dreadnought": 1}, {"corvette": 6}, {"defense": "strongest"})


def test_technology():
    g = game()
    a, _ = far_apart(g)
    x = put(g, "f1", "p1", {"cruiser": 1, "carrier_3": 1}, a)
    c = step(g, "battle_barrage")
    crew = lambda: {u.type: (pt.guns(c, u), pt.guard(c, u)) for u in barrage.units_at(c, a, "p1")}                                                 # noqa: E731
    assert crew() == {"cruiser": (10, 3), "carrier_3": (0, 15)}
    g.seat("p1").mods += ["improved_ship_weaponry", "improved_defense"]
    assert crew() == {"cruiser": (13, 4), "carrier_3": (0, 19)}
    pt.put(x, "cruiser", [[5, 0, 0, 1]])
    assert crew()["cruiser"] == (7, 4)                     # half of 13, rounded up
    base = barrage.Unit("msl:0", "p1", "", "missile_base", 1, True)
    assert (pt.guns(c, base), pt.guard(c, base)) == (3, 2)


def test_damage_stays_is_seen_by_its_owner_and_leads_to_the_next_fight():
    g = game()
    a, b = far_apart(g)
    settle(g, b, "p1")
    put(g, "f1", "p1", {"dreadnought": 1}, a), put(g, "f2", "p2", {"corvette": 5}, a)
    g.seat("p1").standing |= NEVER
    x = g.groups["f1"]
    pt.put(x, "dreadnought", [[6, 2, 0, g.round]])
    settle(g, a, "p2")
    c = step(g, "ask")
    mine = next(f for f in fog.view(c, "p1")["mine"] if f["id"] == "f1")
    assert mine["damage"] == {"dreadnought": [{"offense": 16, "defense": 8, "left": 24, "full": 32}]}
    assert not any("damage" in y.flags for y in fog.known_game(c, "p2").groups.values() if y.owner == "p1")
    u = next(u for u in barrage.units_at(c, a, "p1"))
    assert u.lost[:3] == [6, 2, 0] and pt.guns(c, u) == 16


def test_split_merge_dissolve_and_what_stays_behind():
    g = game()
    a, _ = far_apart(g)
    x = put(g, "f1", "p1", {"cruiser": 4, "corvette": 1}, a)
    pt.put(x, "cruiser", [[1, 0, 0, 5], [8, 1, 0, 5]])
    c = step(g, "ask")
    assert not travel.apply_orders(c, "p1", [{"do": "split", "group": "f1", "units": {"cruiser": 1}, "new_id": "n1"}])
    assert pt.damaged(g.groups["n1"], "cruiser") == [[8, 1, 0, 5]] and pt.damaged(g.groups["f1"], "cruiser") == [[1, 0, 0, 5]]
    assert not travel.apply_orders(c, "p1", [{"do": "merge", "groups": ["f1", "n1"], "new_id": "n2"}])
    assert len(pt.damaged(g.groups["n2"], "cruiser")) == 2
    assert not travel.apply_orders(c, "p1", [{"do": "dissolve", "group": "n2"}])
    assert sorted(len(pt.damaged(y, "cruiser")) for y in g.groups.values()) == [0, 2]
    y = put(g, "f9", "p1", {"carrier_1": 1, "patrol_boat": 3}, a)
    pt.put(y, "patrol_boat", [[1, 0, 0, 5]]), pt.put(y, "carrier_1", [[0, 1, 1, 5]])
    _, rest = boats.leave_behind(c, y)
    assert pt.damaged(rest, "patrol_boat") == [[1, 0, 0, 5]] and pt.damaged(y, "carrier_1") and "patrol_boat" not in y.flags["damage"]


def test_repairs_in_a_whole_round():
    g = game()
    a, b = far_apart(g)
    settle(g, a, "p1")
    x, y = put(g, "f1", "p1", {"cruiser": 1}, a), put(g, "f2", "p1", {"cruiser": 1}, b)
    for z in (x, y):
        pt.put(z, "cruiser", [[6, 2, 0, g.round]])
    pt.Mend().run(step(g, "mend"))
    assert "damage" not in x.flags and sum(y.flags["damage"]["cruiser"][0][:3]) == 4
    assert [s["block"] for s in E.pack.sequence["round"]].index("mend") > [s["block"] for s in E.pack.sequence["round"]].index("siege")


def test_a_siege_by_points():
    held = 0
    for n in range(1, 31):
        g = game(n=n)
        a, _ = far_apart(g)
        p = settle(g, a, "p2", missile_bases=4)
        put(g, "f1", "p1", {"cruiser": 3}, a)
        c = step(g, "siege")
        c.events = []
        barrage.Siege().run(c)
        e = next(e for e in c.events if e["type"] == "siege")
        held += p.holder == "p1"
        assert any("damage" in r for r in e["rounds"]) and set().union(*(r.get("damage", {}) for r in e["rounds"])) <= {"attackers", "defences"}
    assert held >= 25


def test_rules_that_change_who_hits():
    c = step(game(("stronger_class_2",)), "battle_barrage")
    U = lambda t, k: barrage.Unit(t, "p1", "f", t, k, True)                                                                                      # noqa: E731
    assert (pt.odds(c, U("cruiser", 2), U("corvette", 1)), pt.odds(c, U("cruiser", 2), U("cruiser", 2))) == (0.5, 0.5)
    c = step(game(), "battle_barrage")
    weak = U("cruiser", 2)
    weak.worse = 1
    assert round(pt.odds(c, U("cruiser", 2), U("corvette", 1)), 3) == 0.333 and pt.odds(c, weak, U("cruiser", 2)) == 2 / 6


def test_the_guards_are_whole_again_each_turn_and_flares_take_damaged_ships_too():
    g = game(("guards",))
    c = step(g, "guard")
    where = c.map.raw["guarded"]
    guard.place(c, where)
    x = next(x for x in g.groups.values() if x.owner not in ("p1", "p2"))
    pt.put(x, "dreadnought", [[3, 0, 0, 1]])
    g.marks["guards"] = {"state": "standing", "site": where}
    guard.Guard().run(c)
    assert "damage" not in x.flags and x.total() == 5
    a, _ = far_apart(g)
    y = put(g, "f1", "p1", {"cruiser": 2}, a)
    pt.put(y, "cruiser", [[3, 0, 0, 1], [1, 0, 0, 1]])
    pt.thin(c, y, "cruiser", 1)
    holds.lose(c, y, "cruiser", 1)
    assert len(pt.damaged(y, "cruiser")) == 1 and mishaps


def test_the_orders_and_their_words():
    st = step(game(), "ask").game.seat("p1").standing
    assert (st["targeting"], st["offense"], st["defense"]) == ("strongest", "enough", "any")
    o = tr.order_from_old({"type": "standing", "offense": "divide", "defense": "even", "fleet_id": "f1"})
    assert o == {"do": "standing", "offense": "divide", "defense": "even", "group": "f1"}
    from starfall.blocks.ask import check_standing
    c = step(game(), "ask")
    assert check_standing(c, {"do": "standing", "offense": "divide"}) is None and check_standing(c, {"do": "standing", "defense": "none"})
