"""The game engine inside the test process, with Sun Barons' plugin: the same code as in its own program, reached the way housekeeping and the
page reach it. Without the engine (it is not in this repository, see local/engine.py) tests that play are skipped."""
import json
import sys
import tempfile

import pytest

from app.engine import GAME, Engine, EngineError
from local.engine import PLUGIN, NoEngine, folder

KEY = b"k" * 40
PLAYED = ("view", "map", "report", "route", "orders", "production", "reorganize", "rename", "opening", "end_turn")      # what the page asks the engine


class Quiet:
    def info(self, *a, **k): pass
    def error(self, event, **k):
        if event not in ("news_not_taken",):
            raise AssertionError((event, k))


class Direct:
    """The plugin, without a process of its own."""
    version = None

    def of(self, run):
        return self

    def call(self, name, body=None):
        from server.plugins import PluginError
        from starfall.plugin import PLUGIN as P
        status, out = P.reply(name, json.loads(json.dumps(body or {})))
        if status != 200:
            raise PluginError(status, out.get("error", "fault"), out.get("problems", []))
        return json.loads(json.dumps(out))


class Here(Engine):
    """`away = True`: as if it could not be reached."""

    def __init__(self):
        super().__init__("http://engine.invalid", "")
        self.calls, self.away = None, False

    def _start(self):
        try:
            at = folder()
        except NoEngine as e:
            pytest.skip(str(e))
        for p in (str(PLUGIN.parent), str(at)):
            if p not in sys.path:
                sys.path.append(p)
        from gamekit.store import Store
        from server import passes
        from server.calls import Calls
        from server.news import News
        from server.runs import Runs
        self.key = passes.key_of(KEY, GAME)
        self.folder = tempfile.TemporaryDirectory()
        self.store = Store(folder=self.folder.name)
        news = News(self.store, Quiet(), KEY, {GAME: "x"}, background=lambda: None)
        self.runs = Runs({GAME: Direct()}, self.store, Quiet(), news)
        self.calls = Calls(self.runs, KEY)

    def answer(self, method, path, body, given):
        """As its web server answers: (status, body)."""
        from server.plugins import PluginError
        path, _, q = path.partition("?")
        try:
            from urllib.parse import parse_qs
            return 200, json.loads(json.dumps(self.calls.answer(method, path, parse_qs(q), json.loads(json.dumps(body)), given)))
        except PluginError as e:
            return e.status, {"error": e.code, "problems": e.problems}

    def call(self, method, path, body=None):
        if self.calls is None:
            self._start()
        if self.away:
            raise EngineError(503, "engine_unreachable", ["away"])
        status, out = self.answer(method, path, body, self._pass(who="housekeeping"))
        if status != 200:
            raise EngineError(status, out["error"], out["problems"])
        return out

    def seat_pass(self, *a):
        if self.calls is None:
            self._start()
        return super().seat_pass(*a)

    def is_engine(self, given):
        if self.calls is None:
            self._start()
        return super().is_engine(given)

    def tell(self, svc):
        """Bring the news that is waiting."""
        for rid, _ in self.store.query("news"):
            news, version = self.store.read("news", rid)
            assert svc.engine_news(self._pass(who="engine"), news) == (200, {"ok": True})
            self.store.delete("news", rid, version)


def edit(svc, gid):
    """The saved game at the engine, to change in a test: `with edit(svc, gid) as g:` gives gamekit's Game."""
    from contextlib import contextmanager

    @contextmanager
    def going():
        svc.engine.calls or svc.engine._start()
        from gamekit.state import Game
        g = Game.from_dict(svc.engine.runs.state(gid))
        yield g
        svc.engine.store.put(f"run#{gid}", "state", g.to_dict())
    return going()


def page(svc, u, gid, action, body=None, query=None, tell=True):
    """What the page does for one action, as in Client/src/lib/game/game.svelte.ts: play goes to the engine, the rest to housekeeping."""
    if action not in PLAYED:
        return svc.play(u, gid, action, body or {}, query)
    st, mine = svc.play(u, gid, "game", {})
    if st != 200 or mine["game"].get("tutorial") and action == "end_turn":
        return svc.play(u, gid, action, body or {}) if st == 200 else (st, mine)
    at, e = f"/runs/{gid}", svc.engine
    if action == "view":
        st, v = e.answer("GET", at + "/view", None, mine["pass"])
        if st == 200:
            v["game"] = mine["game"] | {"ready": v["ready"], "waiting": v["waiting"]}
            for r in (v["result"] or {}).get("table", []):
                r |= mine["game"]["people"][r["player"]]
        return st, v
    if action == "report":
        st, out = e.answer("GET", at + "/report", None, mine["pass"])
        turns = []
        for t in out["events"]:
            if turns and turns[-1]["turn"] == t["turn"]:
                turns[-1]["events"] += t["events"]
            else:
                turns.append(t)
        return st, {"turns": turns[::-1]}
    st, out = e.answer("POST", f"{at}/ask/{action}", {**(body or {}), **(query or {})}, mine["pass"])
    if tell:
        e.tell(svc)
    return st, out
