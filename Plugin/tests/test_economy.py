"""Agriculture, terraforming, trade and overcrowding (optional rules J to M)."""
import pytest
from gamekit.engine import Context
from gamekit.state import Group
from starfall import orders, translate as tr
from starfall.blocks import barrage, explore, fog, prizes, produce, sites, terraform, trade, travel
from starfall.play import TYPES
from starfall.plugin import AI, PLUGIN
from starfall.settler import Planner

E = PLUGIN.engine


@pytest.fixture
def g():
    return game()


def game(*more):
    g = E.new_game("standard", [{"entry": 1}, {"entry": 2}], seed="0" * 31 + "7", options={"rules": ["agriculture", "terraforming", "trade", *more]})
    a, b = sorted(g.top_sites(), key=lambda s: s.id)[:2]
    for s, owner, kind in ((a, "p1", "terran"), (b, "p1", "barren")):
        p = type(s)(f"{s.id}/0", "planet", parent=s.id, index=0, attrs={"type": kind, "capacity": 40, "rich": False}, owner=owner, since=1, stores={"population": 30})
        s.opened, g.sites[p.id] = True, p
        s.known_by.append(owner)
    g.round = 5
    return g, g.sites[f"{a.id}/0"], g.sites[f"{b.id}/0"]


def step(g, name):
    c = Context(E.pack, g)
    c.step = {**c.pack.blocks[name], "block": name}
    return c


def test_farming_makes_room_on_its_own_type_only(g):
    g, terran, barren = g
    c = Context(E.pack, g)
    before = [sites.capacity(c, p, "capacity") for p in (terran, barren)]
    g.seat("p1").mods.append("terran_farming")
    assert [sites.capacity(c, p, "capacity") - n for p, n in zip((terran, barren), before)] == [20, 0]


@pytest.mark.parametrize("pay,rounds", [(5, 18), (10, 9), (15, 6), (22, 5)])
def test_the_more_is_put_in_the_faster_it_goes(g, pay, rounds):
    g, _, barren = g
    c = step(g, "terraform")
    assert terraform.wrong(c, "p1", barren, pay) == "nothing can be terraformed here"
    g.seat("p1").mods.append("barren_terraforming")
    assert terraform.wrong(c, "p1", barren, pay) is None and terraform.wrong(c, "p1", barren, 4) and terraform.wrong(c, "p1", barren, 23)
    terraform.put(c, "p1", barren, pay)
    for n in range(1, 30):
        terraform.Terraform().run(c)
        if barren.attrs["type"] != "barren":
            break
    assert (n, barren.attrs["type"]) == (rounds, "sub_terran") and "works" not in barren.flags


def test_a_trader_goes_to_and_fro_and_is_paid(g):
    g, terran, barren = g
    x = g.groups["t"] = Group("t", "p1", {"trader_small": 1}, g.sites[terran.parent].pos, terran.parent)
    g.orders = {"p1": [{"do": "trade", "group": "t", "stops": [terran.parent, barren.parent]}]}
    c = step(g, "trade")
    trade.Trade().run(c)
    assert x.flags["cargo"] == {"food": 3} and x.goal == barren.parent and x.route
    g.orders, x.site, x.pos, x.route = {}, barren.parent, g.sites[barren.parent].pos, []
    trade.Trade().run(c)
    assert barren.store("trade") >= 4 and "cargo" not in x.flags and x.goal == terran.parent
    income = c.pack.blocks["produce"]["income"]
    assert produce.values.amount(income, barren.stores, barren.attrs) == 30 + barren.store("trade")
    assert not produce.produce(c, "p1", barren, {}) and barren.store("trade") == 0


def test_a_market_is_not_bottomless(g):
    g, terran, barren = g
    d = step(g, "trade").step
    x = g.groups["t"] = Group("t", "p1", {"trader_large": 3}, g.sites[terran.parent].pos, terran.parent)
    g.orders = {"p1": [{"do": "trade", "group": "t", "stops": [terran.parent, barren.parent]}]}
    trade.Trade().run(step(g, "trade"))
    assert x.flags["cargo"] == {"food": trade.makes(step(g, "trade"), d, "food", terran)}


@pytest.mark.parametrize("theirs,spread", [("alp", {0, 1, 2, 3, 4, 5}), ("beavers", {2})])
def test_another_race_pays_more_or_less(g, theirs, spread):
    g, terran, barren = g
    g.seat("p1").mods, g.seat("p2").mods, barren.owner = ["beavers"], [theirs], "p2"
    g.seat("p1").met.append("p2")
    c, got = step(g, "trade"), set()
    for n in range(80):
        g.round = 5 + 4 * n                                # (a fresh market each time)
        k = trade.pays(c, c.step, "p1", "food", barren, 0)
        assert k == trade.pays(c, c.step, "p1", "food", barren, 0)
        got.add(k)
    assert got == spread
    assert trade.pays(c, c.step, "p2", "food", barren, 0) == 2


