"""Turn orchestration: runs the resolution phases in order."""
from __future__ import annotations

from . import capital, colony, combat, disasters, exploration, fleets, identity, movement, neutral, production, scoring, seats
from .gamemap import GameMap
from .orders import OrderSet
from .state import Game


def validate_orders(game: Game, gmap: GameMap, pid: str, order_set: OrderSet) -> list[tuple[int, str]]:
    """Check a whole order set at submission time (moves, reorganization, debark, standing orders)."""
    from .orders import DebarkOrder, DestroyFactoriesOrder, LandCapitalOrder, LoadCapitalOrder, RavageOrder, StandingOrder
    import copy
    scratch = copy.deepcopy(game)                      # reorganizations apply first, so later orders may name new fleets
    errors = [(i, e["reason"]) for e in capital.load(scratch, {pid: order_set}) if e["type"] == "order_rejected"
              for i in [e["index"]]]
    errors += movement._run_orders(scratch, gmap, pid, order_set)
    for i, o in enumerate(order_set.orders):
        if isinstance(o, DebarkOrder):
            err = colony.check_debark(scratch, pid, o)
            if err:
                errors.append((i, err))
        elif isinstance(o, RavageOrder):
            err = colony.check_ravage(game, pid, o)
            if err:
                errors.append((i, err))
        elif isinstance(o, LandCapitalOrder):
            err = capital.check_land(scratch, pid, o)
            if err:
                errors.append((i, err))
        elif isinstance(o, DestroyFactoriesOrder):
            err = colony.check_destroy_factories(game, pid, o)
            if err:
                errors.append((i, err))
        elif isinstance(o, StandingOrder):
            err = combat.check_standing(o)
            f = scratch.fleets.get(o.fleet_id) if o.fleet_id else None
            if not err and o.fleet_id and (f is None or f.owner != pid):
                err = f"no such fleet {o.fleet_id!r}"
            if err:
                errors.append((i, err))
    return sorted(errors)


def resolve_turn(game: Game, gmap: GameMap, order_sets: dict[str, OrderSet]) -> list[dict]:
    """Resolve one turn. Phases: movement, exploration, ship combat, colony attacks, ravaging, debarking, end of turn, then production for the colonies that are due. Returns all events."""
    fleets.ensure_names(game)
    events = combat.apply_standing_orders(game, order_sets)
    events += capital.load(game, order_sets)               # Capture the Flag: the capital boards its fleet
    events += movement.resolve_movement(game, gmap, order_sets)
    events += combat.apply_standing_orders(game, order_sets, late=True)   # overrides for fleets made this turn
    events += exploration.sightings(game, events)
    events += exploration.explore(game, gmap, exploration.collect_skips(game, gmap, order_sets))
    events += combat.resolve_combat(game, gmap, order_sets)
    events += colony.colony_attacks(game, gmap)
    events += colony.ravage(game, order_sets)
    events += colony.debark(game, gmap, order_sets)
    events += capital.land(game, order_sets)
    events += colony.destroy_factories(game, order_sets)  # rule 4.4.10: before upkeep, so a colony held this turn counts
    events += colony.end_of_turn(game, gmap)
    events += neutral.end_of_turn(game, gmap)              # rule H2: the Draconis guards come back, or fall for good
    events += disasters.end_of_turn(game, gmap)            # random disasters (a creation option)
    events += capital.end_of_turn(game)                    # Capture the Flag: a fallen capital ends its empire
    events += production.resolve_due(game, gmap, order_sets)
    events += identity.update_contacts(game, events)
    events += seats.eliminate(game)
    events.append({"type": "turn_end", "turn": game.turn})
    for e in events:
        e["turn"] = game.turn          # every event says which turn it happened in
    game.turn += 1
    events += scoring.check_wins(game)
    if game.phase != "finished" and not scoring.before_end(game, game.turn - 1):
        events += scoring.finish(game, "turns", turn=game.turn - 1)
    for e in events:
        if e["type"] == "game_over":
            e["turn"] = game.result["turn"] = game.turn - 1
    return events


def can_act(game: Game, gmap: GameMap, pid: str) -> bool:
    """Can this player do anything useful this turn? If not, their turn is skipped automatically.

    A fleet in open space that is already travelling cannot be redirected (unless the player has Unlimited Ship
    Communication), so a player whose every fleet is in that state has nothing to decide. Production, research and
    colonies will count here once they exist.
    """
    if game.player(pid).status != "active":
        return False
    if production.colony_rows(game, pid, due_only=True):
        return True                                  # a colony is due to produce: there is a plan to make
    free = movement.has_free_orders(game, pid)
    for f in game.fleets_of(pid):
        locked = f.pos is not None and f.at is None and bool(f.route)
        if free or not locked:
            return True
    return False
