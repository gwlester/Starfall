"""Units without engines for the way between sites, and the carriers that take some of them along.

A unit with the tag "immobile" stays at its site, unless its group has carriers with room for it: a group may leave with no more of them than fit aboard.
There is nothing to order for it: what is aboard is in the carrier's group, what is left behind is split off. In a fight all of them are launched, and
when the carriers leave a battle, these stay behind. From outside only the carriers are seen, as something else, until they have launched.

Data ("boats"): holds {carrier: how many units}, takes [units that go aboard], as (unit a carrier looks like). A group's flag "launched" is the round in which it did.
"""
from __future__ import annotations

FIXED = "immobile"


def data(ctx) -> dict:
    return ctx.pack.blocks.get("boats") or {}


def room(ctx, units: dict[str, int]) -> int:
    return sum(n * data(ctx).get("holds", {}).get(t, 0) for t, n in units.items())


def fixed(ctx, units: dict[str, int]) -> dict[str, int]:
    """Those of the units that cannot travel by themselves."""
    kinds = ctx.tagged(FIXED)
    return {t: n for t, n in units.items() if t in kinds and n}


def stuck(ctx, units: dict[str, int]) -> bool:
    """Do some of these units have no way to leave?"""
    held = fixed(ctx, units)
    return bool(held) and (not set(held) <= set(data(ctx).get("takes", [])) or sum(held.values()) > room(ctx, units))


def travels(ctx, units: dict[str, int]) -> bool:
    """Is there anything among them that can leave?"""
    return len(fixed(ctx, units)) < sum(1 for n in units.values() if n)


def why(ctx, units: dict[str, int]) -> str:
    return "the carriers have no room for all the boats (split some off first)" if room(ctx, units) and set(fixed(ctx, units)) <= set(data(ctx)["takes"]) \
        else "some units of this group can never leave their site (split them off first)"


def face(ctx, x) -> dict[str, int]:
    """The units of a group as others see them: what is aboard is not seen, and carriers look like something else, until the round after they have launched."""
    d, n = data(ctx), room(ctx, x.units)
    if not n or x.flags.get("launched", -9) >= ctx.game.round - 1:
        return dict(x.units)
    out: dict[str, int] = {}
    for t, k in x.units.items():
        if t in d["takes"]:
            inside = min(k, n)
            n, k = n - inside, k - inside
        t = d["as"] if t in d["holds"] else t
        if k:
            out[t] = out.get(t, 0) + k
    return out


def launch(ctx, groups) -> None:
    for x in groups:
        if x.id in ctx.game.groups and room(ctx, x.units) and fixed(ctx, x.units):
            x.flags["launched"] = ctx.game.round


def leave_behind(ctx, x):
    """The group is about to leave a fight. Returns (does it go at all?, the group of those that stay or None)."""
    from . import holds
    from .travel import default_name
    from gamekit.state import Group
    held = fixed(ctx, x.units)
    if not held:
        return True, None
    if len(held) == len(x.units):
        return False, None
    for t, n in held.items():
        x.lose(t, n)
    gid = ctx.game.new_group_id(x.owner)
    new = ctx.game.groups[gid] = Group(gid, x.owner, held, x.pos, x.site, arrived=x.arrived, name=default_name(ctx, x.owner, held), standing=dict(x.standing))
    holds.part(x, new, held)
    return True, new
