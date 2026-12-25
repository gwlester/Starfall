"""Copies the maps that come with Starfall from the server into the pack: PYTHONPATH=Plugin:<folder of the game engine> python Plugin/tools/bring_maps.py"""
import json
from pathlib import Path

from starfall.translate import map_from_old

ROOT = Path(__file__).resolve().parents[2]
FROM, TO = ROOT / "Server" / "data" / "maps", ROOT / "Plugin" / "starfall" / "pack" / "maps"


def main() -> None:
    for f in sorted(FROM.glob("*.json")):
        (TO / f.name).write_text(json.dumps(map_from_old(json.loads(f.read_text())), indent=1, ensure_ascii=False) + "\n")
        print(f.stem)


if __name__ == "__main__":
    main()
