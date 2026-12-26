"""Bioweapons: plagues made for one species, who may release them where, and what the victims are told."""
import json

import pytest
from gamekit.engine import Context, Refused
from gamekit.state import Group
from games import ENGINE, RACES, later, new, turn
from starfall import translate as tr
from starfall.blocks import fog, plagues, produce, travel
from starfall.plugin import AI, PLUGIN



def step(act):
    return {**ENGINE.pack.form({"rules": ["bioweapons"]}).blocks["plagues"], "act": act}


def ctx_of(g, act="release"):
    return Context(ENGINE.pack, g, step(act))


def run(g, act):
    c = ctx_of(g, act)
    plagues.Plagues().run(c)
    return c.events


@pytest.fixture
def table():
    """p1 has a scout at a world of p2; p1 knows it and has met p2. Nobody else is there."""
    g = later(12, 2, "bio", races=True)
    assert all(g.settled(s) for s in ("p1", "p2", "p3"))
    home = max(g.settled("p2"), key=lambda p: p.store("population"))
    home.stores["population"] = max(20, home.store("population"))
    base = g.settled("p1")[0].parent
    for x in list(g.groups_at(home.parent)):
        x.site, x.pos, x.route = base, g.sites[base].pos, []
    scout = next((x for x in g.groups_of("p1") if x.pos), g.groups_of("p1")[0])
    scout.units, scout.site, scout.pos, scout.route, scout.goal = {"scout": 1}, home.parent, g.sites[home.parent].pos, [], None
    g.sites[home.parent].opened = True
    if "p1" not in g.sites[home.parent].known_by:
        g.sites[home.parent].known_by.append("p1")
    for a, b in (("p1", "p2"), ("p2", "p1")):
        if b not in g.seat(a).met:
            g.seat(a).met.append(b)
            g.seat(a).met_at[b] = {"turn": 5, "site": home.parent}
    for s in g.seats:
        s.standing |= {"visitors": "welcome", "quarantine": False}
    g.orders = {}
    if not g.requests:
        ENGINE.run(g)
    assert {r.seat for r in g.requests} >= {"p1", "p2"}
    return g, home, scout


def give(g, home, delay=0, hard=False, level=2, order=True):
    c = {"id": "p1-x", "against": plagues.species(ctx_of(g), "p2"), "level": level, "hard": hard, "delay": delay}
    plagues.state(g)["hands"]["p1"] = [c]
    if order:
        g.orders = {"p1": [{"do": "release", "site": home.parent, "part": home.index, "plague": "p1-x"}]}
    return c


@pytest.mark.parametrize("rules,medicine,cost,weapons", [("plain", False, 0, False), ("disasters", True, 20, False), ("bio", True, 15, True), ("bio+disasters", True, 15, True)])
def test_medicine_comes_with_disasters_or_bioweapons(rules, medicine, cost, weapons):
    items = produce.rules(ctx_of(new(1, rules)))["upgrades"]
    assert ("sanitation" in items, "xenobiology" in items, "plague_alp" in items) == (medicine, weapons, weapons)
    assert not medicine or items["sanitation"]["cost"] == cost


def test_what_research_needs(table):
    g, _, _ = table
    c, s = ctx_of(g), g.seat("p1")
    s.mods = [m for m in s.mods if m in RACES]
    s.met = ["p2"]
    sp, items = plagues.species(c, "p2"), produce.rules(c)["upgrades"]
    other = next(m for m in items if items[m].get("against") not in (None, sp))
    open_ = lambda: {m for m in items if m not in s.mods and produce.is_open(c, "p1", m) and items[m]["track"] in ("bioweapons", "projects")}                     # noqa: E731
    assert open_() == set()
    s.mods.append("sanitation")
    assert open_() == {"xenobiology"}
    s.mods.append("xenobiology")
    assert open_() == {"tailored_pathogens", "delayed_onset", f"plague_{sp}"} and other not in open_()
    s.mods.append("delayed_onset")                         # beside the ladder: it opens no more of it
    assert "resistant_strains" not in open_()
    s.mods.append("tailored_pathogens")
    assert "resistant_strains" in open_()


