"""Turn orchestration: runs the resolution phases in order."""
from __future__ import annotations

from . import colony, combat, exploration, movement
from .gamemap import GameMap
from .orders import OrderSet
from .state import Game


def resolve_turn(game: Game, gmap: GameMap, order_sets: dict[str, OrderSet]) -> list[dict]:
    """Resolve one turn. Phases: movement, exploration, ship combat, colony attacks, debarking, end of turn. Production comes later. Returns all events."""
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
