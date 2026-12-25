"""Fleet naming. Names are shown to their owner only; ids stay internal."""
from __future__ import annotations

import re

from .state import Fleet, Game

MAX_NAME = 30
_PLURAL = {"scout": "Scouts", "transport": "Transports", "transport_cet": "Transports", "corvette": "Corvettes",
           "cruiser": "Cruisers", "dreadnought": "Dreadnoughts"}


def clean_name(name: str) -> str:
    name = re.sub(r"\s+", " ", str(name)).strip()
    if not name:
        raise ValueError("a fleet name cannot be empty")
    if len(name) > MAX_NAME:
        raise ValueError(f"a fleet name can have at most {MAX_NAME} characters")
    if any(not ch.isprintable() for ch in name):
        raise ValueError("a fleet name can only have printable characters")
    return name


def name_taken(game: Game, pid: str, name: str, ignore: str | None = None) -> bool:
    low = name.lower()
    return any(f.owner == pid and f.id != ignore and f.name.lower() == low for f in game.fleets.values())


def default_name(game: Game, pid: str, ships: dict[str, int], task_force: bool = False) -> str:
    if task_force:
        base = "Task Force"
    else:
        main = max(ships, key=lambda t: ships[t]) if ships else "scout"
        base = _PLURAL.get(main, "Fleet") if len(ships) == 1 else "Fleet"
    if not name_taken(game, pid, base):
        return base
    n = 2
    while name_taken(game, pid, f"{base} {n}"):
        n += 1
    return f"{base} {n}"


def rename_fleet(game: Game, pid: str, fleet_id: str, name: str) -> str:
    """Rename one of the player's fleets. Raises ValueError with a message the player can read."""
    f = game.fleets.get(fleet_id)
    if f is None or f.owner != pid:
        raise ValueError("no such fleet")
    new = clean_name(name)
    if name_taken(game, pid, new, ignore=fleet_id):
        raise ValueError(f"you already have a fleet called '{new}'")
    f.name = new
    return new


def ensure_names(game: Game) -> None:
    """Give every unnamed fleet a default name (older saves, new fleets)."""
    for f in sorted(game.fleets.values(), key=lambda f: f.id):
        if not f.name:
            f.name = default_name(game, f.owner, f.ships, f.is_task_force)


def reorganize_now(game, pid: str, order_set) -> list[tuple[int, str]]:
    """Apply split / merge / dissolve orders immediately (initial organization before the first turn).

    All-or-nothing: returns the errors and leaves `game` untouched if any order fails.
    """
    from .orders import DissolveOrder, MergeOrder, SplitOrder
    from .state import Game
    from . import movement
    trial = Game.from_dict(game.to_dict())
    errors = []
    for i, o in enumerate(order_set.orders):
        if not isinstance(o, (SplitOrder, MergeOrder, DissolveOrder)):
            errors.append((i, "only split, merge and dissolve orders are allowed here"))
            continue
        err = movement.reorg_block(trial, pid, o) or movement._apply_reorg(trial, pid, o)
        if err:
            errors.append((i, err))
    if errors:
        return errors
    game.fleets = trial.fleets
    return []
