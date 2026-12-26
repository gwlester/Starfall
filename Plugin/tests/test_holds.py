"""Enhanced life support: transports for more than one million people."""
import pytest
from gamekit.engine import Context
from gamekit.state import Group
from games import ENGINE, later, new
from starfall.blocks import barrage, explore, holds, produce, sites, travel


@pytest.fixture
def table():
    g = later(4, 1, "life")
    home = max(g.settled("p1"), key=lambda p: p.store("population"))
    home.stores["population"], home.attrs["capacity"], home.since = 60, 60, g.round - 4
    for s in g.seats:
        s.mods, s.banked, s.info["color"] = [m for m in s.mods if not m.startswith("life")], {}, "#123456"
    for x in g.groups.values():
        x.flags.pop("loads", None)
    return g, home


def ctx_of(g, block="produce"):
    c = Context(ENGINE.pack, g, {})
    c.step = {**c.pack.blocks.get(block, {}), "block": block}
    return c


def ships(g, home, each):
    g.groups["t"] = Group("t", "p1", {"transport": len(each)}, g.sites[home.parent].pos, home.parent)
    holds.put(g.groups["t"], "transport", each)
    return g.groups["t"]


@pytest.mark.parametrize("techs, each", [([], [1] * 13), (["life_support_2"], [2] * 6 + [1]), (["life_support_2", "life_support_3"], [4, 4, 4, 1]),
                                         (["life_support_2", "life_support_3", "life_support_4"], [8, 5])])
def test_new_transports_are_as_big_as_the_research_allows(table, techs, each):
    g, home = table
    g.seat("p1").mods += techs
    c, before = ctx_of(g), set(g.groups)
    grown = produce.growth(c, home)
    assert produce.produce(c, "p1", home, {"send": 10}) == []                                 # 3 more come along
    x = g.groups[(set(g.groups) - before).pop()]
    ev = next(e for e in c.events if e["type"] == "production")
    assert x.units == {"transport": len(each)} and holds.loads(x, "transport") == each and holds.people(c, x) == 13
    assert ev["spent"] == len(each) and ev["built"] == {"transport": len(each)} and (ev["sent"], ev["bonus"]) == (10, 3)
    assert ("loads" in x.flags) == bool(techs) and home.store("population") == min(60, 60 + grown - 10)


def test_research_goes_level_by_level_and_works_at_once(table):
    g, home = table
    items = produce.rules(ctx_of(g))["upgrades"]
    assert [(items[f"life_support_{n}"]["level"], items[f"life_support_{n}"]["cost"]) for n in (2, 3, 4)] == [(1, 15), (2, 30), (3, 60)]
    assert produce.is_open(ctx_of(g), "p1", "life_support_2") and not produce.is_open(ctx_of(g), "p1", "life_support_3")
    c, before = ctx_of(g), set(g.groups)
    home.stores["factories"] = 40
    assert produce.produce(c, "p1", home, {"pay": {"life_support_2": 15}, "send": 6}) == []
    assert holds.loads(g.groups[(set(g.groups) - before).pop()], "transport") == [2, 2, 2, 2]


def test_games_with_expanded_technology_have_it_and_games_without_the_rule_do_not():
    pack = ENGINE.pack
    assert "life_support_2" not in pack.form({"rules": []}).blocks["produce"]["upgrades"]
    assert "life_support_4" in pack.form({"rules": ["life_support", "expanded_technology"]}).blocks["produce"]["upgrades"]
    g = later(12, 1, "plain")
    assert not any("loads" in x.flags for x in g.groups.values())


def test_people_land_from_the_emptiest_and_the_rest_stays_aboard(table):
    g, home = table
    x, c = ships(g, home, [8, 8, 3]), ctx_of(g, "land")
    home.stores["population"] = 5
    land = {"do": "land", "group": "t", "part": home.index}
    assert sites.check_orders(c, "p1", [land | {"count": 11}]) == []
    g.orders = {"p1": [land | {"count": 5}]}
    sites.Land().run(c)
    assert home.store("population") == 10 and x.units == {"transport": 2} and holds.loads(x, "transport") == [8, 6]
    g.orders = {"p1": [land | {"count": 99}]}
    sites.Land().run(c)
    assert home.store("population") == 24 and "t" not in g.groups


