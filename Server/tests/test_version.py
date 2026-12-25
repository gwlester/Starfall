"""The versions of the four parts, as the help page shows them."""
import re

import pytest

import app.storage
from app import version
from app.router import Request, route
from app.service import Service


@pytest.fixture
def svc():
    return Service(app.storage.SqliteStorage(":memory:"))


def ask(svc):
    return route(svc, Request("GET", "/api/version", {}, {}, b"", "1.2.3.4"))


def test_everybody_may_see_the_versions(svc, monkeypatch):
    st, out = ask(svc)
    assert st == 200 and list(out) == ["housekeeping", "engine", "plugin"]
    if out["engine"]:
        assert all(re.fullmatch(r"\d{8}\.\d{4}", v) for v in out.values())
    asked = []
    monkeypatch.setattr(svc.engine, "call", lambda *a: asked.append(a) or {"engine": "20270101.0002", "version": "20270101.0003"})
    assert ask(svc)[1] == out and not asked                                                                  # not asked every time
    svc._asked = -1e9
    assert ask(svc)[1] == {"housekeeping": version.OWN, "engine": "20270101.0002", "plugin": "20270101.0003"}


def test_without_an_engine_the_rest_is_still_told(svc, monkeypatch):
    from app.engine import EngineError

    def away(*a):
        raise EngineError(503, "engine_unreachable", ["away"])
    monkeypatch.setattr(svc.engine, "call", away)
    assert ask(svc) == (200, {"housekeeping": version.OWN, "engine": None, "plugin": None})


def test_a_package_says_its_version(tmp_path):
    (tmp_path / "version.txt").write_text("20270101.0004\n")
    assert version.own(stamp=tmp_path / "version.txt") == "20270101.0004" and re.fullmatch(r"\d{8}\.0000", version.own())
