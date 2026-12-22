"""One turn of travel along a route, in real distance (turn-resolution section 3).

A fleet moves up to `speed` map units per turn along its route. Cloud rules: a fleet that would run into a cloud stops
at the edge and waits there (entering is a separate move); a fleet that starts the turn at the edge or inside a cloud
moves at most CLOUD_SPEED units that turn.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import space
from .gamemap import GameMap
from .space import CLOUD_SPEED, EPS, Point, dist


@dataclass
class Plan:
    points: list[Point]                  # polyline travelled this turn, starting at the start point
    consumed: int                        # how many of the route's waypoints were reached
    reason: str | None = None            # "cloud" when the fleet stopped at a cloud's edge
    length: float = field(default=0.0)


def plan_turn(gmap: GameMap, start: Point, route: list[Point], budget: float) -> Plan:
    """Where a fleet at `start` heading along `route` gets with `budget` units of movement."""
    obs = gmap.obstacles
    pts = [start]
    traveled = 0.0
    consumed = 0
    in_cloud_start = obs.in_cloud(start)
    if in_cloud_start:
        budget = min(budget, CLOUD_SPEED)
    cur = start
    for wp in route:
        seg = dist(cur, wp)
        if seg <= EPS:
            consumed += 1
            continue
        limit = budget - traveled
        if not in_cloud_start:
            enter = _first_cloud_entry(gmap, cur, wp)
            if enter is not None:
                d_in = enter * seg
                if d_in <= 1e-6:                              # standing at the edge: go in, slowly
                    budget = min(budget, traveled + CLOUD_SPEED)
                    limit = budget - traveled
                    in_cloud_start = True                      # the cap now applies to the rest of this move
                elif d_in < limit - 1e-9:                      # the edge is reached before the move runs out: wait there
                    pts.append(space.lerp(cur, wp, enter))
                    return Plan(pts, consumed, "cloud", traveled + d_in)
        if limit <= EPS:
            break
        if limit >= seg - 1e-9:
            pts.append(wp)
            traveled += seg
            consumed += 1
            cur = wp
        else:
            pts.append(space.lerp(cur, wp, limit / seg))
            traveled += limit
            break
    return Plan(pts, consumed, None, traveled)


def _first_cloud_entry(gmap: GameMap, a: Point, b: Point) -> float | None:
    """Smallest parameter (0..1) at which segment a-b is inside a cloud, or None."""
    best = None
    for c in gmap.clouds:
        if not _bbox(c.bbox, a, b):
            continue
        for lo, hi in c.intervals(a, b):
            if hi - lo > 1e-9 and (best is None or lo < best):
                best = lo
    return best


def _bbox(bb, a, b) -> bool:
    return not (max(a[0], b[0]) < bb[0] or min(a[0], b[0]) > bb[2] or max(a[1], b[1]) < bb[1] or min(a[1], b[1]) > bb[3])


def zone_entry(points: list[Point], center: Point, radius: float = space.STAR_RADIUS) -> float | None:
    """Distance along the polyline at which it first enters the disc around `center`, or None.

    A polyline that starts inside the disc never "enters" it.
    """
    if dist(points[0], center) <= radius + EPS:
        return None
    walked = 0.0
    for a, b in zip(points, points[1:]):
        seg = dist(a, b)
        t = _circle_entry(a, b, center, radius)
        if t is not None:
            return walked + t * seg
        walked += seg
    return None


def _circle_entry(a: Point, b: Point, c: Point, r: float) -> float | None:
    dx, dy = b[0] - a[0], b[1] - a[1]
    fx, fy = a[0] - c[0], a[1] - c[1]
    A = dx * dx + dy * dy
    if A < 1e-18:
        return None
    B = 2 * (fx * dx + fy * dy)
    C = fx * fx + fy * fy - r * r
    disc = B * B - 4 * A * C
    if disc < 0:
        return None
    t = (-B - math.sqrt(disc)) / (2 * A)
    return t if 0 <= t <= 1 + 1e-12 else None


def position_at(points: list[Point], d: float) -> Point:
    return space.point_along(points, d)[0]
