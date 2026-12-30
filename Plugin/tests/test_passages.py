"""Wormholes, ruins, jump gates and gravity wells (an experiment: rules "wormholes", "gates", "interdiction")."""
import pytest
from gamekit.engine import Context
from gamekit.geometry import dist
from gamekit.state import Group
from starfall.blocks import fog, interdict, passages, produce, supply, travel
from starfall.plugin import PLUGIN

E = PLUGIN.engine


def game(n=7, rules=("gates", "interdiction")):
    g = E.new_game("standard", [{"entry": 1}, {"entry": 2}], seed=f"{n:032x}", options={"rules": list(rules)})
    g.round = 5
    return g


def step(g, name, act=None):
    c = Context(E.pack, g)
    c.step = {**c.pack.blocks.get(name, {}), "block": name} | ({"act": act} if act else {})
    return c


def settle(g, name, owner, **stores):
    s = g.sites[name]
    p = g.sites[f"{name}/0"] = type(s)(f"{name}/0", "planet", parent=name, index=0, attrs={"type": "terran", "capacity": 60, "rich": False}, owner=owner, since=1, stores={"population": 50, **stores})
    s.opened = True
    s.known_by.append(owner)
    return p


def put(g, i, owner, units, name):
    x = g.groups[i] = Group(i, owner, units, g.sites[name].pos if name in g.sites else name, name if name in g.sites else None, arrived=1)
    return x


def ways(g, *pairs):
    """Replaces the wormholes of the map."""
    m = g.marks["passages"]
    pos = lambda e: {"pos": list(g.sites[e].pos), "site": e} if isinstance(e, str) else {"pos": list(e), "site": None}                    # noqa: E731
    m["ways"] = [{"id": f"w{i}", "name": f"W{i}", "ends": [pos(a), pos(b)], "loose": False, "moves": None, "open": 0} for i, (a, b) in enumerate(pairs, 1)]
    m["known"] = {}
    return m


def far_apart(g):
    names = [s.id for s in g.top_sites()]
    return max(((a, b) for a in names for b in names), key=lambda p: (dist(g.sites[p[0]].pos, g.sites[p[1]].pos), p))


def go(g, orders):
    g.orders = {"p1": orders}
    c = step(g, "move_together")
    travel.MoveTogether().run(c)
    c2 = step(g, "passages", "through")
    c2.events = getattr(c, "events", [])
    passages.Passages().run(c2)
    return c2


@pytest.mark.parametrize("n", range(1, 13))
def test_every_map_gets_them_all_and_they_are_fair(n):
    g = game(n)
    m, pack = g.marks["passages"], E.pack
    ends = [e for w in m["ways"] for e in w["ends"]]
    assert sum(w["loose"] for w in m["ways"]) == 2 and len(m["ways"]) == 8
    assert {"gate", "archive", "rubble"} == set(m["ruins"].values()) and 2 <= sum(k == "gate" for k in m["ruins"].values()) < len(m["ruins"])
    assert all(dist(*(e["pos"] for e in w["ends"])) >= 7 for w in m["ways"])
    world = pack.map_of(g.options)
    for e in ends:
        assert e["site"] or min(dist(e["pos"], p) for p in world.pos.values()) >= 1.19
    assert not {e["site"] for e in ends} & set(world.raw["homes"].values())
    hubs = [w for w in m["ways"] if sum(v["ends"][0] == w["ends"][0] for v in m["ways"]) == 3]
    assert len(hubs) == 3


@pytest.mark.parametrize("world", sorted(E.pack.maps))
def test_the_bigger_the_map_the_more_wormholes(world):
    for n in (1, 2):
        g = E.new_game("standard", [{"entry": 1}, {"entry": 2}], seed=f"{n:032x}", options={"rules": ["wormholes"], "map": world})
        got, stars = g.marks["passages"]["ways"], len(g.top_sites())
        assert abs(len(got) - stars / 7) <= 1.5 and len({w["name"] for w in got}) == len(got)
        assert abs(sum(w["loose"] for w in got) - stars / 28) <= 1
        assert sum(w["name"][-1].isdigit() for w in got) == 3 * round(stars / 55)


