"""Sensor buoys (rule "buoys") and reports from occupied colonies (rule "resistance"), both an experiment."""
import json
import pytest
from gamekit.geometry import dist
from gamekit.rng import GameRng
from gamekit.state import NOBODY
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


def buoy(pos, since=4, far=1, life=8, owner="p1"):
    return {"owner": owner, "pos": list(pos), "since": since, "range": far, "life": life}


def aboard(x, **load):
    x.flags["buoys"] = {k[1:]: n for k, n in load.items()}
    return x


def test_buoys_are_laid_on_the_way_and_tell_who_passes_next():
    g = game("buoys")
    a, b = lane(g)
    x = aboard(put(g, "x", "p1", {"scout": 1}, a), _1x8=3)
    ev = fly(g, p1=[{"do": "move", "group": "x", "to": b}, {"do": "lay", "group": "x", "share": 50}])
    p, q = g.sites[a].pos, x.pos
    assert [e["type"] for e in ev] == ["buoy_laid"] and dist(ev[0]["at"][0], [(p[i] + q[i]) / 2 for i in (0, 1)]) < 0.01
    assert buoys.carried(step(g, "ask"), x) == {"1x8": 2} and "flown" not in g.marks
    spot = ev[0]["at"][0]
    g.round = 6
    settle(g, a, "p2"), settle(g, b, "p2")
    put(g, "y", "p2", {"scout": 2, "transport": 3}, a)     # unarmed: it does the buoy no harm
    ev = fly(g, p2=[{"do": "move", "group": "y", "to": b}])
    assert [(e["type"], e["seat"], e["units"]) for e in ev] == [("passed", "p1", {"scout": 2, "transport": 3})] and "by" not in ev[0]
    assert abs(dist(ev[0]["start"], spot) - 1) < 0.01 and dist(ev[0]["to"], g.sites[b].pos) < dist(ev[0]["start"], g.sites[b].pos)
    assert g.marks["buoys"] == [buoy(spot, 5)]
    # ... and nobody else knows of it
    assert fog.view(step(g, "ask"), "p1")["buoys"]["out"] == [{"pos": spot, "range": 1, "left": 8}] and fog.view(step(g, "ask"), "p2")["buoys"]["out"] == []
    assert json.dumps(spot) not in json.dumps(fog.known_game(step(g, "ask"), "p2").to_dict())


def test_the_owner_is_named_once_own_ships_or_sites_saw_such_a_ship_of_theirs():
    g = game("buoys")
    a, b = lane(g)
    c = next(s.id for s in g.top_sites() if s.id not in (a, b) and min(dist(s.pos, g.sites[i].pos) for i in (a, b)) > 3)
    settle(g, a, "p2"), settle(g, b, "p2")
    put(g, "z", "p1", {"scout": 1}, c), put(g, "w", "p2", {"corvette": 1}, c)
    g.marks["buoys"] = [buoy(g.sites[a].pos)]
    put(g, "s", "p2", {"scout": 1}, a), put(g, "m", "p2", {"scout": 1, "corvette": 1}, a), put(g, "o", "p3", {"corvette": 1}, a)
    for sid in ("p2", "p3"):
        g.seat(sid).mods += ["extended_ship_range", "unlimited_ship_range"]
    ev = fly(g, p2=[{"do": "move", "group": i, "to": b} for i in ("s", "m")], p3=[{"do": "move", "group": "o", "to": b}])
    assert {json.dumps(e["units"]): e.get("by") for e in ev if e["type"] == "passed" and e["seat"] == "p1"} == {'{"scout": 1}': None, '{"scout": 1, "corvette": 1}': "p2", '{"corvette": 1}': None}
    # the same holds for ships on the map within the range of a buoy
    put(g, "q", "p2", {"scout": 4}, (0.0, 0.0)), put(g, "r", "p2", {"corvette": 4}, (0.0, 0.0))
    g.marks["buoys"] = [buoy((0.5, 0.5))]
    seen = {json.dumps(o["units"]): (o["owner"], o.get("unknown")) for o in fog.view(step(g, "ask"), "p1")["others"] if o["pos"] == (0.0, 0.0)}
    assert seen == {'{"scout": 4}': (NOBODY, True), '{"corvette": 4}': ("p2", None)} and not [o for o in fog.view(step(g, "ask"), "p3")["others"] if o["pos"] == (0.0, 0.0)]


