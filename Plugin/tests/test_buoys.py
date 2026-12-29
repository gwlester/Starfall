"""Sensor buoys (rule "buoys") and reports from occupied colonies (rule "resistance"), both an experiment."""
import json
import pytest
from gamekit.geometry import dist
from starfall import orders as old, translate as tr
from starfall.blocks import buoys, fog, produce, resistance, travel
from starfall.play import order_dict
from test_passages import E, far_apart, put, settle, step


def game(*rules, n=7, mods=("sensor_buoys",)):
    g = E.new_game("standard", [{"entry": 1}, {"entry": 2}, {"entry": 3}], seed=f"{n:032x}", options={"rules": list(rules)})
    g.round = 5
    g.groups.clear()
    g.seat("p1").mods += mods
    return g


def fly(g, **orders):
    """One round's movement, and what the buoys make of it."""
    g.orders = orders
    c = step(g, "move_together")
    travel.MoveTogether().run(c)
    d = step(g, "buoys")
    d.events = c.events
    buoys.Buoys().run(d)
    return [e for e in d.events if e["type"] in ("passed", "buoy_laid", "buoy_silent", "buoy_shot", "buoy_ended", "order_rejected")]


def lane(g):
    """A way of 7 or more without a cloud, and other sites far enough from it."""
    m = step(g, "ask").map
    for a in g.top_sites():
        for b in g.top_sites():
            if 7 < dist(a.pos, b.pos) < 12 and len(m.obstacles.route(a.pos, b.pos)) == 2 and travel._slow_entry(m, a.pos, b.pos) is None and not m.slow_at(a.pos):
                return a.id, b.id
    raise AssertionError


def test_a_buoy_is_laid_on_the_way_and_tells_who_passes_next():
    g = game("buoys")
    a, b = lane(g)
    g.seat("p1").points["buoys"] = 2
    put(g, "x", "p1", {"scout": 1}, a)
    ev = fly(g, p1=[{"do": "move", "group": "x", "to": b}, {"do": "lay", "group": "x", "share": 50}])
    p, q = g.sites[a].pos, g.groups["x"].pos
    assert [e["type"] for e in ev] == ["buoy_laid"] and dist(ev[0]["pos"], [(p[i] + q[i]) / 2 for i in (0, 1)]) < 0.01
    assert g.seat("p1").points["buoys"] == 1 and "flown" not in g.marks
    spot = ev[0]["pos"]
    g.round = 6
    settle(g, a, "p2"), settle(g, b, "p2")
    put(g, "y", "p2", {"scout": 2, "transport": 3}, a)     # unarmed: it does the buoy no harm
    ev = fly(g, p2=[{"do": "move", "group": "y", "to": b}])
    assert [(e["type"], e["seat"], e["by"], e["units"]) for e in ev] == [("passed", "p1", "p2", {"scout": 2, "transport": 3})]
    assert abs(dist(ev[0]["start"], spot) - 1) < 0.01 and dist(ev[0]["to"], g.sites[b].pos) < dist(ev[0]["start"], g.sites[b].pos)
    assert g.marks["buoys"] == [{"owner": "p1", "pos": spot, "since": 5}]
    # ... and nobody else knows of it
    assert fog.view(step(g, "ask"), "p1")["buoys"]["out"] == [{"pos": spot, "left": 8}] and fog.view(step(g, "ask"), "p2")["buoys"]["out"] == []
    assert json.dumps(spot) not in json.dumps(fog.known_game(step(g, "ask"), "p2").to_dict())


def test_warships_that_pass_very_close_destroy_it_and_others_do_not():
    for units, off, gone in (({"corvette": 1}, 0, True), ({"corvette": 1}, 0.6, False), ({"scout": 1}, 0, False)):
        g = game("buoys")
        a, b = lane(g)
        p, q = g.sites[a].pos, g.sites[b].pos
        n = dist(p, q)
        spot = [p[0] + (q[0] - p[0]) * 2 / n - off * (q[1] - p[1]) / n, p[1] + (q[1] - p[1]) * 2 / n + off * (q[0] - p[0]) / n]
        g.marks["buoys"] = [{"owner": "p1", "pos": spot, "since": 4}]
        settle(g, a, "p2"), settle(g, b, "p2")            # (near enough to be allowed to go there)
        put(g, "y", "p2", units, a)
        ev = fly(g, p2=[{"do": "move", "group": "y", "to": b}])
        assert [e["type"] for e in ev] == ["passed"] + ["buoy_silent", "buoy_shot"] * gone and bool(g.marks["buoys"]) != gone
        assert not gone or ev[2]["seat"] == "p2" and "owner" not in ev[2]


