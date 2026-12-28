"""Units of nobody that guard one site: they never leave, and come back unless they are all destroyed while somebody holds the site.

Data ("guard"): id (of their group), units, name ("{site}" in it stands for the site). The map says where: "guarded".
The step with "place" puts them there before the game; the other one runs at the end of a round. What became of them is in the
shared mark "guards" {"state": standing | defeated, "site", "by", "round"}.
"""
from __future__ import annotations

from gamekit.state import NOBODY, Group
from gamekit.blocks import Block, register
from . import cloak
from .barrage import armed_at


def place(ctx, where: str) -> None:
    d, g = ctx.pack.blocks["guard"], ctx.game
    g.groups[d["id"]] = Group(d["id"], NOBODY, dict(d["units"]), ctx.map.pos[where], where, name=d["name"].format(site=where))


@register("guard")
class Guard(Block):
    needs = ("id", "units", "name")

    def run(self, ctx) -> bool:
        g, d, where = ctx.game, ctx.step, ctx.map.raw.get("guarded")
        if d.get("place"):
            if where in ctx.map.pos:
                place(ctx, where)
                g.marks["guards"] = {"state": "standing", "site": where}
            return True
        now = g.marks.get("guards") or {}
        if now.get("state") != "standing":
            return True
        x, where, full = g.groups.get(d["id"]), now["site"], sum(d["units"].values())
        here = sorted({y.owner for y in g.groups.values() if y.site == where and not cloak.veiled(ctx, y)} - {NOBODY})
        if x is not None:
            lost = full - x.total()
            x.flags.pop("damage", None)
            if lost > 0:
                x.units = dict(d["units"])
                ctx.emit("guards_back", seats=here, site=where, restored=lost)
            return True
        by = [s for s in here if armed_at(ctx, where, s)]
        if by:
            g.marks["guards"] = now | {"state": "defeated", "by": by, "round": g.round}
            ctx.emit("guards_defeated", seats=[s.id for s in g.seats], site=where, by=by)
        else:
            place(ctx, where)
            ctx.emit("guards_back", seats=here, site=where, restored=full)
        return True
