"""Create a new game and apply the opening purchase."""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Optional

from . import advantages, capital, identity, neutral, fleets as fleetnames
from . import gamemap, rules
from .rng import GameRng, new_seed
from .state import AI_LEVELS, Colony, Fleet, Game, Planet, Player, Settings, StarSystem

DEFAULT_ENTRIES = {2: [1, 3], 3: [1, 2, 3], 4: [1, 2, 3, 4]}     # on a map with 4 entries (the original board)
MAX_PLAYERS = 12
HOME_MIN_CAPACITY = 60  # space_gamer_2 home planet: a terran planet of at least this capacity


@dataclass
class Seat:
    name: str
    user_id: Optional[str] = None      # None for AI seats
    ai_level: Optional[str] = None     # "cowardly" | "cautious" | "balanced" | "aggressive" | "random"; None for humans
    race: Optional[str] = None         # race id, "human", or None (no preference); used when race_choice is "pick"
    human_name: Optional[str] = None   # a Human's own name and color
    human_color: Optional[str] = None


class SetupError(ValueError):
    pass


def _planets_from_card(card: dict) -> list[Planet]:
    return [Planet(p["type"], p["capacity"], p["mineral_rich"]) for p in card["planets"]]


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


def create_game(settings: Settings, seats: list[Seat], seed: Optional[str] = None, game_id: Optional[str] = None,
                gmap: Optional[gamemap.GameMap] = None) -> Game:
    gmap = gmap or gamemap.load(settings.map_id)
    top = min(gmap.max_players, len(gmap.entries), MAX_PLAYERS)
    if not 2 <= len(seats) <= top:
        raise SetupError(f"this map takes 2 to {top} players")
    if not gmap.star_cards:
        settings.star_source = "random"                 # the card decks belong to the original map (R42-4)
    if settings.star_source not in ("cards", "random"):
        raise SetupError("star_source must be 'cards' or 'random'")
    if settings.scenario not in ("standard", "space_gamer_2"):
        raise SetupError("unknown scenario")
    valid_optional = {r["id"] for r in rules.optional_rules()["rules"]}
    bad = set(settings.optional_rules) - valid_optional
    if bad:
        raise SetupError(f"unknown optional rules: {sorted(bad)}")

    entries = settings.entries or default_entries(len(gmap.entries), len(seats))
    if len(entries) != len(seats) or len(set(entries)) != len(entries) or not set(entries) <= set(gmap.entries):
        raise SetupError(f"entries must be distinct numbers from 1-{len(gmap.entries)}, one per seat")

    rng = GameRng(seed or new_seed())

    # Systems and (for card games) shuffled decks.
    systems = {
        s.name: StarSystem(s.name, s.color)
        for s in sorted(gmap.stars.values(), key=lambda s: s.name)
    }
    decks: dict[str, list[str]] = {}
    if settings.star_source == "cards":
        for color in gamemap.STAR_COLORS:
            ids = [c["id"] for c in rules.star_cards()["decks"][color]]
            decks[color] = rng.shuffle(ids, f"shuffle {color} deck")

    players = []
    for i, seat in enumerate(seats):
        level = seat.ai_level
        if level == "random":
            level = rng.choice(list(AI_LEVELS), f"ai level seat {i}")
        if level is not None and level not in AI_LEVELS:
            raise SetupError(f"bad ai level {level!r}")
        if level is None and seat.user_id is None:
            raise SetupError(f"seat {i} is neither human nor AI")
        players.append(Player(
            id=f"p{i + 1}", name=seat.name, seat=i, entry=entries[i],
            user_id=seat.user_id, ai_level=level,
        ))

    game = Game(
        id=game_id or uuid.uuid4().hex,
        engine_version=rules.ENGINE_VERSION,
        settings=settings,
        players=players,
        systems=systems,
        fleets={},
        decks=decks,
        rng=rng,
    )
    try:
        identity.assign(game, [{"race": s.race, "name": s.human_name, "color": s.human_color} for s in seats])
    except ValueError as e:
        raise SetupError(str(e)) from e
    advantages.start(game)                                  # rule G: Beavers start with Industrial Technology
    neutral.place_guards(game, gmap)                        # rule H2: five neutral dreadnoughts at Draconis
    if "secret_target" in settings.win_conditions:          # rule H4: everyone secretly gets another player
        ids = [p.id for p in game.players]
        for _ in range(100):
            order = game.rng.shuffle(list(ids), "secret targets")
            if all(a != b for a, b in zip(ids, order)):
                break
        else:
            order = ids[1:] + ids[:1]
        for p, t in zip(game.players, order):
            p.target = t

    scen = rules.scenarios()[settings.scenario]
    for p in players:
        _add_start_fleet(game, p, scen["fleet"])
        for tech in scen.get("research", []):
            p.techs.append(tech)
        if settings.scenario == "standard":
            p.opening_ip = scen["bonus_ip"]
    if settings.scenario == "space_gamer_2":
        _place_home_colonies(game, gmap, scen)
        for p in players:
            p.opening_done = True
        game.phase = "orders"
    capital.place(game, gmap)                               # Capture the Flag: a capital star per player
    return game



