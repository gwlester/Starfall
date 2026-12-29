"""Sicknesses somebody makes on purpose: each is for one species, is kept until it is used, and is released by a ship at a site.

Data ("plagues"): people (store), species (all there are; a seat without one is the last), ladder (upgrades, each makes them deadlier), late
(the upgrade that allows a delay), hard (the upgrade that makes them harder to cure), delays (rounds one may pick), spread (the real delay is
up to so much shorter or longer), sure (after so many tries one works), chance (in percent: base, level, known (for each round since
meeting), known_most, been (at a site of theirs), most), strains (a plague's level is the research's, or up to so many less one more),
odds (a group brings it to a site of that species one time in so many), as (what the reports call it: the same as the natural sickness).
logs (units that keep a log; armed ones never do).
Upgrades with `against` are projects: they need somebody of that species to be met, and when they are paid for, dice decide.

Steps ("act"):
  visitors    scouts have to leave sites whose owners' standing order `visitors` is not "welcome"; "fire": the defences shoot at them first
  release     what was ordered: it works if a group is still there, and the owner does not forbid it or the group is armed
  log         groups with scouts or carriers write down the sites they are at
  trade       such a group that may land tells what it wrote down, and hears what the carrier that settled the place had written down
  toll        spread, onset, deaths
  projects    what was paid for this round: did it work?
`hold` keeps groups at sick sites whose owner wants quarantine; the movement step calls it.

Marks "plagues": hands {seat: [{id, against, level, hard, delay}]}, delay {seat: {species: rounds}}, tries {seat: {species: n}}, made {seat: n},
turned {seat: {site: round}} (where its scouts or plagues were refused last),
exposed {group: [site, strain]}. A part's flags "strain" {level, left, hard, against} and "strain_due" {.., round}; a group's flag "strain".
Flags "log" [sites]: of a group, where it has been; of a part, where the group that settled it had been.
Who made a plague is kept nowhere.
"""
from __future__ import annotations

import math

from gamekit.state import NOBODY
from gamekit.blocks import Block, register
from . import cloak, foresight
from .ask import let_go


def data(ctx) -> dict | None:
    """None when the game is played without."""
    d = ctx.pack.blocks.get("plagues")
    return d if d and d.get("species") else None


def state(g) -> dict:
    return g.marks.setdefault("plagues", {"hands": {}, "delay": {}, "tries": {}, "made": {}, "exposed": {}, "turned": {}})


def race(ctx, sid: str) -> str | None:
    """A seat's race, also in a game without plagues (None: humans)."""
    s = ctx.game.seat(sid)
    return next((m for m in s.mods if ctx.pack.modifiers.get(m, {}).get("kind") == "trait"), None)


def species(ctx, sid: str) -> str:
    s, all_ = ctx.game.seat(sid), data(ctx)["species"]
    return next((x for x in (s.info.get("race"), *s.mods) if x in all_), all_[-1])


def met(ctx, sid: str) -> dict[str, list[str]]:
    """The species this seat has met: {species: seats}."""
    out: dict[str, list[str]] = {}
    there = {s.id for s in ctx.game.seats}
    for o in ctx.game.seat(sid).met:
        if o in there:
            out.setdefault(species(ctx, o), []).append(o)
    return out


def power(ctx, mods) -> int:
    return sum(m in mods for m in data(ctx)["ladder"])


def chance(ctx, sid: str, sp: str) -> int:
    """How likely a try is to work now, in percent."""
    g, me, c, d = ctx.game, ctx.game.seat(sid), data(ctx)["chance"], data(ctx)
    if state(g)["tries"].get(sid, {}).get(sp, 0) >= d["sure"] - 1:
        return 100
    who = met(ctx, sid).get(sp, [])
    known = max([g.round - me.met_at[o]["turn"] for o in who if o in me.met_at] or [0])
    here = _here(g, sid)
    been = any(sid in g.sites[p.parent].known_by and foresight.owner_seen(ctx, sid, p, here) in who for p in g.sites.values() if p.parent)
    return min(c["most"], c["base"] + c["level"] * power(ctx, me.mods) + min(c["known_most"], c["known"] * known) + c["been"] * been)


def _here(g, sid: str) -> set:
    from .fog import around
    return around(g, sid)


