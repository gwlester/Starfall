"""What is remembered and worked out of others, and the tricks against it (an experiment: rule "foresight")."""
import json

import pytest
from gamekit.engine import Refused
from gamekit.geometry import dist
from starfall.blocks import ask, barrage, fog, foresight, plagues, travel
from test_passages import E, far_apart, put, settle, step

SEES = ["statistics", "forecasting", "census"]


def game(n=7, rules=("foresight",), p1=(), p2=()):
    g = E.new_game("standard", [{"entry": 1}, {"entry": 2}], seed=f"{n:032x}", options={"rules": list(rules)})
    g.round = 5
    g.groups.clear()
    g.seat("p1").mods += p1
    g.seat("p2").mods += p2
    return g


def view(g, sid="p2"):
    return fog.view(step(g, "ask"), sid)


def others(g, sid="p2"):
    return view(g, sid)["others"]


def part(g, name, sid="p2"):
    s = next(s for s in view(g, sid)["sites"] if s["id"] == name)
    return s["parts"][0], s.get("seen")


def remember(g, round_=None):
    g.round = round_ or g.round
    foresight.Remember().run(step(g, "foresight"))


def test_a_star_is_known_as_it_was_seen_last():
    g = game()
    a, b = far_apart(g)
    p = settle(g, a, "p1", shield=1)
    g.sites[a].known_by.append("p2")
    x = put(g, "x", "p2", {"scout": 1}, a)
    remember(g, 5)
    assert part(g, a)[0]["owner"] == "p1" and part(g, a)[1] is None
    x.site, x.pos = b, g.sites[b].pos
    p.clear()
    remember(g, 9)
    now, seen = part(g, a)
    assert (now["owner"], now["stores"], seen) == ("p1", {"shield": 1}, 5)                               # it is gone, and nobody says so
    x.site, x.pos = a, g.sites[a].pos
    assert part(g, a)[0]["owner"] is None
    x.site, x.pos = b, g.sites[b].pos
    remember(g, 10)
    p.owner, p.stores = "p1", {"population": 9}
    assert part(g, a)[0]["owner"] == "p1"                  # (it left before the end of the round: this is what it saw in round 5)


def test_without_the_rule_the_map_shows_what_is():
    g = game(rules=())
    a, _ = far_apart(g)
    p = settle(g, a, "p1")
    g.sites[a].known_by.append("p2")
    assert part(g, a)[0]["owner"] == "p1" and "foresight" not in view(g)
    p.clear()
    assert part(g, a)[0]["owner"] is None


def test_own_lost_colonies_and_those_of_the_eliminated_are_not_remembered():
    g = game()
    a, b = far_apart(g)
    p, q = settle(g, a, "p2"), settle(g, b, "p1")
    g.sites[b].known_by.append("p2")
    put(g, "x", "p2", {"scout": 1}, b)
    remember(g)
    p.clear()
    del g.groups["x"]
    assert part(g, a)[0]["owner"] is None and part(g, b)[0]["owner"] == "p1"
    g.seat("p1").status = "out"
    assert part(g, b)[0]["owner"] is None and q.owner


def test_what_a_player_is_told_does_not_depend_on_what_it_cannot_see():
    """The same view, word for word, whatever has become of the places it has left."""
    seen = []
    for change in (lambda p, g: None, lambda p, g: p.clear(), lambda p, g: p.stores.update(population=3, factories=40, shield=0), lambda p, g: setattr(p, "holder", "p1"), lambda p, g: setattr(p, "owner", "p1")):
        g = game(rules=("foresight", "bioweapons", "harvesting", "trade"), p2=[*SEES, "sanitation", "xenobiology"])
        a, b = far_apart(g)
        p = settle(g, a, "p1", shield=1)
        settle(g, b, "p2")
        g.sites[a].known_by.append("p2")
        g.seat("p2").met.append("p1")
        g.seat("p2").met_at["p1"] = {"turn": 1, "site": a}
        put(g, "x", "p2", {"scout": 1}, a)
        remember(g)
        g.groups["x"].site, g.groups["x"].pos = b, g.sites[b].pos
        g.round = 6
        change(p, g)
        seen.append(json.dumps(view(g), sort_keys=True, default=str))
    assert len(set(seen)) == 1


def test_a_refusal_tells_nothing():
    g = game(rules=("foresight", "bioweapons"))
    a, b = far_apart(g)
    b = min((s.id for s in g.top_sites() if s.id != a), key=lambda s: dist(g.sites[a].pos, g.sites[s].pos))
    settle(g, b, "p2")
    g.sites[a].opened = True
    g.sites[a].known_by.append("p2")
    x = put(g, "x", "p2", {"transport": 5}, a)
    p = settle(g, a, "p1")
    p.clear()
    remember(g)
    c = step(g, "ask")
    ask.Ask().run(c)
    r = next(r for r in g.requests if r.seat == "p2")
    act = [{"do": "land", "group": "x", "count": 5, "part": 0}]
    ask.Ask().answer(c, r, act)
    p.owner, p.stores = "p1", {"population": 9}            # (they are there now, and it sees that)
    x.site, x.pos = b, g.sites[b].pos
    ask.Ask().answer(c, r, [{"do": "move", "group": "x", "to": a}, *act])
    with pytest.raises(Refused):
        ask.Ask().answer(c, r, [{"do": "standing", "group": "x", "course": "Nowhere"}])