def test_warships_that_pass_very_close_destroy_it_and_others_do_not():
    for units, off, gone in (({"corvette": 1}, 0, True), ({"corvette": 1}, 0.6, False), ({"scout": 1}, 0, False)):
        g = game("buoys")
        a, b = lane(g)
        p, q = g.sites[a].pos, g.sites[b].pos
        n = dist(p, q)
        spot = [p[0] + (q[0] - p[0]) * 2 / n - off * (q[1] - p[1]) / n, p[1] + (q[1] - p[1]) * 2 / n + off * (q[0] - p[0]) / n]
        g.marks["buoys"] = [buoy(spot)]
        settle(g, a, "p2"), settle(g, b, "p2")            # (near enough to be allowed to go there)
        put(g, "y", "p2", units, a)
        ev = fly(g, p2=[{"do": "move", "group": "y", "to": b}])
        assert [e["type"] for e in ev] == ["passed"] + ["buoy_silent", "buoy_shot"] * gone and bool(g.marks["buoys"]) != gone
        assert not gone or ev[2]["seat"] == "p2" and "owner" not in ev[2]


def test_better_buoys_are_bigger_and_those_out_stay_as_they_are():
    g = game("buoys")
    c = step(g, "ask")
    assert buoys.kinds(c, "p1") == ["1x8"] and not buoys.kinds(c, "p2")
    g.seat("p1").mods += ["buoy_range_2", "buoy_life_16"]
    assert buoys.kinds(c, "p1") == ["2x16", "2x8", "1x16", "1x8"] and [buoys.size(c, k) for k in ("1x8", "2x16", "3x32")] == [1, 3, 5]
    assert [buoys.price(c, x) for x in ({"1x8": 1}, {"1x8": 10}, {"1x8": 11}, {"3x32": 2}, {"2x16": 3, "1x8": 1}, {})] == [1, 1, 2, 1, 1, 0]
    g.marks["buoys"] = [buoy((0, 0), 1), buoy((5, 5), 1, 2, 16)]
    g.round = 8
    assert not fly(g) and [b["left"] for b in buoys.view(step(g, "ask"), "p1")["out"]] == [2, 10]
    g.round = 9
    assert [(e["type"], e["at"]) for e in fly(g)] == [("buoy_ended", [[0, 0]])] and len(g.marks["buoys"]) == 1


def test_overlapping_circles_and_more_ships_make_it_likelier_to_notice_cloaked_ones():
    assert [buoys.overlap(x) for x in ([], [(0, 2)], [(0, 2), (3, 4)], [(0, 2), (1, 4), (1.5, 1.6), (3, 5)])] == [0, 1, 1, 3]
    seen = {}
    for n, ships in ((1, 1), (5, 1), (5, 10)):
        hits = []
        for seed in range(150):
            g = CLOAKED.setdefault("g", None) or cloaked()
            CLOAKED["g"], (g, a, b) = g, g
            g = g.copy()
            g.rng = GameRng(f"{seed:032x}")
            g.marks["buoys"] = [buoy(g.sites[a].pos)] * n
            put(g, "y", "p2", {"corvette": ships}, a).standing["cloak"] = "on"
            ev = fly(g, p2=[{"do": "move", "group": "y", "to": b}])
            assert all(e["type"] == "passed" and e["units"] == {} and "by" not in e and 1 <= e["cloaked"] <= ships for e in ev) and len(g.marks["buoys"]) == n
            hits.append(bool(ev))
        seen[n, ships] = sum(hits) / len(hits)
    assert seen[1, 1] < 0.07 and 0.03 < seen[5, 1] < 0.2 and 0.5 < seen[5, 10] < 0.78, seen


