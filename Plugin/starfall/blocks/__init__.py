"""Starfall's building blocks: the steps its turn is made of (pack/sequence.json), and what they share. The game engine's
own (turns, dice, maps, saved games) are in gamekit."""
from gamekit.blocks import SERVICES

from . import ask, barrage, buoys, capital, explore, fog, guard, interdict, mishaps, passages, plagues, prizes, produce, resistance, sites, supply, tally, terraform, trade, travel   # noqa: F401  (each registers its steps)

SERVICES["tally"], SERVICES["names"] = tally, travel.default_name