def _add_start_fleet(game: Game, player: Player, fleet: dict) -> None:
    for ship_type, n in fleet.items():
        if n > 0:
            fid = game.new_fleet_id(player.id)
            game.fleets[fid] = Fleet(fid, player.id, {ship_type: n}, None,
                                     name=fleetnames.default_name(game, player.id, {ship_type: n}))


def _place_home_colonies(game: Game, gmap, scen: dict) -> None:
    """Space Gamer #2 start: a 40 million colony on a terran planet at a home yellow star."""
    used = set()
    for p in game.players:
        name = gmap.home_stars.get(p.entry)
        if name not in gmap.stars:
            raise SetupError(f"this map has no home star for entry {p.entry}")
        star = gmap.stars[name]
        if star.name in used:
            raise SetupError("two players share a home star")
        used.add(star.name)
        system = game.systems[star.name]
        # Draw yellow cards until one has a terran planet big enough; the others return to the deck.
        deck = game.decks.get("yellow")
        planets = None
        if deck is not None:
            skipped = []
            while deck:
                cid = deck.pop(0)
                card = next(c for c in rules.star_cards()["decks"]["yellow"] if c["id"] == cid)
                if any(pl["type"] == "terran" and pl["capacity"] >= HOME_MIN_CAPACITY for pl in card["planets"]):
                    planets, system.card_id = _planets_from_card(card), cid
                    break
                skipped.append(cid)
            deck.extend(skipped)
        if planets is None:
            planets = [Planet("terran", 60)]
        system.planets = planets
        home = next(pl for pl in planets if pl.type == "terran" and pl.capacity >= HOME_MIN_CAPACITY)
        home.colony = Colony(owner=p.id, population=scen["home_colony"]["population"])
        system.explored_by.append(p.id)
        for f in game.fleets_of(p.id):  # this start has the fleet already at the home star
            f.pos, f.at = star.pos, star.name


# -- opening purchase ------------------------------------------------------

def apply_opening_purchase(game: Game, player_id: str, buy: dict) -> None:
    """Spend the 25 bonus IP before turn 1.

    buy = {"scouts": n, "corvettes": n, "research": {tech_id: ip, ...}}
    Only scouts, corvettes and level 1 research. Two scouts cost 5, a single scout 3.
    Unspent IP is lost.
    """
    p = game.player(player_id)
    if p.opening_done:
        raise SetupError("opening purchase already made")
    std = rules.standard()
    items = rules.game_research(game)

    scouts = int(buy.get("scouts", 0))
    corvettes = int(buy.get("corvettes", 0))
    research = {k: int(v) for k, v in (buy.get("research") or {}).items()}
    if scouts < 0 or corvettes < 0 or any(v < 0 for v in research.values()):
        raise SetupError("negative amounts")
    if corvettes and rules.ship_types(game)["corvette"]["requires"] not in (None, *p.techs):
        raise SetupError("corvettes need Corvette research first in the expanded variant")
    for tech in research:
        if tech not in items:
            raise SetupError(f"unknown research {tech!r}")
        if items[tech]["level"] != 1:
            raise SetupError(f"{tech} is not a level 1 item")
        if tech in p.techs:
            raise SetupError(f"{tech} already owned")

    scout = std["ship_types"]["scout"]
    scout_cost = (scouts // 2) * scout["cost_pair"] + (scouts % 2) * scout["cost"]
    total = scout_cost + corvettes * std["ship_types"]["corvette"]["cost"] + sum(research.values())
    if total > p.opening_ip:
        raise SetupError(f"spending {total} IP, only {p.opening_ip} available")

    for tech, ip in research.items():
        if ip == 0:
            continue
        paid = p.research_paid.get(tech, 0) + ip
        cost = rules.research_cost(items, set(p.techs), tech)
        if paid >= cost:
            p.techs.append(tech)
            p.research_paid.pop(tech, None)
        else:
            p.research_paid[tech] = paid

    for ship_type, n in (("scout", scouts), ("corvette", corvettes)):
        if n:
            fleet = next((f for f in game.fleets_of(p.id) if f.pos is None and list(f.ships) == [ship_type]), None)
            if fleet:
                fleet.ships[ship_type] += n
            else:
                fid = game.new_fleet_id(p.id)
                game.fleets[fid] = Fleet(fid, p.id, {ship_type: n}, None,
                                         name=fleetnames.default_name(game, p.id, {ship_type: n}))
    p.opening_ip = 0
    p.opening_done = True
    if all(pl.opening_done for pl in game.players):
        game.phase = "orders"
