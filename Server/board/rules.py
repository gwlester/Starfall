"""The lists a game's creator chooses from (JSON in Server/data)."""
from __future__ import annotations

import json
from functools import lru_cache

from .gamemap import DATA_DIR


@lru_cache(maxsize=None)
def _load(name: str) -> dict:
    return json.loads((DATA_DIR / f"{name}.json").read_text())


def random_tables() -> dict:
    return _load("random_star_systems")


def sides() -> list[dict]:
    return _load("sides")["sides"]


def optional_rules() -> dict:
    return _load("optional_rules")