CLOAKED: dict = {}


def cloaked():
    g = game("buoys", "cloaking")
    a, b = lane(g)
    settle(g, a, "p2"), settle(g, b, "p2")
    g.seat("p2").mods += ["low_emissions", "cloaking_device"]
    return g, a, b


def test_unclear_fleets_are_unclear():
    g, a, b = cloaked()
    g.marks["buoys"] = [buoy(g.sites[a].pos)]
    put(g, "y", "p2", {"corvette": 3}, a).standing["cloak"] = "off"
    ev = fly(g, p2=[{"do": "move", "group": "y", "to": b}])
    assert ev[0]["dim"] == "armed" and ev[0]["units"] == {} and "by" not in ev[0] and "buoy_silent" in [e["type"] for e in ev]


@pytest.mark.parametrize("units,orders,why", [({"transport": 3}, [(100, 1)], "cannot carry"), ({"scout": 1}, [(0, 3), (100, 1)], None), ({"scout": 1}, [(0, 3), (100, 2)], "not so many"),
                                               ({"scout": 1}, [(101, 1)], "0 to 100"), ({"scout": 1}, [(0, 0)], "whole numbers"), ({"patrol_boat": 2}, [(0, 1)], "cannot carry"), ({"corvette": 1}, [(0, 3)], "not so many"), ({"corvette": 2}, [(0, 4)], None)])
def test_who_can_lay_how_many(units, orders, why):
    g = game("buoys")
    aboard(put(g, "x", "p1", units, far_apart(g)[0]), _1x8=4)
    bad = buoys.check_orders(step(g, "ask"), "p1", [{"do": "lay", "group": "x", "share": s, "count": n} for s, n in orders])
    assert (bad and why in bad[-1][1]) if why else not bad


def test_colonies_keep_buoys_until_ships_take_them_and_whoever_holds_the_colony_has_them():
    g = game("buoys")
    p = settle(g, far_apart(g)[0], "p1")
    c = step(g, "produce")
    assert produce.offers(c, "p1")[0]["buoys"] == {"per": 10, "kinds": [{"kind": "1x8", "range": 1, "life": 8, "size": 1}]}
    assert not produce.produce(c, "p1", p, {"buoys": {"1x8": 25}}) and p.flags["buoys"] == {"1x8": 25} and (c.events[-1]["buoys"], c.events[-1]["spent"]) == (25, 3)
    assert produce.produce(c, "p1", p, {"buoys": {"3x32": 1}}) == ["these buoys cannot be built here"] and produce.produce(c, "p1", p, {"buoys": 4}) == ["counts must be whole numbers"]
    x, y, h = put(g, "x", "p1", {"corvette": 3}, p.parent), put(g, "y", "p1", {"scout": 1}, p.parent), put(g, "h", "p1", {"scout": 1}, p.parent)
    h.flags["hand"] = True
    buoys.Buoys()._fill(step(g, "ask"))
    assert (y.flags["buoys"], x.flags["buoys"], p.flags["buoys"]) == ({"1x8": 10}, {"1x8": 6}, {"1x8": 9}) and "buoys" not in h.flags
    buoys.Buoys()._fill(step(g, "ask"))
    assert p.flags["buoys"] == {"1x8": 9}
    part = lambda sid: next((q for s in fog.view(step(g, "ask"), sid)["sites"] for q in s["parts"] if q["owner"] == "p1"), {})                                              # noqa: E731
    assert part("p1")["buoys"] == {"1x8": 9}
    p.holder = "p2"
    assert "buoys" not in part("p1") and part("p2")["buoys"] == {"1x8": 9} and "buoys" not in fog.known_game(step(g, "ask"), "p1").sites[p.id].flags


