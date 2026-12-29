"""A computer player for games of exploring, settling and producing. It is given only what its seat may know (fog.known_game),
and answers requests like anyone else. The same position always gives the same orders.

Settings: roles {value {unit: fighting value}, explorer, group (carriers that travel together), rank {kind of part: worth},
rich (attribute, factor), good (worth a site must have to go there), wants [plain, special], keep_away,
roomy (how much more than usual a part holds for this seat, factor), send (when a site sends settlers)} and for each level:
  early             {upgrade: place} where some go in the list of upgrades
  opening           what it buys before the first round
  attack            fighting value needed to attack a known enemy site (null: never)
  withdraw          its standing order for leaving a battle
  research, spend   shares of a site's income: research, then {item to install: share}; the rest buys units
  upgrades, units   what it pays for and builds, best first
  raze              what it destroys at a site it holds when enemies come to take it back
  plagues           makes bioweapons, where the game has them, and sends them to those it has met
  visitors          its standing order for scouts of others then; "once ill" (forbidden as soon as a site of its own is sick) or one of the rule's
  (roles) worth_it  {upgrade: rounds that must be left for it to pay for itself}
  ignores           tracks and rules it takes no notice of (to find out what they are worth)
  swarm             {share (of a site's income), pays (how many times over a piece has to pay for itself), draw (what a place
                    is worth more for each point a piece would earn there), hot (from what a piece earns it comes before factories)}
  terraform         {share (of a site's income), rounds that must be left}
  trade             {within (rounds in which a trader has to pay for itself), share}
  gates             {most (gates of its own), apart, income (of a site that builds one), rounds that must be left}
  wells             {near (how close a known enemy is), rounds that must be left}
  survey            {from (round), income (of a site that builds a survey ship; it wants one at a time)}
  win_over          {rounds that must be left, people} for winning over the people of a part it holds
  mask              {income (of a site that wears one), near (how close known others are)}
  illusions         {income (of a site that makes one), rounds that must be left}: fleets sent to others' sites, where there is nothing to say that they are none
  buoys             {share (of a site's income), store (no more than so many waiting), reach (how far from its own sites they are laid), rounds that must be left}
  watch             {share (of a captured site's income) paid to keep its people quiet}
  timid             keeps away from places near known enemies, and defends only against weaker ones
With "rules" {rule: changes} the settings are other ones when a game has chosen that rule (as in a pack's own rules).
"""
from __future__ import annotations

import copy
from functools import lru_cache

from .blocks import boats, buoys, capital, cloak, fog, foresight, habitat, harvest, holds, illusions, interdict, passages, plagues, prizes, produce, resistance, sites, terraform, trade, travel
from gamekit.blocks import points
from gamekit.engine import Context
from gamekit import geometry
from gamekit.geometry import dist
from gamekit.pack import changed


def suited(level: dict, traits: dict, mods: list[str]) -> dict:
    """A level tuned to the traits a seat has: {trait: {attack: factor, research: change, spend {item: change}}}."""
    level = copy.deepcopy(level)
    for t in (traits[m] for m in mods if m in traits):
        if level["attack"] is not None:
            level["attack"] *= t.get("attack", 1)
        if "research" in t:
            level["research"] = max(0.1, level["research"] + t["research"])
        for item, more in t.get("spend", {}).items():
            level["spend"][item] += more
    return level


def styled(roles: dict, level: dict, style: dict) -> tuple[dict, dict]:
    """Roles and level of a seat that plays in a style of its own: {roles (what to replace), attack and caution (factors on the
    level's own), research, spend {item: change}, first (upgrades wanted before the level's), never (upgrades not wanted),
    units, opening, mass, room_first, stop}. The level still says how bold and how able it is.
      mass          armed groups that are not needed as guards gather where the enemy is nearest, until they are strong enough
      stop          {item: rounds before the end after which it is not installed any more}
      room_first    settlers are sent only while there is room for them that is known and not yet spoken for"""
    roles = {k: {**v, **style.get("roles", {}).get(k, {})} if isinstance(v, dict) else style.get("roles", {}).get(k, v) for k, v in roles.items()}
    level = suited(level, {"it": style}, ["it"])
    level["caution"] = style.get("caution", 1)
    never = style.get("never", [])
    level["upgrades"] = [*style.get("first", []), *(m for m in level["upgrades"] if m not in style.get("first", []) and m not in never)]
    level |= {k: copy.deepcopy(style[k]) for k in ("units", "opening", "mass", "room_first", "stop") if k in style}
    return roles, level


def placed(level: dict) -> list[str]:
    """What it pays for, with those of `early` {upgrade: place in the list} put in."""
    out = [m for m in level["upgrades"] if m not in level.get("early", {})]
    for m, i in level.get("early", {}).items():
        out.insert(i, m)
    return out


def settler(ai: dict, name: str, plain: bool = False):
    """A player of the level `name`. ai: {roles, levels, traits (small changes for a seat's trait), styles (a whole way of playing for it,
    used instead), rules}. `plain`: without styles."""
    @lru_cache(maxsize=None)
    def settings(rules: frozenset) -> dict:
        out = ai
        for r, change in ai.get("rules", {}).items():
            if r in rules:
                out = changed(out, change)
        return out

    def of(pack, mods):
        s = settings(pack.chosen)
        style = None if plain else next((s["styles"][m] for m in mods if m in s.get("styles", {})), None)
        roles, level = styled(s["roles"], s["levels"][name], style) if style else (s["roles"], suited(s["levels"][name], s.get("traits", {}), mods))
        return roles, level | {"upgrades": placed(level)}

    def make(engine, seat, memory):
        def answer(g, req):
            steps = engine.steps(g)
            ctx = Context(engine.pack, g, steps[g.step])
            ctx.game = fog.known_game(ctx, req.seat)
            r, lv = of(ctx.pack, ctx.game.seat(req.seat).mods)
            return [_opening(ctx, req.seat, lv)] if req.kind == "buy" else Planner(ctx, req.seat, r, lv).answer()
        return answer, lambda: None
    return make


def _opening(ctx, sid: str, level: dict) -> dict:
    """The purchase before the first round. What was meant for an upgrade the seat has already goes to the next one it wants."""
    items, have, levels = ctx.pack.blocks["produce"]["upgrades"], ctx.game.seat(sid).mods, ctx.step["levels"]
    buy, pay = level["opening"], {}
    for m, n in buy["pay"].items():
        if m in have or m not in items:
            m = next((u for u in level["upgrades"] if u in items and u not in have and u not in buy["pay"] and items[u]["level"] in levels), None)
        if m:
            pay[m] = min(n, produce.upgrade_price(ctx.pack, items, have, m))
    return {"do": "buy", "units": dict(buy["units"]), "pay": pay}


