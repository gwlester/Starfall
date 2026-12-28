"""How many people each carrier has aboard. A carrier has one, unless modifiers raise "carrier.holds" of the seat that builds it.

A group's flag "loads" {unit: [people aboard each]} is only there when some carrier has more than one, so games without such
modifiers know nothing of it. The fullest come first. What gets smaller has to go through here, or it is not known who was aboard.
"""
from __future__ import annotations

from gamekit.blocks import points


def size(ctx, sid: str) -> int:
    """What a carrier built now can hold."""
    return int(ctx.value("carrier.holds", 1, sid))


def loads(x, t: str) -> list[int]:
    kept, n = x.flags.get("loads", {}).get(t, []), x.count(t)
    return [*kept[:n], *[1] * (n - len(kept))]


def carriers(ctx) -> list[str]:
    return [c["unit"] for c in ctx.pack.blocks["land"]["carriers"]]


def people(ctx, x) -> int:
    return sum(sum(loads(x, t)) for t in carriers(ctx))


def put(x, t: str, each: list[int]) -> None:
    all_ = {k: v for k, v in x.flags.get("loads", {}).items() if k != t} | ({t: sorted(each, reverse=True)} if any(n > 1 for n in each) else {})
    if all_:
        x.flags["loads"] = all_
    else:
        x.flags.pop("loads", None)


def lose(ctx, x, t: str, n: int = 1) -> int:
    """Destroy `n` of them, by chance if they are not all alike. Returns how many people were aboard, if that had to be kept."""
    if t not in x.flags.get("loads", {}):
        x.lose(t, n)
        return 0
    each, gone = loads(x, t), 0
    for _ in range(min(n, len(each))):
        gone += each.pop(ctx.game.rng.roll(len(each), "which carrier") - 1 if len(set(each)) > 1 else -1)
    x.lose(t, n)
    put(x, t, each)
    return gone


def tell(ctx, owner: str, site: str, gone: int) -> None:
    if gone:
        ctx.emit("people_lost", seat=owner, site=site, count=gone)


def leave(x, t: str, n: int) -> int:
    """Up to `n` people go ashore, from the emptiest first; who is empty is used up. Returns how many went."""
    each, left = loads(x, t), n
    while each and left:
        k = min(left, each[-1])
        left -= k
        each[-1] -= k
        if not each[-1]:
            each.pop()
    x.lose(t, x.count(t) - len(each))
    put(x, t, each)
    return n - left


def part(g, new, units: dict) -> None:
    """The group `new` was split off from g (already without them): it has the fullest ones, and the most damaged."""
    points.part(g, new, units, {t: g.flags["damage"][t] for t in units if t in g.flags.get("damage", {})})
    for t in units:
        kept = g.flags.get("loads", {}).get(t)
        if kept:
            all_ = [*kept, *[1] * (g.count(t) + units[t] - len(kept))]
            put(new, t, all_[:units[t]])
            put(g, t, all_[units[t]:])


def join(new, groups) -> None:
    points.join(new, groups)
    for t in {t for g in groups for t in g.flags.get("loads", {})}:
        put(new, t, [n for g in groups for n in loads(g, t)])


def fill(n: int, each: int) -> list[int]:
    """`n` people in ships for `each`: all full but the last."""
    return [each] * (n // each) + ([n % each] if n % each else [])
