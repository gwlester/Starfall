"""Cloaked fleets, fleets seen unclearly, and the sensors against both (an experiment: rule "cloaking")."""
import json
import pytest
from starfall.blocks import ask, barrage, cloak, explore, fog, mishaps, sites, tally, travel
from starfall.blocks.ask import Meet
from test_passages import E, far_apart, put, settle, step

STEALTH = ["low_emissions", "cloaking_device"]


def game(n=7, rules=("cloaking",), mods=STEALTH):
    g = E.new_game("standard", [{"entry": 1}, {"entry": 2}], seed=f"{n:032x}", options={"rules": list(rules)})
    g.round = 5
    g.groups.clear()
    g.seat("p1").mods += mods
    g.seat("p1").standing["cloak"] = "on"
    return g


def types(c):
    return [e["type"] for e in getattr(c, "events", [])]


def others(g, sid="p2"):
    return fog.view(step(g, "ask"), sid)["others"]


@pytest.mark.parametrize("units,order,mods,hidden", [({"corvette": 3, "scout": 1}, "on", STEALTH, True), ({"survey_ship": 1}, "on", STEALTH, True), ({"corvette": 3}, "off", STEALTH, False),
                                                     ({"cruiser": 1, "scout": 1}, "on", STEALTH, False), ({"transport": 1}, "on", STEALTH, False), ({"scout": 1}, "on", ["low_emissions"], False)])
def test_who_can_be_cloaked(units, order, mods, hidden):
    g = game(mods=mods)
    a, _ = far_apart(g)
    settle(g, a, "p2")
    x = put(g, "x", "p1", units, a)
    x.standing["cloak"] = order                            # (what the fleet is told counts more than what all are told)
    c = step(g, "ask")
    assert cloak.veiled(c, x) == hidden and bool(others(g)) != hidden
    assert not cloak.veiled(step(game(rules=()), "ask"), x)


def test_unclear_fleets_are_seen_as_one_and_only_whether_they_are_armed():
    g = game(mods=["low_emissions"])
    a, b = far_apart(g)
    settle(g, a, "p2"), settle(g, b, "p2")
    put(g, "x", "p1", {"scout": 2}, a), put(g, "y", "p1", {"dreadnought": 4}, a), put(g, "z", "p1", {"transport": 9}, b)
    seen = {o["site"]: o for o in others(g)}
    assert len(others(g)) == 2 and seen[a]["dim"] == "armed" and seen[b]["dim"] == "other" and not seen[a]["units"] and not seen[b]["units"]
    assert "dreadnought" not in json.dumps([others(g)])
    copy = step(g, "ask")
    copy.game = fog.known_game(copy, "p2")                 # what a colony may build does not depend on who looks
    assert barrage.armed_at(copy, a, "p1") and not barrage.armed_at(copy, b, "p1")
    c = step(g, "sight")
    for i in "xyz":
        g.groups[i].arrived = g.round
    travel.Sight().run(c)
    told = [e for e in c.events if e["type"] == "sighting"]
    assert {(e["site"], e["dim"]) for e in told} == {(a, "other"), (a, "armed"), (b, "other")} and not any(e["units"] for e in told)
    g.seat("p2").mods.append("deep_scan")
    assert [o["units"] for o in others(g) if o["site"] == a] == [{"dreadnought": 4}, {"scout": 2}] and not any("dim" in o for o in others(g))


def test_deep_scan_sees_between_the_stars():
    g = game(mods=[])
    a, _ = far_apart(g)
    p, (x, y) = settle(g, a, "p2"), g.sites[a].pos
    put(g, "near", "p1", {"cruiser": 1}, (x + 3.9, y)), put(g, "far", "p1", {"cruiser": 1}, (x + 4.1, y))
    assert not others(g)
    g.seat("p2").mods.append("deep_scan")
    assert [(o["site"], o["pos"]) for o in others(g)] == [(None, (x + 3.9, y))]
    p.holder = "p1"                                        # a colony that is held sees nothing
    assert not others(g)


def test_a_net_uncovers_what_is_near_for_everybody():
    g = game()
    a, b = far_apart(g)
    settle(g, a, "p2"), settle(g, b, "p2")
    x = put(g, "x", "p1", {"corvette": 1}, a)
    c = step(g, "ask")
    g.seat("p1").mods.append("tachyon_net")
    assert cloak.veiled(c, x)                              # its own net does not matter
    g.seat("p2").mods.append("tachyon_net")
    assert not cloak.veiled(c, x) and len(others(g)) == 1
    x.pos, x.site = (g.sites[a].pos[0] + 2.1, g.sites[a].pos[1]), None
    assert cloak.veiled(c, x)


