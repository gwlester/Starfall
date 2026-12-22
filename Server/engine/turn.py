"""Turn orchestration: runs the resolution phases in order."""
from __future__ import annotations

from . import colony, combat, exploration, fleets, movement, production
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
    for e in events:
        e["turn"] = game.turn          # every event says which turn it happened in
    game.turn += 1
    if game.turn > game.settings.turns:
        game.phase = "finished"
    elif production.production_due(game):
        game.phase = "production"
    return events


def resolve_production(game: Game, gmap: GameMap, submissions: dict) -> list[dict]:
    """Run the production phase that follows every 4th turn (a missed submission gets the default)."""
    return production.resolve(game, gmap, submissions)


def can_act(game: Game, gmap: GameMap, pid: str) -> bool:
    """Can this player do anything useful this turn? If not, their turn is skipped automatically.

    A fleet in open space that is already travelling cannot be redirected (unless the player has Unlimited Ship
    Communication), so a player whose every fleet is in that state has nothing to decide. Production, research and
    colonies will count here once they exist.
    """
    if game.player(pid).status != "active":
        return False
    if game.phase == "production":
        return bool(production.colony_rows(game, pid))
    free = movement.has_free_orders(game, pid)
    for f in game.fleets_of(pid):
        locked = f.pos is not None and f.at is None and bool(f.route)
        if free or not locked:
            return True
    return False
