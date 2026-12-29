"""A game's settings, and what may be chosen."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional

AI_LEVELS = ("cowardly", "cautious", "balanced", "aggressive")
SCENARIOS = ("standard", "space_gamer_2")
DISASTERS = ("off", "rare", "normal", "often")
MAX_PLAYERS = 12
DEFAULT_ENTRIES = {2: [1, 3], 3: [1, 2, 3], 4: [1, 2, 3, 4]}     # on a map with 4 entries (the original board)
WIN_CONDITIONS = {
    "last_human": {"name": "Last human standing"},          # always on where two or more people play (see `people_win`)
    "terran10": {"name": "Control enough terran planets (how many depends on the map)"},   # (its name is from when it was always 10)
    "pop500": {"name": "500 million of your own people"},
    "guarded_system": {"name": "Take the guarded star (Draconis on the original map) from its 5 neutral guards (turns the guards on)"},
    "secret_target": {"name": "Secret target: win when the player you were given is eliminated (needs rule D)",
                      "requires": "D_weaker_shields"},
}


def people_win(wins: list[str], people: int) -> list[str]:
    """The ways to win of a game with so many people: the last human standing always wins, but not in a solo game."""
    return ["last_human"] * (people > 1) + [w for w in wins if w != "last_human"]


def endless(s: "Settings", people: int) -> str | None:
    """Why a game with these settings might never end (None: it can be won, or it has a last turn). A colony with a planet shield cannot
    be conquered, unless rule D is on: then nobody need ever be out, and no capital need ever fall."""
    if s.turns is not None or any(w != "last_human" for w in s.win_conditions):
        return None
    if people < 2 and not s.capture_the_flag:
        return "a solo game with no turn limit needs at least one way to win"
    if "D_weaker_shields" in s.optional_rules:
        return None
    what = " and ".join(["Capture the Flag"] * s.capture_the_flag + ["last human standing"] * (people > 1))
    return f"with no turn limit, {what} cannot decide the game alone: colonies with a planet shield cannot be conquered. Pick rule D (weaker planet shields) or another way to win"


ADVANTAGES = {
    "beavers": "Starts with Industrial Technology; factories always cost 3 EDP.",
    "bwbach": "Own colonies hold more people: red and orange stars +10 million, yellow +5.",
    "alp": "Terran planets grow by a quarter (not a fifth); every other planet type counts as one type worse; "
           "barren planets can never be settled.",
    "badgers": "Fire first in every round of combat: what they destroy does not shoot back.",
}


@dataclass
class Settings:
    map_id: str = "original"
    scenario: str = "standard"            # "standard" or "space_gamer_2"
    expanded_tech: bool = False
    shared_research: bool = False         # colonies add up what they pay for a tech. New games have it unless switched off; those from before it do not
    disasters: str = "off"                # off | rare | normal | often 
    bioweapons: bool = False              # research that makes plagues against one species (brings Medicine, as disasters do)
    capture_the_flag: bool = False        # capitals; the last capital standing wins 
    optional_rules: list[str] = field(default_factory=list)  # ids from optional_rules.json
    turns: Optional[int] = 44             # None = no turn limit (then win_conditions must name one way to win)
    win_conditions: list[str] = field(default_factory=list)   # rule H ways to win: "terran10", "pop500"
    terran_goal: Optional[int] = None     # how many terran planets "terran10" takes on this map (board/rules.py). None: 10, as in games from before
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
    opening_purchase: bool = True         # standard scenario: players spend the 25 bonus EDP before turn 1 (else it is skipped)

    def to_dict(self) -> dict:
        return asdict(self)

    def turn_seconds(self) -> Optional[int]:
        """The time limit for each turn, or None for none."""
        if self.deadline_minutes:
            return self.deadline_minutes * 60
        return self.deadline_days * 86400 if self.deadline_days else None

    @classmethod
    def from_dict(cls, d: dict) -> "Settings":
        known = cls.__dataclass_fields__
        return cls(**{k: v for k, v in d.items() if k in known})      # a field since dropped (star_source) is ignored


def default_entries(n_entries: int, n_players: int) -> list[int]:
    """Entry points for n players, spread around the map (the original board keeps its old table)."""
    if n_entries == 4 and n_players in DEFAULT_ENTRIES:
        return list(DEFAULT_ENTRIES[n_players])
    picked = sorted({round(i * n_entries / n_players) % n_entries + 1 for i in range(n_players)})
    for e in range(1, n_entries + 1):                     # rounding may join two: fill from the start
        if len(picked) >= n_players:
            break
        if e not in picked:
            picked.append(e)
    return sorted(picked[:n_players])