@pytest.mark.parametrize("mods,shown", [([], False), (SEES[:2], False), (SEES, True)])
def test_a_census_counts_people_where_one_is(mods, shown):
    g = game(p2=mods)
    a, b = far_apart(g)
    settle(g, a, "p1", factories=7, missile_bases=2)
    g.sites[a].known_by.append("p2")
    x = put(g, "x", "p2", {"scout": 1}, a)
    want = {"population": 50, "factories": 7, "missile_bases": 2} if shown else {}
    assert part(g, a)[0]["stores"] == want
    remember(g)
    x.site, x.pos = b, g.sites[b].pos
    assert part(g, a)[0]["stores"] == want


def test_statistics_add_up_what_was_seen():
    g = game()
    a, b = far_apart(g)
    settle(g, a, "p1"), settle(g, b, "p1")
    g.sites[a].known_by.append("p2")
    x = put(g, "x", "p2", {"scout": 1}, a)
    remember(g, 5)
    g.round = 9
    x.site, x.pos = None, (0, 0)
    assert view(g)["foresight"]["statistics"] is None
    g.seat("p2").mods.append("statistics")
    row = {"seat": "p1", "points": 3, "parts": 1, "sites": 1, "people": 0, "counted": 0, "oldest": 5}                      # (not a word of the colony it never saw)
    assert view(g)["foresight"]["statistics"] == [row]
    g.seat("p2").mods += ["forecasting", "census"]
    assert view(g)["foresight"]["statistics"] == [row]     # people are not counted afterwards
    x.site, x.pos = a, g.sites[a].pos
    assert view(g)["foresight"]["statistics"] == [row | {"people": 50, "counted": 1, "oldest": 9}]


def test_forecasts():
    g = game(rules=("foresight", "bioweapons"), p1=["shields"], p2=["statistics"])
    a, b = far_apart(g)
    settle(g, a, "p2")
    x = put(g, "x", "p1", {"cruiser": 2}, (g.sites[a].pos[0] + 5, g.sites[a].pos[1]))
    x.route, x.goal = [g.sites[a].pos], a
    g.seat("p1").banked = {"speed_3": 7, "speed_4": 0}
    assert not others(g) and not view(g)["foresight"]["foretold"]
    g.seat("p2").mods.append("forecasting")
    assert [(o["goal"], o["units"], o["site"]) for o in others(g)] == [(a, {"cruiser": 2}, None)] and not view(g)["foresight"]["foretold"]
    g.seat("p2").met.append("p1")
    f = view(g)["foresight"]["foretold"]["p1"]
    assert f["pays"] == {"speed_3": 7}
    x.route, x.goal = [g.sites[b].pos], b                  # not bound for it: nothing is told
    assert not others(g)
    g.seat("p1").mods.append("false_course")
    x.standing["course"] = a
    assert [o["goal"] for o in others(g)] == [a]           # a threat that is none
    x.route, x.goal = [g.sites[a].pos], a
    x.standing["course"] = b
    assert not others(g)                                   # and one that nobody is told of
    x.site, x.pos = a, g.sites[a].pos
    assert [o["goal"] for o in others(g)] == [b]
    x.standing.clear()
    assert [o["goal"] for o in others(g)] == [""]
    x.standing["course"] = a                               # (it is there: this would give the trick away)
    assert "goal" not in others(g)[0]
    g.seat("p2").mods.append("census")
    assert [o["goal"] for o in others(g)] == [a]


def test_forecasts_show_where_a_fleet_came_from():
    g = game(rules=("foresight", "cloaking"))
    a, b = far_apart(g)
    c0 = next(s.id for s in g.top_sites() if s.id not in (a, b))
    settle(g, a, "p2")
    x = put(g, "x", "p1", {"cruiser": 2}, a)
    shown = lambda: others(g)[0].get("origin")             # noqa: E731
    x.left = b
    assert shown() is None
    g.seat("p2").mods.append("forecasting")
    assert shown() == b and "goal" not in others(g)[0]
    x.left = a
    assert shown() is None
    x.left = None                                          # new, or out of a passage: nothing is told, and nothing that there is nothing to tell
    assert shown() is None
    g.seat("p1").mods.append("false_course")
    assert shown() is None
    x.left = b
    assert shown() == ""
    x.standing["origin"] = c0
    assert shown() == c0
    x.standing["origin"] = a
    assert shown() is None
    g.seat("p1").mods.append("low_emissions")
    x.standing["origin"] = c0
    assert set(others(g)[0]) == {"owner", "units", "pos", "site", "dim"}
    g.seat("p2").mods += ["census", "deep_scan"]
    assert shown() == b


def test_a_real_move_leaves_its_origin():
    g = game(p2=["forecasting"])
    a, b = far_apart(g)
    settle(g, b, "p2")
    x = put(g, "x", "p1", {"scout": 1}, a)
    x.route, x.goal = [g.sites[b].pos], b
    c = step(g, "move")
    travel.MoveTogether().run(c)
    assert x.pos != g.sites[a].pos and [(o["origin"], o.get("goal")) for o in others(g)] == [(a, x.goal)]


