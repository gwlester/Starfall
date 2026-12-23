"""Checks on a star map before it is saved (decision R42-5).

`check(d)` cleans up a map dict (format 2, see `gamemap`) and judges it. Errors stop a save; warnings do not.

Must pass: names 3-20 characters and unique, stars at least 1 unit apart, no star inside a cloud, entries at the map's
edge, every star reachable from every entry by hops within command range, one entry per player, one home star (type
G) per entry, the guarded star (if any) on the map. Warning: uneven starts (what each entry has within 8 and 16 units).
"""
from __future__ import annotations

import math
import re

from . import gamemap, space

COMMAND_RANGE = 8.0
MIN_GAP = 1.0
EDGE_DEPTH = 1.0              # an entry may sit at most this far inside the outline of the stars
MAX_STARS = 2000              # a guard for the server, not a game rule
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 '\-]{1,18}[A-Za-z0-9']$")
MAX_PLAYERS = 12


def _num(v) -> float:
    x = float(v)
    if not math.isfinite(x):
        raise ValueError("not a number")
    return x


def clean(d: dict) -> tuple[dict, list[str]]:
    """The map with only known fields, numbers as numbers. Returns (map, shape errors)."""
    errs: list[str] = []
    if not isinstance(d, dict):
        return {}, ["the file is not a map (a JSON object is expected)"]
    out = {"format": gamemap.FORMAT, "id": str(d.get("id") or ""), "name": str(d.get("name") or "").strip()[:40],
           "author": str(d.get("author") or "").strip()[:40], "description": str(d.get("description") or "").strip()[:500],
           "max_players": 0, "stars": [], "clouds": [], "entries": [], "home_stars": [], "guarded": None}
    if not out["name"]:
        errs.append("the map needs a name")
    try:
        out["max_players"] = int(d.get("max_players") or len(d.get("entries") or []))
    except (TypeError, ValueError):
        errs.append("max_players: a whole number")
    stars = d.get("stars")
    if not isinstance(stars, list) or not stars:
        errs.append("stars: a list of {name, x, y, type}")
        stars = []
    if len(stars) > MAX_STARS:
        errs.append(f"at most {MAX_STARS} stars")
        stars = stars[:MAX_STARS]
    for i, s in enumerate(stars):
        try:
            t = str(s.get("type", "")).upper()
            if t not in gamemap.STAR_TYPES:
                raise ValueError(f"type must be one of {', '.join(gamemap.STAR_TYPES)}")
            out["stars"].append({"name": str(s["name"]).strip(), "x": _num(s["x"]), "y": _num(s["y"]), "type": t})
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            errs.append(f"star {i + 1}: {e if isinstance(e, ValueError) else 'needs name, x, y and type'}")
    for i, c in enumerate(d.get("clouds") or []):
        try:
            disc = {"x": _num(c["x"]), "y": _num(c["y"]), "r": _num(c["r"])}
            if not 0.3 <= disc["r"] <= 20:
                raise ValueError("r: 0.3 to 20 units")
            if c.get("sides") is not None:
                k = int(c["sides"])
                if not 6 <= k <= 64:
                    raise ValueError("sides: 6 to 64")
                disc["sides"] = k
            out["clouds"].append(disc)
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            errs.append(f"cloud disc {i + 1}: {e if isinstance(e, ValueError) else 'needs x, y and r'}")
    for i, e in enumerate(d.get("entries") or []):
        try:
            out["entries"].append({"x": _num(e["x"]), "y": _num(e["y"])})
        except (AttributeError, KeyError, TypeError, ValueError):
            errs.append(f"entry {i + 1}: needs x and y")
    homes = d.get("home_stars") or []
    out["home_stars"] = [str(h) if h else "" for h in homes] if isinstance(homes, list) else []
    out["guarded"] = str(d["guarded"]) if d.get("guarded") else None
    return out, errs


