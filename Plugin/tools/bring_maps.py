"""Copies the maps that come with the live game into the pack: .venv/bin/python -m games.starfall.bring_maps [folder of map files]"""
import json
import sys
from pathlib import Path

from .translate import map_from_old

ROOT = Path(__file__).resolve().parents[2]
TO = Path(__file__).parent / "pack" / "maps"


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "StellarConquest" / "Server" / "data" / "maps"
    for f in sorted(folder.glob("*.json")):
        (TO / f.name).write_text(json.dumps(map_from_old(json.loads(f.read_text())), indent=1, ensure_ascii=False) + "\n")
        print(f.stem)


if __name__ == "__main__":
    main()