def test_nobody_is_told_which_are_unstable_before_wormhole_dynamics():
    g = game()
    a, b = far_apart(g)
    m = ways(g, (a, b))
    m["ways"][0] |= {"loose": True, "moves": 99}
    put(g, "s", "p1", {"survey_ship": 1}, a)
    told = lambda: fog.view(step(g, "ask"), "p1")["passages"]["ways"][0]                             # noqa: E731
    c = step(g, "passages", "look")
    passages.Passages().run(c)
    assert told()["loose"] is None and "moves" not in told()
    assert next(e for e in c.events if e["type"] == "passage_found")["loose"] is None
    g.seat("p1").mods += ["wormhole_theory", "wormhole_dynamics"]
    assert told()["loose"] is True


def test_dynamics_is_no_way_round_the_gates():
    g = game()
    c = step(g, "ask")
    g.seat("p1").mods.append("wormhole_theory")
    assert produce.is_open(c, "p1", "wormhole_dynamics") and produce.is_open(c, "p1", "jump_gates")
    g.seat("p1").mods.append("wormhole_dynamics")
    assert not produce.is_open(c, "p1", "mass_transit")
    g.seat("p1").mods.append("jump_gates")
    assert produce.is_open(c, "p1", "mass_transit")


def test_a_wormhole_has_to_be_found_and_then_leads_through_at_once():
    g = game()
    a, b = far_apart(g)
    ways(g, (a, b))
    x, scout = put(g, "s", "p1", {"survey_ship": 1}, a), put(g, "t", "p1", {"scout": 1}, a)
    jump = {"do": "jump", "group": "s", "way": "w1", "to": 1}
    assert travel.apply_orders(step(g, "ask"), "p1", [jump]) == [(0, "you know no such passage")]
    passages.Passages().run(step(g, "passages", "look"))
    seen = fog.view(step(g, "ask"), "p1")["passages"]["ways"]
    assert seen[0]["ends"][0]["site"] == a and seen[0]["ends"][1] is None and not fog.view(step(g, "ask"), "p2")["passages"]["ways"]
    after = {**jump, "group": "t"}
    assert travel.apply_orders(step(g, "ask"), "p1", [after]) == [(0, "only survey ships go where nobody knows the other end")]
    go(g, [jump])
    assert not travel.apply_orders(step(g, "ask"), "p1", [after])
    assert x.site == b and x.arrived == g.round and x.left is None and "jump" not in x.flags
    assert passages.knows(step(g, "ask"), "p1", g.marks["passages"]["ways"][0]) == [0, 1]


def test_a_group_can_come_out_in_empty_space_and_fly_on():
    g = game()
    a, b = far_apart(g)
    (x0, y0), (x1, y1) = g.sites[a].pos, g.sites[b].pos
    spot = (x1 + (x0 - x1) * 0.15 + 0.3, y1 + (y0 - y1) * 0.15 - 0.4)
    ways(g, (a, spot))["known"] = {"p1": {"w1": [0]}}
    x = put(g, "s", "p1", {"survey_ship": 1}, a)
    go(g, [{"do": "jump", "group": "s", "way": "w1", "to": 1}])
    assert x.site is None and dist(x.pos, spot) < 1e-6
    assert not travel.apply_orders(step(g, "ask"), "p1", [{"do": "move", "group": "s", "to": b}]) and x.route
    x.route, x.goal = [], None
    go(g, [{"do": "jump", "group": "s", "way": "w1", "to": 0}])
    assert x.site == a


def test_warships_go_only_where_they_know_they_are_in_range():
    g = game()
    a, b = far_apart(g)
    m = ways(g, (a, b))
    m["known"] = {"p1": {"w1": [0]}}
    settle(g, a, "p1")
    put(g, "c", "p1", {"cruiser": 1}, a)
    jump, c = {"do": "jump", "group": "c", "way": "w1", "to": 1}, step(g, "ask")
    assert passages.plan(c, "p1", jump)[0] == "only survey ships go where nobody knows the other end"
    assert not supply.in_range(c, "p1", g.sites[b].pos)
    m["known"]["p1"]["w1"] = [0, 1]                        # supply goes through as well
    assert supply.in_range(c, "p1", g.sites[b].pos) and passages.plan(c, "p1", jump)[0] is None