def test_every_colony_has_its_own_taste(g):
    """What is old at one colony may be new at another, of the same player too; and each changes in its own time."""
    g, terran, barren = g
    g.seat("p1").mods, g.seat("p2").mods = ["beavers"], ["alp"]
    g.seat("p1").met.append("p2")
    other = type(barren)(barren.parent + "/1", "planet", parent=barren.parent, index=1, attrs=dict(barren.attrs), owner="p2", since=1, stores={"population": 30})
    barren.owner, g.sites[other.id] = "p2", other
    c, pairs = step(g, "trade"), []
    for n in range(40):
        g.round = 5 + 4 * n
        pairs.append(tuple(trade.pays(c, c.step, "p1", "food", p, 0) for p in (barren, other)))
    assert any(a != b for a, b in pairs) and any(a == b for a, b in pairs)
    g.round += 2
    other.flags["market"]["since"] = g.round - 4            # its time is up, the first one's is not
    was = dict(barren.flags["market"]["taste"])
    trade.pays(c, c.step, "p1", "food", other, 0)
    assert barren.flags["market"]["taste"] == was and other.flags["market"]["since"] == g.round != barren.flags["market"]["since"]


def test_unused_land_grows_food(g):
    g, terran, barren = g
    c = Context(E.pack, g)
    assert (produce.food(c, terran, 30), produce.income_of(c, terran, 30)) == (0, 30)
    g.seat("p1").mods.append("terran_farming")
    assert (produce.food(c, terran, 30), produce.food(c, terran, 60), produce.food(c, barren, 30)) == (15, 0, 0)       # half of the 30 that still fit in
    assert produce.income_of(c, terran, 30) == 45
    assert [produce.food(c, terran, n) for n in (2, 10, 20, 40)] == [1, 5, 10, 10]                                # never more than half an EDP for each million who live there


def test_every_order_a_player_can_give_has_its_names():
    kinds = {k for k in vars(orders) if k.endswith("Order")}
    assert kinds == set(TYPES)
    o = orders.parse([{"type": "trade", "fleet_id": "f1", "stops": ["Vega", "Mira"]}]).orders[0]
    assert tr.order_from_old({"type": TYPES[type(o).__name__], **vars(o)}) == {"do": "trade", "group": "f1", "stops": ["Vega", "Mira"]}


def test_what_a_player_sees(g):
    g, terran, barren = g
    g.seat("p1").mods += ["terran_farming", "barren_terraforming"]
    g.seat("p1").info |= {"title": "Us", "color": "#fff"}
    x = g.groups["t"] = Group("t", "p1", {"trader_small": 1}, g.sites[terran.parent].pos, terran.parent)
    g.orders = {"p1": [{"do": "trade", "group": "t", "stops": [terran.parent, barren.parent]}]}
    trade.Trade().run(step(g, "trade"))
    terraform.put(step(g, "terraform"), "p1", barren, 10)
    v = fog.view(Context(E.pack, g), "p1")
    parts = {s["id"]: s["parts"][0] for s in v["sites"]}
    assert next(m for m in v["mine"] if m["id"] == x.id)["trade"] == {"stops": [terran.parent, barren.parent], "cargo": {"food": 3}, "money": 0}
    assert parts[terran.parent]["market"]["makes"] == {"food": 7, "metals": 0, "goods": 0}
    assert parts[barren.parent]["market"]["prices"]["food"] == 2 and parts[barren.parent]["works"] == {"to": "sub_terran", "put": 10, "left": 9}
    row = next(o for o in v["producing"] if o["site"] == barren.parent)
    assert row["terraform"] == {"to": "sub_terran", "put": 10, "least": 0, "most": 12, "work": 90}
    g.seat("p2").met.append("p1")
    g.sites[terran.parent].known_by.append("p2")
    theirs = next(s["parts"][0] for s in fog.view(Context(E.pack, g), "p2")["sites"] if s["id"] == terran.parent)
    assert set(theirs["market"]) == {"prices", "exotic"} and "works" not in theirs