def test_loading_by_hand():
    g = game("buoys")
    p = settle(g, far_apart(g)[0], "p1")
    p.flags["buoys"] = {"1x8": 9, "2x8": 3}
    x, c = put(g, "x", "p1", {"scout": 1}, p.parent), step(g, "ask")
    order = lambda **k: buoys.load(c, "p1", {"group": "x", "aboard": {i[1:]: n for i, n in k.items()}})                                                                      # noqa: E731
    assert order(_1x8=4, _2x8=4) == "there are not so many buoys here" and order(_1x8=9, _2x8=1) == "the group has no room for so many buoys" and order(_9x9=1)
    assert order(_1x8=4, _2x8=3) is None and x.flags["buoys"] == {"1x8": 4, "2x8": 3} and p.flags["buoys"] == {"1x8": 5} and x.flags["hand"]
    assert order(_1x8=6) is None and x.flags["buoys"] == {"1x8": 6} and p.flags["buoys"] == {"1x8": 3, "2x8": 3}
    assert buoys.load(c, "p1", {"group": "x", "auto": True}) is None and "hand" not in x.flags
    x.site = None
    assert order(_1x8=1) == "buoys are loaded where you have a colony" and order(_1x8=6) is None


def test_buoys_stay_with_the_ships_that_carry_them():
    g = game("buoys")
    a = far_apart(g)[0]
    x, c = aboard(put(g, "x", "p1", {"scout": 2, "corvette": 3}, a), _1x8=13, _2x8=5), step(g, "ask")
    assert not travel.reorganize(c, "p1", {"do": "split", "group": "x", "new_id": "n", "units": {"corvette": 3}})
    n = g.groups["n"]
    total = lambda *xs: {k: sum(x.flags.get("buoys", {}).get(k, 0) for x in xs) for k in ("1x8", "2x8")}                                                                    # noqa: E731
    assert total(x, n) == {"1x8": 13, "2x8": 5} and all(buoys.takes(c, y.flags["buoys"]) <= buoys.room(c, y) for y in (x, n))
    assert not travel.reorganize(c, "p1", {"do": "merge", "groups": ["x", "n"], "new_id": "x"}) and total(g.groups["x"]) == {"1x8": 13, "2x8": 5}
    g.groups["x"].units = {"scout": 1}                     # ships are lost
    assert buoys.takes(c, buoys.carried(c, g.groups["x"])) <= 10


# -- lines ----------------------------------------------------------------------------------------------------------------

def lay_line(g, x, start, to, every, rounds=12):
    """Give the order, and let the rounds pass. Returns (the places of the buoys, where the group was after each round)."""
    orders, been = {"p1": [{"do": "line", "group": x.id, "from": start, "to": to, "every": every}]}, []
    for _ in range(rounds):
        ev = fly(g, **orders)
        assert not [e for e in ev if e["type"] == "order_rejected"], ev
        orders = {}
        been.append((x.pos, x.site))
        g.round += 1
        if not x.route:
            break
    return [b["pos"] for b in g.marks.get("buoys", [])], been