@pytest.mark.parametrize("how,units", [("as_is", {"cruiser": 3, "scout": 1}), ("stronger", {"cruiser": 6, "scout": 2}), ("weaker", {"cruiser": 2, "scout": 1})])
def test_false_signals(how, units):
    g = game()
    a, _ = far_apart(g)
    settle(g, a, "p2")
    x = put(g, "x", "p1", {"cruiser": 3, "scout": 1}, a)
    g.seat("p1").standing["signals"] = how
    seen = lambda: others(g)[0]["units"]                   # noqa: E731
    assert seen() == x.units and "signals" not in view(g, "p1")["mine"][0]
    g.seat("p1").mods.append("false_signals")
    assert seen() == units and view(g, "p1")["mine"][0]["signals"] == how and view(g, "p1")["mine"][0]["units"] == {"cruiser": 3, "scout": 1}
    x.arrived = g.round
    c = step(g, "sight")
    travel.Sight().run(c)
    assert [e["units"] for e in c.events if e["type"] == "sighting"] == [units]
    g.seat("p2").mods.append("statistics")
    assert seen() == units
    g.seat("p2").mods.append("forecasting")
    assert seen() == x.units


def test_a_battle_shows_the_truth_to_those_who_fought():
    g = game(p1=["false_signals"])
    a, _ = far_apart(g)
    settle(g, a, "p2")
    put(g, "x", "p1", {"dreadnought": 4}, a), put(g, "y", "p2", {"scout": 1}, a)
    g.seat("p1").standing["signals"] = "weaker"
    assert others(g)[0]["units"] == {"dreadnought": 2}
    c = step(g, "battle_barrage")
    barrage.BattleBarrage().run(c)
    g.round += 1
    assert others(g)[0]["units"] == {"dreadnought": 4}
    g.round += 1
    assert others(g)[0]["units"] == {"dreadnought": 2}


def test_with_low_emissions_the_trick_is_about_being_armed():
    g = game(rules=("foresight", "cloaking"), p1=["false_signals", "low_emissions"])
    a, _ = far_apart(g)
    settle(g, a, "p2")
    x = put(g, "x", "p1", {"scout": 1}, a)
    for how, units, dim in (("as_is", {"scout": 1}, "other"), ("stronger", {"scout": 1}, "armed"), ("weaker", {"cruiser": 1}, "other"), ("as_is", {"cruiser": 1}, "armed")):
        g.seat("p1").standing["signals"], x.units = how, units
        assert others(g)[0]["dim"] == dim
    g.seat("p1").standing["signals"] = "stronger"
    g.seat("p2").mods.append("deep_scan")
    assert others(g)[0]["units"] == {"cruiser": 1}


def test_charts_that_are_traded_are_as_old_as_they_are():
    g = game(rules=("foresight", "bioweapons"))
    a, b = far_apart(g)
    c0 = next(s.id for s in g.top_sites() if s.id not in (a, b))
    host, far, third = settle(g, a, "p2"), settle(g, b, "p1", shield=1), settle(g, c0, "p1")
    g.sites[c0].known_by.append("p2")
    put(g, "x", "p1", {"scout": 1}, a).flags["log"] = [b, c0]
    g.marks["seen"] = {"p1": {s: {"round": n, "parts": {"0": {"owner": "p1", "stores": {}}}} for s, n in ((b, 3), (c0, 4))}, "p2": {c0: {"round": 2, "parts": {}}}}
    far.clear(), third.clear()
    c = step(g, "plagues", "trade")
    plagues.Plagues()._trade(c)
    e = next(e for e in c.events if e["type"] == "told" and e["seat"] == "p2")
    assert e["sites"] == [b] and e["fresh"] == [c0] and host.owner == "p2"
    assert part(g, b)[0]["owner"] == "p1" and part(g, b)[1] == 3 and part(g, c0)[0]["owner"] == "p1" and part(g, c0)[1] == 4
    c = step(g, "plagues", "trade")
    plagues.Plagues()._trade(c)
    assert not c.events                                    # nothing new