def test_the_owner_of_a_market_sees_what_visitors_carry_and_hears_what_they_trade(g):
    g, terran, barren = g
    for s in g.seats:
        s.info |= {"title": s.id, "color": "#fff"}
    g.seat("p2").met, g.seat("p1").met = ["p1"], ["p2"]
    for s in (terran, barren):
        g.sites[s.parent].known_by = ["p1", "p2"]
    barren.owner = "p2"
    x = g.groups["t"] = Group("t", "p2", {"trader_small": 1}, g.sites[terran.parent].pos, terran.parent, flags={"cargo": {"metals": 2}, "from": barren.parent})
    g.groups["idle"] = Group("idle", "p2", {"trader_medium": 1}, x.pos, x.site, flags={"cargo": {"goods": 1}, "from": barren.parent})
    g.orders = {"p2": [{"do": "trade", "group": "t", "stops": [terran.parent, barren.parent]}]}
    c = step(g, "trade")
    happened = []
    c.emit = lambda kind, **k: happened.append({"type": kind, "round": g.round, **k})
    trade.Trade().run(c)
    heard = [e for e in fog.report(c, "p1", happened) if e["type"] == "dealt"]
    assert heard == [{"type": "dealt", "round": 5, "seat": "p1", "by": "p2", "site": terran.parent, "part": 0, "sold": {"metals": 2}, "bought": {"food": 3}, "duty": 1}]
    assert tr.event_to_old(heard[0]) == {"type": "market_visited", "player": "p1", "by": "p2", "star": terran.parent, "planet": 0, "sold": {"metals": 2}, "bought": {"food": 3}, "duty": 1, "turn": 5}
    assert not [e for e in fog.report(c, "p2", happened) if e["type"] == "dealt"]
    seen = lambda sid: sorted((sum(o["units"].values()), *o["units"], o.get("aboard")) for o in fog.view(Context(E.pack, g), sid)["others"])          # noqa: E731
    assert seen("p1") == [(1, "trader_medium", None), (1, "trader_small", {"food": 3})]
    # on its way, or where there is no market of theirs, nobody sees into it; the goods at home are nobody else's business
    x.site = next(s.id for s in g.top_sites() if s.id not in (terran.parent, barren.parent))
    assert trade.aboard(c, "p1", x) == {}
    x.site = barren.parent
    assert trade.aboard(c, "p1", x) == {}
    g.orders, happened[:] = {}, []
    trade.Trade().run(c)
    assert [e["type"] for e in happened if e["type"] in ("sold", "dealt")] == ["sold"]


def abroad():
    """p2's colony is the barren one; p1's trader goes to and fro between the two."""
    g, terran, barren = game()
    for s in g.seats:
        s.info |= {"title": s.id, "color": "#fff"}
    g.seat("p2").met, g.seat("p1").met, barren.owner = ["p1"], ["p2"], "p2"
    for s in (terran, barren):
        g.sites[s.parent].known_by = ["p1", "p2"]
    here = g.sites[barren.parent]
    x = g.groups["t"] = Group("t", "p1", {"trader_small": 1}, here.pos, here.id, flags={"trade": {"stops": [terran.parent, here.id], "next": 1}, "cargo": {"food": 3}, "from": terran.parent})
    c, happened = step(g, "trade"), []
    c.emit = lambda kind, **k: happened.append({"type": kind, "round": g.round, **k})
    return g, terran, barren, x, c, happened


def test_a_player_keeps_the_traders_of_another_out():
    g, terran, barren, x, c, happened = abroad()
    g.groups["w"] = Group("w", "p2", {"corvette": 2}, x.pos, x.site)
    assert trade.left_alone(c, x)
    no = {"do": "market", "seat": "p1", "open": False}
    g.orders = {"p2": [no]}
    trade.Trade().run(c)
    assert [e["type"] for e in happened] == ["sold", "dealt", "market_rule"]                                # it still sold, and is on its way home
    assert x.goal == terran.parent and "trade" in x.flags and not trade.left_alone(c, x)
    told = {s: [tr.event_to_old(e) for e in fog.report(c, s, happened) if e["type"] == "market_rule"] for s in ("p1", "p2", "p3")}
    assert told["p1"] == told["p2"] == [{"type": "market_rule", "participants": ["p1", "p2"], "by": "p2", "to": "p1", "open": False, "turn": 5}] and not told.get("p3")
    v = {s: fog.view(Context(E.pack, g), s) for s in ("p1", "p2")}
    assert (v["p1"]["markets"], v["p2"]["markets"]) == ({"out": [], "by": ["p2"]}, {"out": ["p1"], "by": []})
    assert not any("market" in p for s in v["p1"]["sites"] for p in s["parts"] if p["owner"] == "p2")
    # at home it hears that the other end is closed, and nobody can give it that route again
    g.orders, happened[:], x.site, x.pos, x.route = {}, [], terran.parent, g.sites[terran.parent].pos, []
    trade.Trade().run(c)
    assert [(e["type"], e.get("reason")) for e in happened] == [("trade_stopped", trade.SHUT)] and "trade" not in x.flags and not x.route
    again = [{"do": "trade", "group": "t", "stops": [terran.parent, barren.parent]}]
    assert trade.check_orders(Context(E.pack, fog.known_game(c, "p1")), "p1", again) == [(0, trade.SHUT)]
    g.orders = {"p2": [no | {"open": True}]}
    trade.Trade().run(c)
    assert happened[-1]["open"] is True and not trade.check_orders(c, "p1", again) and trade.rules_of(c, "p1") == {"out": [], "by": []}