@pytest.mark.parametrize("cruisers,light,rest", [(2, False, 0), (3, False, 1), (5, False, 4), (10, False, 16), (5, True, 1)])
def test_the_more_goes_through_the_longer_it_is_shut(cruisers, light, rest):
    g = game()
    a, b = far_apart(g)
    m = ways(g, (a, b))
    m["known"] = {"p1": {"w1": [0, 1]}}
    settle(g, a, "p1")
    g.seat("p1").mods += ["mass_transit"] * light
    x = put(g, "c", "p1", {"cruiser": cruisers}, a)
    back = put(g, "s", "p1", {"scout": 1}, a)
    go(g, [{"do": "jump", "group": "c", "way": "w1", "to": 1}])
    assert x.site == b
    g.round += 1
    n = 0
    while back.site == a:
        go(g, [{"do": "jump", "group": "s", "way": "w1", "to": 1}] if not n else [])
        n, g.round = n + 1, g.round + 1
    assert n == rest + 1


def test_it_waits_for_an_enemy_at_the_near_end_when_it_has_just_come():
    g = game()
    a, b = far_apart(g)
    ways(g, (a, b))["known"] = {"p1": {"w1": [0, 1]}}
    x = put(g, "s", "p1", {"scout": 1}, a)
    x.arrived, x.flags["jump"] = g.round, {"way": "w1", "to": 1}
    put(g, "e", "p2", {"corvette": 1}, a)
    passages.Passages().run(step(g, "passages", "through"))
    assert x.site == a and "jump" in x.flags


def test_a_loose_end_moves_and_everybody_forgets_where_it_was():
    g = game()
    m = g.marks["passages"]
    w = next(w for w in m["ways"] if w["loose"])
    m["known"] = {"p1": {w["id"]: [0, 1]}}
    before = [dict(e) for e in w["ends"]]
    g.round = w["moves"]
    passages.Passages().run(step(g, "passages", "look"))
    assert w["ends"][0] == before[0] and w["ends"][1] != before[1] and w["moves"] > g.round and m["known"]["p1"][w["id"]] == [0]


@pytest.mark.parametrize("unit,theory,away,found", [("scout", True, 1.0, False), ("survey_ship", False, 1.0, True), ("survey_ship", False, 2.0, False), ("survey_ship", True, 2.9, True),
                                                    ("survey_ship", True, 3.1, False), ("scout", False, 0.0, True)])
def test_survey_ships_see_ends_from_afar(unit, theory, away, found):
    g = game()
    a, _ = far_apart(g)
    ways(g, (a, (0.3, 0.3)))
    g.seat("p1").mods += ["wormhole_theory"] * theory
    put(g, "s", "p1", {unit: 1}, (0.3 + away, 0.3))
    passages.Passages().run(step(g, "passages", "look"))
    assert (passages.knows(step(g, "ask"), "p1", g.marks["passages"]["ways"][0]) == [1]) == found


def test_gates_are_built_in_parts_and_join_up():
    g = game()
    a, b = far_apart(g)
    p, q = settle(g, a, "p1", gate=1), settle(g, b, "p1", gate=2)
    g.seat("p1").mods += ["wormhole_theory", "jump_gates"]
    put(g, "c", "p1", {"cruiser": 1}, a)
    jump, c = {"do": "jump", "group": "c", "way": "gate", "from": a, "to": b}, step(g, "ask")
    assert passages.plan(c, "p1", jump)[0] == "you need a working gate at both places"
    assert not produce.produce(c, "p1", p, {"install": {"jump_gate": 1}}) and p.store("gate") == 2
    assert produce.produce(step(g.copy(), "ask"), "p1", p, {"install": {"jump_gate": 1}}) == ["at most 2 jump_gate"]
    go(g, [jump])
    assert g.groups["c"].site == b
    q.holder = "p2"
    assert b not in passages.gates(c, "p1") and b in passages.gates(c, "p2")


