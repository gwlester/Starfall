"""Let computer players of every level and race play each other, and add up how they did: Server/app/ai_tests.json, which the Admin page shows
beside what they did in people's games.

    PYTHONPATH=Plugin:Plugin/tests:<the engine's folder> python Plugin/tools/ai_record.py <games> [processes]

Four empires, 44 turns, the settings the create page begins with; every second game has the races' advantages (rule G). Who plays what, at which
level and where, is drawn for every game by its number, so the same games come out the same. The file is not in the repository (which is
public: it would tell players how strong each race is); a release takes it from this folder.
"""
import json
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import games
from gamekit.engine import Context
from starfall.blocks import tally

TO = Path(__file__).parents[2] / "Server/app/ai_tests.json"


def one(n: int) -> list[tuple]:
    r = random.Random(f"ai record {n}")
    sides = r.sample([*games.RACES, None], 4)
    s = games.SETTINGS | {"optional_rules": ["G_racial_advantages"] if n % 2 else [], "shared_research": True}
    who = [{"name": f"P{i + 1}", "entry": i + 1, "ai": r.choice(games.LEVELS), "trait": side} for i, side in enumerate(sides)]
    g = games.ENGINE.new_game("standard", who, f"{r.getrandbits(128):032x}", "test", games.tr.options_from_old(s, None))
    while g.stage != "finished":
        g, _ = games.turn(g)
    x = Context(games.ENGINE.pack, g)
    won = tally.result(x)["winners"]
    of = {s.id: (w["ai"], w["trait"] or "human") for s, w in zip(g.seats, who)}
    return [(*of[row["seat"]], row["seat"] in won, games.tr.score_to_old(row)["points"], 1 if row["seat"] in won else row["place"], len(who)) for row in tally.standings(x)]


if __name__ == "__main__":
    many, rows = int(sys.argv[1]), {}
    with ProcessPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else None) as pool:
        for game in pool.map(one, range(many), chunksize=4):
            for level, race, won, points, place, of in game:
                rows.setdefault(f"{level}/{race}", Counter()).update(games=1, won=won, points=points, place=place, of=of)
    TO.write_text(json.dumps({"games": many, "turns": 44, "empires": 4, "rows": {k: {c: rows[k][c] for c in ("games", "won", "points", "place", "of")} for k in sorted(rows)}}, indent=1) + "\n")
