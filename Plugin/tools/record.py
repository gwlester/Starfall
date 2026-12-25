"""Write down what the test games come to now (Plugin/tests/recorded.json), after a rule was changed on purpose:

    PYTHONPATH=Plugin:Plugin/tests:<folder of the game engine> python Plugin/tools/record.py
"""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from games import ODD, WHOLE, odd, whole


def one(kind: str, name: str) -> tuple:
    return kind, name, whole(**WHOLE[name]) if kind == "whole" else odd(**ODD[name])


if __name__ == "__main__":
    out = {"whole": {}, "odd": {}}
    with ProcessPoolExecutor() as pool:
        for kind, name, marks in pool.map(one, ["whole"] * len(WHOLE) + ["odd"] * len(ODD), [*WHOLE, *ODD]):
            out[kind][name] = marks
    (Path(__file__).resolve().parents[1] / "tests" / "recorded.json").write_text(json.dumps(out, indent=0) + "\n")
    print(sum(map(len, out["whole"].values())), "turns of whole games,", sum(map(len, out["odd"].values())), "odd turns")
