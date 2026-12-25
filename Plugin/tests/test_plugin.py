"""Starfall as a plugin: what it tells whom, what it lets people choose, and its computer players."""
import json
from pathlib import Path

import pytest
from gamekit.engine import Context, Refused
from games import ENGINE, LEVELS, later, new, shake
from starfall import translate as tr
from starfall.blocks import fog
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
