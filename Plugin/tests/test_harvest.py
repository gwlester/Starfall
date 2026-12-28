"""Star harvesting: swarms that earn by the color of their star (an experiment: rule "harvesting")."""
import pytest
from starfall.blocks import ask, barrage, fog, harvest, mishaps, produce, sites
from test_passages import E, put, settle, step


def game(color="blue", rules=("harvesting",), n=7):
    g = E.new_game("standard", [{"entry": 1}, {"entry": 2}], seed=f"{n:032x}", options={"rules": list(rules)})
    g.round = 5
    g.groups.clear()
    s = next(s for s in g.top_sites() if s.attrs["color"] == color)
    g.seat("p1").mods.append("solar_collectors")
    return g, s.id, settle(g, s.id, "p1")


def events(c, kind):
    return [e for e in getattr(c, "events", []) if e["type"] == kind]


def build(g, p, n, sid="p1"):
    c = step(g, "produce")
    return c, produce.produce(c, sid, p, {"swarm": n})


@pytest.mark.parametrize("color,each", [("blue", 12), ("green", 10), ("yellow", 7), ("orange", 5), ("red", 3)])
def test_each_piece_earns_by_the_color_of_the_star(color, each):
    g, _, p = game(color)
    c = step(g, "produce")
    before = produce.income_of(c, p, 50)
    p.stores["swarm"] = 2
    assert produce.income_of(c, p, 50) - before == 2 * each
    p.holder, p.held_since = "p2", 0                       # and it earns for whoever holds it
    assert produce.income_of(c, p, 50) - 2 * each >= 0 and harvest.offer(c, "p2", p) is None


def test_it_is_paid_for_bit_by_bit_and_goes_dim_when_complete():
    g, s, p = game()
    c, bad = build(g, p, 20)
    assert not bad and (p.store("swarm"), p.flags["swarm"]) == (0, 20)
    c, bad = build(g, p, 45)
    assert not bad and (p.store("swarm"), p.flags["swarm"]) == (2, 5) and not events(c, "dimmed") and not harvest.complete(c)
    assert harvest.offer(c, "p1", p) == {"put": 5, "most": 25, "cost": 30, "pieces": 2, "parts": 3, "earns": 12}
    assert build(g, p, 26)[1] == ["the swarm takes only 25 more"]
    c, bad = build(g, p, 25)
    assert not bad and p.store("swarm") == 3 and "swarm" not in p.flags and harvest.offer(c, "p1", p) is None
    assert events(c, "dimmed")[0]["seats"] == ["p1", "p2"] and harvest.complete(c) == [s]


def test_nobody_builds_without_the_research_or_the_rule():
    g, _, p = game()
    g.seat("p1").mods.remove("solar_collectors")
    assert build(g, p, 5)[1] == ["no swarm can be built here"]
    g, _, p = game(rules=())
    assert build(g, p, 5)[1] == ["no swarm can be built here"] and harvest.earned(step(g, "ask"), p) == 0


def test_a_star_has_room_for_three_and_the_rest_is_paid_back():
    g, s, p = game()
    q = type(p)(f"{s}/1", "planet", parent=s, index=1, attrs=dict(p.attrs), owner="p2", since=1, stores={"population": 50, "swarm": 2})
    g.sites[q.id] = q
    c, bad = build(g, p, 50)                               # one more fits: 30 of the 50 are used
    assert not bad and p.store("swarm") == 1 and p.flags["swarm"] == 20 and harvest.back(c, p) == 20
    people = p.store("population") + produce.growth(c, p)
    with_it = produce.income_of(c, p, people)
    build(g, p, 0)
    assert "swarm" not in p.flags and produce.income_of(c, p, people) == with_it - 20


