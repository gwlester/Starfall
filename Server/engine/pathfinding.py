"""Shortest paths and route legality on the Starfall map."""
from __future__ import annotations

from collections import deque
from typing import Collection, Iterable

from . import hexgrid
from .gamemap import GameMap
from .hexgrid import Hex


def shortest_distance(start: Hex, goal: Hex, blocked: Collection[Hex] = ()) -> int | None:
    """Fewest steps from start to goal not entering any blocked hex, or None."""
    if start == goal:
        return 0
    seen = {start}
    frontier = deque([(start, 0)])
    while frontier:
        cur, d = frontier.popleft()
        for n in hexgrid.neighbors(cur):
            if n in seen or n in blocked:
                continue
            if n == goal:
                return d + 1
            seen.add(n)
            frontier.append((n, d + 1))
    return None


def shortest_path(
    start: Hex, goal: Hex, blocked: Collection[Hex] = (), prefer_avoid: Collection[Hex] = ()
) -> list[Hex] | None:
    """A shortest path (list of hexes including start and goal), or None.

    Among equally short paths, prefers one entering as few `prefer_avoid` hexes
    as possible. Ties beyond that are broken deterministically.
    """
    if start == goal:
        return [start]
    # Layered BFS to get distances, then walk back picking the lowest-penalty route.
    dist = {start: 0}
    frontier = deque([start])
    while frontier:
        cur = frontier.popleft()
        for n in hexgrid.neighbors(cur):
            if n in dist or n in blocked:
                continue
            dist[n] = dist[cur] + 1
            frontier.append(n)
    if goal not in dist:
        return None
    avoid = set(prefer_avoid)
    # best[h] = (penalty, path) over shortest paths from start to h.
    best: dict[Hex, tuple[int, tuple[Hex, ...]]] = {start: (0, (start,))}
    for h in sorted(dist, key=lambda x: (dist[x], x)):
        if h == start or dist[h] > dist[goal]:
            continue
        cands = [
            (best[p][0] + (1 if h in avoid and h != goal else 0), best[p][1] + (h,))
            for p in hexgrid.neighbors(h)
            if p in best and dist.get(p, -1) == dist[h] - 1
        ]
        best[h] = min(cands, key=lambda c: (c[0], c[1]))
    return list(best[goal][1])


def reachable_within(start: Hex, steps: int, blocked: Collection[Hex] = ()) -> dict[Hex, int]:
    """All hexes reachable within `steps` steps, with their distances."""
    dist = {start: 0}
    frontier = deque([start])
    while frontier:
        cur = frontier.popleft()
        if dist[cur] == steps:
            continue
        for n in hexgrid.neighbors(cur):
            if n in dist or n in blocked:
                continue
            dist[n] = dist[cur] + 1
            frontier.append(n)
    return dist


def is_legal_route(gmap: GameMap, route: list[Hex]) -> bool:
    """Route rule without Unlimited Ship Communication (turn-resolution 2.1).

    The route must be contiguous and as short as possible, except that it may
    detour around star hexes and cloud hexes. Equivalently: the route is a
    shortest path on the graph made of all plain hexes plus the route's own hexes.
    """
    if len(route) < 1 or len(set(route)) != len(route):
        return False
    if not all(hexgrid.is_valid(h) for h in route):
        return False
    for a, b in zip(route, route[1:]):
        if hexgrid.distance(a, b) != 1:
            return False
    on_route = set(route)
    special = {h for h in gmap.stars} | set(gmap.clouds)
    blocked = special - on_route
    best = shortest_distance(route[0], route[-1], blocked)
    return best is not None and best == len(route) - 1


def default_route(gmap: GameMap, start: Hex, goal: Hex) -> list[Hex] | None:
    """Server-chosen route: a shortest path, avoiding clouds when that costs nothing."""
    return shortest_path(start, goal, prefer_avoid=gmap.clouds)


def hexes_within(center: Hex, radius: int) -> Iterable[Hex]:
    for h in hexgrid.all_hexes():
        if hexgrid.distance(center, h) <= radius:
            yield h
