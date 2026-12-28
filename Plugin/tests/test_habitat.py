"""Orbital habitats, the second step of star harvesting: ships that become a place to live."""
from starfall import orders, translate as tr
from starfall.blocks import ask, fog, habitat, produce, sites, tally
from test_passages import E, far_apart, game as plain, put, settle, step


def game(rules=("harvesting",), n=7):
    g = plain(n, rules)
    g.groups.clear()
    a, b = far_apart(g)
    for s in (a, b):
        for p in g.parts(s):
            del g.sites[p.id]
    g.sites[a].opened = True
    g.sites[a].known_by.append("p1")
    return g, a, b


def unfold(g, **by):
    g.orders = {s: [{"do": "unfold", "group": i}] for s, i in (by or {"p1": "f1"}).items()}
    c = step(g, "habitat", "unfold")
    c.events = []
    assert habitat.Habitat().run(c)
    return c, [(e["type"], e.get("reason")) for e in c.events]


def test_a_ship_becomes_a_place_even_where_there_is_no_planet():
    g, a, _ = game()
    put(g, "f1", "p1", {"habitat_ship": 2}, a)
    c, ev = unfold(g)
    p, = g.parts(a)
    assert ev == [("unfolded", None)] and p.attrs == {"type": "habitat", "capacity": 20, "rich": False} and p.owner is None and p.index == 0
    assert g.groups["f1"].units == {"habitat_ship": 1}
    assert unfold(g)[1] == [("unfold_failed", "there is one already")] and g.groups["f1"].units == {"habitat_ship": 1}


def test_the_last_ship_takes_its_group_along_and_the_place_comes_after_the_planets():
    g, a, _ = game()
    settle(g, a, "p1")
    put(g, "f1", "p1", {"habitat_ship": 1}, a)
    unfold(g)
    assert "f1" not in g.groups and [p.attrs["type"] for p in g.parts(a)] == ["terran", "habitat"]


def test_not_under_the_guns_of_an_enemy_nor_where_nobody_has_looked():
    g, a, b = game()
    put(g, "f1", "p1", {"habitat_ship": 1}, a)
    foe = put(g, "f2", "p2", {"corvette": 1}, a)
    assert unfold(g)[1] == [("unfold_failed", "armed enemies are there")] and not g.parts(a)
    foe.units = {"scout": 1}
    assert unfold(g)[1] == [("unfolded", None)]
    put(g, "f3", "p1", {"habitat_ship": 1}, b)
    assert unfold(g, p1="f3")[1] == [("unfold_failed", "you do not know this site")]
    put(g, "f4", "p1", {"habitat_ship": 1}, (1.5, 1.5))
    assert unfold(g, p1="f4")[1] == [("unfold_failed", "the group is not at a site")]


def test_people_live_and_work_there_but_do_not_multiply_or_score():
    g, a, _ = game()
    put(g, "f1", "p1", {"habitat_ship": 1}, a)
    unfold(g)
    p, = g.parts(a)
    p.owner, p.since, p.stores = "p1", 5, {"population": 20}
    c = step(g, "produce")
    assert produce.growth(c, p) == 0 and produce.income_of(c, p, 20) == 20 and sites.capacity(c, p, "capacity", "p1") == 20
    q = settle(g, g.top_sites()[3].id, "p1")
    both = tally.score(c, "p1")
    p.owner = None
    assert tally.score(c, "p1")["points"] == both["points"] > 0 and q.owner == "p1"


def test_people_land_on_it_in_the_same_round():
    g, a, _ = game()
    put(g, "f1", "p1", {"habitat_ship": 1}, a)
    put(g, "f2", "p1", {"transport": 6}, a)
    unfold(g)
    g.orders = {"p1": [{"do": "land", "group": "f2", "count": 4, "part": 0}]}
    c = step(g, "land")
    c.events = []
    sites.Land().run(c)
    p, = g.parts(a)
    assert (p.owner, p.store("population")) == ("p1", 4), c.events


def test_only_those_who_were_there_know_of_it():
    g, a, b = game()
    g.sites[a].known_by.append("p2")
    put(g, "f1", "p1", {"habitat_ship": 1}, a)
    c, _ = unfold(g)
    look = step(g, "habitat", "look")
    habitat.Habitat().run(look)
    assert not fog.known_game(c, "p2").parts(a) and fog.known_game(c, "p1").parts(a)
    put(g, "f2", "p2", {"scout": 1}, a)
    assert fog.known_game(c, "p2").parts(a)
    habitat.Habitat().run(look)
    del g.groups["f2"]
    assert fog.known_game(c, "p2").parts(a)


def allowed(g):
    c = step(g, "ask")
    c.step["allow"] = ["move"]
    return ask.allowed(c)


def test_the_order_and_its_words():
    g, a, _ = game()
    c = step(g, "ask")
    put(g, "f1", "p1", {"scout": 1}, a)
    put(g, "f2", "p2", {"habitat_ship": 1}, a)
    assert "unfold" in allowed(g) and "unfold" not in allowed(game(())[0])
    assert [w for _, w in habitat.check_orders(c, "p1", [{"do": "unfold", "group": "f1"}, {"do": "unfold", "group": "f2"}])] == ["nothing in the group can unfold", "no such group 'f2'"]
    o = orders.parse([{"type": "unfold", "fleet_id": "f1"}]).orders[0]
    assert tr.order_from_old({"type": "unfold", **vars(o)}) == {"do": "unfold", "group": "f1"}
    assert E.pack.units["habitat_ship"]["cost"] == 40 and E.pack.modifiers["orbital_habitats"]


def test_too_many_people_leave_it_empty():
    g, a, _ = game(("harvesting", "overcrowding"))
    put(g, "f1", "p1", {"habitat_ship": 1}, a)
    unfold(g)
    p, = g.parts(a)
    p.owner, p.since, p.stores = "p1", 5, {"population": 40}
    c = step(g, "produce")
    c.events = []
    assert not produce.produce(c, "p1", p, {}) and (p.owner, p.store("population")) == (None, 0)
    assert p.attrs["type"] == "habitat"                    # the place is still there
