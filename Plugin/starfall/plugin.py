"""Starfall as a plugin of the game engine. Its computer players are described by ai.json, which is not part of the pack, so they
can be improved without ending the games that are being played.

The engine starts it as `python -m starfall.plugin`, and AWS calls `handler`."""
import json
from pathlib import Path

from .blocks import fog
from .play import Starfall
from .settler import settler

HERE = Path(__file__).parent
AI = json.loads((HERE / "ai.json").read_text())
PLUGIN = Starfall("starfall", HERE / "pack", knows=fog, ai={k: settler(AI, k) for k in AI["levels"]})
handler = PLUGIN.lambda_handler

if __name__ == "__main__":
    PLUGIN.serve()
