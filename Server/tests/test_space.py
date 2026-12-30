
from board import gamemap, space

M = gamemap.load("frontier")
SQUARE = space.Cloud([(0.0, 0.0)])


def test_cloud_contains_and_clips():
    assert SQUARE.contains((0, 0))
    assert not SQUARE.contains((2, 0))
    iv = SQUARE.intervals((-2, 0), (2, 0))
    assert len(iv) == 1 and abs((iv[0][1] - iv[0][0]) * 4 - 2 * space.DISC_R) < 1e-9    # crosses the corner-to-corner width


def test_route_goes_straight_when_nothing_is_in_the_way():
    a, b = M.stars["Fomalhaut"].pos, M.entries[1]
    r = M.obstacles.route(a, b)
    assert len(r) >= 2
    straight = space.dist(a, b)
    assert space.path_length(r) >= straight - 1e-9


def test_route_around_cloud_is_longer_than_straight_and_stays_out():
    cloud = M.clouds[0]
    obs = space.Obstacles((cloud,))
    cx = sum(c[0] for c in cloud.centers) / len(cloud.centers)
    cy = sum(c[1] for c in cloud.centers) / len(cloud.centers)
    a, b = (cx - 6, cy), (cx + 6, cy)
    assert obs.blocked(a, b)
    r = obs.route(a, b)
    assert space.path_length(r) > 12 - 1e-9
    for p, q in zip(r, r[1:]):
        assert not obs.blocked(p, q)


def test_route_from_inside_a_cloud_ignores_that_cloud():
    cloud = M.clouds[0]
    a = cloud.centers[0]
    assert M.obstacles.in_cloud(a)
    r = M.obstacles.route(a, (a[0] + 0.3, a[1]))
    assert r == [a, (a[0] + 0.3, a[1])]


def test_point_along():
    pts = [(0, 0), (3, 0), (3, 4)]
    assert space.point_along(pts, 1.5)[0] == (1.5, 0)
    p, i = space.point_along(pts, 5)
    assert abs(p[0] - 3) < 1e-9 and abs(p[1] - 2) < 1e-9 and i == 1
