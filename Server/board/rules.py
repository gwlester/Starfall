"""The lists a game's creator chooses from (JSON in Server/data)."""
from __future__ import annotations

import json
from functools import lru_cache

from . import gamemap
from .gamemap import DATA_DIR


@lru_cache(maxsize=None)
def _load(name: str) -> dict:
    return json.loads((DATA_DIR / f"{name}.json").read_text())


def random_tables() -> dict:
    return _load("random_star_systems")


@lru_cache(maxsize=None)
def terran_odds() -> dict[str, float]:
    """How many terran planets a star of each type has on average (all planets are made by dice when a star is first explored)."""
    t = random_tables()
    share = lambda rows, want: sum(hi - lo + 1 for lo, hi, what in rows if what == want) / 100              # noqa: E731
    return {gamemap.COLOR_TYPE[c]: sum((hi - lo + 1) / 100 * n for lo, hi, n in rows) * share(t["planet_type"][c], "terran") for c, rows in t["planet_count"].items()}


def terran_goal(stars: list[dict]) -> int:
    """How many terran planets win a game on this map: two thirds of those its stars can be expected to have (10 on the original map)."""
    odds = terran_odds()
    return max(3, int(sum(odds[s["type"]] for s in stars) * 2 / 3 + 0.5))


def terran_goal_per_star() -> float:
    """The same for each star of a random map, whose stars are not known yet."""
    odds = terran_odds()
    return sum((r["range"][1] - r["range"][0] + 1) / 100 * odds[gamemap.COLOR_TYPE[r["color"]]] for r in random_tables()["star_color"]) * 2 / 3


def sides() -> list[dict]:
    return _load("sides")["sides"]


def optional_rules() -> dict:
    return _load("optional_rules")
