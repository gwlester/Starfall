"""The plugin's tests need the game engine, which is not in this repository: its folder is $KNG_ENGINE_DIR, or a folder whose name ends in GameEngine next to this
repository. Without it there is nothing to test here."""
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get("KNG_ENGINE_DIR") or next(HERE.parents[1].glob("*GameEngine"), "no-engine"))
os.environ.setdefault("KNG_LOG_DIR", tempfile.mkdtemp(prefix="starfall-plugin-"))
sys.path[:0] = [str(HERE), str(HERE / "tests")]
sys.path.append(str(ENGINE))
if not (ENGINE / "gamekit").is_dir():
    collect_ignore_glob = ["test_*.py"]
