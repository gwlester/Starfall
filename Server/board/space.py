"""Real-valued geometry for the Starfall map.

The original board's hexes survive only as data: `gamemap` converts each hex label to a point once, when a map is
loaded. Everything at run time uses points, straight lines and real distances. One unit is the distance between the
centers of two neighbouring spaces on the original board; (0, 0) is the center of the map; east and north are positive.
"""
from __future__ import annotations

import heapq
import math
from typing import Sequence

Point = tuple[float, float]

EPS = 1e-9
STAR_RADIUS = 0.5          # a ship passing this close to a star with an enemy at it is stopped there
CLOUD_SPEED = 1.0          # distance per turn inside a cloud
HEX_R = 1 / math.sqrt(3)   # corner distance of the original board's six-sided spaces (neighbour centers are 1.0 apart)
_COS = math.sqrt(3) / 2


def dist(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def lerp(a: Point, b: Point, t: float) -> Point:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def path_length(pts: Sequence[Point]) -> float:
    return sum(dist(a, b) for a, b in zip(pts, pts[1:]))


def point_along(pts: Sequence[Point], d: float) -> tuple[Point, int]:
    """The point `d` along a polyline, and the index of the last waypoint passed (0 = still on the first leg)."""
    left = d
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        seg = dist(a, b)
        if left <= seg + EPS:
            return (lerp(a, b, left / seg) if seg > EPS else b), i
        left -= seg
    return pts[-1], max(0, len(pts) - 2)


def hex_center(col: int, row: int) -> Point:
    """Center of an original board hex (column index from 0, row from 1)."""
    return ((col - 16) * _COS, (11 if col % 2 == 0 else 10.5) - row)


def disc_polygon(center: Point, r: float, sides: int) -> list[Point]:
    """A regular polygon with its corners on the circle of radius r (counter-clockwise)."""
    cx, cy = center
    return [(cx + r * math.cos(math.radians(360 * k / sides)), cy + r * math.sin(math.radians(360 * k / sides)))
            for k in range(sides)]


def hex_polygon(center: Point) -> list[Point]:
    return disc_polygon(center, HEX_R, 6)


DISC_SIDES = 16            # a cloud disc is drawn as a circle and handled as this regular polygon


class Cloud:
    """One dust cloud: a union of overlapping discs, each handled as a convex regular polygon. With no radii given the
    discs are the six-sided spaces of the original board (radius HEX_R)."""

    def __init__(self, centers: Sequence[Point], radii: Sequence[float] | None = None, sides: Sequence[int] | None = None):
        self.centers = list(centers)
        self.radii = list(radii) if radii is not None else [HEX_R] * len(self.centers)
        self.sides = list(sides) if sides is not None else [6] * len(self.centers)
        self.polys = [disc_polygon(c, r, k) for c, r, k in zip(self.centers, self.radii, self.sides)]
        pad = [r + 0.1 for r in self.radii]
        self.bbox = (min(c[0] - m for c, m in zip(self.centers, pad)), min(c[1] - m for c, m in zip(self.centers, pad)),
                     max(c[0] + m for c, m in zip(self.centers, pad)), max(c[1] + m for c, m in zip(self.centers, pad)))

    def contains(self, p: Point, margin: float = 1e-7) -> bool:
        """Strictly inside (the boundary counts as outside)."""
        if not (self.bbox[0] <= p[0] <= self.bbox[2] and self.bbox[1] <= p[1] <= self.bbox[3]):
            return False
        return any(_inside_convex(poly, p, margin) for poly in self.polys)

    def intervals(self, a: Point, b: Point) -> list[tuple[float, float]]:
        """Parameter ranges (0..1) of the segment a-b that lie inside the cloud, merged."""
        out = []
        for poly in self.polys:
            r = _clip(poly, a, b)
            if r and r[1] - r[0] > 1e-9:
                out.append(r)
        out.sort()
        merged: list[list[float]] = []
        for lo, hi in out:
            if merged and lo <= merged[-1][1] + 1e-9:
                merged[-1][1] = max(merged[-1][1], hi)
            else:
                merged.append([lo, hi])
        return [(lo, hi) for lo, hi in merged]


def _inside_convex(poly: Sequence[Point], p: Point, margin: float) -> bool:
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        if (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax) <= margin:     # polygon is counter-clockwise
            return False
    return True


def _clip(poly: Sequence[Point], a: Point, b: Point) -> tuple[float, float] | None:
    """Cyrus-Beck: the part of segment a-b inside a convex counter-clockwise polygon."""
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        num = ex * (a[1] - ay) - ey * (a[0] - ax)        # >0 means a is inside this edge
        den = ex * dy - ey * dx
        if abs(den) < 1e-14:
            if num <= 0:
                return None
            continue
        t = -num / den
        if den > 0:                                      # entering
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return t0, t1


class Obstacles:
    """The clouds of a map, with straight-line queries and shortest routes around them."""

    def __init__(self, clouds: Sequence[Cloud]):
        self.clouds = list(clouds)
        self._nodes: list[tuple[Point, int]] = []        # corner points pushed slightly outward, with their cloud index
        for ci, c in enumerate(self.clouds):
            for center, poly in zip(c.centers, c.polys):
                for v in poly:
                    dx, dy = v[0] - center[0], v[1] - center[1]
                    n = math.hypot(dx, dy)
                    p = (v[0] + 0.04 * dx / n, v[1] + 0.04 * dy / n)
                    if not any(cc.contains(p) for cc in self.clouds):
                        self._nodes.append((p, ci))
        self._seen: dict[tuple[Point, Point, tuple[int, ...]], bool] = {}

    def cloud_at(self, p: Point) -> int | None:
        for i, c in enumerate(self.clouds):
            if c.contains(p):
                return i
        return None

    def in_cloud(self, p: Point) -> bool:
        return self.cloud_at(p) is not None

    def blocked(self, a: Point, b: Point, ignore: tuple[int, ...] = ()) -> bool:
        key = (a, b, ignore)
        if key not in self._seen:
            self._seen[key] = any(i not in ignore and c.intervals(a, b) and _long(c.intervals(a, b))
                                  for i, c in enumerate(self.clouds)
                                  if _bbox_hit(c.bbox, a, b))
        return self._seen[key]

    def route(self, a: Point, b: Point) -> list[Point]:
        """Shortest polyline from a to b that does not cut through a cloud (clouds holding a or b are ignored)."""
        ignore = tuple(sorted({i for i in (self.cloud_at(a), self.cloud_at(b)) if i is not None}))
        if not self.blocked(a, b, ignore):
            return [a, b]
        nodes = [(p, ci) for p, ci in self._nodes if ci not in ignore] + [(a, -1), (b, -2)]
        pts = [p for p, _ in nodes]
        ia, ib = len(pts) - 2, len(pts) - 1
        best = {ia: 0.0}
        prev: dict[int, int] = {}
        heap = [(dist(a, b), 0.0, ia)]
        done = set()
        while heap:
            _, d, u = heapq.heappop(heap)
            if u in done:
                continue
            done.add(u)
            if u == ib:
                break
            for v in range(len(pts)):
                if v == u or v in done or v == ia:
                    continue
                if self.blocked(pts[u], pts[v], ignore):
                    continue
                nd = d + dist(pts[u], pts[v])
                if nd < best.get(v, 1e18) - 1e-12:
                    best[v] = nd
                    prev[v] = u
                    heapq.heappush(heap, (nd + dist(pts[v], b), nd, v))
        if ib not in prev and ia != ib:
            return [a, b]
        out, u = [pts[ib]], ib
        while u != ia:
            u = prev[u]
            out.append(pts[u])
        return out[::-1]


def _long(intervals) -> bool:
    return any(hi - lo > 1e-6 for lo, hi in intervals)


def _bbox_hit(bb, a: Point, b: Point) -> bool:
    return not (max(a[0], b[0]) < bb[0] or min(a[0], b[0]) > bb[2] or max(a[1], b[1]) < bb[1] or min(a[1], b[1]) > bb[3])
