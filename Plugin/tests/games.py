"""Games for the tests, and what is written down about them."""
import hashlib
import json
import random

from gamekit.state import Group
from starfall import translate as tr
from starfall.plugin import PLUGIN

LEVELS = ("aggressive", "balanced", "cautious", "cowardly")
SETTINGS = {"map_id": "frontier", "scenario": "standard", "turns": 44, "optional_rules": [], "win_conditions": [], "expanded_tech": False, "disasters": "off", "capture_the_flag": False,
            "kicked_policy": "ai", "takeover_level": "balanced", "missed_turn": "kick", "rejoin_limit": 1, "opening_purchase": True}
SETS = {
    "plain": {}, "growth": {"optional_rules": ["A_simple_growth"]}, "fives": {"optional_rules": ["A_simple_growth", "A_groups_of_5"]},
    "class2": {"optional_rules": ["B_stronger_class2"]}, "robots": {"optional_rules": ["C_robotic_cap", "E_range_12"]}, "shields": {"optional_rules": ["D_weaker_shields"]},
    "research": {"optional_rules": ["F_research_cap"]}, "guards": {"optional_rules": ["H2_draconis_guards"]}, "disasters": {"disasters": "often"}, "expanded": {"expanded_tech": True},
    "flag": {"capture_the_flag": True}, "wins": {"win_conditions": ["terran10", "pop500"], "turns": None},
    "target": {"optional_rules": ["D_weaker_shields"], "win_conditions": ["secret_target", "guarded_system"]},
    "everything": {"optional_rules": ["A_simple_growth", "A_groups_of_5", "B_stronger_class2", "C_robotic_cap", "D_weaker_shields", "E_range_12", "F_research_cap", "H2_draconis_guards"],
                   "disasters": "often", "expanded_tech": True, "capture_the_flag": True, "win_conditions": ["terran10", "pop500", "guarded_system", "secret_target"], "turns": None},
    "shared": {"shared_research": True}, "bio": {"bioweapons": True}, "bio+disasters": {"bioweapons": True, "disasters": "normal"},
    "life": {"optional_rules": ["I_life_support"]}, "life+": {"optional_rules": ["A_simple_growth", "A_groups_of_5", "I_life_support"], "shared_research": True, "expanded_tech": True, "disasters": "often"},
    "carriers": {"optional_rules": ["U_carriers", "S_harvesting"]},
}
RACES = ("beavers", "alp", "bwbach", "badgers")
ENGINE = PLUGIN.engine


def new(seed: int, rules: str = "plain", scenario: str | None = None, races: bool = False, map_id: str = "frontier", seats: int = 4):
    """A game of computer players of all levels."""
    s = SETTINGS | SETS[rules] | {"scenario": scenario or ("standard", "space_gamer_2")[seed % 2]}
    s["optional_rules"] = s["optional_rules"] + (["G_racial_advantages"] if races else [])
    who = [{"name": f"P{i + 1}", "entry": i + 1, "ai": LEVELS[(seed + i) % 4], "trait": RACES[i % 4] if races and i < 4 else None} for i in range(seats)]
    return ENGINE.new_game({"space_gamer_2": "quick"}.get(s["scenario"], s["scenario"]), who, f"{seed:032x}", "test",
                           tr.options_from_old(s, None) | ({"map": map_id} if map_id != "frontier" else {}))


def turn(g):
    """Everybody gives their orders; the turn ends. (the game, what happened)"""
    now, happened = (g.stage, g.round), []
    while g.stage != "finished" and (g.stage, g.round) == now:
        if not g.requests:
            happened += ENGINE.run(g)
            continue
        r = g.requests[0]
        g, ev = ENGINE.submit(g, r.seat, PLUGIN.ai[g.seat(r.seat).ai](ENGINE, r.seat, None)[0](g, r), r.id)
        happened += ev
    return g, happened


def later(turns: int, *a, **kw):
    g = new(*a, **kw)
    while g.round <= turns and g.stage != "finished":
        g, _ = turn(g)
    return g


def shake(g, seed: int) -> None:
    """An odd position: strange research, defences, fleets and owners, as hardly any game would have."""
    r, places = random.Random(seed), [s for s in g.top_sites() if s.opened and g.parts(s)]
    for s in g.seats:
        s.mods += [m for m in ("shields", "robotic_industry", "adv_missile", "cruiser_tech", "speed_5") if m in ENGINE.pack.modifiers and m not in s.mods and r.random() < 0.4]
    for site in r.sample(places, min(6, len(places))):
        p, s = r.choice(g.parts(site)), r.choice(g.seats)
        if not p.owner:
            p.owner, p.since = s.id, g.round
            site.known_by = sorted({*site.known_by, s.id})
        p.stores = {"population": r.randint(1, 40), "factories": r.randint(0, 20), "missile_bases": r.randint(0, 6)} | ({"shield": 1} if r.random() < 0.4 else {})
        for _ in range(r.randint(1, 3)):
            q = r.choice(g.seats)
            gid = g.new_group_id(q.id)
            g.groups[gid] = Group(gid, q.id, {r.choice(("corvette", "cruiser", "dreadnought", "transport", "scout")): r.randint(1, 8)}, site.pos, site.id, name=f"Odd {gid}")


def _plain(x):
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    return [_plain(v) for v in x] if isinstance(x, list | tuple) else x


def digest(*what) -> str:
    return hashlib.sha256(json.dumps(_plain(what), sort_keys=True).encode()).hexdigest()[:16]


def mark(g, happened) -> str:
    return digest({k: v for k, v in g.to_dict().items() if k != "pack"}, happened, [PLUGIN._view(g, s.id) for s in g.seats])


WHOLE = {f"{rules} {seed}": {"seed": seed, "rules": rules, "races": seed % 3 == 0} for i, rules in enumerate(SETS) for seed in (2 * i + 1, 2 * i + 2)}
WHOLE |= {f"map {m}": {"seed": i + 40, "map_id": m, "races": True, "scenario": "space_gamer_2"} for i, m in enumerate(sorted(ENGINE.pack.maps)) if m != "frontier"}
ODD = {f"{rules} {seed}": {"seed": seed + 100, "rules": rules, "races": seed == 2} for rules in SETS for seed in (1, 2, 3)}


def whole(**kw) -> list[str]:
    """A game to its end (or turn 60): what each turn came to."""
    g, out = new(**kw), []
    while g.stage != "finished" and g.round <= 60:
        g, happened = turn(g)
        out.append(mark(g, happened))
    return out


def odd(seed: int, **kw) -> list[str]:
    g, out = later(9, seed, **kw), []
    for k in range(3):
        if g.stage == "finished":
            break
        shake(g, seed * 10 + k)
        g, happened = turn(g)
        out.append(mark(g, happened))
    return out
