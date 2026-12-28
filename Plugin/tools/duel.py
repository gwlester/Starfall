"""Starfall's computer players against each other, many games at once.

    export PYTHONPATH=Plugin:<folder of the game engine>
    python Plugin/tools/duel.py levels --games 48         # the four levels in one game, places rotated
    python Plugin/tools/duel.py races --games 48          # the four races at one level, places rotated
    python Plugin/tools/duel.py styles --games 48         # each race with its own style against three plain ones, and all plain

Points are the game's own; more people decide between equals.
"""
from __future__ import annotations

import argparse
import os
import time
from concurrent.futures import ProcessPoolExecutor
from statistics import stdev

from starfall.blocks import tally
from gamekit.engine import Context

from starfall.plugin import AI, PLUGIN
from starfall.settler import settler

E = PLUGIN.engine
PLAIN = {k: settler(AI, k, plain=True) for k in AI["levels"]}                        # as in the live game: no styles
LEVELS, RACES = list(AI["levels"]), list(E.pack.game["races"])


def standing(g, sid: str) -> tuple[int, int]:
    s = tally.score(Context(E.pack, g), sid)
    return s["points"], s["people"]


def game(seats: list[tuple], seed: int, scenario: str = "standard", styled: tuple | None = None) -> dict:
    """One game; a seat is (level, race or None). `styled`: the races that play in their own style (default: all). Entry points go in order."""
    g = E.new_game(scenario, [{"entry": i + 1, "ai": lv, "trait": race} for i, (lv, race) in enumerate(seats)], seed=f"{seed:032x}", game_id=f"duel{seed}")
    trait = {f"p{i + 1}": race for i, (_, race) in enumerate(seats)}
    t0, slow, refused, battles, taken = time.time(), 0.0, 0, 0, 0
    while g.stage != "finished":
        if not g.requests:
            E.run(g)
            continue
        q = g.requests[0]
        t = time.time()
        acts = (PLUGIN.ai if styled is None or trait[q.seat] in styled else PLAIN)[g.seat(q.seat).ai](E, q.seat, None)[0](g, q)
        slow = max(slow, time.time() - t)
        g, ev = E.submit(g, q.seat, acts, q.id)
        refused += sum(e["type"] == "order_rejected" for e in ev)
        battles += sum(e["type"] == "battle" for e in ev)
        taken += sum(e["type"] == "captured" or e["type"] == "siege" and e["outcome"] == "captured" for e in ev)
    return {"standing": [standing(g, s.id) for s in g.seats], "seats": seats, "slow": slow, "time": time.time() - t0, "refused": refused, "battles": battles, "taken": taken}


def _one(x):
    return game(*x)


def many(jobs: list[tuple]) -> list[dict]:
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 2)) as pool:
        return list(pool.map(_one, jobs))


def turn(xs: list, k: int) -> list:
    return xs[k % len(xs):] + xs[:k % len(xs)]


def styles(a) -> None:
    """Each race's gain from its own style: the same games with and without it, against three plain players."""
    line, seeds = [(a.level, r) for r in RACES], range(a.first, a.first + a.games)
    rs = many([(turn(line, s), s, a.scenario, who) for who in [(), *[(r,) for r in RACES]] for s in seeds])
    n = a.games
    for k, race in enumerate(RACES, 1):
        got = [[(r["standing"][r["seats"].index((a.level, race))], max(r["standing"])) for r in rs[i * n:(i + 1) * n]] for i in (0, k)]
        d = [y[0][0] - x[0][0] for x, y in zip(*got)]
        print(f"{race:8} plain: points {sum(x[0] for x, _ in got[0]) / n:4.1f}, first {sum(x == m for x, m in got[0]):2} | own style: points {sum(x[0] for x, _ in got[1]) / n:4.1f}, "
              f"first {sum(x == m for x, m in got[1]):2} of {n} | gain {sum(d) / n:+.1f} (give or take {2 * stdev(d) / n ** 0.5:.1f})")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["levels", "races", "styles"])
    p.add_argument("--games", type=int, default=48)
    p.add_argument("--first", type=int, default=1)
    p.add_argument("--level", default="balanced", help="for races")
    p.add_argument("--scenario", default="standard")
    a = p.parse_args()
    if a.what == "styles":
        return styles(a)
    line = [(lv, None) for lv in LEVELS] if a.what == "levels" else [(a.level, r) for r in RACES]
    rs = many([(turn(line, s), s, a.scenario) for s in range(a.first, a.first + a.games)])
    for who in line:
        got = [(r["standing"][i], max(r["standing"])) for r in rs for i, s in enumerate(r["seats"]) if s == who]
        print(f"{who[1] if a.what == 'races' else who[0]:11} points {sum(x[0] for x, _ in got) / len(got):5.1f}  people {sum(x[1] for x, _ in got) / len(got):5.0f}  first in {sum(x == m for x, m in got)} of {len(got)}")
    print(f"battles {sum(r['battles'] for r in rs) / len(rs):.0f} and captures {sum(r['taken'] for r in rs) / len(rs):.1f} a game; refused orders {sum(r['refused'] for r in rs)}; "
          f"slowest answer {max(r['slow'] for r in rs):.2f} s; a game {sum(r['time'] for r in rs) / len(rs):.0f} s")


if __name__ == "__main__":
    main()
