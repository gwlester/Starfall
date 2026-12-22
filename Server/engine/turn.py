"""Turn orchestration: runs the resolution phases in order."""
from __future__ import annotations

from . import colony, combat, exploration, fleets, movement
from .gamemap import GameMap
from .orders import OrderSet
from .state import Game


def validate_orders(game: Game, gmap: GameMap, pid: str, order_set: OrderSet) -> list[tuple[int, str]]:
    """Check a whole order set at submission time (moves, reorganization, debark, standing orders)."""
    from .orders import DebarkOrder, StandingOrder
    errors = movement.validate_orders(game, gmap, pid, order_set)
    for i, o in enumerate(order_set.orders):
        if isinstance(o, DebarkOrder):
            err = colony.check_debark(game, pid, o)
            if err:
                errors.append((i, err))
        elif isinstance(o, StandingOrder):
            err = combat.check_standing(o)
            if err:
                errors.append((i, err))
    return sorted(errors)


def resolve_turn(game: Game, gmap: GameMap, order_sets: dict[str, OrderSet]) -> list[dict]:
    """Resolve one turn. Phases: movement, exploration, ship combat, colony attacks, debarking, end of turn. Production comes later. Returns all events."""
    fleets.ensure_names(game)
    events = combat.apply_standing_orders(game, order_sets)
    events += movement.resolve_movement(game, gmap, order_sets)
    events += exploration.sightings(game, events)
    events += exploration.explore(game, gmap, exploration.collect_skips(game, gmap, order_sets))
    events += combat.resolve_combat(game, gmap, order_sets)
    events += colony.colony_attacks(game, gmap)
    events += colony.debark(game, gmap, order_sets)
    events += colony.end_of_turn(game, gmap)
    events.append({"type": "turn_end", "turn": game.turn})
    game.turn += 1
    if game.turn > game.settings.turns:
        game.phase = "finished"
    return events