def test_projects_work_by_chance_and_the_fourth_for_certain(table):
    g, _, _ = table
    s, sp = g.seat("p1"), plagues.species(ctx_of(g), "p2")
    s.mods += ["sanitation", "xenobiology"]
    worked = []
    for _ in range(60):
        s.mods.append(f"plague_{sp}")
        ev = run(g, "projects")
        assert f"plague_{sp}" not in s.mods and tr.event_to_old(ev[0])["player"] == "p1"
        worked.append(ev[0]["worked"])
    assert 5 < sum(worked) < 55 and not any(worked[i:i + 4] == [False] * 4 for i in range(57))
    hand = plagues.state(g)["hands"]["p1"]
    assert len(hand) == sum(worked) == len({c["id"] for c in hand}) and {c["level"] for c in hand} == {1, 2} and {c["delay"] for c in hand} == {0}


def test_a_scout_releases_it_and_only_that_species_falls_ill(table):
    g, home, _ = table
    give(g, home)
    before = {p.id: p.store("population") for p in g.sites.values() if p.owner}
    assert [e["type"] for e in run(g, "release")] == ["released", "mishap"] and plagues.state(g)["hands"]["p1"] == []
    ev = run(g, "toll")
    assert {i for i, n in before.items() if g.sites[i].store("population") < n} == {home.id} and home.store("population") == before[home.id] - 3
    assert ev[0]["type"] == "toll" and tr.event_to_old(ev[0])["type"] == "plague"
    for _ in range(5):
        run(g, "toll")
    assert "strain" not in home.flags


def test_it_looks_like_a_natural_one(table):
    g, home, scout = table
    give(g, home, delay=4)
    ev = run(g, "release")
    assert [e["type"] for e in ev] == ["released"] and fog.report(ctx_of(g), "p2", ev) == []
    due = home.flags["strain_due"]["round"]
    assert g.round + 3 <= due <= g.round + 5
    assert '"strain' not in json.dumps(PLUGIN._view(g, "p2")) and not any(p.flags.get("strain_due") for p in fog.known_game(ctx_of(g), "p2").sites.values())
    scout.site = g.settled("p1")[0].parent
    g.round = due
    ev = run(g, "toll")
    told = fog.report(ctx_of(g), "p2", ev)
    assert told[0] == {"type": "mishap", "what": "plague", "how": "outbreak", "seats": ["p2"], "site": home.parent, "part": home.index, "owner": "p2", "level": 2, "rounds": told[0]["rounds"], "round": due}
    assert fog.report(ctx_of(g), "p1", ev) == []           # whoever made it is not told that it worked, unless they are there
    seen = next(p for s in PLUGIN._view(g, "p2")["sites"] if s["id"] == home.parent for p in s["parts"] if p["index"] == home.index)
    assert set(seen["sick"]) == {"level", "left"}
    tr.event_to_old(told[0])


@pytest.mark.parametrize("units,how,works,stays", [({"scout": 1}, "welcome", True, True), ({"scout": 1}, "forbid", False, False), ({"transport": 2}, "forbid", False, True),
                                                    ({"corvette": 1}, "forbid", True, True), ({"scout": 1}, "fire", False, False)])
def test_who_may_land(table, units, how, works, stays):
    g, home, x = table
    x.units, home.stores["missile_bases"] = units, 1
    g.seat("p2").standing["visitors"] = how
    give(g, home)
    ev = run(g, "visitors")
    assert (x.id in g.groups and x.site == home.parent) == stays
    assert all(set(e["seats"]) == {"p1", "p2"} and tr.event_to_old(e) for e in ev) and bool(ev) != stays
    ev = run(g, "release")
    assert ("strain" in home.flags) == works and len(plagues.state(g)["hands"]["p1"]) == (0 if works else 1)
    assert ev[0]["type"] == ("released" if works else "not_released") and tr.event_to_old(ev[0])["player"] == "p1"


def test_medicine_helps_and_resistant_strains_need_more_of_it(table):
    g, home, _ = table
    g.seat("p2").mods.append("nanomedicine")
    give(g, home)
    run(g, "release")
    assert "strain" not in home.flags                      # the fifth level stops everything ...
    hit = 0
    for _ in range(60):
        give(g, home, hard=True)
        run(g, "release")
        hit += "strain" in home.flags
        home.flags.pop("strain", None)
    assert 2 <= hit <= 30                                  # ... but against these it counts as the fourth