def test_the_pages_get_it_in_their_own_words():
    from starfall import orders, translate as tr
    from starfall.play import order_dict
    g = game(p1=["false_signals", "false_course"], p2=SEES)
    a, b = far_apart(g)
    for s in g.seats:
        s.info["color"] = "#123456"
        s.met = [o.id for o in g.seats if o is not s]
        s.met_at = {o: {"turn": 1, "site": a} for o in s.met}
    settle(g, a, "p1", factories=3), put(g, "x", "p1", {"scout": 1}, a)
    g.sites[a].known_by.append("p2")
    put(g, "y", "p2", {"scout": 1}, a)
    act = tr.order_from_old(order_dict(orders.parse([{"type": "standing", "fleet_id": "x", "signals": "weaker", "course": b, "origin": a}]).orders[0]))
    assert {k: v for k, v in act.items() if v is not None} == {"do": "standing", "group": "x", "signals": "weaker", "course": b, "origin": a} and ask.check_standing(step(g, "ask"), act) is None
    g.groups["x"].standing |= {"signals": "weaker", "course": b, "origin": b}
    v = {s: tr.view_to_old(view(g, s) | {"id": "g", "round": 5}) for s in ("p1", "p2")}
    json.dumps(v)
    mine = next(f for f in v["p1"]["fleets"] if f["mine"])
    assert mine["signals"] == "weaker" and mine["course"] == mine["origin"] == b and v["p1"]["foresight"] == {"level": 0, "statistics": None, "foretold": {}}
    g.seat("p2").mods.remove("census")
    assert [f["came_from"] for f in tr.view_to_old(view(g) | {"id": "g", "round": 5})["fleets"] if not f["mine"]] == [b]
    assert next(s for s in v["p2"]["systems"] if s["name"] == a)["planets"][0]["colony"] == {"owner": "p1", "shield": False, "population": 50, "factories": 3, "missile_bases": 0, "adv_missile_bases": 0}
    assert v["p2"]["foresight"]["statistics"] == [{"player": "p1", "points": 3, "colonies": 1, "stars": 1, "population": 50, "counted": 1, "oldest": 5}]
    assert v["p2"]["foresight"]["foretold"]["p1"]["techs"][-2:] == ["false_signals", "false_course"]


@pytest.mark.parametrize("rules", [["foresight"], ["foresight", "bioweapons", "cloaking", "trade", "harvesting", "gates", "interdiction", "terraforming", "disasters"]])
def test_whole_games_of_computer_players(rules):
    from starfall.plugin import PLUGIN
    g = E.new_game("standard", [{"entry": i + 1, "ai": lv} for i, lv in enumerate(("aggressive", "balanced", "cautious", "cowardly"))], seed=f"{3:032x}", options={"rules": rules})
    for s in g.seats:
        s.mods += [*SEES[:2], "false_signals", "masks", "illusions"]
    refused = 0
    while g.stage != "finished" and g.round < 40:
        if not g.requests:
            refused += sum(e["type"] == "order_rejected" for e in E.run(g))
            continue
        r = g.requests[0]
        g, ev = E.submit(g, r.seat, PLUGIN.ai[g.seat(r.seat).ai](E, r.seat, None)[0](g, r), r.id)
        refused += sum(e["type"] == "order_rejected" for e in ev)
    assert g.round == 40 and not refused and len(json.dumps(g.to_dict())) < 400_000


# -- masks and winning people over -----------------------------------------------------------------------------------------------------

WALLS = {"shield": 1, "missile_bases": 4, "factories": 7}


def masked(kind, n=7, rules=("foresight",), p2=("statistics", "forecasting", "census")):
    """A colony of p1 with a mask, and a fleet of p2 there."""
    g = game(n, rules, p1=["masks"], p2=p2)
    a, b = far_apart(g)
    p = settle(g, a, "p1", **WALLS)
    g.sites[a].known_by.append("p2")
    settle(g, b, "p2")
    p.flags["mask"] = kind
    return g, a, p, put(g, "x", "p2", {"cruiser": 3}, a)


def test_masks_show_something_else():
    for kind, want in (("weak", ("p1", {"population": 17, "factories": 7})), ("strong", ("p1", {"shield": 1, "missile_bases": 20, "population": 60, "factories": 7})), ("uninhabited", (None, {}))):
        g, a, p, x = masked(kind)
        q = part(g, a)[0]
        assert (q["owner"], q["stores"]) == want
        remember(g)
        x.site, x.pos = None, (0, 0)
        q = part(g, a)[0]
        assert (q["owner"], q["stores"]) == want                                                           # and so it is remembered
        x.site, x.pos = a, g.sites[a].pos
        g.seat("p2").mods.append("assimilation")
        assert part(g, a)[0]["stores"] == p.stores
        mine = next(s for s in view(g, "p1")["sites"] if s["id"] == a)["parts"][0]
        assert mine["mask"] == kind and mine["stores"] == p.stores
    g, a, p, _ = masked("weak", p2=())
    assert part(g, a)[0]["stores"] == {}                   # without a census only the shield is missing


def test_a_mask_of_a_captured_colony_falls():
    g, a, p, _ = masked("uninhabited")
    p.holder = "p2"
    assert part(g, a)[0]["owner"] == "p1"
    remember(g)
    assert "mask" not in p.flags


RULES = ["foresight", "bioweapons", "cloaking", "trade", "harvesting", "gates", "interdiction", "terraforming"]