def test_traders_under_way_turn_back_when_a_market_closes():
    for more in (False, True):                             # (more: the other end is closed as well, so it goes to the nearest colony of its own)
        g, terran, barren, x, c, happened = abroad()
        x.site, x.pos, x.goal, x.route = None, (x.pos[0] + 0.5, x.pos[1]), barren.parent, [x.pos]
        if more:
            other = next(s for s in g.top_sites() if s.id not in (terran.parent, barren.parent))
            p = type(barren)(f"{other.id}/0", "planet", parent=other.id, index=0, attrs=dict(barren.attrs), owner="p2", since=1, stores={"population": 9})
            g.sites[p.id], other.opened, other.known_by = p, True, ["p1", "p2"]
            x.flags["trade"]["stops"] = [other.id, barren.parent]
        g.orders = {"p2": [{"do": "market", "seat": "p1", "open": False}]}
        trade.Trade().run(c)
        assert x.goal == terran.parent and x.route[-1] == g.sites[terran.parent].pos and ("trade" in x.flags) != more
        assert happened[-1] == {"type": "turned_back", "round": 5, "seat": "p1", "group": "t", "site": barren.parent, "to": terran.parent}


def test_who_can_be_kept_out():
    g, terran, barren, x, c, happened = abroad()
    bad = lambda **k: trade.check_orders(c, "p2", [{"do": "market", "open": False} | k])                    # noqa: E731
    assert not bad(seat="p1") and bad(seat="p2") and bad(seat="nobody") and bad(seat="p1", open=1)
    g.seat("p2").met = []
    assert bad(seat="p1") == [(0, "you have not met that player")]
    assert orders.parse([{"type": "market", "player": "p1", "open": False}]).orders == [orders.MarketOrder("p1", False)]


@pytest.mark.parametrize("rules,lives,income", [((), 40, 60), (("overcrowding",), 60, 30)])
def test_people_over_the_limit(rules, lives, income):
    """They die; or they stay, earn nothing, and the colony loses 1 EDP for every 2 million of them."""
    g, _, barren = game(*rules)
    barren.stores["population"] = 60                       # room for 40
    c = Context(E.pack, g)
    assert produce.income_of(c, barren, 60) == income
    c.step = {**c.pack.blocks["upkeep"], "block": "upkeep"}
    sites.Upkeep().run(c)
    assert barren.store("population") == lives
    assert not produce.produce(c, "p1", barren, {}) and barren.store("population") == lives


def crowd(kind, people, **stores):
    """A colony with room for 40 and so many people after growth."""
    g, _, p = game("overcrowding")
    c = Context(E.pack, g)
    p.attrs["type"] = kind
    for n in range(people + 1):
        p.stores = {"population": n, **stores}
        if n + produce.growth(c, p) == people:
            return c, p
    raise ValueError(people)


@pytest.mark.parametrize("kind,left", [("terran", 3), ("sub_terran", 2), ("minimal_terran", 1), ("barren", 0)])
def test_a_colony_with_twice_its_people_collapses(kind, left):
    c, p = crowd(kind, 79, factories=6)
    assert not produce.produce(c, "p1", p, {}) and p.store("population") == 79 and "collapsed" not in c.events[-1]
    c, p = crowd(kind, 80, factories=6)
    assert not produce.produce(c, "p1", p, {})
    ev = next(x for x in c.events if x["type"] == "production")
    assert ev["collapsed"] and (ev["people"], ev["died"]) == (left, 80 - left)
    assert (p.owner, p.store("population"), p.store("factories")) == (("p1", left, 6) if left else (None, 0, 0))
    c, p = crowd(kind, 84, factories=6)                    # those who leave in time are safe, and save the others
    assert not produce.produce(c, "p1", p, {"send": 5}) and p.store("population") == 79


def test_more_room_researched_in_time_prevents_the_collapse():
    c, p = crowd("terran", 80, factories=40)
    assert not produce.produce(c, "p1", p, {"pay": {"terran_farming": produce.price_for(c, "p1", "terran_farming")}}) and p.store("population") == 80


def test_no_collapse_without_the_rule_or_in_older_games(monkeypatch):
    g, _, p = game()
    assert produce.collapse(Context(E.pack, g), p) is None
    c, p = crowd("barren", 90)
    c.game.seat("p1").info |= {"title": "Us", "color": "#fff"}
    row = next(x for x in tr.production_to_old(fog.view(c, "p1") | {"round": 4}, c.pack)["colonies"] if x["star"] == p.parent)
    assert row["collapse"] == {"at": 80, "to": 0}
    monkeypatch.setitem(c.pack.blocks["produce"], "crowding", {"one_in": 2})                               # (as games begun earlier have it)
    assert not produce.produce(c, "p1", p, {}) and p.store("population") == 90