def pick_delays(ctx, sid: str, picks: dict) -> list[str]:
    """Remember how long plagues that are being made shall take to break out. Returns problems."""
    d, items = data(ctx), ctx.pack.blocks["produce"]["upgrades"]
    bad = []
    for m, n in picks.items():
        sp = items.get(m, {}).get("against")
        if not d or sp is None:
            bad.append(f"no delay can be set for {m!r}")
        elif isinstance(n, bool) or n not in (0, *d["delays"]):
            bad.append(f"a delay is one of {[0, *d['delays']]} rounds")
        elif n and d["late"] not in ctx.game.seat(sid).mods:
            bad.append(f"a delay needs {d['late']} first")
        else:
            state(ctx.game)["delay"].setdefault(sid, {})[sp] = n
    return bad


def span(d: dict, n: int) -> tuple[int, int]:
    """The shortest and the longest the delay may really be."""
    return math.floor(n * (1 - d["spread"])), math.ceil(n * (1 + d["spread"]))


def known(ctx, sid: str) -> dict | None:
    """What a seat may know of this: its own."""
    d = data(ctx)
    if d is None:
        return None
    s, late = state(ctx.game), d["late"] in ctx.game.seat(sid).mods
    return {"hands": {sid: [dict(c) for c in s["hands"].get(sid, [])]}, "delay": {sid: dict(s["delay"].get(sid, {}))}, "tries": {sid: dict(s["tries"].get(sid, {}))}, "made": {}, "exposed": {}, "turned": {sid: dict(s["turned"].get(sid, {}))},
            "chance": {sp: chance(ctx, sid, sp) for sp in sorted(met(ctx, sid))} if power(ctx, ctx.game.seat(sid).mods) else {}, "delays": [0, *d["delays"]] if late else [0]}


# -- orders -----------------------------------------------------------------------------------------------------------------------

def check_orders(ctx, sid: str, actions: list[dict]) -> list[tuple[int, str]]:
    g, bad, used = ctx.game, [], set()
    for i, a in enumerate(actions):
        if a["do"] != "release":
            continue
        d = data(ctx)
        c = d and next((c for c in state(g)["hands"].get(sid, []) if c["id"] == a.get("plague")), None)
        p = g.sites.get(f"{a.get('site')}/{a.get('part')}")
        if d is None:
            bad.append((i, "there are no bioweapons in this game"))
        elif c is None or c["id"] in used:
            bad.append((i, "you do not have that plague"))
        elif p is None or sid not in g.sites[p.parent].known_by:
            bad.append((i, f"you know nothing of {a.get('site')}"))
        elif p.owner in (None, NOBODY):
            bad.append((i, "nobody lives there"))
        elif p.owner != sid and p.owner not in g.seat(sid).met:
            bad.append((i, "you have not met whoever lives there"))
        elif species(ctx, p.owner) != c["against"]:
            bad.append((i, "that plague was made for another species"))
        else:
            used.add(c["id"])
    return bad


def forbids(ctx, p) -> bool:
    return p.owner not in (None, NOBODY) and p.holder is None and ctx.game.seat(p.owner).standing.get("visitors", "welcome") != "welcome"


def hold(ctx) -> None:
    """Quarantine: nobody leaves a sick site of an owner who wants that (visitors do as they like)."""
    g = ctx.game
    if data(ctx) is None:
        return
    for s in g.seats:
        if not s.standing.get("quarantine"):
            continue
        ill = {p.parent for p in g.settled(s.id) if p.flags.get("strain") or p.flags.get("sick")}
        for x in g.groups_of(s.id):
            if x.site in ill and (x.route or "jump" in x.flags):
                x.route, x.goal = [], None
                x.flags.pop("jump", None)
                ctx.emit("kept_in", seat=s.id, group=x.id, name=x.name, site=x.site)


# -- the steps --------------------------------------------------------------------------------------------------------------------

ACTS = ("visitors", "log", "release", "trade", "toll", "projects")