@pytest.mark.parametrize("units", [{"scout": 1}, {"cruiser": 3}, {"trader_small": 1}])
def test_nothing_gives_an_uninhabited_colony_away(units):
    """A whole round at the star, with nobody there and with a colony that looks like nobody: the other is told the same, word for word."""
    said = []
    for real in (False, True):
        g = E.new_game("standard", [{"entry": 1}, {"entry": 2}], seed=f"{5:032x}", options={"rules": RULES})
        while not g.requests or g.requests[0].kind == "buy":
            g = E.submit(g, g.requests[0].seat, g.requests[0].default, g.requests[0].id)[0] if g.requests else (E.run(g), g)[1]
        g.round = 7
        g.groups.clear()
        g.seat("p1").mods.append("masks")
        g.seat("p2").mods += SEES
        a, b = far_apart(g)
        p = settle(g, a, "p1", factories=9, missile_bases=5)
        p.flags |= {"mask": "uninhabited", "log": [b]}
        g.sites[a].known_by.append("p2")
        settle(g, b, "p2"), settle(g, next(s.id for s in g.top_sites() if s.id not in (a, b)), "p1")          # (p1 is still in the game without the one)
        if not real:
            p.clear()
        x = put(g, "x", "p2", units, a)                    # (it has just come)
        x.arrived = 7
        if "trader_small" in units:
            x.flags |= {"trade": {"stops": [b, a], "next": 1}, "cargo": {"food": 1}, "from": b}
        ev = []
        while g.round == 7:
            if g.requests:
                g, more = E.submit(g, g.requests[0].seat, [], g.requests[0].id)
            else:
                more = E.run(g)
            ev += more
        said.append(json.dumps([fog.report(step(g, "ask"), "p2", ev), view(g)], sort_keys=True))
        if real:                                           # p1 knows of the visitor, and p2 of nobody
            assert p.parent == a and g.sites[a + "/0"].owner == "p1" and "p1" not in g.seat("p2").met and "p2" in g.seat("p1").met
            assert [e["by"] for e in fog.report(step(g, "ask"), "p1", ev) if e["type"] == "sighting"] == ["p2"]
    assert said[0] == said[1]


def test_a_disaster_behind_a_mask_is_not_reported():
    from starfall.blocks import mishaps
    g, a, p, _ = masked("uninhabited", rules=("foresight", "disasters"))
    p.stores["shield"] = 0
    other = type(p)(f"{a}/1", "planet", parent=a, index=1, attrs=dict(p.attrs), owner="p1", since=1, stores={"population": 30})
    g.sites[other.id] = other
    c = step(g, "mishaps")
    sweep = next(k for k in c.step["kinds"].items() if k[1]["does"] == "sweep")
    strike = next(k for k in c.step["kinds"].items() if k[1]["does"] == "strike")
    mishaps.Mishaps()._sweep(c, g.sites[a], *sweep)
    e = fog.report(c, "p2", c.events)[0]
    assert [x["part"] for x in e["settled"]] == [1] and "unseen" not in e and [x["part"] for x in fog.report(c, "p1", c.events)[0]["settled"]] == [0, 1]
    other.clear()
    c = step(g, "mishaps")
    mishaps.Mishaps()._sweep(c, g.sites[a], *sweep)
    assert "p1" not in json.dumps(fog.report(c, "p2", c.events)) and p.store("population") < 50
    c = step(g, "mishaps")
    mishaps.Mishaps()._strike(c, p, *strike)
    assert c.events and not fog.report(c, "p2", c.events)


def test_whoever_tries_to_settle_there_finds_out_and_may_attack_then():
    from starfall.blocks import sites
    g, a, p, x = masked("uninhabited")
    p.stores.pop("shield"), p.stores.pop("missile_bases")
    c = step(g, "siege")
    barrage.Siege().run(c)
    assert not c.events and p.holder is None
    x.units["transport"] = 3
    g.orders = {"p2": [{"do": "land", "group": "x", "count": 3, "part": 0}]}
    assert not sites.check_orders(step(g, "ask"), "p2", g.orders["p2"])
    c = step(g, "land")
    sites.Land().run(c)
    assert [e["type"] for e in c.events] == ["land_failed"] and "mask" in c.events[0]["reason"] and x.units["transport"] == 3
    assert part(g, a)[0]["owner"] == "p1"
    g.round += 4
    assert part(g, a)[0]["owner"] == "p1"
    g.round += 1
    assert part(g, a)[0]["owner"] is None
    g.round -= 1
    barrage.Siege().run(step(g, "siege"))
    assert p.holder == "p2"


def test_a_capital_cannot_look_uninhabited():
    g, a, p, _ = masked("uninhabited", rules=("foresight", "capitals"))
    g.marks["capitals"]["p1"] = {"site": a, "part": 0, "home": a}
    assert part(g, a)[0]["owner"] == "p1" and foresight.mask_offer(step(g, "ask"), "p1", p)["kinds"] == ["weak", "strong"]


def test_a_mask_is_paid_for_at_each_production():
    from starfall.blocks import produce
    g = game(p1=["masks"])
    a, _ = far_apart(g)
    p = settle(g, a, "p1")
    offer = lambda: produce.offers(step(g, "produce"), "p1")[0]                                              # noqa: E731
    assert produce.is_due(step(g, "produce"), p) and offer()["mask"] == {"now": None, "cost": 3, "kinds": ["weak", "strong", "uninhabited"]}
    income = offer()["income"]
    do = lambda e: produce.produce(step(g, "produce"), "p1", p, e)                                           # noqa: E731
    keep = dict(p.stores)
    assert do({"mask": "weak", "units": {"scout": income}}) and do({"mask": "pink"})
    p.stores = dict(keep)
    assert not do({"mask": "weak"}) and p.flags["mask"] == "weak"
    p.stores = dict(keep)
    c = step(g, "produce")
    assert not produce.produce(c, "p1", p, {}) and p.flags["mask"] == "weak" and c.events[-1]["spent"] == 3 and c.events[-1]["mask"] == "weak"
    p.last_paid["p1"] = "speed_3"
    p.stores = dict(keep)
    assert sum(produce.fallback(step(g, "produce"), "p1", p)["pay"].values()) <= income - 3
    p.stores = {"population": 1}
    c = step(g, "produce")
    assert not produce.produce(c, "p1", p, {}) and "mask" not in p.flags and "mask_fell" in [e["type"] for e in c.events]
    p.flags["mask"] = "weak"
    p.stores = dict(keep)
    assert not do({"mask": "none"}) and "mask" not in p.flags
    g.seat("p1").mods.remove("masks")
    assert do({"mask": "weak"})