@pytest.mark.parametrize("kind,left", [("terran", 3), ("barren", 0)])
def test_a_colony_held_by_an_enemy_collapses_too(kind, left):
    c, p = crowd(kind, 80)
    p.stores = {"population": 79, "factories": 6}
    p.holder, p.held_since = "p2", 1
    assert not produce.produce(c, "p2", p, {}) and (p.store("population"), p.holder) == (79, "p2")
    p.stores["population"] = 80                            # (it does not grow while held)
    e = next(e for e in Planner(c, "p2", AI["roles"], AI["levels"]["balanced"]).production()["sites"] if e["site"] == p.parent)
    assert not e.get("send")
    assert not produce.produce(c, "p2", p, {})
    assert (p.owner, p.holder, p.store("population")) == (("p1", "p2", left) if left else (None, None, 0))
    assert [(x["seats"], x["lost"]) for x in c.events if x["type"] == "overcrowded"] == [(["p1"], 80 - left)]


def test_computer_players_send_people_away_before_a_collapse():
    c, p = crowd("terran", 84, factories=40)
    c.game.round = 41                                      # (too late to settle anywhere)
    ai = Planner(c, "p1", AI["roles"], AI["levels"]["balanced"])
    e = next(e for e in ai.production()["sites"] if e["site"] == p.parent)
    assert e["send"] == 5
    assert not produce.produce(c, "p1", p, {k: v for k, v in e.items() if k not in ("site", "part")}) and p.store("population") == 79


def test_the_pages_are_told_of_crowding_only_where_the_rule_is_on():
    for rules in ((), ("overcrowding",)):
        g, _, barren = game(*rules)
        g.seat("p1").info |= {"title": "Us", "color": "#fff"}
        barren.stores["population"] = 60
        c = Context(E.pack, g)
        old = tr.production_to_old(fog.view(c, "p1") | {"round": 4}, c.pack)
        row = next(x for x in old["colonies"] if x["star"] == barren.parent)
        assert (old.get("crowding"), row.get("crowded")) == ((2, 10) if rules else (None, None)) and row["ip"] == (30 if rules else 60)


def test_traders_go_only_where_their_player_knows_the_star(g):
    g, terran, barren = g
    pos = lambda s: g.sites[s].pos                                                                         # noqa: E731
    far = min((s.id for s in g.top_sites() if "p1" not in s.known_by), key=lambda s: travel.dist(pos(s), pos(terran.parent)))
    c = step(g, "move_together")
    for i, units in (("t", {"trader_small": 1}), ("m", {"trader_small": 1, "scout": 2}), ("s", {"scout": 2})):
        g.groups[i] = Group(i, "p1", units, pos(terran.parent), terran.parent)
    why = lambda i, to: travel.plan(c, "p1", {"do": "move", "group": i, "to": to})[0]                       # noqa: E731
    no = "traders go only to stars you have explored or been told about"
    assert [tr.words(why(i, far)) for i in "tm"] == [no, no] and why("s", far) is None
    assert why("t", barren.parent) is None
    g.seat("p1").mods.append("unlimited_ship_communication")
    assert tr.words(why("t", [1.0, 1.0])) == no
    assert trade.check_orders(c, "p1", [{"do": "trade", "group": "t", "stops": [terran.parent, far]}]) == [(0, "you do not know both stars")]
    g.sites[far].known_by.append("p1")                                                                     # (as when another player tells of it)
    assert why("t", far) is None and not trade.check_orders(c, "p1", [{"do": "trade", "group": "t", "stops": [terran.parent, far]}])


@pytest.mark.parametrize("units,finds", [({"trader_small": 1}, False), ({"scout": 9}, True)])
def test_a_trader_stopped_on_its_way_finds_out_nothing(g, units, finds):
    g, terran, barren = g
    s = next(s for s in g.top_sites() if "p1" not in s.known_by)
    g.groups = {"x": Group("x", "p1", units, s.pos, s.id, arrived=g.round)}
    explore.Explore().run(step(g, "explore"))
    assert ("p1" in s.known_by) == finds and "x" in g.groups


def test_fleeing_traders_head_for_a_star_they_know(g):
    g, terran, barren = g
    terran.owner = barren.owner = None
    x = g.groups["x"] = Group("x", "p1", {"trader_small": 1}, tuple(n + 1.5 for n in g.sites[terran.parent].pos), None)
    c = step(g, "move_together")
    barrage._head_home(c, x, terran.parent)
    assert x.goal == barren.parent
    g.sites[barren.parent].known_by = []
    barrage._head_home(c, x, terran.parent)
    assert x.goal == terran.parent                         # (nothing else is left: back, rather than lost in space)