def test_quarantine_holds_ships_that_were_just_told_to_leave(table):
    for shut in (False, True):
        g, home, _ = table
        g = g.copy()
        home = g.sites[home.id]
        home.flags["strain"] = {"level": 1, "hard": False, "against": plagues.species(ctx_of(g), "p2"), "left": 3}
        x = next(iter(g.groups_of("p2")))
        x.units, x.site, x.pos, x.route = {"corvette": 1}, home.parent, g.sites[home.parent].pos, []
        g.seat("p2").standing["quarantine"] = shut
        to = min((s for s in g.top_sites() if s.id != home.parent), key=lambda s: (s.pos[0] - x.pos[0]) ** 2 + (s.pos[1] - x.pos[1]) ** 2)
        g, ev = ENGINE.submit(g, "p2", [{"do": "move", "group": x.id, "to": to.id}])
        for r in list(g.requests):
            g, ev = ENGINE.submit(g, r.seat, [], r.id)
        assert any(e["type"] == "kept_in" for e in ev) == shut
        assert not shut or g.groups[x.id].site == home.parent


def test_orders_from_the_pages(table):
    g, home, _ = table
    c = give(g, home, order=False)
    s = g.seat("p1")
    good = {"type": "release", "star": home.parent, "planet": home.index, "plague": c["id"]}
    from starfall import orders, play
    parsed = [play.order_dict(o) for o in orders.parse([good, {"type": "standing", "visitors": "forbid", "quarantine": True}]).orders]
    ENGINE.submit(g, "p1", [tr.order_from_old(o) for o in parsed])
    mine = g.settled("p1")[0]
    for bad in ({"plague": "p2-1"}, {"star": mine.parent, "planet": mine.index}):
        with pytest.raises(Refused):
            ENGINE.submit(g, "p1", [tr.order_from_old(good | bad)])
    with pytest.raises(Refused):
        ENGINE.submit(g, "p1", [tr.order_from_old(good)] * 2)
    plain = later(2, 1, "plain")
    for a in (tr.order_from_old(good), {"do": "standing", "visitors": "forbid"}):
        if a["do"] == "release":
            with pytest.raises(Refused):
                ENGINE.submit(plain, "p1", [a])
    sp = c["against"]
    s.mods += ["sanitation", "xenobiology"]
    cx = ctx_of(g)
    assert plagues.pick_delays(cx, "p1", {f"plague_{sp}": 4}) and plagues.pick_delays(cx, "p1", {"speed_3": 0})
    s.mods.append("delayed_onset")
    assert plagues.pick_delays(cx, "p1", {f"plague_{sp}": 4}) == [] and plagues.pick_delays(cx, "p1", {f"plague_{sp}": 5})
    s.mods.append(f"plague_{sp}")
    plagues.state(g)["tries"] = {"p1": {sp: 3}}
    assert run(g, "projects")[0]["delay"] == 4


def test_nobody_learns_what_others_hold(table):
    g, home, _ = table
    a = json.dumps(PLUGIN._view(g, "p2"), sort_keys=True)
    give(g, home)
    plagues.state(g) | {}
    plagues.state(g)["tries"]["p1"], plagues.state(g)["turned"]["p1"] = {"alp": 2}, {home.parent: 3}
    assert json.dumps(PLUGIN._view(g, "p2"), sort_keys=True) == a
    v = PLUGIN._view(g, "p1")["plagues"]
    assert v["hand"][0]["id"] == "p1-x" and v["delays"] == [0]


def test_computer_players_use_them():
    made = used = 0
    for seed in range(12):                                 # until it has been seen
        if made >= 3 and used:
            break
        g = new(seed, "bio+disasters", scenario="standard", races=True)
        while g.stage != "finished":
            g, ev = turn(g)
            made += sum(e["type"] == "project" and e["worked"] for e in ev)
            used += sum(e["type"] == "released" for e in ev)
            assert not any(e["type"] == "order_rejected" for e in ev)
    assert made >= 3 and used >= 1
    assert AI["rules"]["bioweapons"]["levels"]["aggressive"]["plagues"]


