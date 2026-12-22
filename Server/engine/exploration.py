"""Exploration (turn-resolution section 4): risk rolls, planets, contacts, sightings."""
from __future__ import annotations

from . import hexgrid, rules
from .gamemap import GameMap
from .orders import OrderSet, SkipExploreOrder
from .state import Fleet, Game, Planet, StarSystem

UNARMED = ("scout", "transport", "transport_cet")
WARSHIPS = ("corvette", "cruiser", "dreadnought")


def collect_skips(game: Game, gmap: GameMap, order_sets: dict[str, OrderSet]) -> dict[str, set[str]]:
    """Star hexes each player chose not to explore. Hexes that are not stars are ignored."""
    skips: dict[str, set[str]] = {}
    for pid, os_ in order_sets.items():
        for o in os_.orders:
            if isinstance(o, SkipExploreOrder):
                for lab in o.hexes:
                    try:
                        h = hexgrid.parse(lab)
                    except ValueError:
                        continue
                    if gmap.is_star(h):
                        skips.setdefault(pid, set()).add(lab)
    return skips


# -- planet generation -------------------------------------------------------------

def _lookup(rows: list, roll: int):
    for lo, hi, result in rows:
        if lo <= roll <= hi:
            return result
    raise ValueError(f"roll {roll} not covered")


def generate_planets(game: Game, color: str) -> list[Planet]:
    """Random star system generation (percentile tables)."""
    t = rules.random_tables()
    rng = game.rng
    n = _lookup(t["planet_count"][color], rng.roll(100, f"planet count {color}"))
    planets = []
    for i in range(n):
        ptype = _lookup(t["planet_type"][color], rng.roll(100, f"planet type {color} #{i + 1}"))
        rich = rng.roll(100, f"mineral {ptype} #{i + 1}") <= t["mineral_rich_max_roll"][ptype]
        cap = _lookup(t["capacity"][ptype], rng.roll(100, f"capacity {ptype} #{i + 1}"))
        planets.append(Planet(ptype, cap, rich))
    return planets


def _planets_from_card(card: dict) -> list[Planet]:
    return [Planet(p["type"], p["capacity"], p["mineral_rich"]) for p in card["planets"]]


def reveal_system(game: Game, system: StarSystem) -> None:
    """Make sure the system's planets exist (draw a card, or generate)."""
    if system.planets is not None:
        return
    if game.settings.star_source == "random":
        system.planets = generate_planets(game, system.color)
        return
    deck = game.decks[system.color]
    if not deck:
        raise RuntimeError(f"{system.color} star deck is empty")
    card_id = deck.pop(0)
    card = next(c for c in rules.star_cards()["decks"][system.color] if c["id"] == card_id)
    system.planets, system.card_id = _planets_from_card(card), card_id


# -- exploration ---------------------------------------------------------------------

def _fleets_here(game: Game, pid: str, hex_label: str) -> list[Fleet]:
    return sorted((f for f in game.fleets.values() if f.owner == pid and f.hex == hex_label), key=lambda f: f.id)


def explore(game: Game, gmap: GameMap, skips: dict[str, set[str]] | None = None) -> list[dict]:
    """Resolve exploration for every player. Returns events, each addressed to one player."""
    skips = skips or {}
    events: list[dict] = []
    # (player, hex) pairs: a ship of the player stopped in a star hex this turn.
    jobs: set[tuple[str, str]] = set()
    for f in game.fleets.values():
        if f.hex is None or f.arrived_turn != game.turn:
            continue
        if not gmap.is_star(hexgrid.parse(f.hex)):
            continue
        if game.player(f.owner).status != "active":
            continue
        if f.hex in skips.get(f.owner, set()):
            continue
        jobs.add((f.owner, f.hex))

    for pid, hex_label in sorted(jobs):
        system = game.system_at(hex_label)
        fleets = _fleets_here(game, pid, hex_label)
        lost: dict[str, int] = {}
        first_time = pid not in system.explored_by
        escorted = any(f.count(t) for f in fleets for t in WARSHIPS)

        if first_time and not escorted:
            for f in fleets:
                for t in UNARMED:
                    for _ in range(f.count(t)):
                        if game.rng.roll(6, f"explore risk {pid} {hex_label}") == 1:
                            f.ships[t] -= 1
                            lost[t] = lost.get(t, 0) + 1
                    if f.ships.get(t) == 0:
                        del f.ships[t]
            for f in fleets:
                if not f.ships:
                    del game.fleets[f.id]
            fleets = [f for f in fleets if f.id in game.fleets]

        if not fleets:
            events.append({"type": "exploration_failed", "player": pid, "hex": hex_label, "lost": lost})
            continue

        was_new = system.planets is None
        reveal_system(game, system)
        if first_time:
            system.explored_by.append(pid)
        events.append({
            "type": "explored", "player": pid, "hex": hex_label, "star": system.name, "color": system.color,
            "first_time": first_time, "card_drawn": was_new, "lost": lost,
            "planets": [{"type": p.type, "capacity": p.capacity, "mineral_rich": p.mineral_rich} for p in system.planets],
            "contacts": _contacts(game, pid, system),
        })
    return events


def _contacts(game: Game, pid: str, system: StarSystem) -> dict:
    ships = []
    for f in sorted(game.fleets.values(), key=lambda f: f.id):
        if f.hex == system.hex and f.owner != pid:
            ships.append({"owner": f.owner, "ships": dict(f.ships), "task_force": f.is_task_force})
    colonies = []
    for i, pl in enumerate(system.planets or []):
        c = pl.colony
        if c and c.owner != pid:
            colonies.append({"owner": c.owner, "planet": i, "shield": c.shield})
    return {"ships": ships, "colonies": colonies}


def sightings(game: Game, movement_events: list[dict]) -> list[dict]:
    """Tell colony owners about enemy fleets that entered a star hex holding their colony this turn."""
    out = []
    for e in movement_events:
        if e["type"] != "move":
            continue
        f = game.fleets.get(e["fleet"])
        system = game.system_at(e["to"])
        if f is None or system is None or not system.planets:
            continue
        owners = sorted({pl.colony.owner for pl in system.planets if pl.colony and pl.colony.owner != f.owner})
        for owner in owners:
            out.append({"type": "sighting", "player": owner, "hex": e["to"], "star": system.name,
                        "fleet_owner": f.owner, "ships": dict(f.ships)})
    return out