def test_old_gates_need_theory_and_a_visit():
    g = game()
    c, m = step(g, "ask"), g.marks["passages"]
    s = next(s for s, k in m["ruins"].items() if k == "gate")
    g.sites[s].known_by.append("p1")
    assert not passages.gates(c, "p1")
    g.seat("p1").mods.append("wormhole_theory")
    assert passages.gates(c, "p1") == {s: "old"} and set(fog.view(c, "p1")["passages"]["ruins"]) == {s}


def test_an_archive_helps_once():
    g = game()
    m = g.marks["passages"]
    s = next(s for s, k in m["ruins"].items() if k == "archive")
    settle(g, s, "p1")
    for _ in range(2):
        passages.Passages().run(step(g, "passages", "look"))
    assert sum(g.seat("p1").banked.values()) == 25 and m["ruins"][s] == "empty"


def flying(g, units):
    """A group of p1 on its way to a star of p2 with a gravity well."""
    m = E.pack.map_of(g.options)
    a, b = "Scorpii", min((s.id for s in g.top_sites() if s.id != "Scorpii" and len(m.obstacles.route(m.pos["Scorpii"], m.pos[s.id])) == 2 and not m.slow_at(m.pos[s.id])), key=lambda s: abs(dist(g.sites[s].pos, g.sites["Scorpii"].pos) - 5))
    settle(g, a, "p1")
    settle(g, b, "p2", gravity_well=1)
    g.seat("p1").mods += ["speed_8", "unlimited_ship_range"]
    x = put(g, "c", "p1", units, a)
    travel.apply_orders(step(g, "ask"), "p1", [{"do": "move", "group": "c", "to": b}])
    return x, b


@pytest.mark.parametrize("units,held", [({"cruiser": 1}, True), ({"scout": 1}, False), ({"scout": 1, "corvette": 1}, True)])
def test_a_well_stops_enemies_for_one_round(units, held):
    g = game()
    ways(g)
    x, b = flying(g, units)
    go(g, [])
    if held:
        assert x.site is None and dist(x.pos, g.sites[b].pos) == pytest.approx(1.5, abs=1e-6) and x.goal == b
        g.round += 1
        go(g, [])
    assert x.site == b


def test_ships_make_wells_only_while_they_rest():
    g = game()
    c = step(g, "ask")
    x = put(g, "i", "p2", {"cruiser": 1}, "Phact")
    assert not interdict.wells(c, "p1")
    g.seat("p2").mods.append("interdictors")
    assert interdict.wells(c, "p1") == [("Phact", "p2")] and not interdict.wells(c, "p2")
    x.route = [(0, 0)]
    assert not interdict.wells(c, "p1")


def test_a_well_shuts_gates_but_not_wormholes():
    g = game()
    a, b = far_apart(g)
    settle(g, a, "p1", gate=2), settle(g, b, "p1", gate=2)
    near = min((s.id for s in g.top_sites() if s.id != b), key=lambda s: dist(g.sites[s].pos, g.sites[b].pos))
    settle(g, near, "p2", gravity_well=1)
    x = put(g, "c", "p1", {"cruiser": 1}, a)
    c = step(g, "passages", "through")
    c.pack.blocks["interdict"]["radius"], old = dist(c.map.pos[near], c.map.pos[b]) + 0.1, c.pack.blocks["interdict"]["radius"]
    try:
        x.flags["jump"] = {"way": "gate", "from": a, "to": b}
        passages.Passages().run(c)
        assert x.site == a and "jump" not in x.flags
        ways(g, (a, b))["known"] = {"p1": {"w1": [0, 1]}}
        x.flags["jump"] = {"way": "w1", "to": 1}
        passages.Passages().run(c)
        assert x.site == b
    finally:
        c.pack.blocks["interdict"]["radius"] = old


