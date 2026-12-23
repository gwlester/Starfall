"""Random star maps (decisions R42-6, R42-7).

Stars are scattered at the real density near the Sun (0.14 per cubic parsec, about 5 light-years apart) in a flattened
region, seen from above, then scaled so the average distance from a star to its nearest neighbour is the original
board's (2.4 units): speeds and ranges feel the same as on the original map. Star types follow the random star system
tables (B 15%, F 15%, G 25%, K 15%, M 30%). Stars get catalogue names ("SFC 2381").

With `auto` the generator also picks the entry points (evenly spaced along the perimeter), a home star (type G) near each entry,
the guarded star (the one nearest the middle) and some clouds; otherwise the creator marks those in the editor.
"""
from __future__ import annotations

import math
import random

from . import gamemap, mapcheck, rules, space

DENSITY = 0.14              # stars per cubic parsec
MEAN_GAP = 2.4              # map units: the original board's average nearest-neighbour distance
FLATTEN = 0.35              # thickness of the region against its width
ASPECT = 4 / 3              # wider than tall, like a screen
MIN_STARS, MAX_STARS = 10, mapcheck.MAX_STARS


def _types(rnd: random.Random, n: int) -> list[str]:
    table = rules.random_tables()["star_color"]
    out = []
    for _ in range(n):
        roll = rnd.randint(1, 100)
        color = next(r["color"] for r in table if r["range"][0] <= roll <= r["range"][1])
        out.append(gamemap.COLOR_TYPE[color])
    return out


def _mean_nn(pts: list) -> float:
    cell = 3.0 * (max(1e-9, _spread(pts)) / max(1, len(pts)) ** 0.5)
    grid: dict = {}
    for i, p in enumerate(pts):
        grid.setdefault((math.floor(p[0] / cell), math.floor(p[1] / cell)), []).append(i)
    total = 0.0
    for i, p in enumerate(pts):
        best, ring = math.inf, 1
        cx, cy = math.floor(p[0] / cell), math.floor(p[1] / cell)
        while best == math.inf or best > (ring - 1) * cell:
            for dx in range(-ring, ring + 1):
                for dy in range(-ring, ring + 1):
                    for j in grid.get((cx + dx, cy + dy), []):
                        if j != i:
                            best = min(best, space.dist(p, pts[j]))
            ring += 1
            if ring > 50:
                break
        total += best if best < math.inf else 0
    return total / len(pts)


def _spread(pts: list) -> float:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return max(max(xs) - min(xs), max(ys) - min(ys))


def scatter(rnd: random.Random, n: int) -> list:
    """n star positions in map units, centred on (0, 0), at least 1 unit apart."""
    volume = n / DENSITY                                # cubic parsecs
    # an elliptic slab: width 2a, height 2b = 2a / ASPECT, thickness FLATTEN * 2a
    a = (volume / (math.pi / ASPECT * 2 * FLATTEN)) ** (1 / 3)
    b = a / ASPECT

    def one():
        while True:
            x, y = rnd.uniform(-a, a), rnd.uniform(-b, b)
            if (x / a) ** 2 + (y / b) ** 2 <= 1:
                return (x, y)                           # the depth (z) is dropped: seen from above

    pts = [one() for _ in range(n)]
    for _ in range(8):
        k = MEAN_GAP / _mean_nn(pts)
        pts = [(x * k, y * k) for x, y in pts]
        a, b = a * k, b * k
        moved = False
        grid: dict = {}
        for i, p in enumerate(pts):
            grid.setdefault((math.floor(p[0]), math.floor(p[1])), []).append(i)
        for i in range(n):
            for _try in range(200):
                p = pts[i]
                cx, cy = math.floor(p[0]), math.floor(p[1])
                clash = any(j != i and space.dist(p, pts[j]) < mapcheck.MIN_GAP
                            for dx in (-1, 0, 1) for dy in (-1, 0, 1) for j in grid.get((cx + dx, cy + dy), []))
                if not clash:
                    break
                grid[(cx, cy)].remove(i)
                pts[i] = one()
                grid.setdefault((math.floor(pts[i][0]), math.floor(pts[i][1])), []).append(i)
                moved = True
        if not moved and abs(_mean_nn(pts) - MEAN_GAP) < 0.05:
            break
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    return [(round(x - mx, 3), round(y - my, 3)) for x, y in pts]


def catalogue_names(rnd: random.Random, n: int, prefix: str = "SFC") -> list[str]:
    span = max(9000, n * 3)
    nums = rnd.sample(range(1000, 1000 + span), n)
    return [f"{prefix} {k}" for k in nums]


