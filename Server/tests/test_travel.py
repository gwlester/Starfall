from types import SimpleNamespace

from engine import space, travel

CLOUD = space.Cloud([(0.0, 0.0)])
G = SimpleNamespace(obstacles=space.Obstacles([CLOUD]), clouds=[CLOUD])
EDGE = -space.HEX_R            # the cloud's west corner


def test_plain_travel_uses_the_whole_budget():
    p = travel.plan_turn(G, (-9, 5), [(-9, 9)], 2.0)
    assert p.points[-1] == (-9, 7.0) and p.consumed == 0 and abs(p.length - 2.0) < 1e-9


def test_travel_stops_at_the_last_waypoint_and_counts_it():
    p = travel.plan_turn(G, (-9, 5), [(-9, 6), (-8, 6)], 5.0)
    assert p.points[-1] == (-8, 6) and p.consumed == 2 and abs(p.length - 2.0) < 1e-9


def test_fleet_waits_at_the_cloud_edge_when_it_would_run_into_it():
    p = travel.plan_turn(G, (-3, 0), [(3, 0)], 5.0)
    assert p.reason == "cloud" and abs(p.points[-1][0] - EDGE) < 1e-6


def test_fleet_short_of_the_cloud_just_moves():
    p = travel.plan_turn(G, (-3, 0), [(3, 0)], 2.0)
    assert p.reason is None and p.points[-1] == (-1.0, 0.0)


def test_fleet_at_the_edge_goes_in_one_unit_then_crawls():
    start = (EDGE, 0.0)
    p = travel.plan_turn(G, start, [(3, 0)], 5.0)
    assert abs(p.length - space.CLOUD_SPEED) < 1e-6 and G.obstacles.in_cloud(p.points[-1])
    q = travel.plan_turn(G, p.points[-1], [(3, 0)], 5.0)                 # inside: one unit per turn, even on the way out
    assert abs(q.length - space.CLOUD_SPEED) < 1e-6


def test_zone_entry():
    pts = [(-3.0, 0.0), (3.0, 0.0)]
    assert abs(travel.zone_entry(pts, (0.0, 0.2), 0.5) - (3 - (0.5 ** 2 - 0.2 ** 2) ** 0.5)) < 1e-9
    assert travel.zone_entry(pts, (0.0, 2.0), 0.5) is None
    assert travel.zone_entry([(0.1, 0.0), (3.0, 0.0)], (0.0, 0.0), 0.5) is None      # starts inside: never "enters"