def visit(units: dict, log: list, standing: str = "welcome"):
    """p2 has a colony whose founder had been to B; a group of p1 is there. (the game, the site, stars only p1 / only p2 has been to)"""
    g = later(12, 2, "bio", races=True)
    home = max(g.settled("p2"), key=lambda p: p.store("population"))
    a, b = [s.id for s in g.top_sites() if s.id != home.parent][:2]
    for s, who in ((a, ["p1"]), (b, ["p2"]), (home.parent, ["p1", "p2"])):
        g.sites[s].opened, g.sites[s].known_by = True, list(who)
    for p in g.parts(g.sites[home.parent]):
        if p is not home:
            p.clear()
    home.flags["log"], g.seat("p2").standing["visitors"] = [b, home.parent], standing
    g.groups = {"v": Group("v", "p1", units, g.sites[home.parent].pos, home.parent, flags={"log": [a, home.parent]} if log else {})}
    return g, home, a, b


@pytest.mark.parametrize("units, log, standing, trades", [
    ({"scout": 1}, True, "welcome", True), ({"transport": 2}, True, "welcome", True), ({"scout": 1}, True, "forbid", False), ({"scout": 1}, True, "fire", False),
    ({"corvette": 1}, False, "welcome", False), ({"scout": 1, "corvette": 1}, True, "welcome", False)])
def test_scouts_and_colony_ships_that_may_land_trade_charts(units, log, standing, trades):
    g, home, a, b = visit(units, log, standing)
    ev = run(g, "trade")
    assert ("p2" in g.sites[a].known_by, "p1" in g.sites[b].known_by) == (trades, trades)
    assert [(e["seat"], e["by"], e["sites"], e["guest"]) for e in ev] == ([("p2", "p1", [a], False), ("p1", "p2", [b], True)] if trades else [])
    assert all(e["type"] == "told" and fog.may_read(None, e["seat"], e) and not fog.may_read(None, e["by"], e) for e in ev)
    assert run(g, "trade") == [] and "p3" not in g.sites[a].known_by                        # once is enough


def test_a_held_colony_trades_nothing():
    g, home, a, b = visit({"scout": 1}, True)
    home.holder = "p3"
    assert run(g, "trade") == []


def test_ships_write_down_where_they_were_and_the_colony_keeps_it():
    g, home, a, b = visit({"scout": 1, "corvette": 1}, True)
    c = next(s.id for s in g.top_sites() if s.id not in (a, b, home.parent))
    g.sites[c].known_by = []
    g.groups["v"].site = c
    run(g, "log")
    assert c not in g.groups["v"].flags["log"]                                                # it was not explored
    g.sites[c].known_by = ["p1"]
    run(g, "log"), run(g, "log")
    assert g.groups["v"].flags["log"] == [a, home.parent, c]
    ctx = Context(ENGINE.pack, g, {"block": "ask"})
    assert travel.apply_orders(ctx, "p1", [{"do": "split", "group": "v", "new_id": "w", "units": {"corvette": 1}}]) == []
    run(g, "log")
    assert g.groups["v"].flags["log"] == [a, home.parent, c] and "log" not in g.groups["w"].flags          # warships keep none
    g.groups["t"] = Group("t", "p1", {"transport": 1}, g.groups["v"].pos, c, flags={"log": [b]})
    assert travel.apply_orders(ctx, "p1", [{"do": "merge", "groups": ["v", "t"], "new_id": "m"}]) == []
    assert g.groups["m"].flags["log"] == [a, home.parent, c, b]


def test_a_colony_remembers_its_founders_and_games_without_the_rule_do_not():
    g = later(20, 2, "bio", races=True)
    new_ones = [p for s in g.seats for p in g.settled(s.id) if p.since > 0]
    assert new_ones and all(p.parent in p.flags["log"] for p in new_ones if p.since > 1)
    g = later(12, 2, "plain", races=True)
    assert not any("log" in x.flags for x in [*g.groups.values(), *g.sites.values()])