def test_an_overcrowded_planet_pays_more_for_food_and_sells_none():
    g, terran, barren = game("overcrowding")
    c = step(g, "trade")
    look = lambda p: (trade.price(c, c.step, "food", p, 0), trade.price(c, c.step, "food", p, 8), trade.price(c, c.step, "metals", p, 0), trade.makes(c, c.step, "food", p))      # noqa: E731
    terran.stores["population"] = barren.stores["population"] = 40                                         # just full
    assert (look(terran), look(barren)) == ((0, 0, 1, 10), (2, 3, 1, 0))
    terran.stores["population"] = barren.stores["population"] = 42
    assert (look(terran), look(barren)) == ((2, 3, 1, 0), (4, 5, 1, 0))
    g.seat("p1").mods.append("terran_farming")                                                             # (more room: no longer overcrowded)
    assert look(terran) == (0, 0, 1, 10)


def test_nobody_learns_from_the_price_that_a_foreign_planet_is_overcrowded():
    g, terran, barren = game("overcrowding")
    g.seat("p2").met.append("p1")
    barren.stores["population"] = 60
    g.sites[barren.parent].known_by.append("p2")
    food = lambda sid: next(s["parts"][0] for s in fog.view(Context(E.pack, g), sid)["sites"] if s["id"] == barren.parent)["market"]["prices"]["food"]       # noqa: E731
    for s in g.seats[:2]:
        s.info |= {"title": s.id, "color": "#fff"}
    assert (food("p1"), food("p2")) == (4, 2)


# -- fleeing, and being caught -----------------------------------------------------------------------------------------------------

def meeting(rolls, how="capture", prey=None, hunters=None, guards=None, home=True, more=(), flee="together"):
    """p1's traders at a star without colonies, p2's warships there too. `rolls`: what the dice show."""
    g, terran, barren = game(*more)
    where = next(s for s in g.top_sites() if s.id not in (terran.parent, barren.parent))
    for s in g.seats:
        s.standing |= {"prizes": how, "flee": flee}
        where.known_by.append(s.id)
    if home:
        barren.owner = "p2"
    g.groups = {"t": Group("t", "p1", prey or {"trader_large": 1}, where.pos, where.id, flags={"trade": {"stops": [terran.parent, where.id], "next": 0}, "cargo": {"food": 6}, "from": terran.parent, "money": 4}),
                "w": Group("w", "p2", hunters or {"corvette": 1}, where.pos, where.id, arrived=g.round, name="Hunters")}
    if guards:
        g.groups["g"] = Group("g", "p1", guards, where.pos, where.id)
    c, dice = step(g, "prizes"), iter(rolls)
    c.step["act"] = "chase"
    real = g.rng.roll
    g.rng.roll = lambda sides, why="": next(dice) if why == "chase" else real(sides, why)
    prizes.Prizes().run(c)
    return g, c, where, barren


def test_traders_are_slower_and_slow_down_whoever_goes_with_them(g):
    g, _, barren = g
    c = step(g, "move_together")
    v = lambda units: travel.speed(c, Group("x", "p1", units))                                              # noqa: E731
    assert v({"corvette": 1}) - 1 == v({"trader_small": 1}) == v({"corvette": 1, "trader_large": 1}) == 1
    g.seat("p1").mods.append("speed_5")
    assert (v({"corvette": 1}), v({"trader_small": 1}), v({"scout": 1})) == (5, 4, 5)


def test_traders_always_flee(g):
    g, c, where, _ = meeting([6])                          # (4 or less would have caught it)
    t = g.groups["t"]
    assert t.site is None and t.pos != where.pos and t.goal and t.route and g.groups["w"].units == {"corvette": 1}
    assert c.events[-1]["fled"] == {"trader_large": 1} and not c.events[-1]["taken"]


def test_a_caught_trader_goes_home_with_its_escort():
    g, c, where, barren = meeting([4])
    assert set(g.groups) == {i for i in g.groups if i not in "tw"} and len(g.groups) == 1
    x = next(iter(g.groups.values()))
    assert (x.owner, x.units, x.flags) == ("p2", {"trader_large": 1, "corvette": 1}, {"prize": {"of": "p1"}, "cargo": {"food": 6}, "from": x.flags["from"], "money": 4})
    assert barrage.armed_at(c, where.id, "p2") == 0 and barrage.units_at(c, where.id, "p2") == []          # it does not fight
    c.step["act"] = "home"
    prizes.Prizes().run(c)
    assert x.goal == barren.parent and x.route and tr.words(travel.plan(c, "p2", {"do": "move", "group": x.id, "to": where.id})[0]) == "an escort takes its captured traders home first"
    assert travel.reorganize(c, "p2", {"do": "split", "group": x.id, "units": {"corvette": 1}, "new_id": "n"})
    x.pos, x.site, x.route = g.sites[barren.parent].pos, barren.parent, []
    prizes.Prizes().run(c)
    units = sorted((sorted(y.units), y.flags.get("cargo")) for y in g.groups.values())
    assert units == [(["corvette"], None), (["trader_large"], {"food": 6})] and barren.store("trade") == 4 and all(y.owner == "p2" and "prize" not in y.flags for y in g.groups.values())