def test_people_are_won_over():
    from starfall.blocks import produce
    g = game(p1=["assimilation"])
    a, b = far_apart(g)
    p = settle(g, a, "p2")
    p.holder, p.held_since = "p1", 1
    g.sites[a].known_by.append("p1")
    put(g, "x", "p1", {"cruiser": 3}, a), settle(g, b, "p2")
    order = {"do": "win_over", "site": a, "part": 0}
    g.round = 21
    assert produce.pays(step(g, "produce"), p)

    def turn(orders=()):
        g.round += 1
        g.orders = {"p1": list(orders)}
        c = step(g, "win_over")
        foresight.WinOver().run(c)
        return c.events
    assert not foresight.check_orders(step(g, "ask"), "p1", [order]) and foresight.check_orders(step(g, "ask"), "p2", [order])
    ev = turn([order])
    assert ev[0]["how"] == "begun" and ev[0]["seats"] == ["p1", "p2"] and ev[0]["left"] == 12 and not produce.pays(step(g, "produce"), p)
    assert not turn() and not turn([order])                # (told twice: once is enough)
    assert [next(s for s in view(g, w)["sites"] if s["id"] == a)["parts"][0]["winning"] for w in ("p1", "p2")] == [10, 10]
    y = put(g, "y", "p2", {"cruiser": 1}, a)
    assert turn()[0]["how"] == "again" and not turn()
    y.units = {"scout": 1}                                 # (unarmed)
    for _ in range(11):
        assert not turn()
    assert turn()[0]["how"] == "done" and p.owner == "p1" and p.holder is None and "won" not in p.flags and produce.pays(step(g, "produce"), p)
    p.owner, p.holder = "p2", "p1"
    turn([order])
    assert turn([{**order, "stop": True}])[0]["how"] == "stopped" and "won" not in p.flags
    turn([order])
    p.holder = None
    assert not turn() and "won" not in p.flags
    assert turn([order])[0]["type"] == "win_failed"


def test_masks_and_assimilation_in_the_words_of_the_pages():
    from starfall import orders, translate as tr
    from starfall.play import order_dict
    act = tr.order_from_old(order_dict(orders.parse([{"type": "assimilate", "star": "Vega", "planet": 0}]).orders[0]))
    assert act == {"do": "win_over", "site": "Vega", "part": 0, "stop": False}
    assert tr.order_from_old({"type": "production", "colonies": [{"star": "Vega", "planet": 0, "mask": "weak"}]})["sites"] == [{"site": "Vega", "part": 0, "mask": "weak"}]
    e = tr.event_to_old({"type": "winning", "how": "begun", "seats": ["p1"], "site": "Vega", "part": 0, "owner": "p2", "by": "p1", "left": 12, "round": 3})
    assert e == {"type": "assimilation", "how": "begun", "participants": ["p1"], "star": "Vega", "planet": 0, "owner": "p2", "by": "p1", "left": 12, "turn": 3}


# -- illusions ------------------------------------------------------------------------------------------------------------------------

def ghost(g, i, owner, units, name):
    x = put(g, i, owner, units, name)
    x.flags["phantom"] = True
    return x


def ready(n=5, rules=("foresight",)):
    """A game after its opening, before the orders of round 7: (game, star of p1, star of p2, the one next to it)."""
    g = E.new_game("standard", [{"entry": 1}, {"entry": 2}], seed=f"{n:032x}", options={"rules": list(rules)})
    while not g.requests or g.requests[0].kind == "buy":
        g = E.submit(g, g.requests[0].seat, g.requests[0].default, g.requests[0].id)[0] if g.requests else (E.run(g), g)[1]
    g.round = 7
    g.groups.clear()
    g.seat("p1").mods += ["false_signals", "false_course", "masks", "illusions"]
    a, b = far_apart(g)
    near = min((s.id for s in g.top_sites() if s.id not in (a, b)), key=lambda s: dist(g.sites[s].pos, g.sites[b].pos))
    settle(g, a, "p1"), settle(g, b, "p2")
    return g, a, b, near


def play(g, orders=None):
    """One round: (game, events)."""
    ev, now = [], g.round
    while g.round == now:
        if g.requests:
            q = g.requests[0]
            g, more = E.submit(g, q.seat, (orders or {}).get(q.seat, []), q.id)
        else:
            more = E.run(g)
        ev += more
    return g, ev