def test_life_and_range_follow_the_research_for_those_already_out():
    g = game("buoys")
    g.marks["buoys"] = [{"owner": "p1", "pos": [0, 0], "since": 1}]
    g.round = 8
    assert not fly(g) and buoys.view(step(g, "ask"), "p1")["out"][0]["left"] == 2
    g.seat("p1").mods += ["buoy_range_2", "buoy_life_16"]
    g.round = 9
    assert not fly(g) and buoys.reach(step(g, "ask"), "p1") == 2
    g.round = 17
    assert [e["type"] for e in fly(g)] == ["buoy_ended"] and g.marks["buoys"] == []


def test_cloaked_fleets_pass_unseen_and_unclear_ones_are_unclear():
    for order, seen in (("on", []), ("off", ["armed"])):
        g = game("buoys", "cloaking")
        a, b = lane(g)
        settle(g, a, "p2"), settle(g, b, "p2")
        g.seat("p2").mods += ["low_emissions", "cloaking_device"]
        g.marks["buoys"] = [{"owner": "p1", "pos": list(g.sites[a].pos), "since": 4}]
        put(g, "y", "p2", {"corvette": 3}, a).standing["cloak"] = order
        ev = fly(g, p2=[{"do": "move", "group": "y", "to": b}])
        assert [e["dim"] for e in ev if e["type"] == "passed"] == seen and len(g.marks["buoys"]) == (order == "on") and all("units" not in e or not e["units"] for e in ev)


def test_a_fleet_that_stays_in_range_is_on_the_map():
    g = game("buoys")
    put(g, "y", "p2", {"corvette": 3}, (0.0, 0.0))
    assert not fog.view(step(g, "ask"), "p1")["others"]
    g.marks["buoys"] = [{"owner": "p1", "pos": [0.5, 0.5], "since": 4}]
    assert [o["units"] for o in fog.view(step(g, "ask"), "p1")["others"]] == [{"corvette": 3}] and not fog.view(step(g, "ask"), "p3")["others"]


@pytest.mark.parametrize("units,orders,why", [({"transport": 3}, [100], "cannot lay"), ({"scout": 1}, [0, 100], "each ship lays one"), ({"scout": 9}, [0, 50, 100], "no more buoys"), ({"scout": 1}, [101], "0 to 100"),
                                               ({"patrol_boat": 2}, [0], "cannot lay"), ({"corvette": 2}, [0, 100], None), ({"survey_ship": 1}, [0], None)])
def test_who_can_lay_how_many(units, orders, why):
    g = game("buoys")
    g.seat("p1").points["buoys"] = 2
    put(g, "x", "p1", units, far_apart(g)[0])
    bad = buoys.check_orders(step(g, "ask"), "p1", [{"do": "lay", "group": "x", "share": n} for n in orders])
    assert (bad and why in bad[-1][1]) if why else not bad


def test_buoys_are_bought_at_production():
    g = game("buoys")
    p = settle(g, far_apart(g)[0], "p1")
    c = step(g, "produce")
    assert produce.offers(c, "p1")[0]["buoys"] == {"cost": 1}
    assert not produce.produce(c, "p1", p, {"buoys": 4}) and g.seat("p1").points["buoys"] == 4 and c.events[-1]["buoys"] == 4 and c.events[-1]["spent"] == 4
    g.seat("p1").mods.remove("sensor_buoys")
    assert produce.produce(c, "p1", p, {"buoys": 1}) == ["buoys cannot be built here"]


def test_the_orders_of_the_page():
    o = old.parse([{"type": "lay_buoy", "fleet_id": "x", "share": 40}]).orders[0]
    assert tr.order_from_old(order_dict(o)) == {"do": "lay", "group": "x", "share": 40}
    made = tr.order_from_old({"type": "production", "colonies": [{"star": "Vega", "planet": 0, "buoys": 3, "watch": 2}]})
    assert made["sites"] == [{"site": "Vega", "part": 0, "buoys": 3, "watch": 2}]
    assert tr.event_to_old({"type": "passed", "seat": "p1", "by": "p2", "units": {"scout": 1}, "start": [0, 0], "to": [1, 0], "round": 3}) == {"type": "buoy_report", "player": "p1", "fleet_owner": "p2", "ships": {"scout": 1}, "from": [0, 0], "to": [1, 0], "turn": 3}


# -- reports from occupied colonies ---------------------------------------------------------------------------------------

def taken(*rules, base=None):
    g = game("resistance", *rules, mods=())
    a, b = far_apart(g)
    p = settle(g, a, "p1")
    p.holder, p.held_since = "p2", 1
    settle(g, b, "p1"), g.sites[a].known_by.append("p2")
    put(g, "y", "p2", {"corvette": 2}, a)
    return g, p


def tell(g, **change):
    c = step(g, "resistance")
    c.pack.blocks["resistance"].update(change)
    c.events = []
    resistance.Resistance().run(c)
    return c


