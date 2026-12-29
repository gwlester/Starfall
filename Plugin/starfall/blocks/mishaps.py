"""Things that go wrong at settled sites, by dice, at the end of a round.

Data ("mishaps"): people (store), odds (one in so many, for each settled part each round), mix [[name, weight]], kinds {name: what it
does}. "does" is
  strike    takes from the stores of one part: loses {store: {upto, leave, round}}; without "upto" a store loses one in `part` (or in
            `part_with` {store: n}, where that store is there). `leave`: what stays at least; `round` "up" or down.
            stopped_by {store, as}: always; chance {stores, die, as}: each of these may stop it with a 1.
  sweep     hits the whole site: every part without the store `spared_by` loses one in `part` of its people (one stays), and units are
            lost on a 1 of `die`.
  sickness  lasts some rounds and spreads with units (at most one kind may): levels (weights, from level 1 on), returns_within, forget
            (rounds an emptied part stays dangerous) and odds {near, far, back, back_other}: units bring it to their own people
            one time in `near`, to others in `far`; it comes back to the seat that lost the part in `back`, to others in `back_other`.
Value modifiers may change: mishaps.resist (0-5: how many fifths less likely the sickness is, and rounds shorter).

Marks: a part's flags "sick" {level, left} and "due" {level, round}; a group's flag "carries"; the shared marks "exposed" (groups at a
sick site) and "emptied" (parts it emptied).
"""
from __future__ import annotations

from gamekit.state import NOBODY
from gamekit.blocks import Block, points, register
from . import cloak, foresight, harvest, holds
from .ask import let_go


def pick(rng, weights, purpose: str) -> int:
    """The index of one of these weights, by one die."""
    r = rng.roll(sum(weights), purpose)
    for i, w in enumerate(weights):
        if r <= w:
            return i
        r -= w
    raise AssertionError