@register("plagues")
class Plagues(Block):
    needs = ("act", "people", "species", "ladder", "late", "hard", "delays", "spread", "sure", "chance", "strains", "odds", "as", "logs")

    def check(self, pack, step) -> list[str]:
        items = pack.blocks["produce"]["upgrades"]
        return super().check(pack, step) + [f"no upgrade {m!r}" for m in [*step.get("ladder", []), step.get("late"), step.get("hard")] if m not in items] \
            + ([] if step.get("act") in ACTS else [f"act must be one of {ACTS}"])

    def run(self, ctx) -> bool:
        getattr(self, f"_{ctx.step['act']}")(ctx)
        return True

    def _visitors(self, ctx) -> None:
        from . import barrage
        g, s = ctx.game, ctx.pack.blocks["siege"]
        for site in g.top_sites():
            for p in g.parts(site):
                if not forbids(ctx, p):
                    continue
                for o in sorted({x.owner for x in g.groups_at(site.id) if x.owner != NOBODY and g.enemies(p.owner, x.owner) and not cloak.veiled(ctx, x)}):
                    only = {x.id for x in g.groups_at(site.id) if x.owner == o and set(x.units) == {"scout"} and not cloak.veiled(ctx, x)}
                    if not only or barrage.armed_at(ctx, site.id, o) or foresight.hidden(ctx, o, p):
                        continue
                    units, lost = [u for u in barrage.units_at(ctx, site.id, o) if u.group in only], 0
                    if g.seat(p.owner).standing["visitors"] == "fire":
                        shots = sum(p.store(x["store"]) for x in s["defences"])
                        dead = [u for u in units[:shots] if barrage.fire(ctx, 1, u.cls)]
                        barrage.remove(ctx, dead)
                        units, lost = [u for u in units if u not in dead], len(dead)
                    if units:
                        barrage.retreat(ctx, barrage.Battle(site.id, sorted({o, p.owner}), {o}, units), o, only)
                    state(g)["turned"].setdefault(o, {})[site.id] = g.round
                    ctx.emit("sent_away", seats=sorted({o, p.owner}), site=site.id, part=p.index, owner=p.owner, visitor=o, lost=lost, left=len(units))

    def _release(self, ctx) -> None:
        from . import barrage
        g, s = ctx.game, state(ctx.game)
        for sid in sorted(g.orders):
            for a in g.orders[sid]:
                if a["do"] != "release":
                    continue
                p, hand = g.sites[f"{a['site']}/{a['part']}"], s["hands"].get(sid, [])
                c = next((c for c in hand if c["id"] == a["plague"]), None)
                if c is None:
                    continue
                why = "you have no ships there" if not any(x.site == a["site"] for x in g.groups_of(sid)) else \
                    "nobody of that species lives there any more" if p.owner in (None, NOBODY) or species(ctx, p.owner) != c["against"] else \
                    "landing is forbidden there, and you have no warship there" if p.owner != sid and forbids(ctx, p) and not barrage.armed_at(ctx, a["site"], sid) else None
                ctx.emit("released" if why is None else "not_released", seat=sid, site=a["site"], part=a["part"], against=c["against"], level=c["level"], **({"reason": why} if why else {"delay": c["delay"]}))
                if why:
                    s["turned"].setdefault(sid, {})[a["site"]] = g.round
                    continue
                hand.remove(c)
                strain = {k: c[k] for k in ("level", "hard", "against")}
                if c["delay"]:
                    low, high = span(ctx.step, c["delay"])
                    p.flags["strain_due"] = strain | {"round": g.round + low + g.rng.roll(high - low + 1, "onset") - 1}
                else:
                    self._infect(ctx, p, strain, "outbreak")

    def _log(self, ctx) -> None:
        g = ctx.game
        for _, x in sorted(g.groups.items()):
            if not any(x.count(u) for u in ctx.step["logs"]):
                x.flags.pop("log", None)                    # what a scout knew does not stay with the warships that flew with it
            elif x.site and x.owner in g.sites[x.site].known_by and x.site not in x.flags.get("log", []):
                x.flags["log"] = [*x.flags.get("log", []), x.site]

    def _trade(self, ctx) -> None:
        from . import barrage
        g = ctx.game
        was = {s.id: dict(foresight.memory(ctx, s.id)) for s in g.seats}                           # (nothing heard now is passed on now)
        for site in g.top_sites():
            hosts: dict[str, set] = {}
            for p in g.parts(site):
                if p.owner not in (None, NOBODY) and p.holder is None and not forbids(ctx, p):
                    hosts.setdefault(p.owner, set()).update(p.flags.get("log", []))
            guests: dict[str, set] = {}
            for x in g.groups_at(site.id) if hosts else []:
                if x.owner != NOBODY and "log" in x.flags and not cloak.veiled(ctx, x) and not barrage.armed_at(ctx, site.id, x.owner):
                    guests.setdefault(x.owner, set()).update(x.flags["log"])
            told = [(to, frm, log) for h in sorted(hosts) for o in sorted(guests) if o != h and any(p.owner == h and not forbids(ctx, p) and not foresight.hidden(ctx, o, p) for p in g.parts(site)) for to, frm, log in ((h, o, guests[o]), (o, h, hosts[h]))]            # (nothing heard now is passed on now)
            for n, (to, frm, log) in enumerate(told):
                fresh = foresight.tell(ctx, to, was[frm], sorted(log), _here(g, to))
                new = sorted(s for s in log if to not in g.sites[s].known_by)
                for s in new:
                    g.sites[s].known_by.append(to)
                if new or fresh:
                    ctx.emit("told", seat=to, site=site.id, by=frm, sites=new, guest=n % 2 == 1, **({"fresh": fresh} if fresh else {}))

    def _infect(self, ctx, p, strain: dict, how: str) -> None:
        """It looks like the natural one: the same report, with nothing in it that says otherwise."""
        g = ctx.game
        if p.owner in (None, NOBODY) or p.flags.get("strain") or p.flags.get("sick") or species(ctx, p.owner) != strain["against"]:
            return
        fit = max(0, ctx.value("mishaps.resist", 0, p.owner) - bool(strain["hard"]))
        if fit >= 5 or fit > 0 and g.rng.roll(5, "resisted") <= fit:
            return
        left = max(1, 1 + strain["level"] - fit)
        p.flags["strain"] = {k: strain[k] for k in ("level", "hard", "against")} | {"left": left}
        ctx.emit("mishap", what=ctx.step["as"], how=how, seats=self._hear(ctx, p), site=p.parent, part=p.index, owner=p.owner, level=strain["level"], rounds=left)

    @staticmethod
    def _hear(ctx, p) -> list[str]:
        return sorted(({p.owner} | {x.owner for x in ctx.game.groups_at(p.parent) if not cloak.veiled(ctx, x)}) - {None, NOBODY} - foresight.fooled(ctx, p))

    def _toll(self, ctx) -> None:
        g, d, s = ctx.game, ctx.step, state(ctx.game)
        for gid, (site, strain) in sorted(s["exposed"].items()):                 # groups that left a sick site carry it, once, to the next where that species lives
            x = g.groups.get(gid)
            if x is not None and x.site != site:
                x.flags["strain"] = strain
        for _, x in sorted(g.groups.items()):
            strain = x.flags.get("strain")
            if not strain or x.site is None or s["exposed"].get(x.id, [None])[0] == x.site:
                continue
            there = [p for p in g.parts(x.site) if p.owner not in (None, NOBODY) and species(ctx, p.owner) == strain["against"]]
            for p in there:
                if g.rng.roll(d["odds"], "it spreads") == 1:
                    self._infect(ctx, p, strain, "units")
            if there:
                del x.flags["strain"]
        s["exposed"] = {}
        for site in g.top_sites():
            for p in g.parts(site):
                due = p.flags.get("strain_due")
                if due and due["round"] <= g.round:
                    del p.flags["strain_due"]
                    self._infect(ctx, p, due, "outbreak")
                ill = p.flags.get("strain")
                if p.owner is None or not ill:
                    continue
                lost = min(p.store(d["people"]), 1 + ill["level"])
                p.stores[d["people"]] = p.store(d["people"]) - lost
                ill["left"] -= 1
                ev = ctx.emit("toll", what=d["as"], seats=self._hear(ctx, p), site=site.id, part=p.index, owner=p.owner, level=ill["level"], lost=lost, people=p.store(d["people"]), left=ill["left"])
                s["exposed"].update({x.id: [site.id, {k: ill[k] for k in ("level", "hard", "against")}] for x in g.groups_at(site.id)})
                if p.store(d["people"]) <= 0:
                    let_go(ctx, p, "empty")
                    ctx.emit("abandoned", seats=[p.owner], site=site.id, part=p.index, cause=d["as"])
                    p.clear()
                elif ill["left"] <= 0:
                    del p.flags["strain"]
                    ev["cured"] = True

    def _projects(self, ctx) -> None:
        g, d, s = ctx.game, ctx.step, state(ctx.game)
        items = ctx.pack.blocks["produce"]["upgrades"]
        for seat in g.seats:
            for m in [m for m in seat.mods if "against" in items.get(m, {})]:
                seat.mods.remove(m)
                sp, tries = items[m]["against"], s["tries"].setdefault(seat.id, {})
                worked = g.rng.roll(100, "project") <= chance(ctx, seat.id, sp)
                tries[sp] = 0 if worked else tries.get(sp, 0) + 1
                ev = ctx.emit("project", seat=seat.id, against=sp, worked=worked)
                if not worked:
                    continue
                n = s["made"][seat.id] = s["made"].get(seat.id, 0) + 1
                level = power(ctx, seat.mods) + g.rng.roll(d["strains"], "strain") - 1
                delay = s["delay"].get(seat.id, {}).get(sp, 0) if d["late"] in seat.mods else 0
                s["hands"].setdefault(seat.id, []).append({"id": f"{seat.id}-{n}", "against": sp, "level": level, "hard": d["hard"] in seat.mods, "delay": delay})
                ev |= {"level": level, "delay": delay}