@pytest.fixture(autouse=True)
def as_it_was():
    yield
    E.pack._forms.clear()                                  # (some tests change the numbers of a rule)


def test_the_founder_sees_only_what_the_people_tell():
    g, p = taken()
    assert not fog.view(step(g, "ask"), "p1")["others"]    # without a report there is nothing to see
    tell(g, base=100, guard=0, paid=0)
    seen = fog.view(step(g, "ask"), "p1")["others"]
    assert [(o["site"], o["owner"], o["units"], o["told"]) for o in seen] == [(p.parent, "p2", {"corvette": 2}, 5)]
    put(g, "x", "p1", {"scout": 1}, p.parent)              # a ship there sees for itself
    assert "told" not in fog.view(step(g, "ask"), "p1")["others"][0]
    tell(g)
    assert not resistance.reports(step(g, "ask"), "p1")
    old_rules = game(mods=())
    a = far_apart(old_rules)[0]
    settle(old_rules, a, "p1").holder = "p2"
    put(old_rules, "y", "p2", {"corvette": 2}, a)
    assert "told" not in fog.view(step(old_rules, "ask"), "p1")["others"][0]


def test_false_reports_are_not_marked_as_false_and_stay_the_same_all_turn():
    g, p = taken()
    c = tell(g, base=0, least=0, wrong=100)
    told = resistance.reports(c, "p1")[p.parent]["groups"]
    assert told[0]["units"] in ({"corvette": 1}, {"corvette": 3}) and set(told[0]) == {"owner", "units"}
    assert fog.view(step(g, "ask"), "p1") == fog.view(step(g, "ask"), "p1")


def test_warships_money_and_dead_people_keep_it_quiet():
    g, p = taken()
    c = tell(g)
    assert resistance.chance(c, p) == 70
    p.flags["watch"] = 4
    assert resistance.chance(c, p) == 50
    p.stores["population"] = 25
    assert resistance.chance(c, p) == 25
    p.holder = None
    tell(g)
    assert "watch" not in p.flags and "were" not in p.flags


def test_a_share_of_the_research_there_counts_for_the_founder():
    g, p = taken("shared_research")
    c = tell(g, base=100, guard=0, paid=0)
    c.step = c.pack.blocks["produce"]
    assert produce.offers(c, "p2")[0]["watch"] == {"now": 0} if produce.is_due(c, p) else True
    assert not produce.produce(c, "p2", p, {"pay": {"missile_base_tech": 20}, "units": {"scout": 2}, "watch": 3}) and p.flags["watch"] == 3
    before = g.seat("p2").banked["missile_base_tech"]
    e = next(e for e in tell(g).events if e["type"] == "overheard")
    assert (e["seat"], e["by"], e["pay"], e["shared"], e["built"], e["acquired"]) == ("p1", "p2", {"missile_base_tech": 20}, {"missile_base_tech": 5}, {"scout": 2}, [])
    assert g.seat("p1").banked == {"missile_base_tech": 5} and g.seat("p2").banked["missile_base_tech"] == before       # shared, not taken
    g.seat("p1").banked["missile_base_tech"] = 23
    g.marks["heard"] = [{"owner": "p1", "by": "p2", "part": p.id, "pay": {"missile_base_tech": 20}, "units": {}}]
    e = next(e for e in tell(g).events if e["type"] == "overheard")
    assert e["acquired"] == ["missile_base_tech"] and "missile_base_tech" in g.seat("p1").mods and e["shared"] == {"missile_base_tech": 2}
    assert "heard" not in g.marks


def test_the_holder_may_pay_for_silence_only_where_there_is_somebody_to_keep_quiet():
    g, p = taken()
    own = settle(g, sorted(s.id for s in g.top_sites() if s.id not in (p.parent, *(q.parent for q in g.settled("p1"))))[0], "p2")
    c = step(g, "produce")
    assert produce.produce(c, "p2", own, {"watch": 2}) == ["there is nobody to keep quiet here"]
    p.flags["watch"] = 2
    assert "watch" in fog.known_game(step(g, "ask"), "p2").sites[p.id].flags and "watch" not in fog.known_game(step(g, "ask"), "p1").sites[p.id].flags


def test_whole_games_with_both_rules():
    from games import SETS, new, turn
    SETS["spies"] = {"optional_rules": ["V_sensor_buoys", "W_resistance", "R_cloaking", "T_foresight"], "shared_research": True}
    seen = set()
    for seed in (3, 4):
        g = new(seed, "spies", races=True)
        while g.stage != "finished":
            g, ev = turn(g)
            seen |= {e["type"] for e in ev}
            assert not [e for e in ev if e["type"] == "order_rejected"]
    assert {"buoy_laid", "passed", "buoy_ended"} <= seen
