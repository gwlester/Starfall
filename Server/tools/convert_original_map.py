"""Make Server/data/maps/original.json (format 2) from the original board's hex file. Run once; kept for the record.

    Server/.venv/bin/python Server/tools/convert_original_map.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import gamemap  # noqa: E402

src = json.loads((ROOT / "data/maps/source/original-hex.json").read_text())
homes = json.loads((ROOT / "data/scenarios.json").read_text())["space_gamer_2"]["home_stars"]
out = gamemap.from_hex_dict(src, homes, "Draconis")
(ROOT / "data/maps/original.json").write_text(json.dumps(out, indent=1) + "\n")
print(f"{len(out['stars'])} stars, {len(out['clouds'])} cloud discs, {len(out['entries'])} entries")
