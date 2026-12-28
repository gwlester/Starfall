"""Starfall as a plugin: what it tells whom, what it lets people choose, and its computer players."""
import json
from pathlib import Path

import pytest
from gamekit.engine import Context, Refused
from gamekit.state import Group
from games import ENGINE, LEVELS, later, new, shake, turn
from starfall import translate as tr
from starfall.blocks import fog, produce, sites, supply
from starfall.plugin import AI, PLUGIN, settler

ROOT = Path(__file__).resolve().parents[2]
PACK = ENGINE.pack


def test_the_packs_maps_are_the_servers():
    """After a change to a map: Plugin/tools/bring_maps.py."""
    server = {f.stem: json.loads(f.read_text()) for f in (ROOT / "Server/data/maps").glob("*.json")}
    ours = {f.stem: json.loads(f.read_text()) for f in (ROOT / "Plugin/starfall/pack/maps").glob("*.json")}
    assert set(server) == set(ours) and all(json.loads(json.dumps(tr.map_from_old(m))) == ours[k] for k, m in server.items())


def test_which_rules_go_together():
    def begin(**o):
        return ENGINE.new_game("quick", [{"entry": 1}, {"entry": 2}], options=o)
    for bad in ({"rules": ["nonsense"]}, {"rules": "guards"}, {"rules": ["groups_of_5"]}, {"rules": ["secret_target"]}, {"rules": ["disasters_rare", "disasters_often"]},
                {"rounds": None}, {"rounds": None, "rules": ["guards"]}):
        with pytest.raises(Refused):
            begin(**bad)
    g = begin(rounds=None, rules=["guarded_star"])
    assert g.marks["guards"]["state"] == "standing" and Context(PACK, g).rounds == float("inf")            # winning by the guards brings the guards


def test_nobody_is_told_what_is_secret():
    """Others' targets, a capital that has been moved, a sickness that will return, and which groups carry it."""
    g = later(3, 3, "everything")
    home = g.marks["capitals"]["p2"]["home"]
    x = next(x for x in g.groups_of("p2"))
    before = json.dumps(PLUGIN._view(g, "p1"), sort_keys=True)
    g.marks["capitals"]["p2"] = {"carrier": x.id, "from": home, "home": home}
    g.seat("p2").info["target"] = "p1"
    next(p for p in g.sites.values() if p.owner == "p1").flags["due"] = {"level": 5, "round": g.round + 2}
    next(x for x in g.groups_of("p1")).flags["carries"] = 4
    g.marks["exposed"], g.marks["emptied"] = {x.id: [home, 3]}, {f"{home}#1": {"owner": "p2", "round": 1, "level": 1}}
    assert json.dumps(PLUGIN._view(g, "p1"), sort_keys=True) == before
    k = fog.known_game(Context(PACK, g), "p1")
    assert set(k.marks) == {"guards", "capitals"} and k.marks["capitals"]["p2"] == {"site": home, "home": home}
    assert not any(p.flags.get("due") for p in k.sites.values()) and not any(x.flags.get("carries") for x in k.groups.values())


@pytest.mark.parametrize("seed", range(1, 5))
def test_what_a_computer_player_gets_is_what_a_person_sees(seed):
    """Changing what a seat cannot know changes neither its view nor what its computer player does."""
    g = later(6, seed, "plain", races=True)
    shake(g, seed)
    ctx = PLUGIN._context(g)
    for s in g.seats:
        k = fog.known_game(ctx, s.id)
        assert json.dumps(fog.view(ctx, s.id), sort_keys=True) == json.dumps(fog.view(PLUGIN._context(k), s.id), sort_keys=True)
        assert k.rng.seed != g.rng.seed and {x.id for x in k.groups.values() if x.owner == s.id} == {x.id for x in g.groups_of(s.id)}
        assert all(set(p.known_by) <= {s.id} and set(p.paid) <= {s.id} for p in k.sites.values())


@pytest.mark.parametrize("race", sorted(AI["styles"]))
def test_a_race_plays_in_its_own_way_and_by_the_rules(race):
    plain, differ = {k: settler(AI, k, plain=True) for k in LEVELS}, 0
    for turns in (4, 9):
        g = later(turns, 5, races=True, scenario="space_gamer_2")
        shake(g, turns)
        if not g.requests:
            ENGINE.run(g)
        sid = next(s.id for s in g.seats if race in s.mods)
        r = next(r for r in g.requests if r.seat == sid)
        for level in LEVELS:
            got = PLUGIN.ai[level](ENGINE, sid, None)[0](g, r)
            _, happened = ENGINE.submit(g, sid, got, r.id)
            assert not [e for e in happened if e["type"] == "order_rejected" and e.get("seat") == sid]
            differ += got != plain[level](ENGINE, sid, None)[0](g, r)
    assert differ


