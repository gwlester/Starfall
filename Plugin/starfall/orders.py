"""Player orders (intents only) and their JSON parsing.

Reorganization orders (split / merge / dissolve) are applied first, in the order given,
then move orders. A client names the ids of new fleets itself ("new_id") so later orders
in the same set can refer to them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


class OrderParseError(ValueError):
    pass


@dataclass
class SplitOrder:
    fleet_id: str
    ships: dict[str, int]          # ships to take out into the new fleet
    new_id: str
    name: Optional[str] = None     # name for the new fleet; a default is chosen if omitted


@dataclass
class MergeOrder:
    fleet_ids: list[str]           # at least two fleets, same hex
    new_id: str                    # the merged fleet is a task force with this id
    name: Optional[str] = None


@dataclass
class DissolveOrder:
    fleet_id: str                  # a task force becomes one plain fleet per ship type
    new_ids: dict[str, str] = field(default_factory=dict)  # ship type -> new fleet id (optional)


@dataclass
class MoveOrder:
    fleet_id: str
    destination: Optional[object]  # star name, or [x, y] (only with Unlimited Ship Communication); None = hold
    route: Optional[list] = None   # optional waypoints [[x, y], ...] from the fleet to the destination (default: straight, around clouds)


@dataclass
class SkipExploreOrder:
    stars: list[str]               # names of stars where this player's ships stop but should not explore


@dataclass
class StandingOrder:
    """Changes to the player's standing orders; fields left None are unchanged. With fleet_id, an override for that
    fleet only (targeting, withdraw, colony_attack); there the value "default" removes the override."""
    targeting: Optional[str] = None
    withdraw: Optional[dict | str] = None
    colony_attack: Optional[dict | str] = None
    destroy_factories: Optional[bool] = None
    visitors: Optional[str] = None         # bioweapons: "welcome", "forbid" or "fire" (scouts of others at your colonies)
    quarantine: Optional[bool] = None      # bioweapons: your fleets stay at your sick colonies
    fleet_id: Optional[str] = None
    prizes: Optional[str] = None           # trade: "fire" at the enemy's traders, or "capture" them; also for one fleet
    flee: Optional[str] = None             # trade, ship speeds: traders and transports "together", or "scatter"; also for one fleet
    cloak: Optional[str] = None            # cloaking: "on" or "off"; also for one fleet
    signals: Optional[str] = None          # deception: fleets look "as_is", "stronger" or "weaker"; also for one fleet
    course: Optional[str] = None           # deception, for one fleet: the star that forecasts show as its destination
    origin: Optional[str] = None           # the same for the star it came from
    offense: Optional[str] = None          # how each warship divides its shots: "enough", "concentrate" or "divide"; also for one fleet
    defense: Optional[str] = None          # what its defense stops: "any", "even" or "strongest"; also for one fleet


@dataclass
class DebarkOrder:
    """Land colonists from a fleet's transports onto a planet in the fleet's star hex.

    Give either `planet` (index of a planet the player already knows) or `want`, which is resolved
    after exploration: "terran" (terran only), "sub_terran" (terran or sub-terran) or "any".
    """
    fleet_id: str
    count: int
    planet: Optional[int] = None
    want: Optional[str] = None


@dataclass
class RavageOrder:
    """Kill people of a colony this player holds as conqueror (rule 4.4.10). Each corvette at the star can kill 1 million
    a turn, each cruiser 3, each dreadnought 5; a larger count is cut to that limit."""
    star: str
    planet: int
    count: int


@dataclass
class DestroyFactoriesOrder:
    """Destroy factories of a colony this player holds as conqueror (rule 4.4.10), at the end of the turn."""
    star: str
    planet: int
    count: int


@dataclass
class CutSwarmOrder:
    """Star harvesting: destroy parts of the swarm of a colony this player holds as conqueror, at the end of the turn."""
    star: str
    planet: int
    count: int


@dataclass
class AssimilateOrder:
    """Assimilation: begin to win over the people of a colony this player holds as conqueror, or stop it."""
    star: str
    planet: int
    stop: bool = False


@dataclass
class DispelOrder:
    """Deception: end an illusion of this player's, a fleet or a colony."""
    fleet_id: Optional[str] = None
    star: Optional[str] = None
    planet: Optional[int] = None


@dataclass
class UnfoldOrder:
    """Star harvesting: a habitat ship of this fleet becomes a place to live at the star where the fleet is at the end of its move."""
    fleet_id: str


@dataclass
class LoadCapitalOrder:
    """Capture the Flag: put the capital on this fleet (it needs a transport and must be at the capital star)."""
    fleet_id: str


@dataclass
class LandCapitalOrder:
    """Capture the Flag: make the colony at this planet of the carrying fleet's star the capital (end of turn)."""
    fleet_id: str
    planet: int


@dataclass
class LayBuoyOrder:
    """Sensor buoys: this fleet leaves so many behind, after so many percent of the way it flies this turn."""
    fleet_id: str
    share: int = 100
    count: int = 1
    kind: Optional[str] = None


@dataclass
class BuoyLineOrder:
    """Sensor buoys: fly to `start` and from there to `to` (stars or points), leaving a buoy every so many hexes."""
    fleet_id: str
    start: object
    to: object
    every: float
    kind: Optional[str] = None


@dataclass
class LoadBuoysOrder:
    """Sensor buoys: what this fleet shall have aboard ({kind: count}); auto: it fills up by itself again."""
    fleet_id: str
    aboard: dict = field(default_factory=dict)
    auto: bool = False