def test_splitting_and_merging_keep_who_is_aboard(table):
    g, home = table
    ships(g, home, [8, 4, 4, 1])
    c = ctx_of(g, "ask")
    assert travel.apply_orders(c, "p1", [{"do": "split", "group": "t", "new_id": "u", "units": {"transport": 2}}]) == []
    assert (holds.loads(g.groups["u"], "transport"), holds.loads(g.groups["t"], "transport")) == ([8, 4], [4, 1])        # the fullest go
    g.groups["s"] = Group("s", "p1", {"transport": 2, "scout": 1}, g.groups["t"].pos, home.parent)
    assert travel.apply_orders(c, "p1", [{"do": "merge", "groups": ["t", "u", "s"], "new_id": "m"}]) == []
    assert holds.loads(g.groups["m"], "transport") == [8, 4, 4, 1, 1, 1] and holds.people(c, g.groups["m"]) == 19
    assert travel.apply_orders(c, "p1", [{"do": "dissolve", "group": "m", "new_ids": {"transport": "a", "scout": "b"}}]) == []
    assert holds.loads(g.groups["a"], "transport") == [8, 4, 4, 1, 1, 1] and "loads" not in g.groups["b"].flags


def test_who_is_aboard_dies_with_the_ship(table):
    g, home = table
    x, c = ships(g, home, [8, 8, 8]), ctx_of(g, "battle_barrage")
    barrage.remove(c, [u for u in barrage.units_at(c, home.parent, "p1") if u.group == "t"][:2])
    assert holds.loads(x, "transport") == [8] and [(e["type"], e["seat"], e["count"]) for e in c.events] == [("people_lost", "p1", 16)]
    ships(g, home, [8, 1, 1])
    lost = []
    for _ in range(60):
        x = ships(g, home, [8, 1, 1])
        lost.append(holds.lose(c, x, "transport"))
        assert lost[-1] + holds.people(c, x) == 10
    assert 8 < lost.count(8) < 34                                                               # any of the three, by chance


def test_exploring_alone_can_cost_a_whole_ship(table):
    g, home = table
    star = next(s for s in g.top_sites() if "p1" not in s.known_by)
    for _ in range(30):
        x = ships(g, home, [8] * 6)
        x.site, x.arrived, star.known_by = star.id, g.round, []
        c = ctx_of(g, "explore")
        g.orders = {}
        explore.Explore().run(c)
        told = [e["count"] for e in c.events if e["type"] == "people_lost"]
        left = holds.people(c, g.groups["t"]) if "t" in g.groups else 0
        assert sum(told) + left == 48
        if told:
            return
    raise AssertionError("nobody was ever lost")


def test_a_player_sees_who_is_aboard_and_others_do_not(table):
    from starfall import translate as tr
    from starfall.blocks import fog
    g, home = table
    ships(g, home, [8, 3])
    f = {x["id"]: x for x in tr.view_to_old(fog.view(ctx_of(g, "ask"), "p1") | {"id": "g", "round": g.round})["fleets"] if x["mine"]}
    assert f["t"]["loads"] == {"transport": [8, 3]} and all("loads" not in x for i, x in f.items() if i != "t")
    g.groups["spy"] = Group("spy", "p2", {"scout": 1}, g.groups["t"].pos, home.parent)
    assert not any(x.get("loads") for x in fog.view(ctx_of(g, "ask"), "p2")["others"])


def test_computer_players_research_and_use_it():
    for seed in range(1, 6):
        g = later(30, seed, "life", races=True)
        if any("life_support_2" in s.mods for s in g.seats):
            return
    raise AssertionError("nobody ever wanted it")