def test_a_level_never_plays_a_game_of_its_own():
    """Asked twice, a computer player answers the same."""
    g = new(1)
    r = g.requests[0] if g.requests else (ENGINE.run(g), g.requests[0])[1]
    assert [PLUGIN.ai["balanced"](ENGINE, r.seat, None)[0](g, r) for _ in range(2)][0] == PLUGIN.ai["balanced"](ENGINE, r.seat, None)[0](g, r)


@pytest.mark.parametrize("rules, counts, refused", [("plain", (3, 3, 3), 0), ("fives", (5, 4), 0), ("fives", (3, 3, 3), 3), ("fives", (4, 5), 1)])
def test_one_group_settles_several_planets_in_a_turn(rules, counts, refused):
    g = later(1, 1, rules)
    if not g.requests:
        ENGINE.run(g)
    r = next(r for r in g.requests if r.seat == "p1")
    site = next(s for s in g.top_sites() if s.opened and len(g.parts(s)) >= len(counts))
    site.known_by = sorted({*site.known_by, "p1"})
    parts = g.parts(site)[:len(counts)]
    for p in parts:
        p.owner, p.holder, p.stores = None, None, {}
        p.attrs = p.attrs | {"type": "terran", "capacity": 40}
    g.groups = {k: x for k, x in g.groups.items() if x.owner == "p1"}                     # nobody comes to fight
    gid = g.new_group_id("p1")
    g.groups[gid] = Group(gid, "p1", {"transport": 9}, site.pos, site.id, name="Settlers")
    land = [{"do": "land", "group": gid, "count": n, "part": p.index} for p, n in zip(parts, counts)]
    assert len(sites.check_orders(PLUGIN._context(g), "p1", land)) == refused
    if refused:
        return
    g, happened = ENGINE.submit(g, "p1", land, r.id)
    now = g.round
    while g.round == now and g.stage != "finished":
        g, more = turn(g)
        happened += more
    assert [(e["part"], e["count"]) for e in happened if e["type"] == "landed" and e["group"] == gid] == [(p.index, n) for p, n in zip(parts, counts)]
    assert gid not in g.groups


def two_colonies(rules):
    """p1 has two colonies that produce this round, with 10 people each."""
    g = later(4, 1, rules)
    if not g.requests:
        ENGINE.run(g)
    for p in g.sites.values():
        if p.owner == "p1":
            p.owner = None
    parts = [p for s in g.top_sites() for p in g.parts(s)][:2]
    for p in parts:
        p.clear()
        p.owner, p.since, p.stores, p.attrs = "p1", g.round - 4, {"population": 10}, p.attrs | {"type": "terran", "capacity": 60, "rich": False}
    g.groups = {k: x for k, x in g.groups.items() if x.owner == "p1"}
    me = g.seat("p1")
    me.mods, me.banked = [m for m in me.mods if m not in ENGINE.pack.blocks["produce"]["upgrades"]], {}
    return g, me, parts


def test_colonies_may_share_what_they_pay_for_research():
    pay = lambda p, n: {"site": p.parent, "part": p.index, "pay": {"speed_3": n}}                            # noqa: E731
    cost = ENGINE.pack.blocks["produce"]["upgrades"]["speed_3"]["cost"]
    for rules, together in (("plain", False), ("shared", True)):
        g, me, (a, b) = two_colonies(rules)
        ctx = PLUGIN._context(g)
        half = cost // 2
        assert not produce.produce(ctx, "p1", a, pay(a, half)) and "speed_3" not in me.mods
        assert produce.paid(ctx, "p1", b, "speed_3") == (half if together else 0)
        row = produce.outlook(ctx, "p1")["speed_3"]
        assert row["paid"] == half and bool(row["sites"]) != together
        if together:
            assert produce.produce(PLUGIN._context(g.copy()), "p1", b, pay(b, cost - half + 1)) == [f"speed_3 needs only {cost - half} more"]
        assert not produce.produce(ctx, "p1", b, pay(b, cost - half))
        assert ("speed_3" in me.mods) == together and "speed_3" not in me.banked


