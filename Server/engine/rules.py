"""Rules data access (JSON in Server/data) and small helpers."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .gamemap import DATA_DIR

ENGINE_VERSION = "0.1.0"
BASE_SPEED = 2


@lru_cache(maxsize=None)
def _load(name: str, data_dir: Path = DATA_DIR) -> dict:
    with open(data_dir / f"{name}.json") as f:
        return json.load(f)


def standard() -> dict:
    return _load("rules_standard")


def expanded() -> dict:
    return _load("research_expanded")


IMMOBILE = ("patrol_boat", "gunboat", "monitor")     # expanded variant: built without stardrive, never leave their star


@lru_cache(maxsize=None)
def _ship_table(expanded_tech: bool) -> dict:
    out = {k: dict(v) for k, v in standard()["ship_types"].items()}
    if expanded_tech:                                   # corvettes need research; three immobile defence ships
        out["corvette"]["requires"] = "corvette_tech"
        for t, v in expanded()["ship_types"].items():
            out[t] = {"warship": True, "cost": v["cost"], "class": v["class"], "requires": f"{t}_tech",
                      "range_limited": False, "mobile": False}
    return out


@lru_cache(maxsize=None)
def _installation_table(expanded_tech: bool) -> dict:
    out = {k: dict(v) for k, v in standard()["installations"].items()}
    if expanded_tech:
        out["mega_missile_base"] = {"cost": expanded()["installations"]["mega_missile_base"]["cost"],
                                    "requires": "mega_missile_base_tech", "class": 3}
        out["climate_control"] = {"cost": 25, "requires": "planet_climate_control", "max_per_planet": 1}
    return out


def ship_types(game=None) -> dict:
    """Ship types of the game (the expanded variant adds immobile ones and makes corvettes need research)."""
    return _ship_table(bool(game is not None and game.settings.expanded_tech))


def installations(game=None) -> dict:
    return _installation_table(bool(game is not None and game.settings.expanded_tech))


def scenarios() -> dict:
    return _load("scenarios")


def star_cards() -> dict:
    return _load("star_cards")


def random_tables() -> dict:
    return _load("random_star_systems")


def sides() -> list[dict]:
    return _load("sides")["sides"]


def opt(game, rule_id: str) -> bool:
    """Is this optional rule on in the game? (ids from optional_rules.json, e.g. "A_simple_growth")"""
    return game is not None and rule_id in game.settings.optional_rules


def optional_rules() -> dict:
    return _load("optional_rules")


MEDICINE_TRACK = [   # with random disasters on (R36-2): each level makes plague a fifth less likely
    {"id": "sanitation", "level": 1, "cost": 20, "effect": "plague a fifth less likely, and shorter"},
    {"id": "vaccines", "level": 2, "cost": 45, "effect": "plague two fifths less likely, and shorter"},
    {"id": "antivirals", "level": 3, "cost": 80, "effect": "plague three fifths less likely, and shorter"},
    {"id": "gene_therapy", "level": 4, "cost": 130, "effect": "plague four fifths less likely, and shorter"},
    {"id": "nanomedicine", "level": 5, "cost": 200, "effect": "no plague"},
]


def research_items(expanded_tech: bool = False, medicine: bool = False) -> dict[str, dict]:
    """All research items by id, with their track name added."""
    src = expanded()["research"] if expanded_tech else standard()["research"]
    out = {}
    for track in ("ship_speed", "weapons", "technology"):
        for item in src[track]:
            out[item["id"]] = {**item, "track": track}
    if medicine:
        for item in MEDICINE_TRACK:
            out[item["id"]] = {**item, "track": "medicine"}
    return out


def game_research(game) -> dict[str, dict]:
    """The research items of this game: its variant, plus Medicine when random disasters are on."""
    return research_items(game.settings.expanded_tech, getattr(game.settings, "disasters", "off") != "off")


def research_cost(items: dict[str, dict], owned: set[str] | frozenset[str], tech_id: str) -> int:
    item = items[tech_id]
    cost = item["cost"]
    for prereq, reduced in item.get("cost_with", {}).items():
        if prereq in owned or _speed_at_least(prereq, owned, items):
            cost = min(cost, reduced)
    return cost


def _speed_at_least(prereq: str, owned: set[str] | frozenset[str], items: dict[str, dict]) -> bool:
    """'speed_5' counts as owned if a faster speed tech is owned (price rule 'speed 5 or more')."""
    if not prereq.startswith("speed_"):
        return False
    need = int(prereq.split("_")[1])
    return any(o.startswith("speed_") and int(o.split("_")[1]) >= need for o in owned if o in items)


def ship_speed(owned: set[str] | frozenset[str]) -> int:
    speeds = [int(o.split("_")[1]) for o in owned if o.startswith("speed_")]
    return max(speeds, default=BASE_SPEED)