def test_what_others_see_of_it():
    g, s, p = game()
    view = lambda: fog.view(step(g, "ask"), "p2")                                                    # noqa: E731
    p.stores["swarm"] = 2
    g.sites[s].known_by.append("p2")
    part = lambda: next(x for x in view()["sites"] if x["id"] == s)["parts"][0]                      # noqa: E731
    assert "swarm" not in part()["stores"] and view()["swarms"] == []
    x = put(g, "x", "p2", {"scout": 1}, s)
    assert part()["stores"]["swarm"] == 2 and view()["swarms"] == []
    del g.groups[x.id]
    p.stores["swarm"] = 3
    assert part()["stores"]["swarm"] == 3
    g.sites[s].known_by.remove("p2")                       # that a star is dim is seen by those who were never there, but not whose work it is
    assert view()["swarms"] == [s] and s not in {x["id"] for x in view()["sites"]}


@pytest.mark.parametrize("shield,left", [(0, 2), (1, 3)])
def test_a_siege_breaks_a_piece_unless_there_is_a_shield(shield, left):
    g, s, p = game()
    p.stores |= {"swarm": 3, "shield": shield, "missile_bases": 40}
    put(g, "x", "p2", {"corvette": 1}, s)
    c = step(g, "siege")
    barrage.Siege().run(c)
    assert p.store("swarm") == left and [e["left"] for e in events(c, "swarm_broken")] == ([left] if left < 3 else [])


@pytest.mark.parametrize("shield,left", [(0, 2), (1, 3)])
def test_so_does_a_flare(shield, left):
    g, s, p = game(rules=("harvesting", "disasters"))
    p.stores |= {"swarm": 3, "shield": shield}
    c = step(g, "mishaps")
    mishaps.Mishaps()._sweep(c, g.sites[s], "flare", c.step["kinds"]["flare"])
    assert p.store("swarm") == left


def test_a_conqueror_can_cut_it_down():
    from starfall import orders, translate as tr
    from starfall.play import order_dict
    g, s, p = game()
    p.stores["swarm"] = 3
    act = tr.order_from_old(order_dict(orders.parse([{"type": "cut_swarm", "star": s, "planet": 0, "count": 2}]).orders[0]))
    assert act == {"do": "cut_swarm", "site": s, "part": 0, "count": 2} and "cut_swarm" in ask.allowed(step(g, "ask") if False else _with_allow(g))
    p.holder = "p2"
    g.sites[s].known_by.append("p2")
    assert not sites.check_orders(step(g, "ask"), "p2", [act])
    g.orders = {"p2": [act]}
    c = step(g, "raid")
    c.step |= {"only": "cut_swarm"}
    sites.Raid().run(c)
    assert p.store("swarm") == 1
    old = tr.event_to_old({**events(c, "raided")[0], "round": 5})
    assert (old["type"], old["destroyed"], old["left"]) == ("swarm_cut", 2, 1)


def _with_allow(g):
    c = step(g, "ask")
    c.step |= {"allow": ["move"]}
    return c


def test_the_pages_get_all_they_need():
    from starfall import translate as tr
    g, s, p = game()
    for x in g.seats:
        x.info["color"] = "#123456"
    p.since = 1
    p.stores["swarm"], p.flags["swarm"] = 1, 12
    v = fog.view(step(g, "ask"), "p1") | {"id": "g", "round": 5}
    old = tr.view_to_old(v)
    col = next(c for c in old["colonies"] if c["star"] == s)
    assert (col["swarm"], col["swarm_put"], old["dim_stars"]) == (1, 12, [])
    row = next(r for r in tr.production_to_old(v, step(g, "ask").pack)["colonies"] if r["star"] == s)
    assert row["swarm_offer"]["most"] == 48 and row["harvest"] == 12 and row["swarm"] == 1
    assert tr.order_from_old({"type": "production", "colonies": [{"star": s, "planet": 0, "swarm": 7}]})["sites"][0]["swarm"] == 7
    for e in ({"type": "swarm_paid", "seat": "p1", "site": s, "part": 0, "paid": 7, "put": 19, "new": 0, "pieces": 1}, {"type": "swarm_broken", "seats": ["p1"], "site": s, "part": 0, "owner": "p1", "why": "siege", "left": 0},
              {"type": "dimmed", "seats": ["p1"], "site": s}):
        assert tr.event_to_old({**e, "round": 5})["star"] == s