def test_escorts_stay_out_of_battles():
    g, c, where, _ = meeting([4], hunters={"corvette": 1})
    g.groups["d"] = Group("d", "p1", {"dreadnought": 2}, where.pos, where.id, arrived=g.round)
    assert not barrage._hostile(c, where.id)


def test_who_fires_does_not_capture():
    g, c, where, _ = meeting([1], how="fire")
    assert not [x for x in g.groups.values() if x.owner == "p2" and "prize" in x.flags] and g.groups["w"].units == {"corvette": 1}
    e = c.events[-1]
    assert not e["taken"] and sum(e["lost"].values()) + sum(e["fled"].values()) == 1


def test_without_a_colony_there_is_nowhere_to_take_a_prize():
    g, c, *_ = meeting([1], home=False)
    assert not c.events[-1]["taken"]


@pytest.mark.parametrize("guards,taken", [(None, 2), ({"corvette": 1}, 1), ({"corvette": 3}, 0)])
def test_a_trader_s_own_warships_keep_the_hunters_busy(guards, taken):
    g, c, where, _ = meeting([1, 1], prey={"trader_small": 3}, hunters={"corvette": 1, "cruiser": 1}, guards=guards)
    e = c.events[-1]
    assert (e["taken"].get("p2", {}).get("trader_small", 0), e["fled"].get("trader_small", 0)) == (taken, 3 - taken)
    if taken == 1:                                         # the weakest hunter is the one to go
        assert next(x for x in g.groups.values() if "prize" in x.flags).units == {"trader_small": 1, "corvette": 1}
    assert sum(n for x in g.groups.values() for t, n in x.units.items() if t.startswith("trader")) == 3


def test_traders_leave_the_warships_they_travel_with():
    g, c, where, _ = meeting([6, 6], prey={"trader_small": 1, "corvette": 1})
    assert g.groups["t"].units == {"corvette": 1} and g.groups["t"].site == where.id
    y = next(x for x in g.groups.values() if x.units == {"trader_small": 1})
    assert y.site is None and y.flags["cargo"] == {"food": 6} and "cargo" not in g.groups["t"].flags


def test_a_prize_can_be_taken_back():
    g, c, where, barren = meeting([4])
    x = next(iter(g.groups.values()))
    g.groups["r"] = Group("r", "p1", {"corvette": 2}, where.pos, where.id, arrived=g.round)
    dice = iter([4])
    g.rng.roll = lambda sides, why="": next(dice, 6)
    prizes.Prizes().run(c)
    assert "prize" not in x.flags and x.units == {"corvette": 1}
    back = next(y for y in g.groups.values() if y.owner == "p1" and "prize" in y.flags)
    assert back.units == {"trader_large": 1, "corvette": 1} and back.flags["cargo"] == {"food": 6}


def test_patrol_boats_hunt_nobody():
    g, c, where, _ = meeting([], hunters={"patrol_boat": 4})
    assert c.events[-1]["fled"] == {"trader_large": 1}


def test_standing_orders_for_traders():
    c = step(game()[0], "standing")
    from starfall.blocks.ask import check_standing
    assert check_standing(c, {"do": "standing", "prizes": "capture"}) is None and check_standing(c, {"do": "standing", "group": "x", "prizes": "default"}) is None
    assert check_standing(c, {"do": "standing", "prizes": "eat"})


def test_a_game_can_have_its_own_number_of_terran_planets_to_win(monkeypatch):
    from starfall.blocks import tally
    import games
    for goal, need in ((None, 10), (6, 6), (17, 17)):
        old = games.SETTINGS | {"win_conditions": ["terran10"], "terran_goal": goal}
        g = E.new_game("standard", [{"entry": 1}, {"entry": 2}], seed="1" * 32, options=tr.options_from_old(old))
        assert ("goals" in g.options) == bool(goal)
        c = Context(E.pack, g)
        for n, won in ((need - 1, False), (need, True)):
            monkeypatch.setattr(tally, "score", lambda ctx, sid, n=n: {"points": 0, "people": 0, "count": {"terran": n if sid == "p1" else 0, "sub_terran": 0}})
            v = tally.victory(c)
            assert (v is not None) == won and (not won or v["winners"] == ["p1"] and v["reached"] == {"p1": ["ten_terran"]})


