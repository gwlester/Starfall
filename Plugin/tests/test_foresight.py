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
        s.mods += [*SEES[:2], "false_signals"]
    refused = 0
    while g.stage != "finished" and g.round < 40:
        if not g.requests:
            refused += sum(e["type"] == "order_rejected" for e in E.run(g))
            continue
        r = g.requests[0]
        g, ev = E.submit(g, r.seat, PLUGIN.ai[g.seat(r.seat).ai](E, r.seat, None)[0](g, r), r.id)
        refused += sum(e["type"] == "order_rejected" for e in ev)
    assert g.round == 40 and not refused and len(json.dumps(g.to_dict())) < 400_000
