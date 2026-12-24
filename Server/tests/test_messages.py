"""Messages from the admins to a user, and the terms of service everyone agrees to on AWS."""
from pathlib import Path

import pytest

from app.router import Request, route
from app.terms import VERSION
from .test_aws import aws, call, token  # noqa: F401  (the fixture)


@pytest.fixture
def three(aws):  # noqa: F811
    ann, bob, boss = token("ann"), token("bob"), token("boss", groups=["admin"])
    for t in (ann, bob, boss):
        call(aws, "GET", "/api/me", t)
    return aws, ann, bob, boss


def test_an_admin_warns_a_player_who_reads_it(three):
    svc, ann, bob, boss = three
    assert call(svc, "POST", "/api/admin/messages", ann, {"to": "bob", "text": "hi"})[0] == 403
    assert call(svc, "GET", "/api/admin/messages", ann)[0] == 403
    for bad in ({"to": "bob", "text": "  "}, {"to": "nobody", "text": "x"}, {"to": "bob", "text": "x" * 2001},
                {"to": "bob", "text": "x", "kind": "odd"}, {"to": svc.system_user()["name"], "text": "x"}):
        assert not call(svc, "POST", "/api/admin/messages", boss, bad)[1]["ok"]
    assert call(svc, "POST", "/api/admin/messages", boss, {"to": "bob", "text": "Be kind.", "kind": "warning"})[1]["ok"]
    assert call(svc, "GET", "/api/notices", ann)[1]["notices"] == []
    n, = call(svc, "GET", "/api/notices", bob)[1]["notices"]
    assert (n["kind"], n["text"], n["warning"]) == ("admin_message", "Be kind.", True) and "by" not in n
    m, = call(svc, "GET", "/api/admin/messages", boss)[1]["messages"]
    assert (m["to"], m["by"], m["read"]) == ("bob", "boss", None)
    assert call(svc, "POST", "/api/notices/dismiss", ann, {"id": n["id"]})[0] == 404
    assert call(svc, "POST", "/api/notices/dismiss", bob, {"id": n["id"]})[0] == 200
    assert call(svc, "GET", "/api/admin/messages", boss)[1]["messages"][0]["read"]


def test_a_reply_goes_to_who_sent_the_feedback(three):
    svc, ann, bob, boss = three
    call(svc, "POST", "/api/feedback", ann, {"kind": "idea", "text": "More stars", "context": ""})
    f, = call(svc, "GET", "/api/admin/feedback", boss)[1]["feedback"]
    r = {"feedback": f["id"], "to": "bob", "text": "Coming.", "kind": "reply", "done": True}
    assert call(svc, "POST", "/api/admin/messages", boss, r)[1]["ok"]
    assert call(svc, "GET", "/api/notices", bob)[1]["notices"] == []
    assert call(svc, "GET", "/api/notices", ann)[1]["notices"][0]["about"] == "More stars"
    f, = call(svc, "GET", "/api/admin/feedback", boss)[1]["feedback"]
    assert f["done"] and f["replied"]
    assert call(svc, "POST", "/api/admin/messages", boss, r | {"feedback": 999})[0] == 404


def test_deleting_an_account_removes_messages_to_it_and_its_name_from_ones_it_sent(three):
    svc, ann, bob, boss = three
    call(svc, "POST", "/api/admin/messages", boss, {"to": "ann", "text": "one"})
    call(svc, "POST", "/api/admin/messages", boss, {"to": "bob", "text": "two"})
    svc.delete_user("ann", "test")
    svc.delete_user("boss", "test")
    m, = svc.store.list_messages()
    assert m["text"] == "two" and m["by"] != "boss"


