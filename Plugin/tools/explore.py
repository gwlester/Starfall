"""What a rule does to the game: computer players against each other with and without it.

    export PYTHONPATH=Plugin:<folder of the game engine>
    python Plugin/tools/explore.py effect agriculture --games 32        # everybody uses it, against the same games without it
    python Plugin/tools/explore.py worth agriculture --games 32         # one of four uses it, against the same games in which nobody does
    ... --pack '{"modifiers": {...}}'  other numbers: laid over the pack;  --ai '{...}'  the same for ai.json
"""
from __future__ import annotations

import argparse
import copy
import json
import os
from concurrent.futures import ProcessPoolExecutor
from statistics import mean, stdev

from starfall.blocks import tally
from gamekit.engine import Context, Engine
from gamekit.pack import changed

from starfall.plugin import AI, PLUGIN
from starfall.settler import settler

RACES = list(PLUGIN.engine.pack.game["races"])


def game(rules: list, seed: int, users: tuple, over: dict, ai_over: dict, level: str, rounds: int, watch: list) -> dict:
    """Four players of one level, a race each, places rotated. `users`: the races that take notice of the `watch`ed tracks and rules."""
    pack = PLUGIN.engine.pack
    pack._forms.clear()
    if over or rounds > 44:                                # (longer than anybody may choose: only to see what would happen)
        from dataclasses import replace
        pack = replace(pack, rules=changed(pack.rules, over.get("rules", {})), modifiers=changed(pack.modifiers, over.get("modifiers", {})), units=changed(pack.units, over.get("units", {})),
                       game=changed(pack.game, {"choose": {"rounds": [10, max(44, rounds)]}}), _forms={})
    e, ai = Engine(pack), changed(copy.deepcopy(AI), ai_over)
    blind = copy.deepcopy(ai)
    paths = lambda r: {it["track"] for it in pack.rules[r].get("changes", {}).get("blocks", {}).get("produce", {}).get("upgrades", {}).values() if "track" in it}                  # noqa: E731
    usual = {it["track"] for it in pack.blocks["produce"]["upgrades"].values()}
    blind["levels"][level]["ignores"] = [*watch, *sorted(set().union(*(paths(r) for r in watch if r in pack.rules)) - usual)]
    players = {True: settler(ai, level), False: settler(blind, level)}
    race = RACES[seed % 4:] + RACES[:seed % 4]
    g = e.new_game("standard", [{"entry": i + 1, "ai": level, "trait": r} for i, r in enumerate(race)], seed=f"{seed:032x}", game_id=f"x{seed}",
                   options={"rules": rules, "rounds": rounds})
    n = {k: {r: 0 for r in race} for k in ("income", "sold", "carried", "built", "lost", "terraformed", "paid_works", "refused", "wasted", "captures", "abroad", "duty", "traders_lost", "stopped", "jumps", "gate_jumps", "shut", "caught", "gates", "wells", "found", "archives", "swarms", "broken", "dims", "masks", "unmasked", "won_over", "won_again", "collapsed", "guards", "boats", "carriers", "carriers_lost", "habitats", "buoys", "laid", "passed", "silent", "worn", "attacks", "warned", "heard", "shared", "leaked", "told", "told_right", "told_wrong", "cloaked_seen", "unnamed")}
    lately: dict = {}                                      # (who, of whom) -> round of the last report of a buoy
    who, when, curve, ships = {f"p{i + 1}": r for i, r in enumerate(race)}, {r: {} for r in race}, {r: {} for r in race}, {}
    while g.stage != "finished":
        ev = e.run(g) if not g.requests else None
        if ev is None:
            q = g.requests[0]
            g, ev = e.submit(g, q.seat, players[who[q.seat] in users](e, q.seat, None)[0](g, q), q.id)
        if g.marks.get("told") and lately.get("day") != g.round:
            lately["day"] = g.round
            for sid, sites in g.marks["told"].items():
                for site, rep in sites.items():
                    said = [x["units"] for x in rep["groups"]]
                    real = [x.units for x in g.groups_at(site) if x.owner != sid]
                    n["told"][who[sid]] += len(real)
                    n["told_right"][who[sid]] += sum(u in real for u in said)
                    n["told_wrong"][who[sid]] += sum(u not in real for u in said)
        for x in ev:
            t, r = x["type"], who.get(x.get("seat"))
            if t == "production":
                n["income"][r] += x["income"]
                n["wasted"][r] += x["wasted"]
                n["masks"][r] += "mask" in x
                n["gates"][r] += x["installed"].get("jump_gate", 0) / 2
                n["wells"][r] += x["installed"].get("gravity_well", 0)
                n["collapsed"][r] += x.get("collapsed", False)
                n["buoys"][r] += x.get("buoys", 0)
                n["boats"][r] += x["built"].get("patrol_boat", 0)
                n["habitats"][r] += x["built"].get("habitat_ship", 0)
                n["guards"][r] += x["built"].get("gunboat", 0) + x["built"].get("monitor", 0)
                n["carriers"][r] += sum(k for u, k in x["built"].items() if u.startswith("carrier"))
                n["built"][r] += sum(k for u, k in x["built"].items() if u.startswith("trader"))
                curve[r][x["round"] // 11] = curve[r].get(x["round"] // 11, 0) + x["income"]
            elif t in ("buoy_laid", "passed", "buoy_silent", "buoy_ended"):
                n[{"buoy_laid": "laid", "passed": "passed", "buoy_silent": "silent", "buoy_ended": "worn"}[t]][r] += len(x.get("at", [0]))
                if t == "passed":
                    n["cloaked_seen"][r] += "cloaked" in x
                    n["unnamed"][r] += "by" not in x
                if t == "passed" and "by" in x and (x.get("dim") == "armed" or set(x["units"]) & {"corvette", "cruiser", "dreadnought"}):
                    lately[x["seat"], x["by"]] = [*lately.get((x["seat"], x["by"]), []), x["round"]]
            elif t == "sighting" and r and set(x["units"]) & {"corvette", "cruiser", "dreadnought"} and x["by"] in who:
                n["attacks"][r] += 1                       # (warned: a buoy saw warships of theirs in one of the four turns before)
                n["warned"][r] += any(x["round"] - 4 <= k < x["round"] for k in lately.get((x["seat"], x["by"]), []))
            elif t == "overheard":
                n["heard"][r] += 1
                n["shared"][r] += sum(x["shared"].values())
                n["leaked"][r] += len(x["acquired"])
            elif t == "sold":
                n["sold"][r] += x["paid"]
                n["carried"][r] += x["count"]
                n["abroad"][r] += x["paid"] * (x["owner"] != x["seat"])
                n["duty"][who[x["owner"]]] += x["duty"]
            elif t == "battle":
                for o in x["seats"]:
                    if o in who:
                        n["carriers_lost"][who[o]] += sum(k for q in x["rounds"] for u, k in q["destroyed"].get(o, {}).items() if u.startswith("carrier"))
                        n["traders_lost"][who[o]] += sum(k - x["survivors"].get(o, {}).get(u, 0) for u, k in x["start"].get(o, {}).items() if u.startswith("trader")) if o not in {w["seat"] for w in x["withdrew"]} else 0
            elif t == "terraformed":
                n["terraformed"][r] += 1
            elif t == "works_paid":
                n["paid_works"][r] += x["paid"]
            elif t == "jumped":
                n["jumps"][r] += 1
                n["gate_jumps"][r] += x["way"] == "gate"
            elif t in ("jump_waits", "jump_failed"):
                n["shut"][r] += 1
            elif t in ("caught", "passage_found", "archive"):
                n[{"caught": "caught", "passage_found": "found", "archive": "archives"}[t]][r] += 1
            elif t == "swarm_paid":
                n["swarms"][r] += x["new"]
                n["dims"][r] += x["new"] and x["pieces"] >= 3
            elif t == "swarm_broken":
                n["broken"][who[x["owner"]]] += 1
            elif t == "winning":
                n["won_over"][who[x["by"]]] += x["how"] == "done"
                n["won_again"][who[x["by"]]] += x["how"] == "again"
            elif t == "land_failed":
                n["unmasked"][r] += "mask" in x["reason"]
            elif t == "order_rejected":
                n["refused"][r] += 1
            elif t == "trade_stopped":
                n["stopped"][r] += 1
            elif t == "upgrade" and x["acquired"]:
                when[r][x["item"]] = x["round"]
            elif t == "siege" and x["outcome"] == "captured":
                n["captures"][who[x["attacker"]]] += 1
    c, out = Context(pack, g), {}
    for s in g.seats:
        sc = tally.score(c, s.id)
        parts = [p for p in g.settled(s.id)]
        full = [p.store("population") / max(1, p.attrs["capacity"]) for p in parts]
        out[who[s.id]] = {"points": sc["points"], "people": sc["people"], "planets": len(parts), "terran": sum(p.attrs["type"] == "terran" for p in parts), "full": mean(full) if full else 0,
                          "traders": sum(k for x in g.groups_of(s.id) for u, k in x.units.items() if u.startswith("trader")), "warships": sum(k for x in g.groups_of(s.id) for u, k in x.units.items() if u in ("corvette", "cruiser", "dreadnought")),
                          "when": when[who[s.id]], "curve": curve[who[s.id]]} | {k: v[who[s.id]] for k, v in n.items()}
    return out


def _one(x):
    return game(*x)


def many(jobs: list) -> list[dict]:
    with ProcessPoolExecutor(max(1, int(os.environ.get("PROCS", 12)))) as pool:
        return list(pool.map(_one, jobs))


def line(name: str, xs: list) -> str:
    return f"{name:12} {mean(xs):7.1f}"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["effect", "worth"])
    p.add_argument("rules", nargs="+")
    p.add_argument("--games", type=int, default=32)
    p.add_argument("--first", type=int, default=1)
    p.add_argument("--level", default="balanced")
    p.add_argument("--rounds", type=int, default=44)
    p.add_argument("--also", nargs="*", default=["shared_research"], help="rules in both sets of games (default: as new games have it)")
    p.add_argument("--pack", default="{}")
    p.add_argument("--ai", default="{}")
    p.add_argument("--watch", nargs="*", help="worth: only these tracks or rules are ignored by the others (default: the rules)")
    p.add_argument("--new-only", action="store_true", help="effect: without the games it is compared with")
    a = p.parse_args()
    seeds, over, aio = range(a.first, a.first + a.games), json.loads(a.pack), json.loads(a.ai)
    job = lambda rules, users: [(rules, s, users, over, aio, a.level, a.rounds, a.watch or a.rules) for s in seeds]                       # noqa: E731
    if a.what == "effect":
        rs = many(job(a.also, ()) * (not a.new_only) + job(a.also + a.rules, tuple(RACES)))
        old, new = ([], rs) if a.new_only else (rs[:a.games], rs[a.games:])
        for title, xs in (("without", old), ("with", new))[a.new_only:]:
            rows = [r for g in xs for r in g.values()]
            best = lambda k: mean(max(r[k] for r in g.values()) for g in xs)                                               # noqa: E731
            gap = mean((lambda q: q[0] - q[1])(sorted((r["points"] for r in g.values()), reverse=True)) for g in xs)
            print(f"{title:8}" + "".join(f" {k} {mean(r[k] for r in rows):.1f}" for k in ("points", "people", "planets", "terran", "income", "warships", "captures", "wasted", "sold", "abroad", "duty", "built", "traders", "traders_lost", "terraformed", "paid_works", "refused", "stopped", "jumps", "gate_jumps", "shut", "caught", "gates", "wells", "found", "archives", "swarms", "broken", "dims", "masks", "unmasked", "won_over", "won_again", "collapsed", "guards", "boats", "carriers", "carriers_lost", "habitats", "buoys", "laid", "passed", "silent", "worn", "attacks", "warned", "heard", "shared", "leaked", "told", "told_right", "told_wrong", "cloaked_seen", "unnamed"))
                  + f" full {mean(r['full'] for r in rows):.2f} | best points {best('points'):.1f}, lead {gap:.1f}")
            print("         income by 11 turns", [round(mean(r["curve"].get(q, 0) for r in rows)) for q in range(-(-a.rounds // 11))], "| points by race", {k: round(mean(g[k]["points"] for g in xs), 1) for k in RACES},
                  "| wins", {k: sum(g[k]["points"] == max(r["points"] for r in g.values()) for g in xs) for k in RACES})
        got = {}
        for g in new:
            for r in g.values():
                for m, t in r["when"].items():
                    got.setdefault(m, []).append(t)
        print("         researched (share of players, mean turn):", {m: (round(len(t) / 4 / a.games, 2), round(mean(t))) for m, t in sorted(got.items(), key=lambda x: mean(x[1])) if any(k in m for k in ("farming", "terraforming", "wormhole", "gate", "mass_", "gravity", "interdict", "emission", "cloak", "scan", "tachyon", "solar", "statistics", "forecast", "census", "false_", "masks", "assimil", "carrier", "habitats", "buoy"))})
        return
    both = a.also + a.rules
    rs = many([j for who in [(), *[(r,) for r in RACES]] for j in job(both, who)])
    n, all_ = a.games, []
    inc, ppl, win = [], [], [0, 0]
    for k, race in enumerate(RACES, 1):
        x, y = rs[:n], rs[k * n:(k + 1) * n]
        d = [b[race]["points"] - c[race]["points"] for b, c in zip(y, x)]
        inc += [b[race]["income"] - c[race]["income"] for b, c in zip(y, x)]
        ppl += [b[race]["people"] - c[race]["people"] for b, c in zip(y, x)]
        win = [win[0] + sum(g[race]["points"] == max(r["points"] for r in g.values()) for g in x), win[1] + sum(g[race]["points"] == max(r["points"] for r in g.values()) for g in y)]
        all_ += d
        print(f"   {race:8} points {mean(c[race]['points'] for c in x):5.1f} -> {mean(b[race]['points'] for b in y):5.1f}")
    e = lambda q: f"{mean(q):+.1f} (give or take {2 * stdev(q) / len(q) ** .5:.1f})"                                          # noqa: E731
    print(f"worth of {'+'.join(a.watch or a.rules)}: points {e(all_)}, income {e(inc)}, people {e(ppl)}, firsts {win[0]} -> {win[1]} of {4 * n}")


if __name__ == "__main__":
    main()