def test_a_line_between_two_stars():
    g = game("buoys")
    a, b = lane(g)
    x = aboard(put(g, "x", "p1", {"scout": 1}, a), _1x8=10)
    out, been = lay_line(g, x, a, b, 2)
    p, q = g.sites[a].pos, g.sites[b].pos
    n = int(dist(p, q) // 2) + 1
    assert len(out) == n and all(abs(dist(p, s) - 2 * i) < 0.01 for i, s in enumerate(out)) and all(abs(dist(p, s) + dist(s, q) - dist(p, q)) < 0.01 for s in out)
    assert been[-1] == (q, b) and len(been) > 1 and "line" not in x.flags and x.flags["buoys"] == {"1x8": 10 - n}


def test_a_line_between_points_ends_at_the_nearest_star_that_is_known():
    for where in ("home", "elsewhere"):
        g = game("buoys")
        a, b = lane(g)
        p, q = g.sites[a].pos, g.sites[b].pos
        on = lambda t: [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]                                                                                                  # noqa: E731
        g.sites[a].known_by.append("p1")                   # (the only one: it goes back to where it began)
        x = aboard(put(g, "x", "p1", {"scout": 1}, a), _1x8=10)
        start, to = (a, on(0.7)) if where == "home" else (on(0.3), on(0.7))
        c = step(g, "ask")
        why, route, goal, line = buoys.plan(c, "p1", {"group": "x", "from": start, "to": to, "every": 1})
        assert not why and goal == a and x.flags["buoys"] == {"1x8": 10}
        out, been = lay_line(g, x, start, to, 1)
        assert len(out) == len(line["spots"]) >= 3 and dist(out[0], p if where == "home" else on(0.3)) < 0.01 and been[-1] == (p, a) and max(dist(s[0], p) for s in been) > 2


def test_a_group_that_can_be_told_anywhere_stays_at_the_end_of_its_line():
    g = game("buoys")
    g.seat("p1").mods.append("unlimited_ship_communication")
    a, b = lane(g)
    p, q = g.sites[a].pos, g.sites[b].pos
    end = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]
    x = aboard(put(g, "x", "p1", {"scout": 1}, a), _1x8=2)
    out, been = lay_line(g, x, a, end, 1)
    assert len(out) == 2 and dist(x.pos, end) < 0.01 and x.site is None


def test_what_is_wrong_with_a_line_and_what_ends_it():
    g = game("buoys")
    a, b = lane(g)
    x, c = aboard(put(g, "x", "p1", {"scout": 1}, a), _1x8=5), step(g, "ask")
    why = lambda **k: buoys.plan(c, "p1", {"group": "x", "from": a, "to": b, "every": 2} | {("from" if i == "start" else i): v for i, v in k.items()})[0]                       # noqa: E731
    assert why() is None and why(to=a) == "a line needs two different ends" and why(to=[999, 0]) == "that is off the map" and why(to="Nowhere") == "that is off the map"
    assert "0.1 to 50" in why(every=0) and "0.1 to 50" in why(every=float("nan")) and "not so many" in why(kind="2x8") and why(start=["x", 1]) == "that is off the map"
    fly(g, p1=[{"do": "line", "group": "x", "from": a, "to": b, "every": 2}])
    assert "must be at a site" in why() and buoys.about(c, x)["line"]["to"] == b
    g.seat("p1").mods.append("unlimited_ship_communication")
    fly(g, p1=[{"do": "move", "group": "x", "to": None}])
    assert "line" not in x.flags and len(g.marks["buoys"]) >= 1


def test_the_orders_of_the_page():
    def sent(o):
        return tr.order_from_old(order_dict(old.parse([o]).orders[0]))
    assert sent({"type": "lay_buoy", "fleet_id": "x", "share": 40, "count": 3, "kind": "1x8"}) == {"do": "lay", "group": "x", "share": 40, "count": 3, "kind": "1x8"}
    assert sent({"type": "buoy_line", "fleet_id": "x", "start": "Vega", "to": [1, 2.5], "every": 2}) == {"do": "line", "group": "x", "from": "Vega", "to": [1, 2.5], "every": 2, "kind": None}
    assert sent({"type": "load_buoys", "fleet_id": "x", "aboard": {"1x8": 4}}) == {"do": "load", "group": "x", "aboard": {"1x8": 4}, "auto": False}
    made = tr.order_from_old({"type": "production", "colonies": [{"star": "Vega", "planet": 0, "buoys": {"1x8": 3}, "watch": 2}]})
    assert made["sites"] == [{"site": "Vega", "part": 0, "buoys": {"1x8": 3}, "watch": 2}]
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


def test_distances_are_told_in_units_also_in_games_from_before():
    from starfall import translate as tr
    assert tr.told("colonies can build buoys that see 2 hexes far") == "colonies can build buoys that see 2 units far"
    assert tr.told("orders may change in any hex") == "orders may change anywhere"
    assert tr.told("1 hex more") == "1 unit more" and tr.told(None) is None
