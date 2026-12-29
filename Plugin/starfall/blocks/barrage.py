"""Combat in rounds, where each unit fires at a target: battles between groups at a site, and sieges of a site's
defences.

Data ("battle_barrage"): table [firing class][target class] = {"sides", "dice", "upto"} or {"sides", "dice", "exact"} or
"always" or "never"; judged {class: {class: ...}} (what a seat reckons with instead when it weighs its chances); max_rounds, quiet_rounds, retreat_distance, zone.
Data ("siege"): defences [{store, unit, tag}], shield (a store that stops attacks), shield_lowers (then it does not stop them but lowers
the class of the attackers by so much, and falls with the last defence), scorch (store its owner may destroy).
Values modifiers may change: battle.shots; battle.screen (of the target's owner: takes away a second shot; a single one is lost on a
roll of so much or less).
In a pack with the data "battle_points" units have points instead of being hit once by a table: see gamekit/blocks/points.py.
Units have a class, and the tag "armed" if they fight; those with the tag "target" do not fire, but are fired at like those that do.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from gamekit.geometry import dist
from gamekit.state import NOBODY
from gamekit.blocks import Block, points, register
from . import boats, cloak, foresight, harvest, holds, illusions
from .ask import let_go, met_in, standing_of


def rules(ctx) -> dict:
    return ctx.pack.blocks["battle_barrage"]


@dataclass(eq=False)
class Unit:
    id: str
    owner: str
    group: str
    type: str
    cls: int
    armed: bool
    target: bool = False                   # fired at like the armed ones
    lost: list | None = None               # by points: what it has lost
    worse: int = 0                         # and so much less on the die when it fires


@dataclass
class Battle:
    site: str
    sides: list[str]                       # seat ids
    arrived: set[str]
    units: list[Unit] = field(default_factory=list)
    rounds: int = 0
    quiet: int = 0
    log: list[dict] = field(default_factory=list)
    withdrew: list[dict] = field(default_factory=list)

    def of(self, sid: str) -> list[Unit]:
        return [u for u in self.units if u.owner == sid]

    def armed(self, sid: str) -> list[Unit]:
        return [u for u in self.units if u.owner == sid and u.armed]

    def live(self) -> list[str]:
        return [s for s in self.sides if self.of(s)]


# -- hitting ----------------------------------------------------------------------------------------------

def chance(ctx, firing: int, target: int, judged: bool = False) -> float:
    spec = rules(ctx)["table"][str(firing)][str(target)] if firing > 0 else "never"
    if judged:
        spec = rules(ctx).get("judged", {}).get(str(firing), {}).get(str(target), spec)
    if isinstance(spec, str):
        return 1.0 if spec == "always" else 0.0
    sides, dice = spec["sides"], spec["dice"]
    totals = [0]
    for _ in range(dice):
        totals = [t + k for t in totals for k in range(1, sides + 1)]
    good = sum(1 for t in totals if (t == spec["exact"] if "exact" in spec else t <= spec["upto"]))
    return good / sides ** dice


def fire(ctx, firing: int, target: int) -> bool:
    if points.data(ctx):
        return points.any_hit(ctx, firing, "", points.row(ctx, "", firing)[0], target)
    spec = rules(ctx)["table"][str(firing)][str(target)] if firing > 0 else "never"
    if isinstance(spec, str):
        return spec == "always"
    total = sum(ctx.game.rng.roll(spec["sides"], "fire") for _ in range(spec["dice"]))
    return total == spec["exact"] if "exact" in spec else total <= spec["upto"]


def shoot(ctx, u: Unit, target: Unit, shots: int) -> bool:
    if points.data(ctx):
        return points.any_hit(ctx, u.cls, target.type, points.guns(ctx, u), target.cls)
    screen = ctx.value("battle.screen", 0, target.owner)
    if screen:
        if shots > 1:
            shots -= 1
        elif ctx.game.rng.roll(6, "screened") <= screen:
            return False
    return any(fire(ctx, u.cls, target.cls) for _ in range(shots))


def escorting(g) -> bool:
    """Is it taking a prize home (see blocks/prizes.py)? Then it counts for nothing in any fight."""
    return "prize" in g.flags


def apart(ctx, g) -> bool:
    """Has it no part in what happens at its site: with a prize, cloaked, or not there at all?"""
    return escorting(g) or illusions.is_one(g) or cloak.veiled(ctx, g)


def units_at(ctx, site: str, sid: str) -> list[Unit]:
    out = []
    for g in ctx.game.groups_at(site):
        if g.owner == sid and not apart(ctx, g):
            for t in sorted(g.units):
                d, hurt = ctx.pack.units[t], points.damaged(g, t)
                out += [Unit(f"{g.id}:{t}:{i}", sid, g.id, t, d["class"], "armed" in d.get("tags", []), "target" in d.get("tags", []), list(hurt[i]) if i < len(hurt) else None) for i in range(g.units[t])]
    return out


def armed_at(ctx, site: str, sid: str) -> int:
    armed = ctx.tagged("armed")
    return sum(n if t in armed else 0 for g in ctx.game.groups.values() if g.owner == sid and g.site == site and not apart(ctx, g)
               for t, n in (g.units.items() if "dim" not in g.flags else [(next(iter(armed)), 1)] if g.flags["dim"] == "armed" else []))


def tally(units: list[Unit]) -> dict[str, int]:
    out: dict[str, int] = {}
    for u in units:
        out[u.type] = out.get(u.type, 0) + 1
    return out


def aim(ctx, units: list[Unit], enemies: list[Unit], mode_of, spread_key) -> dict[str, Unit]:
    """A target for every unit that can hurt something: armed enemies before others; spread evenly, or all on the
    strongest or weakest."""
    out, turn = {}, {}
    for u in sorted(units, key=lambda u: u.id):
        able = [e for e in enemies if chance(ctx, u.cls, e.cls) > 0]
        pool = [e for e in able if e.armed or e.target] or able
        if not pool:
            continue
        mode = mode_of(u)
        if mode == "weakest":
            out[u.id] = min(pool, key=lambda e: (e.cls, e.id))
            continue
        pool = sorted(pool, key=lambda e: (-e.cls, e.id))
        if mode == "strongest":
            out[u.id] = pool[0]
        else:
            k = spread_key(u)
            out[u.id] = pool[turn.get(k, 0) % len(pool)]
            turn[k] = turn.get(k, 0) + 1
    return out


def remove(ctx, dead: list[Unit]) -> None:
    gone: dict = {}
    for u in dead:
        x = ctx.game.groups[u.group]
        gone[x.owner, x.site] = gone.get((x.owner, x.site), 0) + holds.lose(ctx, x, u.type)
    for (owner, site), n in gone.items():
        holds.tell(ctx, owner, site, n)
    for gid in {u.group for u in dead}:
        if not ctx.game.groups[gid].units:
            del ctx.game.groups[gid]


# -- battles ------------------------------------------------------------------------------------------------

@register("battle_barrage")
class BattleBarrage(Block):
    needs = ("max_rounds", "quiet_rounds", "retreat_distance", "zone")

    def check(self, pack, step) -> list[str]:
        return super().check(pack, step) + ["needs 'table'" for _ in range("table" not in step and "battle_points" not in pack.blocks)]

    def run(self, ctx) -> bool:
        fought: set[str] = set()
        for _ in range(3):                                 # (a retreat may start another battle)
            todo = sorted(s for s in ctx.map.pos if s not in fought and _hostile(ctx, s))
            if not todo:
                break
            for site in todo:
                if _hostile(ctx, site):
                    battle(ctx, site)
                    fought.add(site)
        return True


def _hostile(ctx, site: str) -> bool:
    from . import trade
    who = sorted({g.owner for g in ctx.game.groups.values() if g.site == site and not apart(ctx, g) and not trade.left_alone(ctx, g)})
    return any(ctx.game.enemies(a, b) for i, a in enumerate(who) for b in who[i + 1:])


def battle(ctx, site: str) -> None:
    g, r = ctx.game, rules(ctx)
    from . import trade
    spared = {x.id for x in g.groups.values() if x.site == site and (apart(ctx, x) or trade.left_alone(ctx, x))}
    here = [x for x in g.groups.values() if x.site == site and x.id not in spared]
    b = Battle(site, sorted({x.owner for x in here}), {x.owner for x in here if x.arrived == g.round})
    for s in b.sides:
        b.units += [u for u in units_at(ctx, site, s) if u.group not in spared]
    start = {s: tally(b.of(s)) for s in b.sides}
    boats.launch(ctx, here)
    outcome = "decided"
    if not any(u.armed for u in b.units):
        for s in _unarmed_leavers(b):
            b.withdrew.append(retreat(ctx, b, s))
        outcome = "unarmed"
    else:
        while True:
            if b.rounds >= r["max_rounds"]:
                outcome = "round_limit"
                break
            hurt, lucky = {}, []
            if points.data(ctx):
                dead, hurt, lucky = points.volley(ctx, [(s, b.armed(s), [u for u in b.units if g.enemies(s, u.owner)]) for s in sorted(b.sides)],
                                                  lambda u: standing_of(g, u.owner, u.group), {s for s in b.sides if ctx.allowed("battle.fires_first", s)})
                lost = {o: [u for u in dead if u.owner == o] for o in sorted({u.owner for u in dead})}
            else:
                lost = _round(ctx, b)
            b.rounds += 1
            dead = [u for us in lost.values() for u in us]
            b.log.append({"round": b.rounds, "destroyed": {o: tally(us) for o, us in lost.items()}} | ({"damage": dict(sorted(hurt.items()))} if hurt else {})
                         | ({"lucky": {o: tally([u for u in lucky if u.owner == o]) for o in sorted({u.owner for u in lucky})}} if lucky else {}))
            remove(ctx, dead)
            gone = {u.id for u in dead}
            b.units = [u for u in b.units if u.id not in gone]
            points.save(ctx, b.units)
            b.quiet = 0 if dead or hurt else b.quiet + 1
            if len(b.live()) <= 1:
                break
            if not any(u.armed for u in b.units):
                for s in _unarmed_leavers(b):
                    b.withdrew.append(retreat(ctx, b, s))
                outcome = "unarmed_left"
                break
            _withdrawals(ctx, b)
            live = b.live()
            if len(live) <= 1:
                break
            if b.quiet >= r["quiet_rounds"]:
                cands = [s for s in live if s in b.arrived and boats.travels(ctx, tally(b.of(s)))]
                if not cands:
                    outcome = "stalemate"
                    break
                loser = min(cands, key=lambda s: (len(b.armed(s)), g.rng.roll(1000, "stalemate"), s))
                b.withdrew.append(retreat(ctx, b, loser))
                b.quiet, outcome = 0, "stalemate_withdrawal"
    ctx.emit("battle", site=site, seats=list(b.sides), arrived=sorted(b.arrived), start=start, rounds=b.log, outcome=outcome,
             withdrew=b.withdrew, survivors={s: tally(b.of(s)) for s in b.live()})
    foresight.bare(ctx, here, b.sides)
    met_in(ctx, site, *b.sides)


def _round(ctx, b: Battle) -> dict[str, list[Unit]]:
    """One round: all fire at once, except that a side allowed to fire first does so. Returns losses by owner."""
    aims: dict[str, Unit] = {}
    for s in sorted(b.sides):
        foes = [u for u in b.units if ctx.game.enemies(s, u.owner)]
        aims |= aim(ctx, b.armed(s), foes, lambda u: standing_of(ctx.game, u.owner, u.group).get("targeting", "spread"), lambda u: u.cls)
    first = [s for s in sorted(b.sides) if ctx.allowed("battle.fires_first", s)]
    rest = [s for s in sorted(b.sides) if s not in first]
    dead: dict[str, Unit] = {}
    early: set[str] = set()
    for s in first + rest:
        if first and rest and s == rest[0]:
            early = set(dead)
        shots, mine = ctx.value("battle.shots", 1, s), set()
        for u in sorted((u for u in b.armed(s) if u.id in aims and u.id not in early), key=lambda u: (aims[u.id].id, u.id)):
            t = aims[u.id]
            if t.id not in mine and shoot(ctx, u, t, shots):        # (a second unit's shot at a dead target is lost)
                mine.add(t.id)
                dead[t.id] = t
    out: dict[str, list[Unit]] = {}
    for u in dead.values():
        out.setdefault(u.owner, []).append(u)
    return out


def strength(ctx, b: Battle, sid: str) -> float:
    """Expected kills a round against the enemies present (by points: the part of them)."""
    foes = [u for u in b.units if ctx.game.enemies(sid, u.owner)]
    if points.data(ctx):
        return points.strength(ctx, b.armed(sid), foes)
    total = 0.0
    for u in b.armed(sid) if foes else []:
        total += sum(chance(ctx, u.cls, e.cls, True) for e in foes) / len(foes)
    return total


def _wants_out(ctx, b: Battle, sid: str, home: bool, gid: str | None = None) -> bool:
    if not any(u.armed for u in b.units if ctx.game.enemies(sid, u.owner)):
        return False
    if not b.armed(sid):
        return True
    if home and sid not in b.arrived:
        return False
    if not boats.travels(ctx, tally([u for u in b.of(sid) if gid in (None, u.group)])):
        return False
    w = standing_of(ctx.game, sid, gid)["withdraw"]
    if w["mode"] == "never":
        return False
    if w["mode"] == "rounds":
        return b.rounds >= w["n"]
    mine = strength(ctx, b, sid)
    theirs = sum(strength(ctx, b, e) for e in b.sides if ctx.game.enemies(sid, e) and b.of(e))
    return theirs > 0 and (mine == 0 or theirs >= w["ratio"] * mine)


def _withdrawals(ctx, b: Battle) -> None:
    """Each side decides whether to leave: arrivals first, then the one with fewer armed units, ties by dice."""
    keyed = [(0 if s in b.arrived else 1, len(b.armed(s)), ctx.game.rng.roll(1000, "who decides first"), s) for s in b.live()]
    for *_, s in sorted(keyed):
        if not b.of(s) or len(b.live()) <= 1:
            continue
        home = any(p.owner == s and p.holder is None for p in ctx.game.parts(b.site))
        ids = sorted({u.group for u in b.of(s)})
        if not any(ctx.game.groups[i].standing.get("withdraw") for i in ids):
            if _wants_out(ctx, b, s, home):
                b.withdrew.append(retreat(ctx, b, s))
            continue
        leaving = {i for i in ids if _wants_out(ctx, b, s, home, i)}
        if leaving:
            b.withdrew.append(retreat(ctx, b, s, leaving))


def _unarmed_leavers(b: Battle) -> list[str]:
    live = b.live()
    came = [s for s in live if s in b.arrived]
    if len(came) != len(live):
        return came
    fewest = min(len(b.of(s)) for s in live)
    losers = [s for s in live if len(b.of(s)) == fewest]
    return losers


def retreat(ctx, b: Battle, sid: str, only: set | None = None) -> dict:
    """Leave the site together, straight away from the nearest support, then head for the nearest own site."""
    m, here = ctx.map, ctx.map.pos[b.site]
    support = [m.pos[p.parent] for p in ctx.game.settled(sid) if p.holder is None] or [here if sid == NOBODY else m.entry(ctx.game.seat(sid).entry)]
    to = _away(ctx, here, support)
    moved = []
    for g in ctx.game.groups_at(b.site):
        if g.owner == sid and (g.id in only if only is not None else not cloak.veiled(ctx, g)):
            goes, rest = boats.leave_behind(ctx, g)
            if rest:
                for u in b.units:
                    if u.group == g.id and u.type in rest.units:
                        u.group = rest.id
            if not goes:
                continue
            g.pos, g.site, g.arrived, g.left = to, None, ctx.game.round, b.site
            _head_home(ctx, g, b.site)
            moved.append(g.id)
    b.units = [u for u in b.units if u.group not in moved]
    return {"seat": sid, "to": [round(to[0], 3), round(to[1], 3)], "groups": moved, "names": [ctx.game.groups[i].name for i in moved]}


def _away(ctx, here, support):
    r, m = rules(ctx), ctx.map
    d, goal = r["retreat_distance"], min(support, key=lambda s: dist(here, s))
    base = math.atan2(here[1] - goal[1], here[0] - goal[0]) if dist(here, goal) > 1e-9 else 0.0
    x0, y0, x1, y1 = m.bounds
    for step in range(7):
        for sign in (1,) if step == 0 else (1, -1):
            ang = base + sign * math.radians(30 * step)
            p = (here[0] + d * math.cos(ang), here[1] + d * math.sin(ang))
            if x0 - 1 <= p[0] <= x1 + 1 and y0 - 1 <= p[1] <= y1 + 1 and not m.slow_at(p) and not m.site_near(p, r["zone"] + 0.01):
                return p
    return (here[0] + d * math.cos(base), here[1] + d * math.sin(base))


def ways_off(ctx, here, n: int) -> list:
    """`n` points around a site, as far apart as there is room for; the same ones again when there is not."""
    r, m = rules(ctx), ctx.map
    x0, y0, x1, y1 = m.bounds
    ring = [(here[0] + r["retreat_distance"] * math.cos(math.radians(a)), here[1] + r["retreat_distance"] * math.sin(math.radians(a))) for a in range(0, 360, 30)]
    free = [p for p in ring if x0 - 1 <= p[0] <= x1 + 1 and y0 - 1 <= p[1] <= y1 + 1 and not m.slow_at(p) and not m.site_near(p, r["zone"] + 0.01)] or ring
    k = min(n, len(free))
    return [free[(i % k) * len(free) // k] for i in range(n)]


def _head_home(ctx, g, left: str, but: set | frozenset = frozenset()) -> None:
    g.goal, g.route = None, []
    from .travel import charted
    m, only_known = ctx.map, charted(ctx, g)
    own = [p.parent for p in ctx.game.settled(g.owner) if p.holder is None and p.parent != left]
    for pool in ([s for s in own if s not in but], own, [s for s in m.pos if s != left and (not only_known or g.owner in ctx.game.sites[s].known_by)], [left] if only_known else []):
        if pool:
            goal = min(pool, key=lambda s: (dist(g.pos, m.pos[s]), s))
            route = m.obstacles.route(g.pos, m.pos[goal])[1:]
            if route:
                g.goal, g.route = goal, list(route)
                return


# -- sieges ---------------------------------------------------------------------------------------------------

@register("siege")
class Siege(Block):
    """Where only one seat has groups, its armed units attack the enemy's settled parts of that site."""
    needs = ("people", "defences", "shield", "scorch")

    def run(self, ctx) -> bool:
        g = ctx.game
        for site in g.top_sites():
            who = {x.owner for x in g.groups.values() if x.site == site.id and not apart(ctx, x)}
            if len(who) != 1 or not g.parts(site):
                continue
            sid = next(iter(who))
            if not armed_at(ctx, site.id, sid):
                continue
            goals = [p for p in g.parts(site) if p.owner and p.holder != sid and g.enemies(sid, p.owner) and not foresight.hidden(ctx, sid, p)]
            goals.sort(key=lambda p: (-p.store(ctx.step["people"]), p.index))
            if not any(standing_of(g, sid, x.id)["siege"]["attack"] for x in g.groups_at(site.id) if not apart(ctx, x)):
                continue
            for p in goals:
                if not armed_at(ctx, site.id, sid):
                    break
                self._attack(ctx, site.id, p, sid)
        return True

    def _attack(self, ctx, site: str, p, sid: str) -> None:
        g, s = ctx.game, ctx.step
        ev = ctx.emit("siege", seats=[sid, p.owner], site=site, part=p.index, attacker=sid, owner=p.owner, rounds=[], outcome=None)
        met_in(ctx, site, *sorted((sid, p.owner)))
        foresight.unmask(ctx, p, sid)
        foresight.bare(ctx, [x for x in g.groups_at(site) if x.owner == sid and not apart(ctx, x)], [p.owner])
        boats.launch(ctx, [x for x in g.groups_at(site) if x.owner == sid and not apart(ctx, x)])
        lower = s.get("shield_lowers", 0) if p.store(s["shield"]) else 0
        if p.store(s["shield"]) and not lower:
            ev["outcome"] = "shielded"
            return
        harvest.broken(ctx, p, [sid, p.owner], "siege")
        walls = []
        for d in s["defences"]:
            walls += [Unit(f"{d['tag']}:{i}", p.owner, "", d["unit"], d["class"], True) for i in range(p.store(d["store"]))]
        if not walls:
            p.stores.pop(s["shield"], None)
            let_go(ctx, p, "taken", sid)
            p.holder, p.held_since = sid, g.round
            ev["outcome"] = "captured"
            return
        ev["defences"] = first = len(walls)
        n = 0
        while ev["outcome"] is None:
            force = units_at(ctx, site, sid)
            for u in force if lower else ():
                if points.data(ctx):
                    u.worse = lower
                else:
                    u.cls = max(0, u.cls - lower)
            if not any(u.armed for u in force):
                ev["outcome"] = "repelled"
                break
            firing = [u for u in force if u.armed and self._goes_on(ctx, sid, u.group, n)]
            if not firing:
                ev["outcome"] = "called_off"
                break
            n += 1
            hurt = {}
            if points.data(ctx):
                dead, hurt, _ = points.volley(ctx, [("in", firing, walls), ("out", walls, force)], lambda u: standing_of(g, u.owner, u.group or None),
                                              {k for k, s_ in (("in", sid), ("out", p.owner)) if ctx.allowed("battle.fires_first", s_)})
                lost, fallen = [u for u in dead if u.group], [u for u in dead if not u.group]
            else:
                lost, fallen = self._round(ctx, sid, p.owner, firing, force, walls)
            remove(ctx, lost)
            points.save(ctx, [u for u in force if u not in lost])
            walls = [u for u in walls if u not in fallen]
            for d in s["defences"]:
                left = sum(1 for u in walls if u.type == d["unit"])
                p.stores[d["store"]] = left
            ev["rounds"].append({"round": n, "attackers_lost": tally(lost), "defences_lost": tally(fallen)} | ({"damage": {("attackers" if o == sid else "defences"): n for o, n in sorted(hurt.items())}} if hurt else {}))
            if g.seat(p.owner).standing.get("scorch") and walls and len(walls) * 2 <= first:
                p.stores[s["scorch"]] = 0
            if not walls:
                if lower:
                    p.stores.pop(s["shield"], None)
                    ev["shield_destroyed"] = True
                if armed_at(ctx, site, sid):
                    let_go(ctx, p, "taken", sid)
                    p.holder, p.held_since = sid, g.round
                    ev["outcome"] = "captured"
                else:
                    ev["outcome"] = "repelled"
            elif n >= rules(ctx)["max_rounds"]:
                ev["outcome"] = "round_limit"

    @staticmethod
    def _goes_on(ctx, sid: str, gid: str, rounds: int) -> bool:
        o = standing_of(ctx.game, sid, gid)["siege"]
        return o.get("attack", True) and (o.get("stop_after") is None or rounds < o["stop_after"])

    @staticmethod
    def _round(ctx, sid, owner, firing, force, walls):
        aims = aim(ctx, firing, walls, lambda u: standing_of(ctx.game, sid, u.group).get("targeting", "spread"), lambda u: 0)
        back = aim(ctx, walls, force, lambda u: "spread", lambda u: 0)

        def volley(units, targets, shots, silent):
            hit: dict[str, Unit] = {}
            for u in sorted((u for u in units if u.id in targets and u.id not in silent), key=lambda u: (targets[u.id].id, u.id)):
                t = targets[u.id]
                if t.id not in hit and shoot(ctx, u, t, shots):
                    hit[t.id] = t
            return hit
        shots = ctx.value("battle.shots", 1, sid)
        a, d = ctx.allowed("battle.fires_first", sid), ctx.allowed("battle.fires_first", owner)
        if d and not a:
            lost = volley(walls, back, 1, ())
            fallen = volley(firing, aims, shots, lost)
        else:
            fallen = volley(firing, aims, shots, ())
            lost = volley(walls, back, 1, fallen if a else ())
        return list(lost.values()), list(fallen.values())