def told(g, ev, sid="p2"):
    return json.dumps([fog.report(step(g, "ask"), sid, ev), view(g, sid)], sort_keys=True)


@pytest.mark.parametrize("where", ["on its way", "at its colony", "seen by sensors"])
def test_a_phantom_fleet_is_told_like_a_real_one(where):
    """Word for word, before and after a whole round."""
    said = []
    for real in (True, False):
        g, a, b, near = ready(rules=RULES)
        g.seat("p2").mods += [*SEES, "deep_scan"][:4 if where == "seen by sensors" else 3]
        g.seat("p1").standing["siege"] = {"attack": False}
        x0, y0 = g.sites[b].pos
        x = put(g, "x", "p1", {"cruiser": 5}, {"on its way": (x0 + 9, y0), "at its colony": (x0 + 2, y0), "seen by sensors": (x0 + 3.5, y0 + 1)}[where])
        x.route, x.goal, x.left = ([(x0 + 3.5, y0 + 40)], None, a) if where == "seen by sensors" else ([(x0, y0)], b, a)
        if not real:
            x.flags["phantom"] = True
        assert any(o["units"] for o in others(g))
        before = json.dumps(view(g), sort_keys=True)
        g, ev = play(g)
        said.append(before + told(g, ev))
        if where == "at its colony":
            assert g.groups["x"].site == b and '"sighting"' in said[-1]
    assert said[0] == said[1]


def test_a_phantom_fleet_does_nothing():
    from starfall.blocks import tally
    g, a, b, near = ready()
    base = json.dumps(view(g, "p1")["score"])
    ghost(g, "x", "p1", {"cruiser": 5}, b).arrived = 7
    v = view(g, "p1")
    assert not v["others"] and not next((s["known"] for s in v["sites"] if s["id"] == b), False) and json.dumps(v["score"]) == base and v["mine"][0]["phantom"]
    c = step(g, "ask")
    assert not barrage.armed_at(c, b, "p1") and tally.controllers(c, g.sites[f"{b}/0"]) == ["p2"]
    for a_, why in (({"do": "split", "group": "x", "units": {"cruiser": 1}, "new_id": "n"}, "reorganized"), ({"do": "land", "group": "x", "count": 1, "part": 0}, "carries nobody")):
        with pytest.raises(Refused, match=why):
            E.submit(g, "p1", [a_])
    g, ev = play(g)
    assert "p1" not in g.sites[b].known_by and "p2" not in g.seat("p1").met and "p1" in g.seat("p2").met and g.groups["x"].units == {"cruiser": 5}
    assert not [e for e in ev if e["type"] in ("explored", "battle", "siege")]
    g, ev = play(g)                                        # it stood there for a round, and did not attack
    assert "x" not in g.groups and [(e["seat"], e["how"]) for e in ev if e["type"] == "illusion"] == [("p1", "stood"), ("p2", "stood")]


def test_a_phantom_fleet_ends_in_its_first_battle_and_stops_only_those_who_believe_in_it():
    for believes in (True, False):
        g, a, b, near = ready()
        if not believes:
            g.seat("p2").mods += [*SEES, "assimilation"]
        ghost(g, "x", "p1", {"dreadnought": 5}, near)
        y = put(g, "y", "p2", {"cruiser": 1}, near)
        assert bool([o for o in others(g) if o["units"]]) == believes
        c = step(g, "move_together")
        assert travel._enemy_there(c, {}, y, near, 0) == believes
        g, ev = play(g)
        ends = [(e["seat"], e["how"], e["owner"]) for e in ev if e["type"] == "illusion"]
        assert ends == ([("p1", "battle", "p1"), ("p2", "battle", "p1")] if believes else []) and ("x" in g.groups) != believes
        assert "y" in g.groups and not [e for e in ev if e["type"] == "battle"]


def phantom_colony(look="strong", n=5):
    g, a, b, near = ready(n)
    p = settle(g, near, "p1")
    p.clear()
    g.sites[near].known_by.append("p2")
    g.marks["illusions"] = {"sites": {p.id: {"owner": "p1", "look": look}}, "away": []}
    return g, near, p


def test_a_phantom_colony_looks_like_one():
    for look, stores in (("strong", {"shield": 1, "missile_bases": 20, "factories": 10, "population": 60}), ("weak", {"population": 15})):
        said = []
        for real in (True, False):
            g, near, p = phantom_colony(look)
            g.seat("p2").mods += SEES
            if real:
                g.marks["illusions"]["sites"].clear()
                p.owner, p.since, p.stores = "p1", 1, dict(stores)
            put(g, "y", "p2", {"scout": 1}, near).arrived = 7
            before = json.dumps(view(g), sort_keys=True)
            g, ev = play(g)
            said.append(before + told(g, ev))
            assert "p1" in g.seat("p2").met and ("p2" in g.seat("p1").met) == real
        assert said[0] == said[1]
        assert view(g, "p1")["foresight"]["illusions"]["sites"] == [{"site": near, "part": 0, "look": look}]
        g.seat("p2").mods.append("assimilation")
        assert part(g, near)[0]["owner"] is None