def pick_entries(pts: list, n: int, rnd: random.Random) -> list:
    """n entry points spaced evenly along the perimeter of the map (the outline of the stars), 1 unit outside it."""
    hull = mapcheck._hull(pts)
    edges = list(zip(hull, hull[1:] + hull[:1]))
    lengths = [space.dist(a, b) for a, b in edges]
    total = sum(lengths)
    start = rnd.uniform(0, total / n)
    out = []
    for k in range(n):
        s_ = (start + k * total / n) % total
        for i, ((a, b), ln) in enumerate(zip(edges, lengths)):
            if s_ <= ln or i == len(edges) - 1:
                t = min(1.0, s_ / ln) if ln else 0.0
                px, py = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                nx, ny = (b[1] - a[1]) / ln, -(b[0] - a[0]) / ln        # outward: the outline runs counter-clockwise
                out.append((round(px + nx, 3), round(py + ny, 3)))
                break
            s_ -= ln
    return out


def pick_homes(stars: list[dict], entries: list) -> list[str]:
    """A star 2 to 8 units from each entry (nearest to 4 units), made type G."""
    used: set[str] = set()
    out = []
    for e in entries:
        cands = [s for s in stars if s["name"] not in used]
        best = min(cands, key=lambda s: (0 if 2 <= space.dist(e, (s["x"], s["y"])) <= 8 else 1,
                                         abs(space.dist(e, (s["x"], s["y"])) - 4)))
        best["type"] = "G"
        used.add(best["name"])
        out.append(best["name"])
    return out


def pick_guarded(stars: list[dict], homes: list[str]) -> str:
    return min((s for s in stars if s["name"] not in homes), key=lambda s: math.hypot(s["x"], s["y"]))["name"]


def make_clouds(rnd: random.Random, stars: list[dict], entries: list, count: int) -> list[dict]:
    """`count` clouds of 2 to 6 overlapping discs, in the gaps (never over a star or an entry)."""
    pts = [(s["x"], s["y"]) for s in stars] + list(entries)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    out: list[dict] = []

    def clear(x, y, r):
        return all(space.dist((x, y), p) > r + 0.35 for p in pts)

    for _ in range(count):
        for _try in range(60):
            x, y = rnd.uniform(min(xs), max(xs)), rnd.uniform(min(ys), max(ys))
            r = rnd.uniform(0.7, 1.4)
            if clear(x, y, r):
                break
        else:
            continue
        discs = [{"x": round(x, 3), "y": round(y, 3), "r": round(r, 2)}]
        for _k in range(rnd.randint(1, 5)):
            last = discs[-1]
            ang = rnd.uniform(0, 2 * math.pi)
            r2 = rnd.uniform(0.6, 1.3)
            step = (last["r"] + r2) * 0.6
            nx, ny = last["x"] + step * math.cos(ang), last["y"] + step * math.sin(ang)
            if clear(nx, ny, r2):
                discs.append({"x": round(nx, 3), "y": round(ny, 3), "r": round(r2, 2)})
        out += discs
    return out


def generate(n_stars: int, max_players: int, seed: str | int | None = None, auto: bool = True,
             name: str = "", clouds: int | None = None, prefix: str = "SFC") -> dict:
    """A format-2 map dict. Tries a few layouts until one passes `mapcheck` (only with `auto`; without it the creator
    still has entries and home stars to mark)."""
    if not MIN_STARS <= n_stars <= MAX_STARS:
        raise ValueError(f"number of stars: {MIN_STARS} to {MAX_STARS}")
    if not 2 <= max_players <= mapcheck.MAX_PLAYERS:
        raise ValueError(f"players: 2 to {mapcheck.MAX_PLAYERS}")
    if n_stars < 3 * max_players:
        raise ValueError("at least 3 stars per player")
    base = random.Random(str(seed if seed is not None else random.random()))
    best, best_score = None, math.inf
    for attempt in range(8):
        rnd = random.Random(f"{base.random()}-{attempt}")
        pts = scatter(rnd, n_stars)
        types = _types(rnd, n_stars)
        names = catalogue_names(rnd, n_stars, prefix)
        stars = [{"name": nm, "x": p[0], "y": p[1], "type": t} for nm, p, t in zip(names, pts, types)]
        m = {"format": gamemap.FORMAT, "id": "", "name": name or f"Random map ({n_stars} stars)", "author": "",
             "description": f"Generated: {n_stars} stars for up to {max_players} players.", "max_players": max_players,
             "stars": stars, "clouds": [], "entries": [], "home_stars": [], "guarded": None}
        if not auto:
            return m
        ents = pick_entries(pts, max_players, rnd)
        m["entries"] = [{"x": x, "y": y} for x, y in ents]
        m["home_stars"] = pick_homes(stars, ents)
        m["guarded"] = pick_guarded(stars, m["home_stars"])
        n_clouds = clouds if clouds is not None else max(1, round(n_stars / 7))
        m["clouds"] = make_clouds(rnd, stars, ents, n_clouds)
        r = mapcheck.check(m)
        score = (0 if r["ok"] else 100) + _unevenness(r["stats"])
        if score < best_score:
            best, best_score = m, score
        if r["ok"] and not r["warnings"]:
            break
    return best


def _unevenness(stats: dict) -> float:
    """0 when every entry has as many stars near it as the others."""
    out = 0.0
    for key in ("within_8", "within_16"):
        c = stats.get(key) or [0]
        out += (max(c) - min(c)) / max(1, max(c))
    return out
