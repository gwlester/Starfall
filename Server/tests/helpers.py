"""Small helpers for building game states in tests (everything is in real coordinates)."""
from engine import gamemap, space
from engine.state import Fleet

M = gamemap.load("original")


def at_star(game, fid, owner, ships, star, **kw) -> Fleet:
    """A fleet sitting at a star."""
    f = Fleet(fid, owner, dict(ships), M.stars[star].pos, star, **kw)
    game.fleets[fid] = f
    return f


def in_space(game, fid, owner, ships, pos, **kw) -> Fleet:
    """A fleet at an arbitrary point (in transit)."""
    f = Fleet(fid, owner, dict(ships), tuple(pos), M.star_near(pos, 1e-9).name if M.star_near(pos, 1e-9) else None, **kw)
    game.fleets[fid] = f
    return f


def offset(star, dx, dy):
    p = M.stars[star].pos
    return (p[0] + dx, p[1] + dy)


def free_spot_near(star, away=1.0):
    """A point `away` units from the star that is outside clouds and not near any other star."""
    import math
    p = M.stars[star].pos
    for k in range(36):
        a = math.radians(10 * k)
        q = (p[0] + away * math.cos(a), p[1] + away * math.sin(a))
        if not M.in_cloud(q) and not M.star_near(q, 0.6):
            return q
    raise AssertionError("no free spot")
