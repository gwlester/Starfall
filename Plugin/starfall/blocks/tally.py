"""Points for the settled and empty parts each seat controls, and the final standings.

Data ("tally"): attr and points {value of attr: points} (a value not named gives none), count (values whose parts are counted
in the score), people (store that decides between equal points), wins {name: what ends the game at the end of a round}: {count
{value: how many}}, {people: how many}, {took: "guards"} (see blocks/guard.py) or {target: true} (the seat it was given is out).
A game may have other numbers for a `count`: its option "goals" {name: {value: how many}}.

A seat controls a part when: its people are there and nobody holds it; it holds the part and has an armed unit there; the
part is empty and it has a unit at the site; or the part is empty, its people are elsewhere at the site, and nobody else has
a unit there. An empty part can have several controllers.
"""
from __future__ import annotations

from gamekit.blocks import Block, register
from . import capital, cloak, illusions, sites
from .barrage import armed_at


def controllers(ctx, p) -> list[str]:
    g = ctx.game
    if p.owner:
        return [p.holder] if p.holder and armed_at(ctx, p.parent, p.holder) else [p.owner]
    here = {x.owner for x in g.groups.values() if x.site == p.parent and (x.units or "dim" in x.flags) and not illusions.is_one(x) and not cloak.veiled(ctx, x)}
    settled = {q.holder or q.owner for q in g.parts(p.parent) if q.owner}
    return sorted(here | {s for s in settled if not here - {s}})


def score(ctx, sid: str) -> dict:
    d, g = ctx.pack.blocks["tally"], ctx.game
    out = {"points": 0, "count": {k: 0 for k in d["count"]}, "people": 0}
    if g.seat(sid).status in ("out", "removed"):
        return out
    crowd = ctx.pack.blocks.get("produce", {}).get("crowding")
    for p in g.sites.values():
        if not p.parent or not p.attrs:
            continue
        kind = p.attrs[d["attr"]]
        if sid in controllers(ctx, p):
            out["points"] += d["points"].get(kind, 0)
            if kind in out["count"]:
                out["count"][kind] += 1
        if p.owner == sid and not p.holder:
            out["people"] += p.store(d["people"])
            if crowd:                                      # (those there is no room for do not count for a victory)
                out["housed"] = out.get("housed", 0) + min(p.store(d["people"]), sites.capacity(ctx, p, "capacity", sid))
    return out


def standings(ctx) -> list[dict]:
    """Every seat, best first. Equal points and people share a place."""
    rows = sorted(({"seat": s.id, **score(ctx, s.id)} for s in ctx.game.seats), key=lambda r: (-r["points"], -r["people"], r["seat"]))
    for i, r in enumerate(rows):
        before = rows[i - 1] if i else None
        r["place"] = before["place"] if before and (r["points"], r["people"]) == (before["points"], before["people"]) else i + 1
    return rows


def result(ctx) -> dict:
    table = standings(ctx)
    return {"reason": "rounds", "winners": [r["seat"] for r in table if r["place"] == 1 and (r["points"] or r["people"])], "standings": table}


def _reached(ctx, s, how: dict, name: str = "") -> bool:
    g, sc = ctx.game, score(ctx, s.id)
    if "count" in how:
        return all(sc["count"][k] >= n for k, n in {**how["count"], **g.options.get("goals", {}).get(name, {})}.items())
    if "people" in how:
        return sc.get("housed", sc["people"]) >= how["people"]
    if "took" in how:                                      # only at the end of the very round it happened
        m = g.marks.get(how["took"]) or {}
        return m.get("round") == g.round - 1 and s.id in m.get("by", [])
    return bool(s.info.get("target")) and g.seat(s.info["target"]).status == "out"


def victory(ctx) -> dict | None:
    """Has somebody won the game with the round that has just ended? If several have, the standings decide."""
    g, last = ctx.game, capital.last(ctx)
    if last:
        return result(ctx) | {"reason": "victory", "winners": [last], "reached": {last: ["last_capital"]}}
    wins = ctx.pack.blocks["tally"].get("wins", {})
    reached = {s.id: got for s in g.seats if s.status == "active" and (got := [w for w, how in wins.items() if _reached(ctx, s, how, w)])}
    if not reached:
        return None
    out = result(ctx)
    rows = [r for r in out["standings"] if r["seat"] in reached]
    return out | {"reason": "victory", "winners": [r["seat"] for r in rows if r["place"] == rows[0]["place"]], "reached": reached}


@register("targets")
class Targets(Block):
    """Before the game, every seat is secretly given another one (see "target" above)."""

    def run(self, ctx) -> bool:
        g = ctx.game
        ids = [s.id for s in g.seats]
        for _ in range(100):
            got = g.rng.shuffle(ids, "secret targets")
            if all(a != b for a, b in zip(ids, got)):
                break
        else:
            got = ids[1:] + ids[:1]
        for s, t in zip(g.seats, got):
            s.info["target"] = t
        return True