def test_a_cloaked_fleet_fights_nobody_and_counts_for_nothing():
    g = game()
    a, _ = far_apart(g)
    p = settle(g, a, "p2")
    x, y = put(g, "x", "p1", {"corvette": 9}, a), put(g, "y", "p2", {"corvette": 1}, a)
    q = type(p)(f"{a}/1", "planet", parent=a, index=1, attrs={"type": "terran", "capacity": 60, "rich": False})
    g.sites[q.id] = q

    def fight():
        c = step(g, "battle_barrage")
        barrage.BattleBarrage().run(c)
        c2 = step(g, "siege")
        barrage.Siege().run(c2)
        return types(c) + types(c2)
    c = step(g, "ask")
    assert not fight() and not barrage.armed_at(c, a, "p1") and tally.controllers(c, q) == ["p2"]
    del g.groups["y"]
    assert not fight() and p.holder is None                # no siege either
    x.standing["cloak"] = "off"
    assert "siege" in fight() and barrage.armed_at(c, a, "p1") == x.count("corvette")
    p.holder = "p1"
    x.standing["cloak"] = "on"
    assert tally.controllers(c, p) == ["p2"]               # hiding gives up what was held


def test_a_cloaked_fleet_and_its_enemies_pass_each_other():
    g = game()
    a, _ = far_apart(g)
    x, y = put(g, "x", "p1", {"corvette": 1}, a), put(g, "y", "p2", {"corvette": 1}, a)
    there = lambda z: travel._enemy_there(step(g, "ask"), {}, z, a, 0)                                    # noqa: E731
    assert not there(x) and not there(y)
    x.standing["cloak"] = "off"
    assert there(x) and there(y)


def test_nobody_is_told_of_a_cloaked_fleet():
    g = game(rules=("cloaking", "disasters", "bioweapons"))
    a, _ = far_apart(g)
    settle(g, a, "p2")
    x, y = put(g, "x", "p1", {"scout": 1}, a), put(g, "y", "p2", {"scout": 1}, a)
    x.arrived = y.arrived = g.round
    c = step(g, "sight")
    travel.Sight().run(c)
    c2 = step(g, "explore")
    explore.Explore().run(c2)
    c3 = step(g, "meet")
    Meet().run(c3)
    assert "sighting" not in types(c) and "contact" not in types(c3) and not g.seat("p2").met
    seen = {e["seat"]: e for e in c2.events if e["type"] == "explored"}
    assert not seen["p2"]["groups"] and [o["owner"] for o in seen["p1"]["groups"]] == ["p2"]
    assert mishaps.Mishaps._hear(step(g, "ask"), a) == ["p2"]
    assert next(m for m in fog.view(step(g, "ask"), "p1")["mine"])["cloak"] == "on"
    x.standing["cloak"] = "off"
    assert next(m for m in fog.view(step(g, "ask"), "p1")["mine"])["cloak"] == "off" and mishaps.Mishaps._hear(step(g, "ask"), a) == ["p1", "p2"]


def test_cloaked_ships_do_not_ravage():
    g = game()
    a, _ = far_apart(g)
    p = settle(g, a, "p2")
    p.holder = "p1"
    put(g, "x", "p1", {"corvette": 2}, a)
    g.orders = {"p1": [{"do": "ravage", "site": a, "part": 0, "count": 2}]}
    c = step(g, "raid")
    c.step |= {"only": "ravage"}
    sites.Raid().run(c)
    assert types(c) == ["raid_failed"]


def test_the_pages_get_it_in_their_own_words():
    from starfall import orders, translate as tr
    from starfall.play import order_dict
    g = game()
    a, _ = far_apart(g)
    for s in g.seats:
        s.info["color"] = "#123456"
    settle(g, a, "p2"), put(g, "x", "p1", {"scout": 1}, a), put(g, "y", "p1", {"cruiser": 2}, a)
    o = orders.parse([{"type": "standing", "fleet_id": "x", "cloak": "off"}]).orders[0]
    act = tr.order_from_old(order_dict(o))
    assert {k: v for k, v in act.items() if v is not None} == {"do": "standing", "group": "x", "cloak": "off"} and ask.check_standing(step(g, "ask"), act) is None
    v = {s: tr.view_to_old(fog.view(step(g, "ask"), s) | {"id": "g", "round": 5}) for s in ("p1", "p2")}
    assert [(f["dim"], f["ships"]) for f in v["p2"]["fleets"]] == [("armed", {})]
    assert {f["id"]: f.get("cloak") for f in v["p1"]["fleets"]} == {"x": "on", "y": None} and v["p1"]["me"]["standing"]["cloak"] == "on"