def test_nothing_works_until_the_terms_are_agreed_to(three):
    svc, ann, bob, boss = three
    svc.terms_version = "v1"
    assert call(svc, "GET", "/api/me", ann)[1]["terms_needed"] == "v1"
    for who in (ann, boss):
        for method, path in (("GET", "/api/games"), ("POST", "/api/games"), ("GET", "/api/admin/users"), ("POST", "/api/feedback")):
            st, out = call(svc, method, path, who)
            assert st == 403 and out["terms"]
    assert not call(svc, "POST", "/api/me/terms", ann, {"version": "v0"})[1]["ok"]
    assert call(svc, "GET", "/api/games", ann)[0] == 403
    assert call(svc, "POST", "/api/me/terms", ann, {"version": "v1"})[1]["ok"]
    assert call(svc, "GET", "/api/me", ann)[1]["terms_needed"] is None
    assert call(svc, "GET", "/api/games", ann)[0] == 200
    agreed = svc.store.get_user("ann")["terms"]
    assert agreed["version"] == "v1" and agreed["at"] and agreed["ip"] == "1.2.3.4"
    assert "terms" not in call(svc, "GET", "/api/me", ann)[1]["user"]
    call(svc, "POST", "/api/me/terms", boss, {"version": "v1"})
    seen = {x["name"]: x["terms"] for x in call(svc, "GET", "/api/admin/users", boss)[1]["users"]}
    assert seen["ann"] == agreed and seen["bob"] is None                          # only the admins see it
    svc.terms_version = "v2"                              # changed terms: everyone is asked again
    assert call(svc, "GET", "/api/games", ann)[0] == 403


def test_guests_are_not_asked_and_may_leave_without_agreeing(three):
    svc, ann, bob, boss = three
    svc.terms_version = "v1"
    guest = call(svc, "POST", "/api/guest")[1]["token"]
    assert call(svc, "GET", "/api/tutorials", guest)[0] == 200
    st, out = call(svc, "POST", "/api/me/delete", token("ann", auth_time=1))      # reaches the "sign in again" check
    assert not out.get("terms") and not out.get("ok"), (st, out)


def test_a_server_of_your_own_has_no_terms():
    from app.service import Service
    from app.storage import SqliteStorage
    svc = Service(SqliteStorage(":memory:"), dev=True)
    assert svc.terms_version is None
    assert route(svc, Request("GET", "/api/games", {}, {"x-dev-user": "player1"}, b"", "1.2.3.4"))[0] == 200


def test_the_page_players_agree_to_has_the_servers_version():
    page = Path(__file__).parents[2] / "Client/src/lib/terms.ts"
    assert f"TERMS_VERSION = '{VERSION}'" in page.read_text()


def test_a_player_finds_read_messages_and_dismissed_announcements_again(three):
    svc, ann, bob, boss = three
    for kind, text in (("message", "One"), ("warning", "Two")):
        call(svc, "POST", "/api/admin/messages", boss, {"to": "bob", "text": text, "kind": kind})
    call(svc, "POST", "/api/admin/announcements", boss, {"text": "Welcome"})
    call(svc, "POST", "/api/admin/announcements", boss, {"text": "Over", "start": 1, "end": 2})
    gone = svc._send_message("bob", "starfall", "message", "Replaced before it was read")
    svc._withdraw_message("bob", gone)
    two, one = call(svc, "GET", "/api/notices", bob)[1]["notices"]
    call(svc, "POST", "/api/notices/dismiss", bob, {"id": one["id"]})
    call(svc, "POST", "/api/notices/dismiss", bob, {"system_id": call(svc, "GET", "/api/notices", bob)[1]["system"][0]["id"]})
    out = call(svc, "GET", "/api/messages", bob)[1]
    assert {(m["text"], m["kind"], bool(m["read"])) for m in out["messages"]} == {("One", "message", True), ("Two", "warning", False)}
    assert [(n["text"], n["dismissed"]) for n in out["announcements"]] == [("Welcome", True)]
    assert not any("by" in m for m in out["messages"] + out["announcements"])
    other = call(svc, "GET", "/api/messages", ann)[1]
    assert other["messages"] == [] and [n["dismissed"] for n in other["announcements"]] == [False]
    assert route(svc, Request("GET", "/api/messages"))[0] == 401