@register("mishaps")
class Mishaps(Block):
    needs = ("people", "odds", "mix", "kinds")

    def check(self, pack, step) -> list[str]:
        kinds = step.get("kinds", {})
        return super().check(pack, step) + [f"no kind {n!r}" for n, _ in step.get("mix", []) if n not in kinds] \
            + (["only one kind may be a sickness"] if sum(k["does"] == "sickness" for k in kinds.values()) > 1 else [])

    def run(self, ctx) -> bool:
        g, d = ctx.game, ctx.step
        name, ill = next(((n, k) for n, k in d["kinds"].items() if k["does"] == "sickness"), (None, None))
        if ill:
            self._spread(ctx, name, ill)
            self._return(ctx, name)
        swept: set[str] = set()
        for site in g.top_sites():
            for p in g.parts(site):
                if p.owner in (None, NOBODY) or g.rng.roll(d["odds"], "mishap") != 1:
                    continue
                what = d["mix"][pick(g.rng, [w for _, w in d["mix"]], "which mishap")][0]
                kind = d["kinds"][what]
                if kind["does"] == "sickness":
                    self._infect(ctx, p, pick(g.rng, kind["levels"], "how bad") + 1, what, "outbreak")
                elif kind["does"] == "strike":
                    self._strike(ctx, p, what, kind)
                elif site.id not in swept:
                    swept.add(site.id)
                    self._sweep(ctx, site, what, kind)
        if ill:
            self._toll(ctx, name)
            self._exposed(ctx)
            self._resettled(ctx, ill)
        return True

    @staticmethod
    def _hear(ctx, site: str, *owners, part=None) -> list[str]:
        return sorted(({*owners} | {x.owner for x in ctx.game.groups.values() if x.site == site and not cloak.veiled(ctx, x)}) - {None, NOBODY} - foresight.fooled(ctx, part))

    # -- blows ---------------------------------------------------------------------------------------------------------
    def _strike(self, ctx, p, what: str, k: dict) -> None:
        ev = ctx.emit("mishap", what=what, seats=self._hear(ctx, p.parent, p.owner, part=p), site=p.parent, part=p.index, owner=p.owner)
        always, chance = k.get("stopped_by"), k["chance"]
        if always and p.store(always["store"]):
            ev["stopped_by"] = always["as"]
            return
        if any(ctx.game.rng.roll(chance["die"], "stopped?") == 1 for _ in range(sum(p.store(s) for s in chance["stores"]))):
            ev["stopped_by"] = chance["as"]
            return
        n = k.get("part")
        for store, m in k.get("part_with", {}).items():
            ev["weakened"] = bool(p.store(store))
            n = m if p.store(store) else n
        ev["lost"] = {}
        for store, how in k["loses"].items():
            have = p.store(store)
            lost = how["upto"] if "upto" in how else -(-have // n) if how.get("round") == "up" else have // n
            ev["lost"][store] = lost = max(0, min(lost, have - how.get("leave", 0)))
            if lost:
                p.stores[store] = have - lost

    def _sweep(self, ctx, site, what: str, k: dict) -> None:
        g, people = ctx.game, ctx.step["people"]
        ev = ctx.emit("mishap", what=what, seats=self._hear(ctx, site.id, *(p.owner for p in g.parts(site))), site=site.id, settled=[], units={})
        for p in g.parts(site):
            if p.owner is None or p.store(k["spared_by"]):
                continue
            have = p.store(people)
            lost = max(0, min(-(-have // k["part"]), have - 1))
            if lost:
                p.stores[people] = have - lost
            ev["settled"].append({"part": p.index, "owner": p.owner, "lost": lost, "stores": {}})
            tricked = foresight.fooled(ctx, p) & set(ev["seats"])
            if tricked:
                ev.setdefault("unseen", {})[p.index] = sorted(tricked)
            harvest.broken(ctx, p, [s for s in ev["seats"] if s not in tricked], what)
        for x in g.groups_at(site.id):
            for t in sorted(x.units):
                gone = sum(g.rng.roll(k["die"], "swept away") == 1 for _ in range(x.count(t)))
                if gone:
                    points.thin(ctx, x, t, gone)
                    holds.tell(ctx, x.owner, site.id, holds.lose(ctx, x, t, gone))
                    mine = ev["units"].setdefault(x.owner, {})
                    mine[t] = mine.get(t, 0) + gone
                    if x.owner != NOBODY and x.owner not in ev["seats"]:                                         # (a cloaked group: its loss gives it away)
                        ev["seats"] = sorted([*ev["seats"], x.owner])
            if not x.units:
                del g.groups[x.id]

    # -- sickness ------------------------------------------------------------------------------------------------------
    def _infect(self, ctx, p, level: int, what: str, how: str) -> None:
        if p.owner is None or p.flags.get("sick") or p.flags.get("strain"):
            return
        fit = ctx.value("mishaps.resist", 0, p.owner)
        if fit >= 5 or fit > 0 and ctx.game.rng.roll(5, "resisted") <= fit:
            return
        p.flags["sick"] = {"level": level, "left": max(1, 1 + level - fit)}
        ctx.emit("mishap", what=what, how=how, seats=self._hear(ctx, p.parent, p.owner, part=p), site=p.parent, part=p.index, owner=p.owner, level=level, rounds=p.flags["sick"]["left"])

    def _spread(self, ctx, what: str, k: dict) -> None:
        """Groups that left a sick site carry it, once, to the next one where people live."""
        g = ctx.game
        exposed = g.marks.get("exposed", {})
        for gid, (site, level) in sorted(exposed.items()):
            x = g.groups.get(gid)
            if x is not None and x.site != site:
                x.flags["carries"] = max(x.flags.get("carries", 0), level)
        for _, x in sorted(g.groups.items()):
            if not x.flags.get("carries") or x.site is None or exposed.get(x.id, [None])[0] == x.site:
                continue
            settled = [p for p in g.parts(x.site) if p.owner]
            for p in settled:
                if g.rng.roll(k["odds"]["near" if p.owner == x.owner else "far"], "it spreads") == 1:
                    self._infect(ctx, p, x.flags["carries"], what, "units")
            if settled:
                del x.flags["carries"]

    def _return(self, ctx, what: str) -> None:
        for site in ctx.game.top_sites():
            for p in ctx.game.parts(site):
                if p.owner and p.flags.get("due") and p.flags["due"]["round"] <= ctx.game.round:
                    self._infect(ctx, p, p.flags.pop("due")["level"], what, "returned")

    def _toll(self, ctx, what: str) -> None:
        g, people = ctx.game, ctx.step["people"]
        for site in g.top_sites():
            for p in g.parts(site):
                sick = p.flags.get("sick")
                if p.owner is None or not sick:
                    continue
                lost = min(p.store(people), 1 + sick["level"])
                p.stores[people] = p.store(people) - lost
                sick["left"] -= 1
                ev = ctx.emit("toll", what=what, seats=self._hear(ctx, site.id, p.owner, part=p), site=site.id, part=p.index, owner=p.owner, level=sick["level"], lost=lost,
                              people=p.store(people), left=sick["left"])
                if p.store(people) <= 0:
                    g.marks.setdefault("emptied", {})[f"{site.id}#{p.index}"] = {"owner": p.owner, "round": g.round, "level": sick["level"]}
                    let_go(ctx, p, "empty")
                    ctx.emit("abandoned", seats=[p.owner], site=site.id, part=p.index, cause=what)
                    p.clear()
                elif sick["left"] <= 0:
                    del p.flags["sick"]
                    ev["cured"] = True

    @staticmethod
    def _exposed(ctx) -> None:
        g, now = ctx.game, {}
        for site in g.top_sites():
            worst = max([p.flags["sick"]["level"] for p in g.parts(site) if p.owner and p.flags.get("sick")], default=0)
            if worst:
                now.update({x.id: [site.id, worst] for x in g.groups_at(site.id)})
        g.marks["exposed"] = now

    @staticmethod
    def _resettled(ctx, k: dict) -> None:
        g = ctx.game
        g.marks["emptied"] = old = {i: e for i, e in g.marks.get("emptied", {}).items() if g.round - e["round"] <= k["forget"]}
        for i, e in sorted(old.items()):
            p = g.sites[i.replace("#", "/")]
            if p.owner is None or p.since != g.round or e["round"] == g.round:
                continue
            del old[i]
            if g.rng.roll(k["odds"]["back" if p.owner == e["owner"] else "back_other"], "still there") == 1:
                p.flags["due"] = {"level": e["level"], "round": g.round + g.rng.roll(k["returns_within"], "when")}