def test_with_shared_research_nothing_is_paid_twice():
    """A tech one colony completes takes nothing from the next; a computer player plans for that."""
    cost = ENGINE.pack.blocks["produce"]["upgrades"]["speed_3"]["cost"]
    for rules, bad in (("plain", 0), ("shared", 1)):
        g, _, parts = two_colonies(rules)
        for p in parts:
            p.stores["population"] = 40
        a = {"do": "produce", "sites": [{"site": p.parent, "part": p.index, "pay": {"speed_3": cost}} for p in parts]}
        assert len(produce.check_orders(PLUGIN._context(g.copy()), "p1", [a])) == bad
    g, _, parts = two_colonies("shared")
    r = next(r for r in g.requests if r.seat == "p1")
    plan = next(a for a in PLUGIN.ai["balanced"](ENGINE, "p1", None)[0](g, r) if a["do"] == "produce")
    assert not produce.check_orders(PLUGIN._context(g.copy()), "p1", [plan])
    assert len(plan["sites"]) == 2 and all(len(e) > 2 for e in plan["sites"])                               # neither colony's income is lost


PATHS = {"warships": {"cruiser_tech": 1, "dreadnought_tech": 2, "improved_ship_weaponry": 3}, "defense": {"missile_base_tech": 1, "advanced_missile_base_tech": 2, "planet_shield_tech": 3},
         "industry": {"industrial_technology": 1, "improved_industrial_technology": 2, "robotic_industry": 3}, "life_support": {"controlled_environment": 1},
         "shipboard": {"extended_ship_range": 1, "unlimited_ship_range": 2, "unlimited_ship_communication": 3}}


def test_the_research_paths():
    out, items = {}, ENGINE.pack.blocks["produce"]["upgrades"]
    for m, it in items.items():
        out.setdefault(it["track"], {})[m] = it["level"]
    assert out.pop("ship_speed") and out == PATHS and items["extended_ship_range"]["cost"] == 15
    g = new(1, "expanded")
    items = PLUGIN._context(g).pack.blocks["produce"]["upgrades"]
    for path in {it["track"] for it in items.values()}:                                 # none has a gap
        levels = {it["level"] for it in items.values() if it["track"] == path}
        assert levels == set(range(1, max(levels) + 1)), path


@pytest.mark.parametrize("rules, reach", [("plain", [8, 12, None]), ("robots", [8, 12, 16]), ("expanded", [8, 12, 16, None])])
def test_how_far_ships_may_go(rules, reach):
    g, me = (g := new(1, rules)), g.seat("p1")
    got = [supply.reach_of(PLUGIN._context(g), "p1")]
    for m in ["extended_ship_range", *["advanced_ship_range"] * (rules == "expanded"), "unlimited_ship_range"]:
        me.mods.append(m)
        got.append(supply.reach_of(PLUGIN._context(g), "p1"))
    assert got == reach


def test_bigger_transports_need_the_smaller_ones_first():
    """Controlled Environment is on the same path, and opens no level of theirs."""
    g = new(1, "life")
    me = g.seat("p1")
    me.mods.append("controlled_environment")
    assert not produce.is_open(PLUGIN._context(g), "p1", "life_support_3")
    me.mods.append("life_support_2")
    assert produce.is_open(PLUGIN._context(g), "p1", "life_support_3")



@pytest.mark.parametrize("wins, over", [(["last_human"], True), ([], False)])
def test_the_last_human_standing_in_capture_the_flag(wins, over):
    """Where the game says so (every new one does); games begun before it go on until one capital is left."""
    import games
    from starfall.plugin import PLUGIN
    s = games.SETTINGS | {"capture_the_flag": True, "win_conditions": wins}
    seats = [{"name": f"P{i}", "entry": i, "ai": None if i < 3 else "balanced", "human": i < 3, "race": None, "title": f"T{i}", "color": "#fff"} for i in (1, 2, 3)]
    status, out = PLUGIN.reply("new", {"id": "x", "seed": "3" * 32, "options": {"settings": s}, "seats": seats})
    assert status == 200, out
    status, out = PLUGIN.reply("do", {"state": out["state"], "name": "leave", "args": {"seat": "p2", "how": "resigned"}})
    assert status == 200 and (out["answer"]["sync"]["phase"] == "finished") == over
