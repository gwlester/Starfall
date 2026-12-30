"""The local server over real HTTP: the API, the built client's files, the log, the demo game, HTTPS and the start."""
import http.client
import json
import ssl
import sys
import threading

import pytest

from app import auth
from app.router import MAX_BODY
from app.service import Service
from app.storage import SqliteStorage
from local import engine
from local import server


@pytest.fixture
def build(tmp_path, monkeypatch):
    d = tmp_path / "build"
    (d / "_app" / "immutable").mkdir(parents=True)
    (d / "200.html").write_text("<p>app</p>")
    (d / "index.html").write_text("<p>front</p>")
    (d / "how-to-play").mkdir()
    (d / "how-to-play.html").write_text("<p>guides</p>")
    (d / "how-to-play" / "battles.html").write_text("<p>battles</p>")
    (d / "_app" / "immutable" / "a.js").write_text("1")
    (d / "icon.svg").write_text("<svg/>")
    (d / "notes.xyz").write_text("private")
    (tmp_path / "secret.txt").write_text("no")
    monkeypatch.setattr(server, "APP_DIR", d)
    return d


@pytest.fixture
def web(build, tmp_path, monkeypatch):
    """Requests to a running server: web(method, path, body, headers) -> (status, headers, bytes)."""
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    monkeypatch.setattr(server, "LOG", server.JsonLog(tmp_path / "logs" / "s.log"))
    svc = Service(SqliteStorage(":memory:"), log=server.log, dev=True)
    monkeypatch.setattr(server.Handler, "svc", svc, raising=False)
    srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    def ask(method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
        c.request(method, path, body, headers or {})
        r = c.getresponse()
        out = r.status, dict(r.getheaders()), r.read()
        c.close()
        return out
    ask.svc, ask.log = svc, tmp_path / "logs" / "s.log"
    yield ask
    srv.shutdown()
    srv.server_close()


def test_the_client_is_served(web, build):
    st, h, b = web("GET", "/")
    assert st == 200 and b == b"<p>front</p>" and h["Cache-Control"] == "no-cache" and h["Content-Type"].startswith("text/html")
    assert web("GET", "/play/abc?x=1")[2] == b"<p>app</p>"                        # the client's own pages
    st, h, b = web("GET", "/_app/immutable/a.js")
    assert b == b"1" and "immutable" in h["Cache-Control"] and h["Content-Type"] == "text/javascript"
    assert web("GET", "/icon.svg")[1]["Content-Type"] == "image/svg+xml"
    assert [web("GET", p)[2] for p in ("/how-to-play", "/how-to-play/battles")] == [b"<p>guides</p>", b"<p>battles</p>"]
    for path in ("/nothing", "/how-to-play/nothing", "/how-to-play/battles/x", "/how-to-play/..", "/missing.js", "/notes.xyz", "/../secret.txt", "/%2e%2e/secret.txt"):
        assert web("GET", path)[0] == 404, path                                   # nor anything outside the build
    (build / "200.html").unlink()
    assert b"not built" in web("GET", "/help")[2]


def test_the_api_and_the_log(web):
    assert json.loads(web("GET", "/api/dev/users")[2])["users"] == ["player1", "player2", "player3"]
    st, h, b = web("POST", "/api/feedback", json.dumps({"text": "Hi"}), {"X-Dev-User": "player1"})
    assert st == 200 and json.loads(b)["ok"] and h["Cache-Control"] == "no-store"
    assert web("POST", "/api/feedback", b"{", {"X-Dev-User": "player1"})[0] == 400
    assert web("POST", "/api/feedback", b"", {"X-Dev-User": "player1", "Content-Length": str(MAX_BODY + 1)})[0] == 400   # too big: not read
    assert web("PUT", "/api/me")[0] == 501
    lines = [json.loads(x) for x in web.log.read_text().splitlines()]
    r = next(x for x in lines if x["event"] == "request" and x["path"] == "/api/feedback")
    assert (r["method"], r["status"], r["user"]) == ("POST", 200, "player1") and r["ms"] >= 0
    assert any(x["event"] == "http_message" for x in lines)


def test_a_crash_is_logged_and_the_server_lives(web, monkeypatch):
    real = server.route
    monkeypatch.setattr(server, "route", lambda *a: 1 / 0)
    with pytest.raises((http.client.HTTPException, ConnectionError)):
        web("GET", "/api/me")
    monkeypatch.setattr(server, "route", real)
    assert web("GET", "/api/me")[0] == 200
    assert "ZeroDivisionError" in web.log.read_text()


def test_the_demo_game(monkeypatch, capsys):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    svc = Service(SqliteStorage(":memory:"), dev=True)
    gid = server.make_demo(svc)
    m = svc.store.get_game(gid)["meta"]
    assert m["status"] == "running" and [s["user"] for s in m["seats"]] == ["player1", "player2", "player3", None]
    assert server.make_demo(svc) is None                                          # one is enough
    monkeypatch.setattr(server, "SEATS", ["ai:genius", "ai:bold"])
    assert server.make_demo(Service(SqliteStorage(":memory:"), dev=True)) is None
    assert "Demo game not created" in capsys.readouterr().out


def test_the_log_is_optional_and_the_address_falls_back(monkeypatch):
    monkeypatch.setattr(server, "LOG", None)
    server.log("nothing")
    assert server.lan_ip()

    def none(*_a):
        raise OSError
    monkeypatch.setattr(server.socket, "socket", none)
    assert server.lan_ip() == "127.0.0.1"


class Stop(BaseException):
    pass


def test_the_loops_outlive_an_error(tmp_path, monkeypatch):
    log = tmp_path / "s.log"
    monkeypatch.setattr(server, "LOG", server.JsonLog(log))
    slept = []

    def sleep(s):
        slept.append(s)
        if len(slept) > 3:
            raise Stop
    monkeypatch.setattr(server.time, "sleep", sleep)

    class Svc:
        n = 0

        def daily(self):
            self.n += 1
            if self.n == 1:
                raise ValueError("daily broke")

        def check_deadlines(self):
            self.n += 1
            if self.n == 1:
                raise ValueError("deadlines broke")
            return ["g1"]
    for loop in (server.daily_loop, server.deadline_loop):
        slept.clear()
        s = Svc()
        with pytest.raises(Stop):
            loop(s)
        assert s.n >= 3
        assert all(0 < x <= 86401 for x in slept)
    text = log.read_text()
    assert "daily broke" in text and "deadlines broke" in text and "deadline_resolved" in text


@pytest.fixture
def start(tmp_path, build, monkeypatch):
    """main() with the given arguments and settings, stopped as soon as it would serve (as by Ctrl+C)."""
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    monkeypatch.setattr(server, "LOG_PATH", tmp_path / "s.log")
    monkeypatch.setattr(server, "DB_PATH", tmp_path / "data" / "s.db")
    monkeypatch.setattr(server, "TLS_DIR", tmp_path / "tls")
    monkeypatch.setattr(server, "LOG", None)
    monkeypatch.setattr(server, "daily_loop", lambda svc: None)
    monkeypatch.setattr(server, "deadline_loop", lambda svc: None)
    monkeypatch.setattr(server.Handler, "secure", False)
    monkeypatch.setattr(server.Handler, "svc", None, raising=False)
    made = []

    class Srv(server.ThreadingHTTPServer):
        def __init__(self, address, handler):
            super().__init__(("127.0.0.1", 0), handler)                         # any free port, this computer only
            made.append(self)

        def serve_forever(self):
            raise KeyboardInterrupt
    monkeypatch.setattr(server, "ThreadingHTTPServer", Srv)

    def go(*args, **env):
        for k, v in env.items():
            monkeypatch.setenv(k, v)
        monkeypatch.setattr(sys, "argv", ["server", *args])
        server.main()
        return server.Handler.svc
    yield go
    for s in made:
        s.server_close()


def has_engine() -> bool:
    try:
        return bool(engine.folder())
    except engine.NoEngine:
        return False


needs_engine = pytest.mark.skipif(not has_engine(), reason="needs the game engine")


@needs_engine
def test_starting_the_server(start, capsys):
    svc = start()
    out = capsys.readouterr().out
    assert not svc.dev and svc.cloud is None and svc.mailer is None
    assert "First user created" in out and "http://localhost:8200" in out and "DEV MODE" not in out


@needs_engine
def test_starting_the_dev_server_with_https_and_the_aws_screens(start, capsys, tmp_path):
    svc = start("--dev", "--https", STARFALL_MODE="aws")
    out = capsys.readouterr().out
    assert "https://localhost" in out and "DEV MODE" in out and "Demo game" in out and server.Handler.secure
    assert svc.cloud.cognito.verify("a.b.c") is None                              # no tokens on the offline sign-in
    svc.cloud.cognito.delete_user("x"), svc.cloud.cognito.reset_password("x")
    assert (tmp_path / "tls" / "key.pem").stat().st_mode & 0o777 == 0o600
    first = (tmp_path / "tls" / "cert.pem").read_bytes()
    assert isinstance(server.tls_context(), ssl.SSLContext) and (tmp_path / "tls" / "cert.pem").read_bytes() == first    # made once


def test_the_aws_screens_are_for_the_dev_server(start):
    with pytest.raises(SystemExit, match="dev server only"):
        start(STARFALL_MODE="aws")
