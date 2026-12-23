"""Star maps (ToDo item 9, decisions R42).

A map file (JSON, `Server/data/maps/<id>.json`, or a creator's map from storage) is in real coordinates: one unit is
the spacing of the original board's hexes (ships move 2-8 units a turn, command range 8); east and north are positive.

    {"format": 2, "id", "name", "author", "description", "max_players",
     "stars":   [{"name", "x", "y", "type"}],        type B, F, G, K or M (shown blue, green, yellow, orange, red)
     "clouds":  [{"x", "y", "r", "sides"?}],         discs; overlapping discs make one cloud
     "entries": [{"x", "y"}],                        one per player, numbered from 1 in this order
     "home_stars": ["star", ...],                    one per entry (quick start), type G
     "guarded": "star" | null,                       where optional rule H2 puts the neutral guards
     "star_cards": true}                             only the original map: planets come from the card decks

The original board's hex file (`maps/source/original-hex.json`) is read only by `from_hex_dict`, to make the original
map once (`tools/convert_original_map.py`).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import space
from .space import Point

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
STAR_COLORS = ("blue", "green", "yellow", "orange", "red")
STAR_TYPES = ("B", "F", "G", "K", "M")
TYPE_COLOR = dict(zip(STAR_TYPES, STAR_COLORS))
COLOR_TYPE = dict(zip(STAR_COLORS, STAR_TYPES))
FORMAT = 2


@dataclass(frozen=True)
class Star:
    name: str
    pos: Point
    color: str

    @property
    def type(self) -> str:
        return COLOR_TYPE[self.color]


@dataclass(frozen=True)
class GameMap:
    id: str
    name: str
    stars: dict[str, Star]               # by name
    clouds: tuple[space.Cloud, ...]
    entries: dict[int, Point]            # entry number (from 1) -> where ships enter the map
    obstacles: space.Obstacles
    max_players: int = 4
    home_stars: dict[int, str] = field(default_factory=dict)   # entry number -> quick-start home star
    guarded: str | None = None
    star_cards: bool = False
    author: str = ""
    description: str = ""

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


def group_discs(discs: list[dict]) -> list[list[dict]]:
    """Overlapping discs make one cloud (connected groups, in the order of their first disc)."""
    n = len(discs)
    parent = list(range(n))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(n):
        for j in range(i + 1, n):
            a, b = discs[i], discs[j]
            if space.dist((a["x"], a["y"]), (b["x"], b["y"])) < a["r"] + b["r"] - 1e-9:
                ri, rj = root(i), root(j)
                if ri != rj:
                    parent[max(ri, rj)] = min(ri, rj)
    groups: dict[int, list[dict]] = {}
    for i in range(n):
        groups.setdefault(root(i), []).append(discs[i])
    return [groups[k] for k in sorted(groups)]


def cloud_of(group: list[dict]) -> space.Cloud:
    return space.Cloud([(float(d["x"]), float(d["y"])) for d in group], [float(d["r"]) for d in group],
                       [int(d.get("sides") or space.DISC_SIDES) for d in group])


def from_dict(d: dict) -> GameMap:
    """A map from the format-2 dict. Only shape errors are raised here; `mapcheck` judges whether a map is good."""
    if d.get("format") != FORMAT:
        raise ValueError("not a format 2 map")
    stars = {}
    for s in d["stars"]:
        if s["type"] not in TYPE_COLOR:
            raise ValueError(f"bad star type {s['type']!r}")
        if s["name"] in stars:
            raise ValueError(f"two stars called {s['name']!r}")
        stars[s["name"]] = Star(s["name"], (float(s["x"]), float(s["y"])), TYPE_COLOR[s["type"]])
    if len({s.pos for s in stars.values()}) != len(stars):
        raise ValueError("two stars at the same place")
    clouds = tuple(cloud_of(g) for g in group_discs(list(d.get("clouds") or [])))
    entries = {i + 1: (float(e["x"]), float(e["y"])) for i, e in enumerate(d["entries"])}
    homes = {i + 1: h for i, h in enumerate(d.get("home_stars") or []) if h}
    return GameMap(str(d["id"]), str(d["name"]), stars, clouds, entries, space.Obstacles(clouds),
                   max_players=int(d.get("max_players") or len(entries)), home_stars=homes,
                   guarded=d.get("guarded") or None, star_cards=bool(d.get("star_cards")),
                   author=str(d.get("author") or ""), description=str(d.get("description") or ""))


def for_game(game, base: GameMap) -> GameMap:
    """The map of one game: the base map plus the stars the game added (Capture the Flag capitals)."""
    extra = (getattr(game, "extras", None) or {}).get("extra_stars") or []
    if not extra or all(s["name"] in base.stars for s in extra):
        return base
    stars = dict(base.stars)
    for s in extra:
        stars[s["name"]] = Star(s["name"], (float(s["pos"][0]), float(s["pos"][1])), s["color"])
    return replace(base, stars=stars)


def builtin_ids(data_dir: Path = DATA_DIR) -> list[str]:
    return sorted(p.stem for p in (data_dir / "maps").glob("*.json"))


def load_dict(map_id: str = "original", data_dir: Path = DATA_DIR) -> dict:
    if "/" in map_id or "\\" in map_id or map_id.startswith("."):
        raise ValueError("bad map id")
    with open(data_dir / "maps" / f"{map_id}.json") as f:
        return json.load(f)


def load(map_id: str = "original", data_dir: Path = DATA_DIR) -> GameMap:
    return from_dict(load_dict(map_id, data_dir))


# -- the original board's hex file (source only) --------------------------------------------------------------

def from_hex_dict(d: dict, home_hexes: list[str], guarded: str | None) -> dict:
    """The original board's hex file as a format-2 map dict. Positions are the hex centres, exactly; each cloud hex
    becomes a 6-sided disc of the hex's corner radius, so the clouds are the same shapes as on the board."""
    from . import hexgrid

    def pt(label: str) -> Point:
        h = hexgrid.parse(label)
        return space.hex_center(h.col, h.row)

    stars = [{"name": s["name"], "x": pt(s["hex"])[0], "y": pt(s["hex"])[1], "type": COLOR_TYPE[s["color"]]}
             for s in d["stars"]]
    clouds = [{"x": pt(x)[0], "y": pt(x)[1], "r": space.HEX_R, "sides": 6} for group in d["clouds"] for x in group]
    keys = sorted(d["entry_hexes"], key=int)
    entries = [{"x": pt(d["entry_hexes"][k])[0], "y": pt(d["entry_hexes"][k])[1]} for k in keys]
    by_pos = {(s["x"], s["y"]): s["name"] for s in stars}
    homes_pos = [pt(h) for h in home_hexes]
    home_stars = []
    for e in entries:                                   # the home star nearest each entry, as the quick start had it
        hp = min(homes_pos, key=lambda p: space.dist(p, (e["x"], e["y"])))
        home_stars.append(by_pos[hp])
    return {"format": FORMAT, "id": d["id"], "name": d["name"], "author": "Starfall",
            "description": "The original board: 54 stars, 8 clouds, 4 corners to enter from.",
            "max_players": len(entries), "stars": stars, "clouds": clouds, "entries": entries,
            "home_stars": home_stars, "guarded": guarded, "star_cards": True}
