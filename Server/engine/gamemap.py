"""Map definition loading (JSON from Server/data/maps).

The map files keep the original board's hex labels as a data format. They are converted to real coordinates once, here;
nothing outside this module and `hexgrid` knows about hexes.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from . import hexgrid, space
from .space import Point

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
STAR_COLORS = ("blue", "green", "yellow", "orange", "red")


@dataclass(frozen=True)
class Star:
    name: str
    pos: Point
    color: str


@dataclass(frozen=True)
class GameMap:
    id: str
    name: str
    stars: dict[str, Star]               # by name
    clouds: tuple[space.Cloud, ...]
    entries: dict[int, Point]            # entry number (1-4) -> where ships enter the map
    obstacles: space.Obstacles

    def star_by_name(self, name: str) -> Star:
        return self.stars[name]

    def star_near(self, p: Point, radius: float = space.STAR_RADIUS) -> Star | None:
        """The closest star within `radius` of p, if any."""
        best = min(self.stars.values(), key=lambda s: space.dist(s.pos, p))
        return best if space.dist(best.pos, p) <= radius + space.EPS else None

    def in_cloud(self, p: Point) -> bool:
        return self.obstacles.in_cloud(p)

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        pts = [s.pos for s in self.stars.values()] + list(self.entries.values())
        return min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)


def _pt(label: str) -> Point:
    h = hexgrid.parse(label)
    return space.hex_center(h.col, h.row)


def from_dict(d: dict) -> GameMap:
    stars = {}
    for s in d["stars"]:
        if s["color"] not in STAR_COLORS:
            raise ValueError(f"bad star color {s['color']!r}")
        if s["name"] in stars:
            raise ValueError(f"two stars called {s['name']!r}")
        stars[s["name"]] = Star(s["name"], _pt(s["hex"]), s["color"])
    if len({s.pos for s in stars.values()}) != len(stars):
        raise ValueError("two stars at the same place")
    clouds = tuple(space.Cloud([_pt(x) for x in group]) for group in d["clouds"])
    entries = {int(k): _pt(v) for k, v in d["entry_hexes"].items()}
    return GameMap(d["id"], d["name"], stars, clouds, entries, space.Obstacles(clouds))


def for_game(game, base: GameMap) -> GameMap:
    """The map of one game: the base map plus the stars the game added (Capture the Flag capitals)."""
    extra = (getattr(game, "extras", None) or {}).get("extra_stars") or []
    if not extra or all(s["name"] in base.stars for s in extra):
        return base
    stars = dict(base.stars)
    for s in extra:
        stars[s["name"]] = Star(s["name"], (float(s["pos"][0]), float(s["pos"][1])), s["color"])
    return GameMap(base.id, base.name, stars, base.clouds, base.entries, base.obstacles)


def load(map_id: str = "original", data_dir: Path = DATA_DIR) -> GameMap:
    with open(data_dir / "maps" / f"{map_id}.json") as f:
        return from_dict(json.load(f))
