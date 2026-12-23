"""Seed the click-through tests' fresh database before the server starts: player3 is an admin (the dev users are not)."""
import sys
import time

from app import auth
from app.storage import SqliteStorage

store = SqliteStorage(sys.argv[1])
store.put_user({"name": "player3", "email": "player3@example.invalid", "roles": list(auth.ROLES),
                "pw_hash": auth.hash_password("player3-dev"), "system_auth": False, "disabled": False,
                "created": time.time(), "last_seen": None})
