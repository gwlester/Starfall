"""Map definition loading (JSON from Server/data/maps)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from . import hexgrid
from .hexgrid import Hex

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
STAR_COLORS = ("blue", "green", "yellow", "orange", "red")


@dataclass(frozen=True)
class Star:
    name: str
    hex: Hex
    color: str


@dataclass(frozen=True)
class GameMap:
    id: str
    name: str
    stars: dict[Hex, Star]
    clouds: frozenset[Hex]
    entry_hexes: dict[int, Hex]  # entry number (1-4) -> hex

    def star_at(self, h: Hex) -> Star | None:
        return self.stars.get(h)

    def is_star(self, h: Hex) -> bool:
        return h in self.stars

    def is_cloud(self, h: Hex) -> bool:
        return h in self.clouds

    def star_by_name(self, name: str) -> Star:
        for s in self.stars.values():
            if s.name == name:
                return s
        raise KeyError(name)


def from_dict(d: dict) -> GameMap:
    stars = {}
    for s in d["stars"]:
        h = hexgrid.parse(s["hex"])
        if s["color"] not in STAR_COLORS:
            raise ValueError(f"bad star color {s['color']!r}")
        if h in stars:
            raise ValueError(f"two stars in hex {s['hex']}")
        stars[h] = Star(s["name"], h, s["color"])
    clouds = frozenset(hexgrid.parse(x) for group in d["clouds"] for x in group)
    entries = {int(k): hexgrid.parse(v) for k, v in d["entry_hexes"].items()}
    return GameMap(d["id"], d["name"], stars, clouds, entries)


def load(map_id: str = "original", data_dir: Path = DATA_DIR) -> GameMap:
    with open(data_dir / "maps" / f"{map_id}.json") as f:
        return from_dict(json.load(f))
