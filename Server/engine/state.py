"""Game state. Plain dataclasses holding only JSON types, so a game serializes to one JSON document.

Places are real coordinates (x, y) in map units; a fleet that sits at a star also records the star's name (`at`).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional

from . import rules
from .rng import GameRng

SHIP_TYPES = ("scout", "transport", "transport_cet", "corvette", "cruiser", "dreadnought")
# "transport_cet": a transport built after Controlled Environment, allowed to settle barren planets.
AI_LEVELS = ("cowardly", "cautious", "balanced", "aggressive")


@dataclass
class Settings:
    map_id: str = "original"
    star_source: str = "cards"            # "cards" or "random"
    scenario: str = "standard"            # "standard" or "space_gamer_2"
    expanded_tech: bool = False
    disasters: str = "off"                # off | rare | normal | often (engine/disasters.py)
    capture_the_flag: bool = False        # capitals; the last capital standing wins (engine/capital.py)
    optional_rules: list[str] = field(default_factory=list)  # ids from optional_rules.json
    turns: Optional[int] = 44             # None = no turn limit (then win_conditions must name one way to win)
    win_conditions: list[str] = field(default_factory=list)   # rule H ways to win: "terran10", "pop500"
    deadline_days: Optional[int] = None   # None = no deadline (test games)
    deadline_minutes: Optional[int] = None  # a real-time game: 1 to 15 minutes per turn (instead of days)
    missed_turn: str = "kick"             # a player who misses the time limit: "kick" (leaves, kicked_policy) or "skip"
    visible_command_posts: bool = False
    alliances: bool = False
    alliance_victory: str = "individual"  # "individual" or "alliance"
    kicked_policy: str = "ai"             # "ai", "remove" or "freeze"
    rejoin_limit: int = 0                 # how many times a kicked or resigned player may be let back in
    takeover_level: str = "balanced"      # AI level that takes over a leaving player's empire (kicked_policy "ai")
    entries: Optional[list[int]] = None   # entry number per seat; None = default for player count
    racial_advantages: str = "by_seat"    # superseded by race_choice (kept so old saved games load)
    race_choice: str = "pick"             # "pick" (each seat picks a race or Human), "by_seat" (race of the entry point), "random"
    shared_races: bool = False            # several players may play the same race (each gets their own name and color)
    opening_purchase: bool = True         # standard scenario: players spend the 25 bonus IP before turn 1 (else it is skipped)

    def to_dict(self) -> dict:
        return asdict(self)

    def turn_seconds(self) -> Optional[int]:
        """The time limit for each turn, or None for none."""
        if self.deadline_minutes:
            return self.deadline_minutes * 60
        return self.deadline_days * 86400 if self.deadline_days else None

    @classmethod
    def from_dict(cls, d: dict) -> "Settings":
        return cls(**d)


def default_standing() -> dict:
    """Standing orders applied when a player has set none (turn-resolution 5.4 and 6)."""
    return {
        "targeting": "spread",                         # spread | strongest | weakest
        "withdraw": {"mode": "ratio", "ratio": 3.0},   # never | rounds (n) | ratio (ratio)
        "colony_attack": {"attack": True, "stop_after": None},
        "destroy_factories": False,
    }


NEUTRAL = "neutral"     # owner of neutral fleets and colonies (Draconis guards, a fallen capital's empire); not a player


def neutral_player() -> "Player":
    """Stands in for the neutral owner wherever a player record is asked for: no techs, never withdraws, never
    attacks colonies, never destroys factories. Not in game.players, never saved."""
    return Player(NEUTRAL, "Neutral", -1, 0, status="neutral",
                  standing={"targeting": "spread", "withdraw": {"mode": "never"},
                            "colony_attack": {"attack": False, "stop_after": None}, "destroy_factories": False})


@dataclass
class Player:
    id: str
    name: str
    seat: int                              # 0-based
    entry: int                             # entry hex number 1-4
    user_id: Optional[str] = None          # None for AI
    ai_level: Optional[str] = None         # one of AI_LEVELS, None for humans
    status: str = "active"                 # active | kicked | resigned | eliminated
    rejoins_used: int = 0
    techs: list[str] = field(default_factory=list)
    research_paid: dict[str, int] = field(default_factory=dict)  # tech id -> IP paid so far
    last_research: Optional[str] = None    # tech most heavily funded in the last production (default sink for unspent IP)
    opening_ip: int = 0                    # unspent bonus IP before the opening purchase
    opening_done: bool = False
    advantage: Optional[str] = None        # optional rule G advantage id (the player's race; Humans have none)
    race: Optional[str] = None             # side id (beavers, bwbach, alp, badgers), or None for a Human
    title: Optional[str] = None            # a Human's chosen name (races are called by their race name)
    color: Optional[str] = None            # a Human's chosen color "#rrggbb" (races use their race color)
    met: list[str] = field(default_factory=list)          # players this one has met (contact)
    met_at: dict = field(default_factory=dict)            # pid -> {"turn", "star"}: when and where they first met
    left: Optional[str] = None             # "kicked" or "resigned" once a human leaves; None while they play
    left_turn: Optional[int] = None
    labels: dict = field(default_factory=dict)            # private names/colors for others: pid -> {"name", "color"}
    target: Optional[str] = None           # rule H4: the player whose elimination wins the game for this one (secret)
    standing: dict = field(default_factory=default_standing)

    @property
    def is_ai(self) -> bool:
        return self.ai_level is not None


@dataclass
class Fleet:
    """A group of ships of one owner in one place. A task force is a fleet with is_task_force set."""
    id: str
    owner: str
    ships: dict[str, int]
    pos: Optional[tuple] = None            # (x, y); None = still off the map, waiting to enter at the owner's entry point
    at: Optional[str] = None               # star name when the fleet is at a star (then pos is the star's position)
    destination: Optional[str] = None      # star name the route leads to, if it ends at a star
    route: list = field(default_factory=list)   # remaining waypoints [(x, y), ...]; off-map fleets start with the entry point
    last_star: Optional[str] = None        # star last departed (cannot be the next destination)
    is_task_force: bool = False
    arrived_turn: Optional[int] = None     # turn the fleet last arrived somewhere
    name: str = ""                         # player-chosen name, unique per player
    standing: dict = field(default_factory=dict)  # per-fleet overrides of targeting / withdraw / colony_attack
    plague: int = 0                        # level of a plague these ships carry (disasters); 0 = none

    def __post_init__(self):
        self.pos = tuple(self.pos) if self.pos is not None else None
        self.route = [tuple(p) for p in self.route]

    def count(self, ship_type: str) -> int:
        return self.ships.get(ship_type, 0)

    def total(self) -> int:
        return sum(self.ships.values())


@dataclass
class Colony:
    owner: str
    population: int                        # millions
    factories: int = 0
    missile_bases: int = 0
    adv_missile_bases: int = 0
    mega_missile_bases: int = 0            # expanded variant (class 3)
    shield: bool = False
    conqueror: Optional[str] = None        # player id holding it as a conquered colony
    conquered_turn: Optional[int] = None
    founded_turn: int = 0                  # turn the colonists landed (0 = before the game); production every 4 turns after it
    research_paid: dict = field(default_factory=dict)   # player id -> {tech id: IP paid into it at this colony}
    plague: Optional[dict] = None          # {"level": 1-5, "left": turns} while a plague lasts (disasters)
    plague_due: Optional[dict] = None      # {"level", "turn"}: the plague comes back then (resettled planet)
    last_research: dict = field(default_factory=dict)   # player id -> tech this colony funded most (default sink for unspent IP)


@dataclass
class Planet:
    type: str                              # barren | minimal_terran | sub_terran | terran
    capacity: int                          # max population in millions
    mineral_rich: bool = False
    colony: Optional[Colony] = None


@dataclass
class StarSystem:
    name: str
    color: str
    planets: Optional[list[Planet]] = None  # None until someone first explores the star
    card_id: Optional[str] = None
    explored_by: list[str] = field(default_factory=list)


@dataclass
class Game:
    id: str
    engine_version: str
    settings: Settings
    players: list[Player]
    systems: dict[str, StarSystem]          # by star name
    fleets: dict[str, Fleet]
    decks: dict[str, list[str]]             # color -> remaining card ids (top first); empty with random source
    rng: GameRng
    turn: int = 1
    phase: str = "opening"                  # opening | orders | production | finished
    next_fleet_no: int = 1
    result: Optional[dict] = None           # once finished: {"reason", "winners", "turn"}
    extras: dict = field(default_factory=dict)   # small mode state: Draconis guards, capitals ...

    # -- lookups ---------------------------------------------------------
    def player(self, pid: str) -> Player:
        for p in self.players:
            if p.id == pid:
                return p
        if pid == NEUTRAL:
            return neutral_player()
        raise KeyError(pid)

    def system_at(self, star_name: Optional[str]) -> Optional[StarSystem]:
        return self.systems.get(star_name) if star_name else None

    def fleets_of(self, pid: str) -> list[Fleet]:
        return [f for f in self.fleets.values() if f.owner == pid]

    def colonies_of(self, pid: str) -> list[tuple[StarSystem, Planet]]:
        out = []
        for s in self.systems.values():
            for pl in s.planets or []:
                if pl.colony and pl.colony.owner == pid:
                    out.append((s, pl))
        return out

    def new_fleet_id(self, owner: str) -> str:
        fid = f"{owner}-f{self.next_fleet_no}"
        self.next_fleet_no += 1
        return fid

    # -- serialization ---------------------------------------------------
    def to_dict(self) -> dict:
        d = asdict(self)
        d["rng"] = self.rng.to_dict()
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Game":
        systems = {}
        for name, s in d["systems"].items():
            planets = None
            if s["planets"] is not None:
                planets = [
                    Planet(p["type"], p["capacity"], p["mineral_rich"], Colony(**p["colony"]) if p["colony"] else None)
                    for p in s["planets"]
                ]
            systems[name] = StarSystem(s["name"], s["color"], planets, s["card_id"], list(s["explored_by"]))
        return cls(
            id=d["id"],
            engine_version=d["engine_version"],
            settings=Settings.from_dict(d["settings"]),
            players=[Player(**p) for p in d["players"]],
            systems=systems,
            fleets={k: Fleet(**v) for k, v in d["fleets"].items()},
            decks={k: list(v) for k, v in d["decks"].items()},
            rng=GameRng.from_dict(d["rng"]),
            turn=d["turn"],
            phase=d["phase"],
            next_fleet_no=d["next_fleet_no"],
            result=d.get("result"),
            extras=d.get("extras") or {},
        )