@dataclass
class ReleaseOrder:
    """Bioweapons: release a plague this player holds on the people of a planet, if a fleet of theirs is at the star after the fighting."""
    star: str
    planet: int
    plague: str


@dataclass
class TradeOrder:
    """Trade: a fleet of traders goes to and fro between two stars and sells there what it brings, until it is given a move order."""
    fleet_id: str
    stops: list[str]


@dataclass
class MarketOrder:
    """Trade: may the traders of another player use the markets of this one? From the next turn on."""
    player: str
    open: bool


@dataclass
class JumpOrder:
    """Wormholes and gates: a fleet flies to one end and goes through. `way`: the wormhole's id and `to` 0 or 1 (the end where it comes out), or "gate" and
    the stars `start` and `to`."""
    fleet_id: str
    way: str
    to: object
    start: Optional[str] = None


@dataclass
class ProductionOrder:
    """What a player spends in a production phase. `colonies` is a list of dicts, one per colony being spent:
    {"star": name, "planet": index, "emigrate": n, "ships": {type: n}, "installations": {type: n}, "research": {tech: ip},
    "delays": {plague project: turns}, "terraform": ip, "swarm": ip, "mask": "weak", "strong", "uninhabited" or "none",
    "illusions": [{"ship": type, "count": n} or {"star": name, "planet": index, "look": "weak" or "strong"}], "buoys": {kind: n}, "watch": ip}
    (every key but star and planet is optional)."""
    colonies: list = field(default_factory=list)


@dataclass
class OrderSet:
    orders: list = field(default_factory=list)


def parse(items: list[dict]) -> OrderSet:
    out = []
    for i, d in enumerate(items):
        try:
            kind = d["type"]
            if kind == "split":
                out.append(SplitOrder(d["fleet_id"], {k: int(v) for k, v in d["ships"].items()}, d["new_id"], d.get("name")))
            elif kind == "merge":
                out.append(MergeOrder(list(d["fleet_ids"]), d["new_id"], d.get("name")))
            elif kind == "dissolve":
                out.append(DissolveOrder(d["fleet_id"], dict(d.get("new_ids", {}))))
            elif kind == "skip_explore":
                out.append(SkipExploreOrder(list(d["stars"])))
            elif kind == "debark":
                out.append(DebarkOrder(d["fleet_id"], int(d["count"]), d.get("planet"), d.get("want")))
            elif kind == "standing":
                out.append(StandingOrder(d.get("targeting"), d.get("withdraw"), d.get("colony_attack"),
                                         d.get("destroy_factories"), d.get("visitors"), d.get("quarantine"), d.get("fleet_id"), d.get("prizes"), d.get("flee"), d.get("cloak"), d.get("signals"), d.get("course"), d.get("origin"), d.get("offense"), d.get("defense")))
            elif kind == "ravage":
                out.append(RavageOrder(str(d["star"]), int(d["planet"]), int(d["count"])))
            elif kind == "load_capital":
                out.append(LoadCapitalOrder(str(d["fleet_id"])))
            elif kind == "land_capital":
                out.append(LandCapitalOrder(str(d["fleet_id"]), int(d["planet"])))
            elif kind == "destroy_factories":
                out.append(DestroyFactoriesOrder(str(d["star"]), int(d["planet"]), int(d["count"])))
            elif kind == "cut_swarm":
                out.append(CutSwarmOrder(str(d["star"]), int(d["planet"]), int(d["count"])))
            elif kind == "assimilate":
                out.append(AssimilateOrder(str(d["star"]), int(d["planet"]), bool(d.get("stop"))))
            elif kind == "dispel":
                out.append(DispelOrder(str(d["fleet_id"])) if d.get("fleet_id") else DispelOrder(None, str(d["star"]), int(d["planet"])))
            elif kind == "unfold":
                out.append(UnfoldOrder(str(d["fleet_id"])))
            elif kind == "lay_buoy":
                out.append(LayBuoyOrder(str(d["fleet_id"]), int(d.get("share", 100)), int(d.get("count", 1)), d.get("kind")))
            elif kind == "buoy_line":
                out.append(BuoyLineOrder(str(d["fleet_id"]), d["start"], d["to"], float(d["every"]), d.get("kind")))
            elif kind == "load_buoys":
                out.append(LoadBuoysOrder(str(d["fleet_id"]), {str(k): int(n) for k, n in (d.get("aboard") or {}).items()}, bool(d.get("auto"))))
            elif kind == "release":
                out.append(ReleaseOrder(str(d["star"]), int(d["planet"]), str(d["plague"])))
            elif kind == "trade":
                out.append(TradeOrder(str(d["fleet_id"]), [str(s) for s in d["stops"]]))
            elif kind == "market":
                if not isinstance(d["open"], bool):
                    raise OrderParseError(f"order {i}: open must be true or false")
                out.append(MarketOrder(str(d["player"]), d["open"]))
            elif kind == "jump":
                gate = d["way"] == "gate"
                out.append(JumpOrder(str(d["fleet_id"]), str(d["way"]), str(d["to"]) if gate else int(d["to"]), str(d["start"]) if gate else None))
            elif kind == "production":
                out.append(ProductionOrder([dict(c) for c in d["colonies"]]))
            elif kind == "move":
                out.append(MoveOrder(d["fleet_id"], d.get("destination"), d.get("route")))
            else:
                raise OrderParseError(f"order {i}: unknown type {kind!r}")
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            if isinstance(e, OrderParseError):
                raise
            raise OrderParseError(f"order {i}: malformed ({e})") from e
    return OrderSet(out)