def test_a_phantom_colony_ends_when_it_is_attacked_or_settled():
    g, near, p = phantom_colony()
    put(g, "y", "p2", {"cruiser": 1}, near)
    g, ev = play(g)
    assert [(e["seat"], e["how"], e["part"]) for e in ev if e["type"] == "illusion"] == [("p1", "siege", 0), ("p2", "siege", 0)] and part(g, near)[0]["owner"] is None
    g, near, p = phantom_colony()
    p.owner, p.stores = "p2", {"population": 5}            # (p1 cannot know)
    g, ev = play(g)
    assert g.marks["illusions"]["sites"] and not [e for e in ev if e["type"] == "illusion"] and part(g, near)[0]["owner"] == "p2"
    put(g, "z", "p1", {"scout": 1}, near)
    g, ev = play(g)
    assert not g.marks["illusions"]["sites"] and [(e["seat"], e["how"]) for e in ev if e["type"] == "illusion"] == [("p1", "settled")]


def test_illusions_are_made_at_production_and_dispelled():
    g, a, b, near = ready()
    c0 = min((s.id for s in g.top_sites() if s.id != a), key=lambda s: dist(g.sites[s].pos, g.sites[a].pos))
    settle(g, c0, "p1").clear()                            # an empty place nearby
    far = settle(g, near, "p1")
    far.clear()
    g.round = 9
    entry = lambda *i: [{"do": "produce", "sites": [{"site": a, "part": 0, "illusions": list(i)}]}]                                             # noqa: E731
    fleet = {"unit": "corvette", "count": 10}
    with pytest.raises(Refused, match="at most 0 more"):
        E.submit(g, "p1", entry(fleet))
    others_ = [s.id for s in g.top_sites() if s.id not in (a, b, c0, near)][:5]
    for s in others_:
        settle(g, s, "p1").since = 8
    row = next(r for r in view(g, "p1")["producing"])["illusions"]
    assert row["left"] == 2 and row["cost"] == 10 and row["units"][:2] == ["scout", "corvette"] and "cruiser" not in row["units"]
    if dist(g.sites[c0].pos, g.sites[a].pos) <= 4:
        assert {"site": c0, "part": 0} in view(g, "p1")["foresight"]["illusions"]["places"]
    colony = {"site": c0, "part": 0, "look": "weak"}
    for bad, why in (({"unit": "dreadnought", "count": 1}, "no illusion can show"), ({"unit": "corvette", "count": 11}, "1 to 10"), ({"unit": "corvette", "count": True}, "1 to 10"), ({**colony, "look": "pink"}, "look must"), ({**colony, "site": a}, "empty place")):
        with pytest.raises(Refused, match=why):
            E.submit(g, "p1", entry(bad))
    with pytest.raises(Refused):
        E.submit(g, "p1", entry(colony, colony))
    g, ev = play(g, {"p1": entry(fleet, colony)})
    made = next(e for e in ev if e["type"] == "production" and e["site"] == a)
    assert made["illusions"] == 2 and made["spent"] >= 20
    x = next(x for x in g.groups.values() if "phantom" in x.flags)
    assert x.units == {"corvette": 10} and x.site == a and view(g, "p1")["foresight"]["illusions"]["used"] == 2
    E.run(g)
    with pytest.raises(Refused, match="no illusion of yours"):
        E.submit(g, "p2", [{"do": "dispel", "group": x.id}])
    g, ev = play(g, {"p1": [{"do": "dispel", "group": x.id}, {"do": "dispel", "site": c0, "part": 0}]})
    assert x.id not in g.groups and not g.marks["illusions"]["sites"] and view(g, "p1")["foresight"]["illusions"]["used"] == 0


def test_the_illusions_of_somebody_who_is_out_end():
    g, near, p = phantom_colony()
    ghost(g, "x", "p1", {"cruiser": 1}, near)
    for q in g.settled("p1"):
        q.clear()
    g, ev = play(g)
    assert g.seat("p1").status == "out" and not g.groups and not g.marks["illusions"]["sites"]


def test_illusions_in_the_words_of_the_pages():
    from starfall import orders, translate as tr
    from starfall.play import order_dict
    old = lambda d: tr.order_from_old(order_dict(orders.parse([d]).orders[0]))                               # noqa: E731
    assert {k: v for k, v in old({"type": "dispel", "fleet_id": "x"}).items() if v is not None} == {"do": "dispel", "group": "x"}
    assert {k: v for k, v in old({"type": "dispel", "star": "Vega", "planet": 0}).items() if v is not None} == {"do": "dispel", "site": "Vega", "part": 0}
    e = old({"type": "production", "colonies": [{"star": "Vega", "planet": 0, "illusions": [{"ship": "scout", "count": 2}, {"star": "Mira", "planet": 1, "look": "weak"}]}]})
    assert e["sites"][0]["illusions"] == [{"unit": "scout", "count": 2}, {"site": "Mira", "part": 1, "look": "weak"}]
    g, near, p = phantom_colony()
    for s in g.seats:
        s.info["color"] = "#123456"
    f = tr.view_to_old(view(g, "p1") | {"id": "g", "round": 7})["foresight"]["illusions"]
    assert f["colonies"] == [{"star": near, "planet": 0, "look": "strong"}] and f["used"] == 1
