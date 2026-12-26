"""A computer player for games of exploring, settling and producing. It is given only what its seat may know (fog.known_game),
and answers requests like anyone else. The same position always gives the same orders.

Settings: roles {value {unit: fighting value}, explorer, group (carriers that travel together), rank {kind of part: worth},
rich (attribute, factor), good (worth a site must have to go there), wants [plain, special], keep_away,
roomy (how much more than usual a part holds for this seat, factor), send (when a site sends settlers)} and for each level:
  opening           what it buys before the first round
  attack            fighting value needed to attack a known enemy site (null: never)
  withdraw          its standing order for leaving a battle
  research, spend   shares of a site's income: research, then {item to install: share}; the rest buys units
  upgrades, units   what it pays for and builds, best first
  raze              what it destroys at a site it holds when enemies come to take it back
  plagues           makes bioweapons, where the game has them, and sends them to those it has met
  visitors          its standing order for scouts of others then; "once ill" (forbidden as soon as a site of its own is sick) or one of the rule's
  (roles) worth_it  {upgrade: rounds that must be left for it to pay for itself}
  timid             keeps away from places near known enemies, and defends only against weaker ones
With "rules" {rule: changes} the settings are other ones when a game has chosen that rule (as in a pack's own rules).
"""
from __future__ import annotations

import copy
from functools import lru_cache

from .blocks import capital, fog, holds, plagues, produce, sites, travel
from gamekit.engine import Context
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
        return roles, level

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
        self.need_explorer = False

    # -- what it knows ------------------------------------------------------------------------------------------
    def _look(self) -> None:
        g, sid = self.g, self.sid
        self.known = {s.id for s in g.top_sites() if sid in s.known_by}
        self.enemies: dict[str, float] = {}                # site -> fighting value of the enemies there now
        for x in g.groups.values():
            if x.site and g.enemies(sid, x.owner):
                self.enemies[x.site] = self.enemies.get(x.site, 0) + self.value(x) + 0.1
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
        return sum(self.roles["value"].get(t, 0) * n for t, n in x.units.items())

    def armed(self, x) -> bool:
        return x.total() > 0 and all(t in self.roles["value"] for t in x.units)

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
        return (warm if roomy else 1.0) * sum(self.roles["rank"][sites.kind_for(self.ctx, self.sid, p)] * n * (times if p.attrs[attr] else 1) for p, n in spots)

    def good(self, site: str, special: bool) -> bool:
        return self.worth(site, special) >= self.roles["good"]

    # -- orders to groups -----------------------------------------------------------------------------------------
    def mine(self) -> list:
        return sorted(self.trial.game.groups_of(self.sid), key=lambda x: x.id)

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
        return x.pos is None or x.site is not None or self.trial.allowed("orders.anywhere", self.sid)

    def route(self, x, site: str):
        bad, route, _ = travel.plan(self.trial, self.sid, {"do": "move", "group": x.id, "to": site})
        return None if bad else route

    def go(self, x, site: str) -> bool:
        if x.site == site:
            return True
        if self.route(x, site) is None:
            return False
        self.orders.append({"do": "move", "group": x.id, "to": site})
        self.claimed.add(site)
        return True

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
                guard = next((w for w in self.roles["value"] if x.count(w) > 1), None)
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
            if x.site and self.armed(x) and self.free(x):
                at.setdefault(x.site, []).append(x.id)
        for _, ids in sorted(at.items()):
            if len(ids) > 1:
                self.reorganize({"do": "merge", "groups": sorted(ids), "new_id": self.new_id()})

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

    def explore(self, x) -> None:
        if not any(self.go(x, s) for s in self.near(x, self.unknown())):      # everything is known: keep an eye on the enemy
            any(self.go(x, s) for s in self.near(x, [s for s in self.theirs if s not in self.claimed]))

    def fight(self, x) -> None:
        if x.site in self.held:                            # leaving would give it back
            return
        mine, need = self.value(x), self.level["attack"]
        threatened = [s for s in self.own if s in self.enemies and not (self.level.get("timid") and self.enemies[s] >= mine)]
        if any(self.go(x, s) for s in self.near(x, threatened)) or (x.site in self.own and x.site in self.enemies):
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
            if any(self.enemies.get(s, 0) * self.withdraw_ratio < mine and self.go(x, s) for s in self.near(x, self.theirs)):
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
        income = produce.values.amount(r["income"], {**p.stores, r["people"]: people}, p.attrs) if produce.pays(ctx, p) else 0
        mods = so_far.game.seat(sid).mods
        needs = {m: (produce.price_for(so_far, sid, m), produce.paid(so_far, sid, p, m)) for m in items if m not in mods and produce.is_open(so_far, sid, m)}
        plague = self._weapon(so_far)
        plague = plague if plague in needs else None
        first = max(0, needs[plague][0] - needs[plague][1]) if plague else 0
        needs = {m: n for m, n in needs.items() if m != plague and items[m]["track"] not in ("bioweapons", "projects")
                 and ctx.rounds - g.round >= self.roles.get("worth_it", {}).get(m, 0)}
        up = next((m for m in level["upgrades"] if m in needs), None) or min(needs, key=lambda m: (needs[m][0], m), default=None)
        need = needs[up][0] - needs[up][1] if up else 0
        e, left, most = {}, income, sites.capacity(ctx, p, "capacity")
        besieged = p.holder is None and any(x.id != sid and sites.armed_at(ctx, p.parent, x.id) for x in g.seats)
        units, lone = {}, self.roles["explorer"]
        if self.need_explorer and not besieged and left >= ctx.pack.units[lone]["cost"]:                    # a plague is waiting for one
            units[lone], self.need_explorer = 1, False
            left -= ctx.pack.units[lone]["cost"]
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
        cap = produce.pay_cap(r, people)
        first = min(first, int(income * max(0.6, level["research"])), left, first if cap is None else cap)          # (they are cheap)
        need = need if cap is None else min(need, cap - first)
        pay = min(need, max(0, int(income * level["research"]) - first))
        left -= pay + first
        install = {}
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
        usable = set(seat.mods) | (set(g.seat(p.owner).mods) if p.holder == sid else set())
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

    # -- all of it ------------------------------------------------------------------------------------------------------
    def answer(self) -> list[dict]:
        have = self.g.seat(self.sid).standing
        if new := {k: v for k, v in self._house_rules().items() if have.get(k) != v}:
            self.orders.append({"do": "standing", **new})
        self.split()
        self.gather()
        all_mine = self.mine()
        busy = self.deliver(all_mine)
        all_mine = [x for x in all_mine if x.id not in busy]
        for x in all_mine:                                 # settlers first: they pick their places before anyone else
            if self.free(x) and self.carried(x):
                self.settle(x)
        for x in all_mine:
            if self.free(x) and x.total() == x.count(self.roles["explorer"]):
                self.explore(x)
        for x in all_mine:
            if self.free(x) and self.armed(x):
                self.fight(x)
        self.raze()
        out, made = self._allowed(self.orders), self.production()
        return out + ([made] if made else [])

    def _allowed(self, orders: list[dict]) -> list[dict]:
        """Without what would be refused. That should not happen, but an order must never hold up a game."""
        for _ in range(5):
            t = Context(self.ctx.pack, self.g.copy(), self.ctx.step)
            bad = {i for i, _ in travel.apply_orders(t, self.sid, orders) + sites.check_orders(t, self.sid, orders) + plagues.check_orders(t, self.sid, orders)}
            if not bad:
                return orders
            orders = [a for i, a in enumerate(orders) if i not in bad]
        return []
