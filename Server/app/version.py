"""The versions of Sun Barons' four parts, each YYYYMMDD.nnnn: the day a part was put on AWS, and how many times that had been done that day
(Infrastructure/scripts/release.py). The page shows them as page/housekeeping/engine/plugin.

A release's package has its version in version.txt, beside this folder. Code that was never released has the day of its newest file, and 0000.
"""
from __future__ import annotations

import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEPT = 30                                                  # seconds that the answer of the engine is good for


def own(folder: Path = HERE, stamp: Path = HERE.parent / "version.txt") -> str:
    if stamp.is_file():
        return stamp.read_text().strip()
    return time.strftime("%Y%m%d", time.localtime(max(f.stat().st_mtime for f in folder.rglob("*.py")))) + ".0000"


OWN = own()


class Versions:
    """What GET /api/version answers. The engine and the plugin are released by themselves, so they are asked again now and then."""
    _others, _asked = None, 0.0

    def versions(self):
        from .engine import EngineError
        if self._others is None or time.monotonic() - self._asked > KEPT:
            try:
                about = self.engine.call("GET", "/about") if self.engine else {}
                self._others = {"engine": about.get("engine"), "plugin": about.get("version")}
            except EngineError:
                self._others = {"engine": None, "plugin": None}
            self._asked = time.monotonic()
        return 200, {"housekeeping": OWN, **self._others}