def test_only_people_with_room_count_for_the_victory():
    from starfall.blocks import tally
    g, terran, barren = game("overcrowding")
    terran.stores["population"], barren.stores["population"] = 700, 30
    c = Context(E.pack, g)
    s = tally.score(c, "p1")
    assert (s["people"], s["housed"]) == (730, 70) and not tally._reached(c, g.seat("p1"), {"people": 500}) and tally._reached(c, g.seat("p1"), {"people": 70})
    g, terran, _ = game()
    assert "housed" not in tally.score(Context(E.pack, g), "p1")


# -- speeds, and scattering ----------------------------------------------------------------------------------------------------------------

def test_scouts_are_faster_and_transports_slower_with_the_rule():
    for rules, want in (((), [2, 2, 2, 2]), (("ship_speeds",), [3, 2, 1, 1])):
        g, *_ = game(*rules)
        c = step(g, "move_together")
        assert [travel.speed(c, Group("x", "p1", u)) for u in ({"scout": 2}, {"corvette": 1, "scout": 1}, {"transport": 5}, {"transport_cet": 1, "scout": 3})] == want


def test_scattering_traders_go_different_ways_to_different_homes():
    g, c, where, _ = meeting([6] * 3, prey={"trader_large": 2, "trader_small": 1}, hunters={"corvette": 5}, flee="scatter", home=False)
    ours = [x for x in g.groups.values() if x.owner == "p1"]
    assert sorted(tuple(x.units) for x in ours) == [("trader_large",), ("trader_large",), ("trader_small",)]
    assert len({x.pos for x in ours}) == 3 and {x.goal for x in ours} == {"%s" % s for s in prizes.homes(c, "p1")} and all(x.route and x.site is None for x in ours)
    assert sum(x.flags.get("cargo", {}).get("food", 0) for x in ours) == 6 and sum(x.flags.get("money", 0) for x in ours) == 4
    assert all(x.flags["trade"]["stops"] == ours[0].flags["trade"]["stops"] for x in ours) and c.events[-1]["scattered"]


def test_a_miss_is_final_only_when_they_scatter():
    # five hunters and one trader: the first four miss
    g, *_ = meeting([6, 6, 6, 6, 1], hunters={"corvette": 5})
    assert any("prize" in x.flags for x in g.groups.values())
    g, *_ = meeting([6, 6, 6, 6, 1], hunters={"corvette": 5}, flee="scatter")
    assert not any("prize" in x.flags for x in g.groups.values())


@pytest.mark.parametrize("guards,scatters", [(None, True), ({"corvette": 1}, True), ({"corvette": 2}, False)])
def test_transports_scatter_only_where_they_are_outnumbered(guards, scatters):
    g, c, where, _ = meeting([6] * 9, prey={"transport": 3}, hunters={"corvette": 2}, guards=guards, flee="scatter")
    ours = [x for x in g.groups.values() if x.owner == "p1" and x.count("transport")]
    assert (len(ours), all(x.site is None for x in ours)) == ((3, True) if scatters else (1, False))


def test_transports_told_nothing_stay_as_they_always_did():
    g, *_ = meeting([], prey={"transport": 3}, hunters={"corvette": 2})
    assert g.groups["t"].units == {"transport": 3} and g.groups["t"].site


def test_people_stay_aboard_when_transports_scatter():
    from starfall.blocks import holds
    g, terran, barren = game()
    x = Group("t", "p1", {"transport": 8}, (0, 0), None, flags={"loads": {"transport": [4, 4, 2, 1, 1, 1, 1, 1]}})
    g.groups = {"t": x}
    c = step(g, "prizes")
    parts = prizes._scatter(c, x)
    assert len(parts) == 6 and sum(p.count("transport") for p in parts) == 8 and sum(holds.people(c, p) for p in parts) == 15


def test_transports_are_shot_at_never_captured():
    g, c, where, _ = meeting([1], prey={"transport": 1}, flee="scatter")
    assert not c.events[-1]["taken"]


def test_terraforming_and_climate_control_go_together_but_not_on_one_planet_at_once():
    g, _, p = game("expanded_technology")
    c = step(g, "produce")
    p.stores["population"] = 30
    g.seat("p1").mods += ["controlled_environment", "barren_terraforming", "planet_climate_control"]
    it = produce.rules(c)["install"]["climate_control"]
    assert produce.fits(it, p) and terraform.offer(c, "p1", p)["to"] == "sub_terran"
    assert any("both" in why for why in produce.produce(c, "p1", p, {"terraform": 5, "install": {"climate_control": 1}}))
    terraform.put(c, "p1", p, 5)
    assert not produce.fits(it, p)
    assert any("while the planet is terraformed" in why for why in produce.produce(c, "p1", p, {"install": {"climate_control": 1}}))
    del p.flags["works"]
    assert produce.produce(c, "p1", p, {"install": {"climate_control": 1}}) == [] and p.attrs["type"] == "minimal_terran"