def check(d: dict, builtin: bool = False) -> dict:
    """{"ok", "errors", "warnings", "map", "stats"} for a map dict."""
    m, errors = clean(d)
    if builtin and isinstance(d, dict) and d.get("star_cards"):
        m["star_cards"] = True
    warnings: list[str] = []
    stats: dict = {}
    if errors:
        return {"ok": False, "errors": errors, "warnings": warnings, "map": m, "stats": stats}
    stars = m["stars"]
    names = {}
    for s in stars:
        if not NAME_RE.match(s["name"]):
            errors.append(f"star name {s['name']!r}: 3 to 20 letters, digits, spaces, ' or -")
        key = s["name"].lower()
        if key in names:
            errors.append(f"two stars called {s['name']!r}")
        names[key] = s
    by_name = {s["name"]: s for s in stars}
    pts = {s["name"]: (s["x"], s["y"]) for s in stars}

    for a, b, d_ in _close_pairs(stars, MIN_GAP):
        errors.append(f"{a} and {b} are {d_:.2f} apart (at least {MIN_GAP:g})")

    obst = space.Obstacles([gamemap.cloud_of(g) for g in gamemap.group_discs(m["clouds"])])
    for s in stars if not builtin else []:              # the original board has stars in clouds; new maps may not
        if obst.in_cloud(pts[s["name"]]):
            errors.append(f"{s['name']} is inside a cloud")

    n_ent = len(m["entries"])
    if not 2 <= m["max_players"] <= MAX_PLAYERS:
        errors.append(f"max_players: 2 to {MAX_PLAYERS}")
    if n_ent != m["max_players"]:
        errors.append(f"{m['max_players']} players need {m['max_players']} entry points (the map has {n_ent})")
    hull = _hull(list(pts.values()))
    ents = [(e["x"], e["y"]) for e in m["entries"]]
    for i, e in enumerate(ents):
        depth = _depth_inside(hull, e)
        if depth > EDGE_DEPTH:
            errors.append(f"entry {i + 1} is {depth:.1f} units inside the map: entries must be at the edge")
        if obst.in_cloud(e):
            errors.append(f"entry {i + 1} is inside a cloud")
        for j in range(i):
            if space.dist(e, ents[j]) < MIN_GAP:
                errors.append(f"entries {j + 1} and {i + 1} are at the same place")

    if stars and ents:
        unreached = _unreachable(pts, ents)
        if unreached:
            few = ", ".join(sorted(unreached)[:5]) + (" ..." if len(unreached) > 5 else "")
            errors.append(f"{len(unreached)} stars cannot be reached within command range ({COMMAND_RANGE:g}) "
                          f"by hopping from star to star: {few}")
        for i, e in enumerate(ents):
            if not any(space.dist(e, p) <= COMMAND_RANGE for p in pts.values()):
                errors.append(f"entry {i + 1} has no star within command range ({COMMAND_RANGE:g})")

    homes = m["home_stars"]
    if len(homes) != n_ent:
        errors.append(f"one home star per entry point ({n_ent}); the map has {len(homes)}")
    for i, h in enumerate(homes):
        if h not in by_name:
            errors.append(f"home star {i + 1}: no star called {h!r}" if h else f"entry {i + 1} has no home star")
        elif by_name[h]["type"] != "G":
            errors.append(f"home star {h}: must be type G (yellow)")
    if len(set(h for h in homes if h)) != len([h for h in homes if h]):
        errors.append("two entries share a home star")
    if m["guarded"] and m["guarded"] not in by_name:
        errors.append(f"guarded star: no star called {m['guarded']!r}")

    if ents and stars:
        near = [[sum(1 for p in pts.values() if space.dist(e, p) <= r) for e in ents] for r in (8, 16)]
        stats = {"stars": len(stars), "clouds": len(obst.clouds), "within_8": near[0], "within_16": near[1],
                 "types": {t: sum(1 for s in stars if s["type"] == t) for t in gamemap.STAR_TYPES}}
        for r, counts in zip((8, 16), near):
            if max(counts) and min(counts) < 0.6 * max(counts):
                warnings.append(f"uneven start: stars within {r} units of each entry are {counts}")
    return {"ok": not errors, "errors": errors, "warnings": warnings, "map": m, "stats": stats}


# -- geometry helpers -------------------------------------------------------------------------------------------

def _close_pairs(stars: list[dict], gap: float):
    cells: dict[tuple[int, int], list[dict]] = {}
    for s in stars:
        cells.setdefault((math.floor(s["x"] / gap), math.floor(s["y"] / gap)), []).append(s)
    out = []
    for (cx, cy), group in cells.items():
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for b in cells.get((cx + dx, cy + dy), []):
                    for a in group:
                        if a["name"] < b["name"]:
                            d = space.dist((a["x"], a["y"]), (b["x"], b["y"]))
                            if d < gap - 1e-9:
                                out.append((a["name"], b["name"], d))
    return sorted(set(out))


def _hull(pts: list) -> list:
    """Convex hull, counter-clockwise (monotone chain)."""
    p = sorted(set(pts))
    if len(p) < 3:
        return p

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for q in p:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], q) <= 0:
            lower.pop()
        lower.append(q)
    for q in reversed(p):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], q) <= 0:
            upper.pop()
        upper.append(q)
    return lower[:-1] + upper[:-1]


def _depth_inside(hull: list, p) -> float:
    """How far p is inside the convex polygon (0 when outside or on it)."""
    if len(hull) < 3:
        return 0.0
    depth = math.inf
    for a, b in zip(hull, hull[1:] + hull[:1]):
        ex, ey = b[0] - a[0], b[1] - a[1]
        n = math.hypot(ex, ey)
        side = (ex * (p[1] - a[1]) - ey * (p[0] - a[0])) / n     # > 0: inside this edge
        if side <= 0:
            return 0.0
        depth = min(depth, side)
    return depth


def _unreachable(pts: dict, entries: list) -> set[str]:
    """Stars no entry reaches by hops of at most command range (stars and entries both count as places to hop from)."""
    names = list(pts)
    cell = COMMAND_RANGE
    grid: dict[tuple[int, int], list[str]] = {}
    for n in names:
        grid.setdefault((math.floor(pts[n][0] / cell), math.floor(pts[n][1] / cell)), []).append(n)

    def near(p):
        cx, cy = math.floor(p[0] / cell), math.floor(p[1] / cell)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for n in grid.get((cx + dx, cy + dy), []):
                    if space.dist(p, pts[n]) <= COMMAND_RANGE + 1e-9:
                        yield n

    out: set[str] = set()
    for e in entries:                                   # every star from every entry
        seen = set(near(e))
        todo = list(seen)
        while todo:
            n = todo.pop()
            for m in near(pts[n]):
                if m not in seen:
                    seen.add(m)
                    todo.append(m)
        out |= set(names) - seen
    return out
