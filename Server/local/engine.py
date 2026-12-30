"""The game engine beside the local server, as on AWS: a program of its own, with Sun Barons' plugin (Plugin/starfall).

The engine is not part of this repository. Its folder is $KNG_ENGINE_DIR, or a folder next to this repository whose name ends in GameEngine. To use one that runs
already, give its address and our key: STARFALL_ENGINE and STARFALL_ENGINE_KEY.
"""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

from app.engine import GAME, Engine

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "Plugin" / GAME


class NoEngine(Exception):
    pass


def folder() -> Path:
    at = Path(os.environ.get("KNG_ENGINE_DIR") or next(ROOT.parent.glob("*GameEngine"), "no-engine"))
    if not (at / "server" / "__main__.py").is_file():
        raise NoEngine(f"the game engine is not in {at}; set KNG_ENGINE_DIR to its folder")
    return at


def _server_key(data: Path) -> str:
    f = data / "engine.key"
    if not f.exists():
        data.mkdir(parents=True, exist_ok=True)
        with open(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
            out.write(secrets.token_hex(32))
    return f.read_text().strip()


class Running:
    """The engine's process. `client` is our line to it, and `url` its address on this computer."""

    def __init__(self, data: Path, news: str, logs: Path | None = None):
        """`news`: the address (on this computer) where the engine finds us."""
        at = folder()
        env = {**os.environ, "KNG_SERVER_KEY": _server_key(data), "KNG_PLUGINS": str(PLUGIN), "KNG_HOUSEKEEPING": json.dumps({GAME: news}),
               **({"KNG_LOG_DIR": str(logs)} if logs else {})}
        key = subprocess.run([sys.executable, "-m", "server.passes", "key", GAME], cwd=at, env=env, capture_output=True, text=True, check=True).stdout.strip()
        self.proc = subprocess.Popen([sys.executable, "-m", "server", "--port", "0", "--data", str(data.resolve() / "engine")], cwd=at, env=env, stdout=subprocess.PIPE, text=True)
        self.url = self.proc.stdout.readline().strip()
        if not self.url.startswith("http://"):
            self.proc.kill()
            raise NoEngine("the game engine did not start; see its log")
        self.client = Engine(self.url, key)

    def stop(self) -> None:
        self.proc.terminate()
        try:
            self.proc.wait(20)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