class Planner:
    def __init__(self, ctx, sid: str, roles: dict, level: dict):
        self.ctx, self.g, self.sid, self.roles, self.level = ctx, ctx.game, sid, roles, level
        self.pos, land = ctx.map.pos, ctx.pack.blocks["land"]
        self.special = set(land["special"])                # kinds of parts only special carriers can settle
        self.plain = [c["unit"] for c in land["carriers"] if not c.get("special")]
        self.able = [c["unit"] for c in land["carriers"] if c.get("special")]
        self.withdraw_ratio = level["withdraw"].get("ratio", 1.0) * level.get("caution", 1)
        self._look()
        self.trial = Context(ctx.pack, self.g.copy(), ctx.step)               # splits and merges are tried here, so that moves can name the new groups
        self.orders: list[dict] = []
        self.claimed: set[str] = set()                     # sites some group is already heading for
        self.serial = 0
        self.need_explorer, self.conjured, self.bought = False, 0, 0
        self.ignores = set(level.get("ignores", []))
        self.ways, self.gate_sites = None, None
        self.surveying = any(self.surveys(x) for x in self.g.groups_of(sid))
        self.busy_routes: dict[tuple, int] = {}            # (from, to) -> what traders on it can hold

    # -- what it knows ------------------------------------------------------------------------------------------
    def _look(self) -> None:
        g, sid = self.g, self.sid
        self.known = {s.id for s in g.top_sites() if sid in s.known_by}
        self.enemies: dict[str, float] = {}                # site -> fighting value of the enemies there now
        for x in g.groups.values():
            if x.site and g.enemies(sid, x.owner):
                self.enemies[x.site] = self.enemies.get(x.site, 0) + self.value(x) + 0.1 + (self.roles["guess"] if x.flags.get("dim") == "armed" else 0)
        self.coming: dict[str, float] = {}                 # site -> fighting value of those that forecasts see on their way there
        for x in g.groups.values():
            if g.enemies(sid, x.owner) and isinstance(goal := x.flags.get("goal"), str) and goal != x.site:
                self.coming[goal] = self.coming.get(goal, 0) + self.value(x)
        self.own, self.held, self.theirs = set(), set(), set()                # sites with: own free parts, parts held, others' parts
        for s in sorted(self.known):
            for p in g.parts(s):
                if p.owner == sid and p.holder is None:
                    self.own.add(s)
                elif p.owner and p.holder == sid:
                    self.held.add(s)
                elif p.owner and p.owner != sid:
                    self.theirs.add(s)

    def value(self, x) -> float:
        return 0 if illusions.is_one(x) else (1 - self.wounds(x)) * sum(self.roles["value"].get(t, 0) * n for t, n in x.units.items())

    def wounds(self, x) -> float:
        """What part of all its points this group has lost (known only of its own groups)."""
        if "damage" not in x.flags:
            return 0
        whole = sum(n * points.full(self.ctx, t, self.ctx.pack.units[t]["class"]) for t, n in x.units.items())
        return sum(sum(e[:3]) for t in x.units for e in points.damaged(x, t)) / whole

    def walls(self, site: str) -> float:
        """The missile bases it knows of there (only a census tells)."""
        return sum(v * p.store(k) for p in self.g.parts(site) if p.owner != self.sid for k, v in self.roles.get("walls", {}).items())

    def armed(self, x) -> bool:
        return not illusions.is_one(x) and x.total() > 0 and all(t in self.roles["value"] for t in x.units)

    def carried(self, x) -> int:
        return holds.people(self.ctx, x)

    def room(self, site: str, special: bool) -> list[tuple]:
        """(part, people that can still go there) for every part of a known site that is worth settling."""
        out = []
        if site not in self.known or site in self.theirs or site in self.enemies:
            return out
        people = self.ctx.pack.blocks["upkeep"]["people"]
        for p in self.g.parts(site):
            kind = sites.kind_for(self.ctx, self.sid, p)
            if kind is None or kind in self.special and not special:
                continue
            most = sites.capacity(self.ctx, p, "capacity", self.sid)
            if p.owner is None:
                n = most
            elif p.owner == self.sid and p.holder is None and p.store(people) * 2 < most:
                n = most - p.store(people)                 # a young one; the full ones are where settlers come from
            else:
                continue
            if n > 0:
                out.append((p, n))
        return out

    def worth(self, site: str, special: bool) -> float:
        (attr, times), (more, warm), spots = self.roles["rich"], self.roles["roomy"], self.room(site, special)
        roomy = any(sites.capacity(self.ctx, p, "capacity", self.sid) - p.attrs["capacity"] >= more for p, _ in spots)
        return self._sun(site, spots) + (warm if roomy else 1.0) * sum(self.roles["rank"][sites.kind_for(self.ctx, self.sid, p)] * n * (times if p.attrs[attr] else 1) for p, n in spots)

    def _sun(self, site: str, spots: list) -> float:
        """What a place is worth for the swarm that could be built there."""
        ctx, want = self.ctx, self.level.get("swarm")
        if not want or not spots or not harvest.data(ctx) or "harvesting" in self.ignores or harvest.data(ctx)["requires"] not in self.g.seat(self.sid).mods or site in self.own:
            return 0
        return want["draw"] * harvest.rate(ctx, site) if harvest.rate(ctx, site) >= want["hot"] and ctx.rounds - self.g.round > 32 and not harvest.full(ctx, site) else 0

    def good(self, site: str, special: bool) -> bool:
        return self.worth(site, special) >= self.roles["good"]

    # -- orders to groups -----------------------------------------------------------------------------------------
    def mine(self) -> list:
        return sorted((x for x in self.trial.game.groups_of(self.sid) if "prize" not in x.flags and not illusions.is_one(x)), key=lambda x: x.id)

    def new_id(self) -> str:
        while True:
            self.serial += 1
            i = f"{self.sid}-a{self.g.round}x{self.serial}"
            if i not in self.trial.game.groups:
                return i

    def reorganize(self, a: dict) -> bool:
        if travel.reorganize(self.trial, self.sid, a) is None:
            self.orders.append(a)
            return True
        return False

    def free(self, x) -> bool:
        """Can this group take a new order now?"""
        return x.pos is None or x.site is not None or travel.resting(self.trial, x) or self.trial.allowed("orders.anywhere", self.sid)

    def route(self, x, site: str):
        bad, route, _ = travel.plan(self.trial, self.sid, {"do": "move", "group": x.id, "to": site})
        return None if bad else route

    def go(self, x, site: str) -> bool:
        if x.site == site:
            return True
        way = self.route(x, site)
        jump = self.shortcut(x, site, way)
        if way is None and jump is None:
            return False
        self.orders.append(jump or {"do": "move", "group": x.id, "to": site})
        self.claimed.add(site)
        return True

    def _passages(self) -> list[tuple]:
        """(order, near end, far end or None) for everything it could go through."""
        if self.ways is None:
            self.ways, c = [], self.ctx
            if passages.data(c) and "wormholes" not in self.ignores:
                for w in self.g.marks["passages"]["ways"]:
                    for to in (0, 1):
                        if w["ends"][1 - to]:
                            self.ways.append(({"way": w["id"], "to": to}, w["ends"][1 - to], w["ends"][to]))
                mine = sorted(passages.gates(c, self.sid))
                self.ways += [({"way": "gate", "from": a, "to": b}, {"pos": self.pos[a], "site": a}, {"pos": self.pos[b], "site": b}) for a in mine for b in mine if a != b]
                self.ways = [w for w in self.ways if not passages.shut(c, w[0])]
        return self.ways

    def shortcut(self, x, site: str, way) -> dict | None:
        """The jump that gets it there sooner than flying does (`way`), if there is one."""
        if not self._passages():
            return None
        here, s, best = travel.start_of(self.trial, x), travel.speed(self.trial, x), None
        n = len(travel.stops(self.trial, x, way)) if way is not None else 99
        for a, near, far in self._passages():
            if far:
                t = max(1, -(-dist(here, near["pos"]) // s)) + -(-dist(self.pos[site], far["pos"]) // s)
                if t < n and t < 80 and passages.plan(self.trial, self.sid, order := {"do": "jump", "group": x.id, **a})[0] is None:
                    n, best = t, order
        return best

    def surveys(self, x) -> bool:
        d = passages.data(self.ctx)
        return bool(d) and all(t in self.ctx.tagged(d["survey"]) for t in x.units)

    def peek(self, x) -> bool:
        """A survey ship goes through a wormhole of which it does not know where it leads, the nearest first."""
        here = travel.start_of(self.trial, x)
        for a, near, far in sorted(self._passages(), key=lambda w: dist(here, w[1]["pos"])):
            if far is None and a["way"] not in self.claimed:
                order = {"do": "jump", "group": x.id, **a}
                if passages.plan(self.trial, self.sid, order)[0] is None:
                    self.orders.append(order)
                    self.claimed.add(a["way"])
                    return True
        return False

    def there_now(self, x, site: str) -> bool:
        """Does it get there this round, if nothing stops it?"""
        way = self.route(x, site)
        ends = travel.stops(self.trial, x, way) if way is not None else []
        return bool(ends) and dist(ends[0], self.pos[site]) < 1e-6

    def near(self, x, those) -> list[str]:
        p = travel.start_of(self.trial, x)
        return sorted(those, key=lambda s: (dist(p, self.pos[s]), s))

    def scary(self, site: str) -> bool:
        return bool(self.level.get("timid")) and any(dist(self.pos[site], self.pos[d]) <= self.roles["keep_away"] for d in set(self.enemies) | self.theirs)

    def unknown(self) -> list[str]:
        return [s for s in self.pos if s not in self.known and s not in self.claimed and not self.scary(s)]

    def split(self) -> None:
        """Explorers go alone. Large bodies of carriers are cut up, each with an armed escort while there is one to spare."""
        lone, group = self.roles["explorer"], self.roles["group"]
        for x in self.mine():
            if not self.free(x) or x.total() <= 1:
                continue
            for _ in range(x.count(lone) if x.total() > x.count(lone) else x.count(lone) - 1):
                self.reorganize({"do": "split", "group": x.id, "units": {lone: 1}, "new_id": self.new_id()})
            while self.carried(x) > group:
                ships = max(1, group * sum(x.count(t) for t in self.plain + self.able) // self.carried(x))
                t = next((t for t in self.able if x.count(t) >= ships), self.plain[0])
                units = {t: min(ships, x.count(t))}
                guard = next((w for w in self.roles["value"] if x.count(w) > 1 and w not in self.ctx.tagged(boats.FIXED)), None)
                if guard:
                    units[guard] = 1
                if not self.reorganize({"do": "split", "group": x.id, "units": units, "new_id": self.new_id()}):
                    break

    def gather(self) -> None:
        """All armed groups at one site become one (not those of a player that only guards)."""
        if self.level["attack"] is None:
            return
        at: dict[str, list[str]] = {}
        for x in self.mine():
            if x.site and self.armed(x) and self.free(x) and not boats.stuck(self.ctx, x.units):
                at.setdefault(x.site, []).append(x.id)
        for site, ids in sorted(at.items()):
            self._embark(site, ids)
            if len(ids) > 1:
                self.reorganize({"do": "merge", "groups": sorted(ids), "new_id": self.new_id()})

    def _embark(self, site: str, ids: list[str]) -> None:
        """Boats waiting there go aboard, as far as there is room: they join the groups to be merged."""
        c, all_ = self.trial, self.trial.game.groups
        takes = set(boats.data(c).get("takes", []))
        room = sum(boats.room(c, all_[i].units) - sum(boats.fixed(c, all_[i].units).values()) for i in ids)
        for x in self.mine() if room > 0 else ():
            if x.site == site and x.id not in ids and self.free(x) and room > 0 and set(x.units) <= takes:
                n = x.total()
                if n > room:
                    new = self.new_id()
                    if not self.reorganize({"do": "split", "group": x.id, "units": {next(iter(x.units)): room}, "new_id": new}):
                        continue
                    n, x = room, all_[new]
                ids.append(x.id)
                room -= n

    def settle(self, x) -> None:
        special, n = any(x.count(t) for t in self.able), self.carried(x)
        if x.site:
            spots = sorted(self.room(x.site, special), key=lambda r: -r[1])
            if spots and self.good(x.site, special):
                land, lots = min(n, spots[0][1]), self.ctx.pack.blocks["land"].get("lots", 1)
                if land < n:
                    land = max(lots, land - land % lots) if n >= lots else n
                self.orders.append({"do": "land", "group": x.id, "count": land, "part": spots[0][0].index})
                self.claimed.add(x.site)
                return
        here = travel.start_of(self.trial, x)
        known = [s for s in self.known if s not in self.claimed and self.good(s, special) and not self.scary(s)]
        known.sort(key=lambda s: (-self.worth(s, special) / (1 + dist(here, self.pos[s])), s))
        if any(self.go(x, s) for s in known):
            return
        for s in self.near(x, self.unknown()):             # nothing known: go and look, and land if it is any good
            if self.go(x, s):
                if self.there_now(x, s):
                    self.orders.append({"do": "land", "group": x.id, "count": n, "want": self.roles["wants"][special]})
                return

    # -- bioweapons ---------------------------------------------------------------------------------------------------
    def _house_rules(self) -> dict:
        """The standing orders it wants: when to leave a battle and, with bioweapons, whom to let land."""
        want = {"withdraw": dict(self.level["withdraw"])}
        if trade.data(self.ctx):
            want["prizes"] = "capture"
        if prizes.data(self.ctx):
            want["flee"] = "scatter"
        if foresight.knows_how(self.ctx, self.sid, "signals"):
            want["signals"] = "stronger"                   # (weaker would only invite them)
        if plagues.data(self.ctx):
            ill, v = any(p.flags.get("sick") for p in self.g.settled(self.sid)), self.level.get("visitors", "once ill")
            want["quarantine"] = True
            if v != "once ill" or ill:
                want["visitors"] = "forbid" if v == "once ill" else v
        return want

    def deliver(self, groups: list) -> set[str]:
        """An explorer goes with each plague, and releases it where it arrives. Where explorers were turned away lately, a small armed group
        goes. Returns the groups that are busy with it."""
        busy, taken, marks = set(), set(), self.g.marks.get("plagues")
        if not marks or not self.level.get("plagues"):
            return busy
        lone = [x for x in groups if self.free(x) and x.units == {self.roles["explorer"]: 1}]
        armed = [x for x in groups if self.free(x) and self.armed(x) and x.total() <= 4 and x.site not in self.held]
        shut = {s for s, n in marks["turned"].get(self.sid, {}).items() if self.g.round - n < 12}
        for c in marks["hands"].get(self.sid, []):
            aims = [p for s in sorted(self.theirs) for p in self.g.parts(s) if p.owner in self.g.seat(self.sid).met and p.owner != self.sid and p.id not in taken
                    and plagues.species(self.ctx, p.owner) == c["against"]]
            ways = []
            for x in lone + armed:
                for p in aims:
                    if (x in armed) != (p.parent in shut):
                        continue
                    way = [] if x.site == p.parent else self.route(x, p.parent)
                    if way is not None:
                        n = len(travel.stops(self.trial, x, way)) if way else 0
                        ways.append((n - p.attrs.get("capacity", 0) / 15, n, x.id, p.id, x, p))                    # a big place is worth a detour
            if not ways:
                self.need_explorer |= bool(aims) and not lone
                continue
            _, n, _, _, x, p = min(ways, key=lambda w: w[:4])
            if n:
                self.orders.append({"do": "move", "group": x.id, "to": p.parent})
            if n <= 1:
                self.orders.append({"do": "release", "site": p.parent, "part": p.index, "plague": c["id"]})
            busy.add(x.id), taken.add(p.id)
            lone, armed = [y for y in lone if y is not x], [y for y in armed if y is not x]
        return busy

    def _weapon(self, so_far) -> str | None:
        """What it pays for next to get a plague."""
        if not self.level.get("plagues") or not plagues.data(self.ctx) or self.g.round < 6 or self.ctx.rounds - self.g.round < 6:
            return None
        mods, marks = so_far.game.seat(self.sid).mods, self.g.marks["plagues"]
        met, mine = plagues.met(self.ctx, self.sid), plagues.species(self.ctx, self.sid)
        if not set(met) - {mine}:                          # it makes none against its own kind
            return None
        up = next((m for m in ("sanitation", "xenobiology", *self.level.get("plague_research", [])) if m not in mods), None)
        if up:
            return up
        seen = {p.owner for s in self.theirs for p in self.g.parts(s)}
        known = {sp: sum(p.owner in who for s in self.theirs for p in self.g.parts(s)) for sp, who in met.items() if set(who) & seen and sp != mine}
        if known and len(marks["hands"].get(self.sid, [])) < 2:
            sp = max(sorted(known), key=known.get)
            m = next(m for m, it in produce.rules(self.ctx)["upgrades"].items() if it.get("against") == sp)
            return None if m in mods else m
        return next((m for m in plagues.data(self.ctx)["ladder"] if m not in mods), None)

    def hide(self) -> None:
        """Explorers are cloaked on their way to others and with them, and only there: elsewhere being seen is what counts."""
        to = {a["group"]: a["to"] for a in self.orders if a["do"] == "move"}
        for x in self.mine():
            if x.id in self.g.groups and cloak.able(self.ctx, x) and x.total() == x.count(self.roles["explorer"]):
                want = "on" if to.get(x.id, x.goal or x.site) in self.theirs else "off"
                if (x.standing.get("cloak") or "off") != want:
                    self.orders.append({"do": "standing", "group": x.id, "cloak": want})

    def explore(self, x) -> None:
        if not any(self.go(x, s) for s in self.near(x, self.unknown())):      # everything is known: keep an eye on the enemy
            any(self.go(x, s) for s in self.near(x, [s for s in self.theirs if s not in self.claimed]))

    def fight(self, x) -> None:
        if x.site in self.own and boats.room(self.ctx, x.units) > 3 * sum(boats.fixed(self.ctx, x.units).values()):
            return                                         # it waits until there are boats for it
        if self.wounds(x) >= self.roles.get("mend", 2) and x.site not in self.own and any(self.go(x, s) for s in self.near(x, self.own - set(self.enemies))):
            return                                         # home for repairs
        if x.site in self.held and not self._garrison(x):  # leaving would give it back
            return
        mine, need = self.value(x), self.level["attack"]
        safe = lambda s: sum(self.value(y) for y in self.trial.game.groups_of(self.sid) if y.site == s and y.id != x.id) >= self.coming[s]                         # noqa: E731
        soon = {s for s, n in self.coming.items() if s in self.own and 0 < n <= mine and not safe(s)}
        if x.site in soon:
            return
        threatened = [s for s in self.own if s in self.enemies and not (self.level.get("timid") and self.enemies[s] >= mine)]
        if any(self.go(x, s) for s in self.near(x, [*threatened, *(s for s in soon - self.claimed if s not in threatened)])) or (x.site in self.own and x.site in self.enemies):
            return
        guarded = {y.site for y in self.trial.game.groups_of(self.sid) if y.id != x.id and y.site and self.armed(y)}
        home = capital.of(self.ctx, self.sid) or {}
        if "site" in home and home["site"] not in guarded and home["site"] not in self.claimed:
            if x.site == home["site"]:
                self.claimed.add(x.site)
                return
            if self.go(x, home["site"]):
                return
        if need is not None and mine >= need:
            seats = [c["site"] for s, c in self.g.marks.get("capitals", {}).items() if s != self.sid and "fallen" not in c and (c["site"] in self.theirs or c["site"] not in self.known)]
            if any(self.enemies.get(s, 0) * self.withdraw_ratio < mine and self.go(x, s) for s in self.near(x, seats)):
                return
            if any(self.enemies.get(s, 0) * self.withdraw_ratio + self.walls(s) < mine and self.go(x, s) for s in self.near(x, self.theirs)):
                return
        if x.site in self.own and x.site not in guarded and not self.level.get("mass"):
            return
        if need is not None and self.level.get("mass") and self.own and self.theirs:
            front = min(sorted(self.own), key=lambda s: min(dist(self.pos[s], self.pos[t]) for t in self.theirs))
            if self.go(x, front):
                return
        if any(self.go(x, s) for s in self.near(x, [s for s in self.own if s not in guarded and s not in self.claimed])):
            return
        if x.pos is None:                                  # still off the map: come in
            any(self.go(x, s) for s in self.near(x, self.pos))

    def _garrison(self, x) -> bool:
        """Carriers leave a few of their boats at a site it holds, and can go on."""
        if x.site in self.enemies or not self.level.get("garrison") or boats.room(self.ctx, x.units) == 0:
            return False
        if any(y.id != x.id and y.site == x.site and self.armed(y) and self.value(y) for y in self.trial.game.groups_of(self.sid)):
            return True
        aboard = boats.fixed(self.ctx, x.units)
        t = max(aboard, key=aboard.get, default=None)
        return t is not None and aboard[t] > 2 * self.level["garrison"] and self.reorganize({"do": "split", "group": x.id, "units": {t: self.level["garrison"]}, "new_id": self.new_id()})

    def raze(self) -> None:
        """Enemies have come to take a held site back: leave them little."""
        acts = self.ctx.pack.blocks["raid"]["actions"]
        for s in self.g.top_sites():
            for p in self.g.parts(s):
                if p.owner and p.holder == self.sid and s.id in self.enemies:
                    for name in self.level.get("raze", []):
                        n, rate = p.store(acts[name]["store"]), acts[name].get("rate")
                        if rate:
                            n = min(n, sum(self.ctx.pack.units[t].get(rate, 0) * k for x in self.g.groups_at(s.id) if x.owner == self.sid for t, k in x.units.items()))
                        if n > 0:
                            self.orders.append({"do": name, "site": s.id, "part": p.index, "count": n})

    def win_over(self) -> None:
        want = self.level.get("win_over")
        if not want or not foresight.can(self.ctx, self.sid, "win_with") or self.ctx.rounds - self.g.round < want["rounds"]:
            return
        for s in sorted(self.held - set(self.enemies)):
            for p in self.g.parts(s):
                if p.owner and p.holder == self.sid and foresight.winning(self.ctx, p) is None and p.store(self.ctx.pack.blocks["upkeep"]["people"]) >= want["people"]:
                    self.orders.append({"do": "win_over", "site": s, "part": p.index})

    def haunt(self) -> None:
        """Every illusion of a fleet goes where others live, each to another place, and stays at home while there is none it can reach."""
        gone: set[str] = set()
        for x in sorted((x for x in self.trial.game.groups_of(self.sid) if illusions.is_one(x) and self.free(x)), key=lambda x: x.id):
            for s in self.near(x, self.theirs - set(self.enemies) - gone):
                if s != x.site and self.route(x, s) is not None:
                    self.orders.append({"do": "move", "group": x.id, "to": s})
                    gone.add(s)
                    break

    def _ghosts(self, p, income: int, so_far) -> list[dict]:
        want, it = self.level.get("illusions"), illusions.offer(so_far, self.sid, so_far.game.sites[p.id])
        if not want or not it or "deception" in self.ignores or it["left"] <= self.conjured * (not produce.rules(self.ctx).get("pooled")) or income < want["income"] or not self.theirs or self.ctx.rounds - self.g.round < want["rounds"]:
            return []
        best = max(it["units"], key=lambda t: self.roles["value"].get(t, 0))
        return [{"unit": best, "count": it["most"] // 2}] if best in self.roles["value"] else []

    def _mask(self, p, income: int) -> str:
        """Where others are near, a site without a shield looks empty: then nobody attacks it."""
        want = self.level.get("mask")
        worth = want and "deception" not in self.ignores and income >= want["income"] and not p.store("shield") and any(dist(self.pos[p.parent], self.pos[s]) <= want["near"] for s in self.theirs | set(self.enemies))
        kinds = foresight.mask_offer(self.ctx, self.sid, p)["kinds"]
        return next((k for k in ("uninhabited", "strong") if k in kinds), "none") if worth else "none"

    # -- what sites make ---------------------------------------------------------------------------------------------
    def production(self) -> dict | None:
        rows = produce.mine(self.ctx, self.sid, due=True)
        if not rows:
            return None
        self.places_left = any(self.good(s, False) for s in self.known) or len(self.known) < len(self.pos)
        if self.level.get("room_first"):
            special = bool(self.able) and self.ctx.value("produce.send_unit", produce.rules(self.ctx)["send_unit"], self.sid) in self.able
            self.spare = sum(n for s in self.known if self.good(s, special) and not self.scary(s) for _, n in self.room(s, special)) - sum(self.carried(x) for x in self.g.groups_of(self.sid))
        done, had, out = Context(self.ctx.pack, self.g.copy(), self.ctx.step), set(self.g.seat(self.sid).mods), []
        for p in rows:                                     # each is planned on what is so now, and checked after those before it
            for e in self._plans(p, done if produce.rules(self.ctx).get("pooled") else self.ctx):
                t = Context(done.pack, done.game.copy(), done.step)
                if not produce.produce(t, self.sid, t.game.sites[p.id], e, had):
                    done = t
                    break
            out.append({"site": p.parent, "part": p.index, **e})
        return {"do": "produce", "sites": out}

    def _plans(self, p, so_far):
        """What to do with one site's income: the plan, then simpler ones in case that is refused. `so_far`: what is paid for upgrades by now."""
        ctx, sid, level, r = self.ctx, self.sid, self.level, produce.rules(self.ctx)
        g, seat, items = self.g, self.g.seat(sid), r["upgrades"]
        grown = produce.growth(ctx, p)
        people = p.store(r["people"]) + grown
        income = produce.income_of(ctx, p, people)
        mods = so_far.game.seat(sid).mods
        needs = {m: (produce.price_for(so_far, sid, m), produce.paid(so_far, sid, p, m)) for m in items if m not in mods and produce.is_open(so_far, sid, m)}
        plague = self._weapon(so_far)
        plague = plague if plague in needs else None
        first = max(0, needs[plague][0] - needs[plague][1]) if plague else 0
        needs = {m: n for m, n in needs.items() if m != plague and items[m]["track"] not in ("bioweapons", "projects", *self.ignores) and self._useful(m)
                 and ctx.rounds - g.round >= self.roles.get("worth_it", {}).get(m, 0)}
        up = next((m for m in level["upgrades"] if m in needs), None) or min(needs, key=lambda m: (needs[m][0], m), default=None)
        need = needs[up][0] - needs[up][1] if up else 0
        e, left, most = {}, income, sites.capacity(ctx, p, "capacity")
        besieged = p.holder is None and any(x.id != sid and sites.armed_at(ctx, p.parent, x.id) for x in g.seats)
        units, lone = {}, self.roles["explorer"]
        if offer := foresight.mask_offer(ctx, sid, p):
            e["mask"] = self._mask(p, income)
            left -= offer["cost"] * (e["mask"] != "none")
        if ghosts := self._ghosts(p, income, so_far):
            e["illusions"] = ghosts
            self.conjured += 1
            left -= illusions.data(ctx)["cost"]
        if self.need_explorer and not besieged and left >= ctx.pack.units[lone]["cost"]:                    # a plague is waiting for one
            units[lone], self.need_explorer = 1, False
            left -= ctx.pack.units[lone]["cost"]
        ship = "survey_ship"
        if ship in r["units"] and self.level.get("survey") and "wormholes" not in self.ignores and not besieged and not self.surveying and g.round >= self.level["survey"]["from"] \
                and ctx.rounds - g.round > 15 and income >= self.level["survey"]["income"] and left >= ctx.pack.units[ship]["cost"]:
            units[ship], self.surveying = 1, True
            left -= ctx.pack.units[ship]["cost"]
        send = self.roles["send"]
        if p.holder is None and self.places_left and g.round <= ctx.rounds - send["stop"] and people > send["over"] * most and most >= send["least_room"]:
            with_bonus = lambda n: n + produce.extra(r, n, grown)          # noqa: E731
            n = people - min(int(send["keep"] * most), int(send.get("leave", 1) * people))
            hold = holds.size(so_far, sid)
            fare = lambda n: -(-with_bonus(n) // hold)                     # noqa: E731
            while n > 0 and with_bonus(n) > left * send.get("share", 0.5) // 1:            # (cheaper ships are no reason to send away more)
                n -= 1
            if self.level.get("room_first"):
                n = min(n, max(0, self.spare))
            n -= n % r.get("lots", 1)
            if n >= send["least"]:
                e["send"] = n
                if self.level.get("room_first"):
                    self.spare -= with_bonus(n)
                left -= fare(n)
        if p.holder is None and (fall := produce.collapse(ctx, p)) and people - e.get("send", 0) >= fall["at"]:                  # as many leave as must, or as can be paid for
            hold, lot = holds.size(so_far, sid), r.get("lots", 1)
            fare = lambda n: -(-(n + produce.extra(r, n, grown)) // hold)  # noqa: E731
            left += fare(e.get("send", 0))
            n = -(-(people - fall["at"] + 1) // lot) * lot
            while n > 0 and fare(n) > left:
                n -= lot
            if n > 0:
                e["send"] = n
                left -= fare(n)
        buy, left = self._works(p, income, left, besieged)
        e |= {k: v for k, v in buy.items() if k != "units"}
        doors, left = self._doors(p, income, left, people)
        for t, n in buy.get("units", {}).items():
            units[t] = units.get(t, 0) + n
        cap = produce.pay_cap(r, people)
        first = min(first, int(income * max(0.6, level["research"])), left, first if cap is None else cap)          # (they are cheap)
        need = need if cap is None else min(need, cap - first)
        pay = min(need, max(0, int(income * level["research"]) - first), max(0, left - first))
        left -= pay + first
        install = dict(doors)
        for t, share in level["spend"].items():
            it = r["install"][t]
            late = g.round > ctx.rounds - level.get("stop", {}).get(t, 0)                # it would not pay for itself any more
            if p.holder is not None or late or it.get("requires") not in (None, *seat.mods):
                continue
            cost = ctx.value(f"install.{t}.cost", it["cost"], sid)
            n = min(int(income * share), left) // cost
            if "per_person" in it:
                per = ctx.value(f"install.{t}.per_person", it["per_person"], sid)
                n = n if per is None else min(n, max(0, per * people - p.store(it["store"])))
            if n > 0:
                install[t] = n
                left -= n * cost
        if install:
            e["install"] = install
        want, d = self.level.get("buoys"), buoys.data(ctx)
        if want and buoys.offer(ctx, sid, p) and "buoys" not in self.ignores and ctx.rounds - g.round > want["rounds"]:
            kind = buoys.kinds(ctx, sid)[0]
            waiting = sum(sum(q.flags.get(buoys.STORE, {}).values()) for q in g.sites.values() if (q.holder or q.owner) == sid)
            pay = min(max(1, int(income * want["share"])), left)
            n = min(pay * d["per"] // buoys.size(ctx, kind), want["store"] - waiting - self.bought)
            if n > 0:
                e["buoys"] = {kind: n}
                self.bought += n
                left -= buoys.price(ctx, e["buoys"])
        want = self.level.get("watch")
        if want and resistance.quiet(ctx, sid, p) and (n := min(left, int(income * want["share"]))) > 0:
            e["watch"] = n
            left -= n
        usable = set(seat.mods) | (set(g.seat(p.owner).mods) if p.holder == sid else set())
        want, d = self.level.get("habitats"), habitat.data(ctx)
        if want and d and "harvesting" not in self.ignores and not besieged and p.holder is None and ctx.pack.units[d["unit"]]["requires"] in mods and ctx.rounds - g.round > want["rounds"] \
                and people >= want["full"] * most and habitat.at(ctx, p.parent) is None and left >= ctx.pack.units[d["unit"]]["cost"] and not any(x.count(d["unit"]) for x in g.groups_of(sid)):
            units[d["unit"]] = 1
            left -= ctx.pack.units[d["unit"]]["cost"]
        if not besieged:
            left = self._boats(p, income, left, usable, units)
        for t in [] if besieged else level["units"]:
            u = ctx.pack.units[t]
            if u.get("requires") in (None, *usable) and left >= u["cost"]:
                n = left // u["cost"]
                units[t] = units.get(t, 0) + n
                left -= n * u["cost"]
        if units:
            e["units"] = units
            left += sum(n * ctx.pack.units[t]["cost"] - produce.unit_price(ctx.pack, t, n) for t, n in units.items())                      # what pairs save
        pay = min(need, pay + max(0, left))                # nothing is wasted
        if pay > 0 or first > 0:
            e["pay"] = ({plague: first} if first > 0 else {}) | ({up: pay} if pay > 0 else {})
            if "against" in items.get(plague, {}) and first > 0 and plagues.data(ctx)["late"] in seat.mods:
                e["delays"] = {plague: 4 if ctx.rounds - g.round > 10 else 2}
        return [e, {"pay": {up: min(income, need)}} if up else {}, {}]

    # -- terraforming and trade ---------------------------------------------------------------------------------------
    def _boats(self, p, income: int, left: int, usable: set, units: dict) -> int:
        """Guards for a site that others are near, and carriers with what they can hold. Returns what is left."""
        ctx, U, value = self.ctx, self.ctx.pack.units, self.roles["value"]
        can = [t for t in produce.rules(ctx)["units"] if U[t].get("requires") in (None, *usable)]
        fixed = [t for t in can if t in ctx.tagged(boats.FIXED)]
        here = [x for x in self.g.groups_at(p.parent) if x.owner == self.sid and not illusions.is_one(x)]
        want = self.level.get("guards")
        if want and fixed and p.holder is None and any(dist(self.pos[p.parent], self.pos[s]) <= want["near"] for s in {*self.enemies, *self.theirs}):
            have = sum(value[t] * n for x in here for t, n in boats.fixed(ctx, x.units).items())
            t = max(fixed, key=lambda t: value[t])
            n = max(min(int(income * want["share"]), left) // U[t]["cost"], int(left >= U[t]["cost"] and income >= 3 * U[t]["cost"]))
            n = min(n, -(-max(0, want["value"] - have) // value[t]))
            if n > 0:
                units[t] = units.get(t, 0) + n
                left -= n * U[t]["cost"]
        holds, want = boats.data(ctx).get("holds", {}), self.level.get("carriers")
        load = next((t for t in boats.data(ctx).get("takes", []) if t in can), None)
        if want and load and "carriers" not in self.ignores and ctx.rounds - self.g.round > want["stop"]:
            waiting = sum(x.count(load) for x in here if not boats.room(ctx, x.units)) - sum(boats.room(ctx, x.units) - x.count(load) for x in here if boats.room(ctx, x.units))
            budget = min(left, int(income * want["share"]))
            hulls = [t for t in can if t in holds and U[t]["cost"] <= budget]
            if waiting >= want["fill"] and hulls:          # the smallest that takes them all, or else the biggest
                t = min(hulls, key=lambda t: (holds[t] < waiting, holds[t] if holds[t] >= waiting else -holds[t]))
                units[t] = units.get(t, 0) + 1
                left, budget, waiting = left - U[t]["cost"], budget - U[t]["cost"], waiting - holds[t]
            most = max((holds[t] for t in can if t in holds), default=0) if income >= want["income"] or waiting > 0 else 0
            n = min(max(0, most - waiting if waiting > 0 else max(-waiting, most)), budget // U[load]["cost"])
            if n > 0:
                units[load] = units.get(load, 0) + n
                left -= n * U[load]["cost"]
        return left

    def _useful(self, m: str) -> bool:
        """Farming and terraforming are for places it has: is there one this would do something for?"""
        if m == "orbital_habitats":
            want = self.level.get("habitats")
            return bool(want) and self.ctx.rounds - self.g.round > want["rounds"] + 8
        if m == "solar_collectors":
            return bool(self.level.get("swarm")) and any(harvest.rate(self.ctx, s) >= self.level["swarm"]["hot"] for s in self.own) and self.ctx.rounds - self.g.round > 24
        if produce.rules(self.ctx)["upgrades"][m]["track"] == "carriers":
            return bool(self.level.get("carriers"))
        kind = m.removesuffix("_farming").removesuffix("_terraforming")
        if kind == m:
            return True
        ours = [p for p in self.g.settled(self.sid) if p.holder is None and p.attrs["type"] == kind]
        if m.endswith("_farming"):                         # (it takes a while until they are full)
            people = self.ctx.pack.blocks["upkeep"]["people"]
            ours = [p for p in ours if produce.rules(self.ctx).get("farms") or p.store(people) >= 0.6 * sites.capacity(self.ctx, p, "capacity")]
        if m.endswith("_farming") and self.level.get("farm_any"):
            ours = [p for p in self.g.settled(self.sid) if p.holder is None and p.attrs["type"] == kind]
        return bool(ours) and self.ctx.rounds - self.g.round > 12

    def _works(self, p, income: int, left: int, besieged: bool) -> tuple[dict, int]:
        """What one site pays for terraforming and for traders. Returns ({terraform, units}, what is left)."""
        ctx, out, more = self.ctx, {}, self.ctx.rounds - self.g.round
        want, it = self.level.get("terraform"), terraform.job(ctx, self.sid, p) if terraform.data(ctx) else None
        if want and it and "terraforming" not in self.ignores:
            put = terraform.put_in(p)
            done = p.flags.get("works", {}).get("done", 0)
            n = min(it["most"] - put, left, max(int(income * want["share"]), it["least"] - put))
            if n > 0 and put + n >= it["least"] and (it["work"] - done) / (put + n) <= more - 1:
                if not put or n >= 5:
                    out["terraform"] = n
                    left -= n
        want, it = self.level.get("swarm"), harvest.offer(ctx, self.sid, p)
        if want and it and "harvesting" not in self.ignores and left:
            n = min(it["most"], left, max(5, int(income * want["share"])))
            f = produce.rules(ctx)["install"]["factory"]   # factories first, where they bring more for the same
            per, open_ = ctx.value("install.factory.per_person", f["per_person"], self.sid), f["requires"] in ctx.game.seat(self.sid).mods
            times = 2 if p.attrs.get("rich") else 1
            better = open_ and times / ctx.value("install.factory.cost", f["cost"], self.sid) > it["earns"] / it["cost"] and (per is None or p.store(f["store"]) < per * p.store("population"))
            wait = -(-(it["cost"] - it["put"] % it["cost"]) // n)
            if (not better or it["earns"] >= want["hot"]) and it["earns"] * (more // 4 - wait) >= want["pays"] * it["cost"]:
                out["swarm"] = n
                left -= n
        want, d = self.level.get("trade"), trade.data(ctx)
        if want and d and "trade" not in self.ignores and not besieged and p.holder is None:
            spend = int(income * want["share"])
            best = max(((self._route_worth(p.parent, s, size) - ctx.pack.units[t]["cost"] / min(want["within"], more * 0.6), t, s) for t, size in d["units"].items()
                        if ctx.pack.units[t]["cost"] <= min(left, spend) for s in self._partners(p.parent)), default=(0, None, None))
            if best[0] > 0:
                out["units"] = {best[1]: 1}
                left -= ctx.pack.units[best[1]]["cost"]
                self._take(p.parent, best[2], d["units"][best[1]])
        return out, left

    def lay(self) -> None:
        """Groups on their way leave buoys around its sites, where none is near."""
        want = self.level.get("buoys")
        if not want or not buoys.data(self.ctx) or "buoys" in self.ignores:
            return
        out = [(b["pos"], b["range"]) for b in buoys.of(self.ctx, self.sid)]
        ours = [self.pos[s] for s in self.own]
        for a in [a for a in self.orders if a["do"] == "move" and a.get("to")]:
            x = self.trial.game.groups.get(a["group"])
            have = buoys.carried(self.ctx, x) if x else {}
            way = self.route(x, a["to"]) if have and x.pos is not None and ours else None
            if way is None:
                continue
            flown = travel.leg(self.ctx, travel.start_of(self.trial, x), way, travel.speed(self.trial, x)).points
            kind, n = max(have, key=lambda k: (buoys.size(self.ctx, k), k)), sum(have.values())
            r = buoys.parts_of(kind)[0]
            for share in (100, 75, 50, 25):
                p = geometry.point_along(flown, geometry.path_length(flown) * share / 100)[0]
                if n and all(dist(p, q) >= 0.9 * (r + s) for q, s in out) and 0.5 < min(dist(p, q) for q in ours) <= want["reach"]:
                    self.orders.append({"do": "lay", "group": x.id, "share": share})
                    out.append((p, r))
                    n -= 1

    def _doors(self, p, income: int, left: int, people: int) -> tuple[dict, int]:
        """Gates, some way apart from each other, and gravity wells where enemies are near. Returns ({item: count}, what is left)."""
        ctx, out, mods, more = self.ctx, {}, self.g.seat(self.sid).mods, self.ctx.rounds - self.g.round
        want, d = self.level.get("gates"), passages.data(ctx)
        if p.holder is not None:
            return out, left
        items = produce.rules(ctx)["install"]
        if want and d and "gates" not in self.ignores and "jump_gate" in items and items["jump_gate"]["requires"] in mods and more >= want["rounds"]:
            if self.gate_sites is None:
                self.gate_sites = {q.parent for q in self.g.settled(self.sid) if q.store(d["store"])} | {s for s, k in passages.gates(ctx, self.sid).items() if k == "old"}
            have, cost = p.store(d["store"]), items["jump_gate"]["cost"]
            new = len(self.gate_sites) < want["most"] and all(dist(self.pos[p.parent], self.pos[s]) >= want["apart"] for s in self.gate_sites)
            if (0 < have < d["parts"] or not have and new and income >= want["income"]) and left >= cost:
                out["jump_gate"] = min(d["parts"] - have, left // cost)
                left -= out["jump_gate"] * cost
                self.gate_sites.add(p.parent)
        want, d = self.level.get("wells"), interdict.data(ctx)
        if want and d and "interdiction" not in self.ignores and items["gravity_well"]["requires"] in mods and more >= want["rounds"] and not p.store(d["store"]) \
                and people >= 10 and left >= items["gravity_well"]["cost"] and any(dist(self.pos[p.parent], self.pos[s]) <= want["near"] for s in self.theirs):
            out["gravity_well"] = 1
            left -= items["gravity_well"]["cost"]
        return out, left

    def _partners(self, site: str) -> list[str]:
        d = trade.data(self.ctx)
        abroad = [s for s in sorted(self.theirs - self.own) if trade.places(self.ctx, self.sid, s) and (d.get("safe") or s not in self.enemies)] if d.get("abroad") else []
        return [s for s in [*(s for s in sorted(self.own) if s not in self.enemies), *abroad] if s != site and dist(self.pos[s], self.pos[site]) <= 12]

    def _markets(self, site: str) -> list:
        """The markets there; of others' it can only guess how many people they have."""
        out = []
        for p in trade.places(self.ctx, self.sid, site):
            if self.sid not in (p.owner, p.holder):
                p = copy.copy(p)
                p.stores = {trade.data(self.ctx)["people"]: int(0.4 * p.attrs["capacity"])}
            out.append(p)
        return out

    def _take(self, a: str, b: str, size: int) -> None:
        for way in ((a, b), (b, a)):
            self.busy_routes[way] = self.busy_routes.get(way, 0) + size

    def _route_worth(self, a: str, b: str, size: int) -> float:
        """What a trader for `size` brings each round between two sites, with those that go there already."""
        ctx, d = self.ctx, trade.data(self.ctx)
        way = dist(self.pos[a], self.pos[b])
        rounds = max(1, -(-way // travel.paced(ctx, ctx.value("group.speed", travel.rules(ctx)["speed"], self.sid), next(iter(d["units"])))))
        trips, total = d["every"] / (2 * rounds), 0.0
        for x, y in ((a, b), (b, a)):
            here, there = self._markets(x), self._markets(y)
            room, taken = size, self.busy_routes.get((x, y), 0)
            for each, kind in sorted(((max([trade.expected(ctx, d, self.sid, k, q, way) for q in there] or [0]), k) for k in d["goods"]), reverse=True):
                if not each:
                    continue
                n = min(sum(trade.makes(ctx, d, kind, q) for q in here), sum(q.store(d["people"]) // d["takes"] for q in there if trade.price(ctx, d, kind, q, way))) / max(trips, 1)
                used = min(n, taken)
                taken -= used
                n = min(room, n - used)
                total += n * each
                room -= n
        return total / (2 * rounds)

    def trade(self, groups: list) -> set[str]:
        """Every trader has a route: the best there is for it now. Returns the groups that are traders."""
        d, out = trade.data(self.ctx), set()
        if not d:
            return out
        fresh = []
        for x in (x for x in groups if trade.is_trader(self.ctx, x)):
            out.add(x.id)
            t = x.flags.get("trade")
            if t and all(s in self.own or s in self.theirs and trade.places(self.ctx, self.sid, s) for s in t["stops"]):
                self._take(*t["stops"], trade.hold(self.ctx, x))
            elif x.site:
                fresh.append(x)
        for x in fresh:
            size = trade.hold(self.ctx, x)
            pairs = [(self._route_worth(a, b, size) / (1 + 0.1 * min(dist(self.pos[x.site], self.pos[a]), dist(self.pos[x.site], self.pos[b]))), a, b)
                     for a in sorted(self.own) for b in self._partners(a) if (a < b or b not in self.own) and a not in self.enemies]
            for worth, a, b in sorted(pairs, reverse=True)[:5]:
                near = a if dist(self.pos[x.site], self.pos[a]) <= dist(self.pos[x.site], self.pos[b]) else b
                if worth > 0 and (x.site == near or self.route(x, near) is not None):
                    self.orders.append({"do": "trade", "group": x.id, "stops": [near, b if near == a else a]})
                    self._take(a, b, size)
                    break
        return out

    # -- all of it ------------------------------------------------------------------------------------------------------
    def answer(self) -> list[dict]:
        have = self.g.seat(self.sid).standing
        if new := {k: v for k, v in self._house_rules().items() if have.get(k) != v}:
            self.orders.append({"do": "standing", **new})
        self.split()
        self.gather()
        all_mine = self.mine()
        busy = self.deliver(all_mine) | self.trade(all_mine)
        all_mine = [x for x in all_mine if x.id not in busy]
        for x in all_mine:                                 # settlers first: they pick their places before anyone else
            if self.free(x) and self.carried(x):
                self.settle(x)
        for x in all_mine:
            if habitat.data(self.ctx) and x.count(habitat.data(self.ctx)["unit"]) and self.free(x):
                free = [s for s in self.near(x, self.own - set(self.enemies)) if habitat.at(self.ctx, s) is None and s not in self.claimed]
                if free and free[0] == x.site:
                    self.orders.append({"do": "unfold", "group": x.id})
                    self.claimed.add(x.site)
                else:
                    any(self.go(x, s) for s in free)
        for x in all_mine:
            if self.free(x) and x.total() == x.count(self.roles["explorer"]):
                self.explore(x)
            elif self.free(x) and self.surveys(x) and not self.peek(x) and not (x.site and self.g.round % 2):       # (otherwise it looks for more)
                stars = sorted(self.pos, key=lambda s: ((sum(map(ord, s + x.id)) + self.g.round) % 7, s))
                any(self.go(x, s) for s in stars if s != x.site and s not in self.enemies and dist(self.pos[s], travel.start_of(self.trial, x)) <= 8)
        for x in all_mine:
            if self.free(x) and self.armed(x) and self.value(x) and not boats.stuck(self.ctx, x.units):
                self.fight(x)
        if cloak.data(self.ctx):
            self.hide()
        self.haunt()
        self.lay()
        self.raze()
        self.win_over()
        out, made = self._allowed(self.orders), self.production()
        return out + ([made] if made else [])

    def _allowed(self, orders: list[dict]) -> list[dict]:
        """Without what would be refused. That should not happen, but an order must never hold up a game."""
        for _ in range(5):
            t = Context(self.ctx.pack, self.g.copy(), self.ctx.step)
            bad = {i for i, _ in travel.apply_orders(t, self.sid, orders) + habitat.check_orders(t, self.sid, orders) + sites.check_orders(t, self.sid, orders) + foresight.check_orders(t, self.sid, orders) + buoys.check_orders(t, self.sid, orders) + plagues.check_orders(t, self.sid, orders) + trade.check_orders(t, self.sid, orders)}
            if not bad:
                return orders
            orders = [a for i, a in enumerate(orders) if i not in bad]
        return []
