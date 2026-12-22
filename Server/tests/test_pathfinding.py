from engine import gamemap, hexgrid, pathfinding
from engine.hexgrid import Hex

H = hexgrid.parse
M = gamemap.load("original")


def test_shortest_path_length_matches_distance():
    a, b = H("A21"), H("FF1")
    p = pathfinding.shortest_path(a, b)
    assert p[0] == a and p[-1] == b
    assert len(p) - 1 == hexgrid.distance(a, b)
    for x, y in zip(p, p[1:]):
        assert hexgrid.distance(x, y) == 1


def test_blocked_hexes_force_detour():
    a, b = H("D10"), H("H10")
    direct = hexgrid.distance(a, b)
    wall = {h for h in hexgrid.all_hexes() if h.col == 5}
    d = pathfinding.shortest_distance(a, b, wall)
    assert d is None  # a full column blocks everything
    wall.discard(H("F10"))
    d = pathfinding.shortest_distance(a, b, wall)
    assert d is not None and d >= direct


def test_unreachable_returns_none():
    a = H("A1")
    blocked = set(hexgrid.neighbors(a))
    assert pathfinding.shortest_path(a, H("L10"), blocked) is None


def test_reachable_within():
    r = pathfinding.reachable_within(H("L10"), 2)
    assert r[H("L10")] == 0
    assert len(r) == 1 + 6 + 12
    assert max(r.values()) == 2


def test_default_route_avoids_clouds_when_free():
    # Pick two hexes whose straight route could cross a cloud; route must still be shortest.
    a, b = H("H7"), H("N7")
    route = pathfinding.default_route(M, a, b)
    assert len(route) - 1 == hexgrid.distance(a, b)
    plain = pathfinding.shortest_path(a, b)
    assert sum(h in M.clouds for h in route) <= sum(h in M.clouds for h in plain)


def test_shortest_route_is_legal():
    a, b = H("C5"), H("L10")
    route = pathfinding.shortest_path(a, b)
    # A shortest path is legal as long as it is also shortest on its own hex set.
    assert pathfinding.is_legal_route(M, route)


def test_detour_around_star_is_legal():
    """A route that skirts a star hex (rather than passing through it) is legal."""
    star = M.star_by_name("Draconis").hex
    ring = [n for n in hexgrid.neighbors(star) if n not in M.stars and n not in M.clouds]
    a = ring[0]
    opposite = max(ring, key=lambda h: hexgrid.distance(a, h))
    around = pathfinding.shortest_path(a, opposite, blocked={star})
    assert around is not None and star not in around
    assert pathfinding.is_legal_route(M, around)


def test_nonshortest_route_is_illegal():
    a = H("D10")
    n1 = hexgrid.neighbors(a)[0]
    # Wander: a -> neighbor -> back-adjacent hex that is not progress toward goal.
    goal = H("H10")
    p = pathfinding.shortest_path(a, goal)
    # Build a longer legal-looking contiguous path by stepping sideways first.
    side = next(n for n in hexgrid.neighbors(a) if hexgrid.distance(n, goal) >= hexgrid.distance(a, goal))
    tail = pathfinding.shortest_path(side, goal)
    longer = [a] + tail
    assert len(longer) - 1 > len(p) - 1
    assert not pathfinding.is_legal_route(M, longer)


def test_discontiguous_or_repeating_routes_illegal():
    assert not pathfinding.is_legal_route(M, [H("A1"), H("C1")])
    a = H("L10")
    n = hexgrid.neighbors(a)[0]
    assert not pathfinding.is_legal_route(M, [a, n, a])
    assert not pathfinding.is_legal_route(M, [])


def test_detour_around_cloud_is_legal_when_cloud_blocks_direct_line():
    cloud = sorted(M.clouds)[0]
    # take a plain hex pair on opposite sides of a cloud hex; the longer way round is legal only
    # if it's the shortest path avoiding all clouds not on the route.
    a = next(n for n in hexgrid.neighbors(cloud) if n not in M.clouds and n not in M.stars)
    far = max(
        (h for h in hexgrid.neighbors(cloud) if h not in M.clouds and h not in M.stars),
        key=lambda h: hexgrid.distance(a, h),
    )
    around = pathfinding.shortest_path(a, far, blocked=M.clouds | set(M.stars))
    assert around is not None
    assert pathfinding.is_legal_route(M, around)
