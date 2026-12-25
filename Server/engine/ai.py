"""Rule-based AI players (ToDo R2-1, R7-4, R11-4).

Four levels: cowardly, cautious, balanced, aggressive. An AI seat sees exactly what a human in that seat would see (its own
fleets and colonies, the stars it has explored, and enemy ships at stars where it has ships or colonies); difficulty
comes only from its choices. AI players never ally and ignore messages.

The AI is deterministic: the same game state gives the same orders. Every order it gives is checked with the same
validation a human's orders get, and anything rejected is dropped, so an AI can never break a turn.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, replace

from . import advantages, capital, movement, production, rules
from .colony import ravage_limit
from .gamemap import GameMap
from .orders import (DebarkOrder, MergeOrder, MoveOrder, OrderSet, ProductionOrder, RavageOrder, DestroyFactoriesOrder, SplitOrder,
                     StandingOrder)
from .space import dist
from .state import Fleet, Game

WARSHIPS = {"corvette": 1, "cruiser": 3, "dreadnought": 6}       # rough fighting value
GROUP = 12                                                      # transports per colonizing group


@dataclass(frozen=True)
class Profile:
    research_share: float
    factory_share: float
    defense_share: float            # missile bases
    attack_at: float | None         # warship value needed before attacking a known enemy colony (None: never attack)
    withdraw: dict                  # standing withdrawal order
    ravage: bool
    research: tuple[str, ...]
    opening: dict
    timid: bool = False             # keeps away from every star where enemies have been seen, and never fights a stronger force

    @property
    def withdraw_ratio(self) -> float:
        return self.withdraw.get("ratio", 1.0)


PROFILES = {
    "cowardly": Profile(0.30, 0.30, 0.35, None, {"mode": "rounds", "n": 1}, False,
                        ("missile_base_tech", "industrial_technology", "speed_3", "advanced_missile_base_tech",
                         "controlled_environment", "improved_industrial_technology", "speed_4", "planet_shield_tech",
                         "robotic_industry", "speed_5"),
                        {"scouts": 2, "research": {"missile_base_tech": 20}}, timid=True),
    "cautious": Profile(0.35, 0.35, 0.20, None, {"mode": "ratio", "ratio": 1.5}, False,
                        ("industrial_technology", "missile_base_tech", "speed_3", "controlled_environment",
                         "improved_industrial_technology", "advanced_missile_base_tech", "speed_4", "cruiser_tech",
                         "robotic_industry", "planet_shield_tech", "speed_5"),
                        {"scouts": 4, "research": {"speed_3": 15}}),
    "balanced": Profile(0.35, 0.30, 0.05, 8, {"mode": "ratio", "ratio": 3.0}, False,
                        ("industrial_technology", "speed_3", "cruiser_tech", "controlled_environment",
                         "improved_industrial_technology", "speed_4", "missile_base_tech", "speed_5", "dreadnought_tech",
                         "robotic_industry", "unlimited_ship_range"),
                        {"scouts": 2, "corvettes": 1, "research": {"industrial_technology": 12}}),
    "aggressive": Profile(0.25, 0.20, 0.0, 5, {"mode": "ratio", "ratio": 5.0}, True,
                          ("cruiser_tech", "speed_3", "industrial_technology", "speed_4", "dreadnought_tech", "speed_5",
                           "improved_ship_weaponry", "unlimited_ship_range", "improved_industrial_technology"),
                          {"scouts": 2, "corvettes": 2, "research": {"cruiser_tech": 4}}),
}


def profile(game: Game, pid: str) -> Profile:
    """The AI level's profile, lightly tuned for the race's rule G advantage (R32-8)."""
    base = PROFILES[game.player(pid).ai_level or "balanced"]
    adv = advantages.of(game, pid)
    if adv == "beavers":                                   # cheap factories: build more of them
        base = replace(base, factory_share=base.factory_share + 0.10, research_share=max(0.1, base.research_share - 0.05))
    elif adv == "badgers" and base.attack_at is not None:  # first fire: attack at slightly worse odds
        base = replace(base, attack_at=base.attack_at * 0.8)
    if game.settings.expanded_tech and base.attack_at is not None:   # expanded: corvettes need research first
        base = replace(base, research=("corvette_tech",) + base.research)
    if getattr(game.settings, "disasters", "off") != "off":        # plague: some medicine, once the basics are in
        base = replace(base, research=base.research + ("sanitation", "vaccines"))
    return base


def opening_purchase(game: Game, pid: str) -> dict:
    """What an AI buys with the 25 bonus IP before turn 1."""
    buy = copy.deepcopy(profile(game, pid).opening)
    if game.settings.expanded_tech and buy.get("corvettes"):      # corvettes need research there: scouts instead
        buy["scouts"] = buy.get("scouts", 0) + buy.pop("corvettes")
    items = rules.game_research(game)
    has, want, research = game.player(pid).techs, buy.get("research", {}), {}
    for t, n in want.items():
        if t in has:                                   # rule G: Beavers start with Industrial Technology; the next one wanted, then
            t = next((x for x in profile(game, pid).research if x in items and items[x]["level"] == 1 and x not in has and x not in want), None)
        if t in items and items[t]["level"] == 1:
            research[t] = n
    buy["research"] = research
    return buy


def fill_orders(game: Game, gmap: GameMap, order_sets: dict[str, OrderSet]) -> None:
    """Give every active AI player its orders for this turn (in place)."""
    for p in game.players:
        if p.is_ai and p.status == "active":
            # the tutorial's AI sits still (ToDo 8)
            order_sets[p.id] = OrderSet() if game.extras.get("passive_ai") else decide(game, gmap, p.id)


# -- what the seat knows ------------------------------------------------------------------------------

class Knowledge:
    def __init__(self, game: Game, gmap: GameMap, pid: str):
        self.game, self.gmap, self.pid = game, gmap, pid
        self.explored = {s.name for s in game.systems.values() if pid in s.explored_by}
        own_stars = {f.at for f in game.fleets_of(pid) if f.at} | {s.name for s, _ in game.colonies_of(pid)}
        self.enemy_ships: dict[str, float] = {}          # star -> fighting value of enemy ships seen there now
        for f in game.fleets.values():
            if f.owner != pid and f.at in own_stars and movement.are_enemies(game, pid, f.owner):
                self.enemy_ships[f.at] = self.enemy_ships.get(f.at, 0) + value(f.ships) + 0.1
        self.seen_enemies: set[str] = set(self.enemy_ships)
        self.enemy_colonies: dict[str, list[int]] = {}   # star -> planet indexes with a colony of someone else
        self.own_colony_stars: set[str] = set()
        self.held_stars: set[str] = set()                 # stars where this player holds a conquered colony
        for name in self.explored:
            for i, pl in enumerate(game.systems[name].planets or []):
                c = pl.colony
                if c is None:
                    continue
                if c.owner == pid and c.conqueror is None:
                    self.own_colony_stars.add(name)
                elif c.conqueror == pid:
                    self.held_stars.add(name)
                elif c.owner != pid and c.conqueror != pid:
                    self.enemy_colonies.setdefault(name, []).append(i)

    def colonizable(self, star: str, barren_ok: bool) -> list[tuple[int, int]]:
        """(planet index, room in million) of planets this player could land on at an explored star."""
        out = []
        if star not in self.explored or star in self.enemy_colonies or star in self.enemy_ships:
            return out
        system = self.game.systems[star]
        for i, pl in enumerate(system.planets or []):
            kind = advantages.settle_type(self.game, self.pid, pl.type)      # rule G: Alp count types worse
            if kind is None or (kind == "barren" and not barren_ok):
                continue
            cap = advantages.capacity(self.game, system, pl, self.pid)      # rule G: Bwbach hold more
            c = pl.colony
            if c is None:
                room = cap
            elif c.owner == self.pid and c.conqueror is None and c.population * 2 < cap:
                room = cap - c.population           # topping up a young colony; full ones are where emigrants come from
            else:
                continue
            if room > 0:
                out.append((i, room))
        return out

    def star_score(self, star: str, barren_ok: bool) -> float:
        """How good a target this star is for colonists (bigger is better)."""
        rank = {"terran": 3.0, "sub_terran": 2.0, "minimal_terran": 0.7, "barren": 0.4}
        system = self.game.systems[star]
        planets = system.planets or []
        warm = 1.15 if advantages.bonus_for(self.game, system, self.pid) >= 10 else 1.0   # Bwbach like red and orange
        return warm * sum(rank[advantages.settle_type(self.game, self.pid, planets[i].type)] * room
                          * (1.3 if planets[i].mineral_rich else 1) for i, room in self.colonizable(star, barren_ok))


def value(ships: dict) -> float:
    return sum(WARSHIPS.get(t, 0) * n for t, n in ships.items())


def warships_only(f: Fleet) -> bool:
    return f.total() > 0 and all(t in WARSHIPS for t in f.ships)


# -- turn orders ----------------------------------------------------------------------------------------

class _Planner:
    def __init__(self, game: Game, gmap: GameMap, pid: str):
        self.game, self.gmap, self.pid = game, gmap, pid
        self.prof = profile(game, pid)
        self.k = Knowledge(game, gmap, pid)
        self.scratch = copy.deepcopy(game)              # reorganizations are applied here so moves can name new fleets
        self.orders: list = []
        self.claimed: set[str] = set()                  # stars some fleet is already heading for
        self.serial = 0

    # helpers
    def new_id(self) -> str:
        while True:
            self.serial += 1
            fid = f"{self.pid}-a{self.game.turn}x{self.serial}"
            if fid not in self.scratch.fleets:
                return fid

    def reorg(self, order) -> bool:
        if movement._apply_reorg(self.scratch, self.pid, order) is None:
            self.orders.append(order)
            return True
        return False

    def free(self, f: Fleet) -> bool:
        """Can this fleet take a new order this turn?"""
        if movement.has_free_orders(self.scratch, self.pid):
            return True
        return f.pos is None or f.at is not None

    def can_go(self, f: Fleet, star: str) -> bool:
        err, _route, _s = movement._plan_move(self.scratch, self.gmap, self.pid, MoveOrder(f.id, star))
        return err is None

    def go(self, f: Fleet, star: str) -> bool:
        if f.at == star:
            return True
        if not self.can_go(f, star):
            return False
        self.orders.append(MoveOrder(f.id, star))
        self.claimed.add(star)
        return True

    def arrives_now(self, f: Fleet, star: str) -> bool:
        """Does a move to `star` get there this turn (if nothing stops it)?"""
        err, route, _s = movement._plan_move(self.scratch, self.gmap, self.pid, MoveOrder(f.id, star))
        if err:
            return False
        stops = movement.turn_stops(self.scratch, self.gmap, f, route)
        return bool(stops) and dist(stops[0], self.gmap.stars[star].pos) < 1e-6

    def here(self, f: Fleet):
        return self.gmap.entries[self.game.player(self.pid).entry] if f.pos is None else f.pos

    def by_distance(self, f: Fleet, stars) -> list[str]:
        p = self.here(f)
        return sorted(stars, key=lambda s: (dist(p, self.gmap.stars[s].pos), s))

    def scary(self, star: str) -> bool:
        """A timid player keeps away from stars with enemy ships or colonies, and from their close neighbours."""
        if not self.prof.timid:
            return False
        pos = self.gmap.stars[star].pos
        danger = set(self.k.enemy_ships) | set(self.k.enemy_colonies) | self.k.seen_enemies
        return any(dist(pos, self.gmap.stars[d].pos) <= 3.0 for d in danger)

    # steps
    def standing(self):
        so = self.game.player(self.pid).standing
        want = dict(self.prof.withdraw)
        if so.get("withdraw") != want:
            self.orders.append(StandingOrder(withdraw=want))

    def split_up(self):
        """Peel scouts off into fleets of their own and cut big transport groups into groups of 12, each with a warship
        escort while one is available."""
        for f in sorted(list(self.scratch.fleets_of(self.pid)), key=lambda f: f.id):
            if not self.free(f) or f.total() <= 1:
                continue
            for _ in range(f.count("scout") if f.total() > f.count("scout") else f.count("scout") - 1):
                self.reorg(SplitOrder(f.id, {"scout": 1}, self.new_id()))
            group = 10 if rules.opt(self.game, "A_groups_of_5") else GROUP     # rule A option: groups of 5
            while f.count("transport") + f.count("transport_cet") > group:
                t = "transport_cet" if f.count("transport_cet") >= group else "transport"
                n = min(group, f.count(t))
                if rules.opt(self.game, "A_groups_of_5") and n % 5 and n != f.count(t):
                    n -= n % 5
                    if not n:
                        break
                ships = {t: n}
                esc = next((w for w in ("corvette", "cruiser", "dreadnought") if f.count(w) > 1), None)
                if esc:
                    ships[esc] = 1
                if not self.reorg(SplitOrder(f.id, ships, self.new_id())):
                    break

    def merge_warships(self):
        """Gather warship-only fleets at the same star into one task force (not the guards of cautious players)."""
        if self.prof.attack_at is None:
            return
        by_star: dict[str, list[Fleet]] = {}
        for f in self.scratch.fleets_of(self.pid):
            if f.at and warships_only(f) and self.free(f):
                by_star.setdefault(f.at, []).append(f)
        for star, fl in sorted(by_star.items()):
            if len(fl) > 1:
                self.reorg(MergeOrder(sorted(x.id for x in fl), self.new_id()))

    def scouts(self, f: Fleet):
        targets = [s for s in self.gmap.stars if s not in self.k.explored and s not in self.claimed and not self.scary(s)]
        for s in self.by_distance(f, targets):
            if self.go(f, s):
                return
        # everything explored: keep an eye on the nearest known enemy colony
        for s in self.by_distance(f, [s for s in self.k.enemy_colonies if s not in self.claimed]):
            if self.go(f, s):
                return

    def colonizers(self, f: Fleet):
        barren_ok = f.count("transport_cet") > 0
        n = f.count("transport") + f.count("transport_cet")
        if f.at:
            spots = sorted(self.k.colonizable(f.at, barren_ok), key=lambda ir: -ir[1])
            if spots and self.k.star_score(f.at, barren_ok) >= 6:
                i, room = spots[0]
                land = min(n, room)
                if rules.opt(self.game, "A_groups_of_5") and land < n:
                    land = max(5, land - land % 5) if n >= 5 else n
                self.orders.append(DebarkOrder(f.id, min(land, n), planet=i))
                self.claimed.add(f.at)
                return
        known = [s for s in self.k.explored if s not in self.claimed and self.k.star_score(s, barren_ok) >= 6
                 and not self.scary(s)]
        here = self.here(f)
        known.sort(key=lambda s: (-self.k.star_score(s, barren_ok) / (1 + dist(here, self.gmap.stars[s].pos)), s))
        for s in known:
            if self.go(f, s):
                return
        # nothing known: go and look, landing on what is found if it is any good
        want = "any" if barren_ok else "sub_terran"
        for s in self.by_distance(f, [s for s in self.gmap.stars
                                      if s not in self.k.explored and s not in self.claimed and not self.scary(s)]):
            if self.go(f, s):
                if self.arrives_now(f, s):
                    self.orders.append(DebarkOrder(f.id, n, want=want))
                return

    def warships(self, f: Fleet):
        prof = self.prof
        # 0. stay at a colony we hold as conqueror: leaving gives it back
        if f.at in self.k.held_stars:
            return
        # 1. defend a colony with enemy ships at it
        threatened = [s for s in self.k.own_colony_stars if s in self.k.enemy_ships
                      and not (prof.timid and self.k.enemy_ships[s] >= value(f.ships))]
        for s in self.by_distance(f, threatened):
            if self.go(f, s):
                return
        if f.at in self.k.own_colony_stars and f.at in self.k.enemy_ships:
            return
        guarded = {x.at for x in self.scratch.fleets_of(self.pid) if x.id != f.id and x.at and warships_only(x)}
        # 1b. Capture the Flag: keep a guard at our own capital
        mine = capital.of(self.game, self.pid)
        if mine and mine.get("star") and mine["star"] not in guarded and mine["star"] not in self.claimed:
            if f.at == mine["star"]:
                self.claimed.add(f.at)
                return
            if self.go(f, mine["star"]):
                return
        # 2. attack a known enemy colony when strong enough (in Capture the Flag, enemy capitals first)
        if prof.attack_at is not None and value(f.ships) >= prof.attack_at:
            # where they stood at the start: that one has moved, and where to, is not known
            caps = [c.get("home", c.get("star")) for p, c in capital.capitals(self.game).items()
                    if capital.on(self.game) and p != self.pid and "fallen" not in c]
            caps = [s for s in caps if s and (s in self.k.enemy_colonies or s not in self.k.explored)]
            for s in self.by_distance(f, caps) + self.by_distance(f, self.k.enemy_colonies):
                if self.k.enemy_ships.get(s, 0) * prof.withdraw_ratio < value(f.ships) and self.go(f, s):
                    return
        # 3. guard: sit at an unguarded own colony (cautious and balanced) or wait at the nearest one
        if f.at in self.k.own_colony_stars and f.at not in guarded:
            return
        cols = [s for s in self.k.own_colony_stars if s not in guarded and s not in self.claimed]
        for s in self.by_distance(f, cols):
            if self.go(f, s):
                return
        if f.pos is None:                               # still off the map: come in towards the nearest star
            for s in self.by_distance(f, self.gmap.stars):
                if self.go(f, s):
                    return

    def ravage(self):
        if not self.prof.ravage:
            return
        for system in sorted(self.game.systems.values(), key=lambda s: s.name):
            for i, pl in enumerate(system.planets or []):
                c = pl.colony
                # kill people only when enemy ships have come to take the colony back (otherwise it pays IP)
                if c and c.conqueror == self.pid and system.name in self.k.enemy_ships:
                    n = min(ravage_limit(self.game, system.name, self.pid), c.population)
                    if n > 0:
                        self.orders.append(RavageOrder(system.name, i, n))
                    if c.factories:                      # and leave the factories in ruins
                        self.orders.append(DestroyFactoriesOrder(system.name, i, c.factories))

    def run(self) -> list:
        self.standing()
        self.split_up()
        self.merge_warships()
        fl = sorted(self.scratch.fleets_of(self.pid), key=lambda f: f.id)
        for f in fl:                                     # colonizers first: they pick their stars before anyone else
            if self.free(f) and (f.count("transport") or f.count("transport_cet")):
                self.colonizers(f)
        for f in fl:
            if self.free(f) and f.total() == f.count("scout"):
                self.scouts(f)
        for f in fl:
            if self.free(f) and warships_only(f):
                self.warships(f)
        self.ravage()
        return self.orders


def _clean(game: Game, gmap: GameMap, pid: str, items: list) -> list:
    """Drop orders the server would reject (it should not happen, but an AI must never break a turn)."""
    from . import turn
    for _ in range(5):
        errs = turn.validate_orders(game, gmap, pid, OrderSet(items))
        if not errs:
            return items
        bad = {i for i, _ in errs}
        items = [o for i, o in enumerate(items) if i not in bad]
    return []


# -- production ------------------------------------------------------------------------------------------

def _ship_buy(budget: int, row: dict, level: str) -> dict:
    out: dict[str, int] = {}
    order = ("dreadnought", "cruiser", "corvette") if level == "aggressive" else ("cruiser", "corvette")
    for t in order:
        if t not in row["ships"]:
            continue
        cost = production.ship_cost(t, 1)
        if budget >= cost:
            out[t] = budget // cost
            budget -= out[t] * cost
    return out


def production_order(game: Game, gmap: GameMap, pid: str) -> ProductionOrder | None:
    st = production.status(game, gmap, pid)
    if not st["colonies"]:
        return None
    prof = profile(game, pid)
    level = game.player(pid).ai_level or "balanced"
    k = Knowledge(game, gmap, pid)
    targets_known = any(k.star_score(s, False) >= 6 for s in k.explored) or len(k.explored) < len(gmap.stars)
    entries: list[dict] = []
    for row in st["colonies"]:
        ip = row["ip"]
        e = {"star": row["star"], "planet": row["planet"]}
        left = ip
        avail = {r["id"]: r for r in row["research"]}
        # research target: the first item of the profile's list that can be funded now, else the cheapest
        tech = next((t for t in prof.research if t in avail), None) or (min(avail, key=lambda t: (avail[t]["cost"], t)) if avail else None)
        # emigration when the colony gets full
        late = game.settings.turns is not None and game.turn > game.settings.turns - 6               # colonists sent now would arrive too late to matter
        if row["can_emigrate"] and targets_known and not late and row["population_after_growth"] > 0.5 * row["capacity"] and row["capacity"] >= 10:
            n = row["population_after_growth"] - int(0.4 * row["capacity"])
            while n > 0 and n + min(n // 3, row["bonus_limit"]) > left // 2:
                n -= 1
            if rules.opt(game, "A_groups_of_5"):
                n -= n % 5
            if n >= 3:
                e["emigrate"] = n
                left -= n + min(n // 3, row["bonus_limit"])
        res = 0
        if tech:
            need = avail[tech]["cost"] - avail[tech]["paid"]
            if row["research_cap"] is not None:       # rule F
                need = min(need, row["research_cap"])
            res = min(need, int(ip * prof.research_share))
            left -= res
        inst: dict[str, int] = {}
        if "factory" in row["installations"]:
            lim = row["factory_limit"]
            room = 10 ** 6 if lim is None else max(0, lim - row["factories"])
            n = min(room, int(ip * prof.factory_share) // row["factory_cost"], left // row["factory_cost"])
            if n > 0:
                inst["factory"] = n
                left -= n * row["factory_cost"]
        if prof.defense_share and "missile_base" in row["installations"]:
            cost = st["costs"]["installations"]["missile_base"]
            n = min(int(ip * prof.defense_share), left) // cost
            if n > 0:
                inst["missile_base"] = n
                left -= n * cost
        if inst:
            e["installations"] = inst
        ships = _ship_buy(left, row, level)
        if ships:
            e["ships"] = ships
            left -= sum(production.ship_cost(t, n) for t, n in ships.items())
        if tech and left > 0:                         # do not waste what is left: more research
            res = min(need, res + left)
        if tech and res > 0:
            e["research"] = {tech: res}
        trial = ProductionOrder(entries + [e])
        if production.validate(game, gmap, pid, trial):
            e = {"star": row["star"], "planet": row["planet"]}
            if tech:
                e["research"] = {tech: min(ip, need)}
            if production.validate(game, gmap, pid, ProductionOrder(entries + [e])):
                e = {"star": row["star"], "planet": row["planet"]}
        entries.append(e)
    return ProductionOrder(entries)


def decide(game: Game, gmap: GameMap, pid: str) -> OrderSet:
    """All of an AI player's orders for this turn, production included."""
    items = _clean(game, gmap, pid, _Planner(game, gmap, pid).run())
    prod = production_order(game, gmap, pid)
    if prod is not None:
        items.append(prod)
    return OrderSet(items)