def test_without_the_rules_nothing_of_it_is_there():
    g = game(rules=())
    c = step(g, "ask")
    assert "passages" not in g.marks and "passages" not in fog.view(c, "p1") and not interdict.wells(c, "p1")
    assert passages.plan(c, "p1", {"group": "p1-f1", "way": "gate"})[0] == "there are no passages in this game"


# -- what the pages get and send --------------------------------------------------------------------------------------------

def test_the_pages_order_and_view():
    from starfall import orders, translate as tr
    from starfall.play import TYPES, Table, order_dict
    g = game()
    a, b = far_apart(g)
    for s in g.seats:
        s.info["color"] = "#123456"
    ways(g, (a, b))["known"] = {"p1": {"w1": [0]}}
    settle(g, a, "p1", gate=2, gravity_well=1), settle(g, b, "p1", gate=2)
    put(g, "s", "p1", {"survey_ship": 1}, a)
    sent = [{"type": "jump", "fleet_id": "s", "way": "w1", "to": 1}, {"type": "jump", "fleet_id": "s", "way": "gate", "start": a, "to": b}]
    acts = [tr.order_from_old(order_dict(o)) for o in orders.parse(sent).orders]
    assert TYPES["JumpOrder"] == "jump" and acts[1] == {"do": "jump", "group": "s", "way": "gate", "from": a, "to": b}
    c = step(g, "ask")
    for act in acts:
        assert passages.plan(c, "p1", act)[0] is None
    g.groups["s"].flags["jump"] = {"way": "gate", "from": a, "to": b}
    v = tr.view_to_old(fog.view(c, "p1") | {"id": "g", "round": 5})
    assert next(f for f in v["fleets"] if f["id"] == "s")["jump"] == {"way": "gate", "start": a, "to": b}
    assert v["passages"]["wormholes"] == [{"id": "w1", "name": "W1", "loose": None, "closed": 0, "ends": [{"pos": [round(n, 3) for n in g.sites[a].pos], "star": a}, None]}]
    assert {x["star"] for x in v["passages"]["gates"]} == {a, b}
    col = next(x for x in v["colonies"] if x["star"] == a)
    assert (col["gate"], col["gravity_well"]) == (2, 1)
    rows = tr.production_to_old(fog.view(c, "p1") | {"round": 5}, c.pack)["colonies"]
    assert all(r["gate"] == 2 for r in rows)

    class T(Table):
        def __init__(self):
            self.p, self.e, self.g = PLUGIN, E, g
    route = lambda **x: PLUGIN.play_route(T(), "p1", {"fleet": "s", **x})                            # noqa: E731
    assert route(way="w1", to="1") == {"route": [], "stops": [], "length": 0, "turns": 0}
    assert "error" in route(way="w1", to="0") and "error" in route(way="w9", to="1") and "error" in route(way="w1", to="x")
    assert "error" not in route(way="gate", start=a, to=b)


def test_every_event_has_words_for_the_pages():
    from starfall import translate as tr
    old = [tr.event_to_old({"round": 3, **e}) for e in (
        {"type": "passage_found", "seat": "p1", "way": "w1", "name": "Ember", "loose": True, "ends": [{"pos": [1, 2], "site": None}], "leads": False},
        {"type": "jumped", "seat": "p1", "group": "f", "name": "x", "way": "w1", "start": [0, 0], "to": [1, 1], "site": "Vega"},
        {"type": "jump_waits", "seat": "p1", "group": "f", "name": "x", "until": 9}, {"type": "jump_failed", "seat": "p1", "group": "f", "name": "x", "reason": "the other end is out of supply range"},
        {"type": "caught", "seat": "p1", "site": "Vega", "by": "p2", "units": {"cruiser": 1}}, {"type": "archive", "seat": "p1", "site": "Vega", "item": "speed_3", "points": 25})]
    assert [e["type"] for e in old] == ["passage_found", "jumped", "jump_waits", "jump_failed", "caught_in_well", "archive_found"] and all(e["player"] == "p1" for e in old)
    assert old[3]["reason"] == "the other end is out of command range" and old[0]["ends"] == [{"pos": [1, 2], "star": None}]
