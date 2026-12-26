"""The API's account, admin, announcement, map and theme calls: what they do, and what they refuse."""
import os
import json

import pytest

from .engine_here import edit, page  # noqa: F401
from app import auth, passkeys
from app.service import Service, cognito_via
from app.storage import SqliteStorage
from .api import Api
from .test_maps import made
from .test_themes import theme


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    a = Api()
    a.user("ann")
    a.user("bob", "join")
    return a


# -- requests -------------------------------------------------------------------------------------------------
def test_unknown_calls_bad_bodies_and_methods(api):
    assert api.get("/api/nope", "ann")[0] == 404 and api.post("/api/nope", "ann")[0] == 404
    assert api.post("/api/games", "ann", raw=b"{not json")[0] == 400
    assert api.call("DELETE", "/api/games", "ann")[0] == 405
    assert api.post("/api/games", None, {})[0] == 401
    assert api.get("/api/dev/users")[1] == {"users": []}


GETS = ["/api/games", "/api/tutorials", "/api/notices", "/api/me/passkeys", "/api/maps", "/api/themes", "/api/games/abc", "/api/g/abc/view",
        "/api/g/abc/chat"]


@pytest.mark.parametrize("path", GETS)
def test_visitors_see_nothing_of_the_players(api, path):
    st, out = api.get(path)
    assert st in (401, 404), out


ADMIN_GETS = ["users", "feedback", "announcements", "games", "quick_settings", "maps", "themes", "messages"]
ADMIN_POSTS = ["users/bob", "users/bob/reset", "feedback/1", "announcements", "announcements/1/delete", "games/abc/end", "quick_settings", "quick",
               "maps/abc/review", "themes/abc/review", "messages"]


@pytest.mark.parametrize("path", ADMIN_GETS)
def test_admin_lists_are_for_admins(api, path):
    assert api.get("/api/admin/" + path, "ann")[0] == 403
    assert api.get("/api/admin/" + path, "boss")[0] == 200


@pytest.mark.parametrize("path", ADMIN_POSTS)
def test_admin_changes_are_for_admins(api, path):
    before = api.svc.store.get_user("bob")
    assert api.post("/api/admin/" + path, "ann", {"roles": ["admin"], "disabled": True, "text": "x", "to": "bob"})[0] == 403
    assert api.svc.store.get_user("bob") == before


# -- your own account -------------------------------------------------------------------------------------------
def test_signing_in_and_out(api):
    st, out = api.post("/api/signin", body={"name": "ann", "password": "password123"})
    assert out["ok"] and api.get("/api/me", out["token"])[1]["user"]["name"] == "ann"
    assert api.post("/api/signout", out["token"])[1]["ok"]
    assert api.get("/api/me", out["token"])[1]["user"] is None
    assert api.post("/api/signout")[1]["ok"]                                   # already out
    new = api.post("/api/signup", body={"name": "cara", "email": "c@x.org", "password": "password123", "display": "Cara C"})[1]
    assert new["ok"] and new["user"]["display"] == "Cara C"


def test_an_expired_session_is_gone(api):
    s = auth.new_session("ann") | {"expires": 1}
    api.svc.store.put_session(s)
    assert api.get("/api/me", s["token"])[1]["user"] is None
    assert api.svc.store.get_session(s["token"]) is None


def test_changing_the_password(api):
    pw = "/api/me/password"
    api.refused(pw, "ann", {"current": "wrong", "new": "longenough"}, "wrong")
    api.refused(pw, "ann", {"current": "password123", "new": "short"}, "at least")
    api.ok(pw, "ann", {"current": "password123", "new": "another-one"})
    assert not api.svc.signin("ann", "password123", local=True)[1]["ok"]
    assert api.svc.signin("ann", "another-one", local=True)[1]["ok"]
    api.refused(pw, "boss", {"current": "x", "new": "longenough"}, "computer's account password")


def test_the_display_name(api):
    api.ok("/api/me/display", "ann", {"display": "  Ann   the  Bold "})
    assert api.svc.display_of("ann") == "Ann the Bold" and api.svc.display_of(None) is None
    api.refused("/api/me/display", "ann", {"display": "x" * 60})


def test_calls_on_behalf_of_nobody(api):
    s = api.svc
    for r in (s.change_password(None, "a", "b", True), s.set_display(None, "x"), s.claim_guest(None, ""), s.feedback(None, None, {}),
              s.list_games(None), s.get_lobby(None, "x"), s.notices(None), s.dismiss(None), s.maps_list(None), s.themes_list(None),
              s.passkeys_list(None), s.passkey_add_begin(None, ""), s.passkey_add_finish(None, "", {}, ""), s.passkey_delete(None, ""),
              page(s, None, "x", "view", {}), s.chat(None, "x", "chat", {})):
        assert r[0] == 401
    assert s.delete_account(None, "")[0] == 403 and s.delete_account(s.system_user(), "")[0] == 403


def test_a_guest_brings_lessons_to_an_account(api):
    guest = api.post("/api/guest")[1]["token"]
    lesson = api.ok("/api/tutorial", guest, {})["id"]
    assert api.post("/api/me/claim_guest", "ann", {"token": "nonsense"})[1] == {"ok": False}
    assert api.post("/api/me/claim_guest", "ann", {"token": api.tokens["bob"]})[1] == {"ok": False}
    api.ok("/api/me/claim_guest", "ann", {"token": guest})
    assert api.svc.store.get_game(lesson)["meta"]["creator"] == "ann"
    assert api.get("/api/me", guest)[1]["user"] is None


# -- passkeys --------------------------------------------------------------------------------------------------
def test_passkey_refusals(api, monkeypatch):
    begin, finish = "/api/me/passkeys/begin", "/api/me/passkeys/finish"
    assert api.get("/api/me/passkeys", "ann")[1] == {"available": True, "passkeys": []}
    for origin, says in ((None, "no origin"), ("https://10.0.0.5:8200", "not an IP"), ("http://starfall.example", "https")):
        for path, who in ((begin, "ann"), ("/api/passkey/begin", None)):
            out = api.post(path, who, **({"Origin": origin} if origin else {}))[1]
            assert says in out["errors"][0]
    api.refused(finish, "ann", {"id": "gone"}, "too long")
    assert "too long" in api.post("/api/passkey/finish", body={"id": "gone"})[1]["errors"][0]
    api.refused("/api/me/passkeys/delete", "ann", {"id": "none"}, "no such passkey")
    out = api.post(begin, "ann", Origin="https://starfall.example")[1]
    api.svc._challenges()[out["id"]]["expires"] = 0                              # the browser took too long
    api.refused(finish, "ann", {"id": out["id"]}, "too long")
    api.change("ann", passkeys=[{"id": str(i), "name": "k", "created": 1} for i in range(passkeys.MAX_PASSKEYS)])
    assert "at most" in api.post(begin, "ann", Origin="https://starfall.example")[1]["errors"][0]
    monkeypatch.setattr(passkeys, "available", lambda: False)
    api.refused(begin, "ann", {}, "not installed")
    assert "not installed" in api.post("/api/passkey/begin")[1]["errors"][0]


# -- the system password (PAM) ---------------------------------------------------------------------------------
class FakePam:
    """libpam and libc: asks once for the password, as `login` does, and accepts "os-pw" for any user but "nobody"."""

    def __init__(self):
        import ctypes
        self.c, self.ended, self.kept = ctypes, 0, []

        class Fn:
            def __init__(self, f):
                self.f = f

            def __call__(self, *a):
                return self.f(*a)
        real = ctypes.CDLL(None)
        self.calloc, self.strdup = real.calloc, real.strdup
        self.pam_start, self.pam_authenticate, self.pam_end = Fn(self.start), Fn(self.authenticate), Fn(self.end)

    def start(self, service, user, conv, handle):
        self.conv = conv._obj.conv
        return 1 if user == b"nobody" else 0

    def authenticate(self, _handle, _flags):
        c = self.c
        texts = [auth._PamMessage(3, b"hello"), auth._PamMessage(auth.PAM_PROMPT_ECHO_OFF, b"Password:")]
        msgs = (c.POINTER(auth._PamMessage) * 2)(*[c.pointer(t) for t in texts])
        resp = c.POINTER(auth._PamResponse)()
        assert self.conv(2, msgs, c.pointer(resp), None) == 0
        answers = c.cast(resp, c.POINTER(auth._PamResponse))
        assert not answers[0].resp                                               # nothing typed for a message
        return 0 if answers[1].resp == b"os-pw" else 7

    def end(self, _handle, _status):
        self.ended += 1


def test_the_system_password_is_checked_through_pam(monkeypatch):
    pam = FakePam()
    monkeypatch.setattr(auth.ctypes.util, "find_library", lambda name: name)
    monkeypatch.setattr(auth.ctypes, "CDLL", lambda name: pam)
    assert auth.system_password_ok("boss", "os-pw") and not auth.system_password_ok("boss", "guess")
    assert not auth.system_password_ok("nobody", "os-pw")
    assert pam.ended == 2                                                        # closed after every check that began
    monkeypatch.setattr(auth.ctypes.util, "find_library", lambda name: None)
    assert not auth.system_password_ok("boss", "os-pw")                          # no PAM here


def test_stored_passwords_of_an_unknown_kind_never_match():
    assert not auth.check_password("x", None) and not auth.check_password("x", "nonsense")
    assert not auth.check_password("x", "md5$1$00$00")
    assert auth.check_name("guest-1") and auth.check_name("Admin") and auth.check_name("x") and not auth.check_name("ann")


def test_how_a_cognito_account_signs_in():
    assert cognito_via({"identities": json.dumps([{"providerName": "Facebook"}])}) == "facebook"
    assert cognito_via({"identities": "not json"}) == cognito_via({}) == "cognito"


# -- admin: users, announcements, feedback -----------------------------------------------------------------------
def test_admin_changes_users(api):
    u = "/api/admin/users/"
    assert api.post(u + "nobody", "boss", {"roles": []})[0] == 404 and api.post(u + "nobody/reset", "boss")[0] == 404
    api.refused(u + "boss", "boss", {"system_auth": False}, "set a game password first")
    api.refused(u + "boss", "boss", {"disabled": True}, "your own account")
    api.refused(u + "boss", "boss", {"roles": ["join"]}, "your own admin role")
    out = api.ok(u + "bob/reset", "boss")
    assert api.svc.signin("bob", out["password"], local=False)[1]["ok"]
    api.ok(u + "bob", "boss", {"disabled": True})
    assert not api.svc.signin("bob", out["password"], local=False)[1]["ok"]


def test_announcements(api):
    a = "/api/admin/announcements"
    api.refused(a, "boss", {"text": " "})
    api.refused(a, "boss", {"text": "x" * 1001}, "at most")
    api.refused(a, "boss", {"text": "x", "start": "soon"}, "times")
    api.ok(a, "boss", {"text": "Maintenance tonight"})
    n, = api.get("/api/notices", "ann")[1]["system"]
    api.ok("/api/notices/dismiss", "ann", {"system_id": n["id"]})
    api.ok("/api/notices/dismiss", "ann", {"system_id": n["id"]})                 # twice is fine
    assert api.get("/api/notices", "ann")[1]["system"] == [] and len(api.get("/api/notices", "bob")[1]["system"]) == 1
    api.ok(f"{a}/{n['id']}/delete", "boss")
    assert api.get("/api/notices", "bob")[1]["system"] == []
    assert api.post("/api/notices/dismiss", "ann", {"id": 999})[0] == 404


def test_feedback_from_a_page_and_from_a_game(api):
    api.refused("/api/feedback", "ann", {"text": " "}, "write something")
    api.refused("/api/feedback", "ann", {"text": "x" * 4001}, "at most")
    gid = api.game("ann", start=True)
    api.ok(f"/api/g/{gid}/feedback", "ann", {"text": "In the game", "kind": "bug"})
    api.ok("/api/feedback", "ann", {"text": "About a lost game", "game": "gone"})
    lost, seen = api.get("/api/admin/feedback", "boss")[1]["feedback"]
    assert (seen["turn"], seen["player"]) == (1, "p1") and not lost.get("turn")
    assert api.ok(f"/api/admin/feedback/{seen['id']}", "boss", {"done": True})
    assert not api.post("/api/admin/feedback/999", "boss", {"done": True})[1]["ok"]
    assert [f["done"] for f in api.get("/api/admin/feedback", "boss")[1]["feedback"]] == [False, True]


def test_a_message_to_a_player(api):
    api.ok("/api/admin/messages", "boss", {"to": "bob", "text": "Welcome"})
    n, = api.get("/api/notices", "bob")[1]["notices"]
    api.ok("/api/notices/dismiss", "bob", {"id": n["id"]})
    assert api.get("/api/admin/messages", "boss")[1]["messages"][0]["read"]
    api.svc.delete_user("bob", "test")
    assert api.get("/api/admin/messages", "boss")[1]["messages"] == []


def test_quick_settings_need_numbers(api):
    api.refused("/api/admin/quick_settings", "boss", {"keep": [{"players": "many"}]}, "numbers")


# -- maps and themes ---------------------------------------------------------------------------------------------
def test_maps_through_the_api(api, monkeypatch):
    m = made("small-30-3")
    assert api.post("/api/maps/check", "ann", {"map": m})[1]["ok"]
    mid = api.ok("/api/maps", "ann", {"map": m})["id"]
    assert api.get(f"/api/maps/{mid}", "ann")[0] == 200 and api.get(f"/api/maps/{mid}", "bob")[0] == 404
    assert api.post("/api/maps", "bob", {"map": m})[0] == 403
    assert api.post("/api/maps", "ann", {"map": m, "id": "none"})[0] == 404
    api.ok(f"/api/maps/{mid}/share", "ann", {"public": True})
    assert [x["id"] for x in api.get("/api/admin/maps", "boss")[1]["pending"]] == [mid]
    api.ok(f"/api/admin/maps/{mid}/review", "boss", {"approve": True})
    assert api.get(f"/api/maps/{mid}", "bob")[0] == 200
    assert api.post("/api/admin/maps/none/review", "boss", {"approve": True})[0] == 404
    monkeypatch.setattr("app.maps.MAX_MAPS", 1)
    api.refused("/api/maps", "ann", {"map": m}, "at most 1 maps")
    api.ok(f"/api/maps/{mid}/delete", "ann")


def test_a_map_that_breaks_a_rule_is_not_approved(api):
    mid = api.ok("/api/maps", "ann", {"map": made("small-30-3")})["id"]
    api.ok(f"/api/maps/{mid}/share", "ann", {"public": True})
    rec = api.svc.store.get_map(mid)
    rec["map"]["stars"] = rec["map"]["stars"][:1]
    api.svc.store.put_map(rec)
    assert api.refused(f"/api/admin/maps/{mid}/review", "boss", {"approve": True}) == 200


def test_themes_through_the_api(api, monkeypatch):
    assert api.post("/api/themes/check", "ann", {"theme": theme()})[1]["ok"]
    assert api.post("/api/themes/check", "bob", {"theme": theme()})[0] == 403
    tid = api.ok("/api/themes", "ann", {"theme": theme()})["id"]
    assert api.get(f"/api/themes/{tid}", "ann")[0] == 200 and api.get(f"/api/themes/{tid}", "bob")[0] == 404
    assert api.post("/api/themes", "ann", {"theme": theme(), "id": "none"})[0] == 404
    assert api.post(f"/api/themes/{tid}/share", "bob", {"public": True})[0] == 404
    api.ok(f"/api/themes/{tid}/share", "ann", {"public": True})
    api.ok(f"/api/admin/themes/{tid}/review", "boss", {"approve": True})
    assert api.get(f"/api/themes/{tid}", "bob")[0] == 200
    lists = {who: api.get("/api/themes", who)[1] for who in ("ann", "bob")}
    assert tid in json.dumps(lists["ann"]) and tid in json.dumps(lists["bob"])
    assert api.post("/api/admin/themes/none/review", "boss", {"approve": True})[0] == 404
    monkeypatch.setattr("app.themes.MAX_THEMES", 1)
    api.refused("/api/themes", "ann", {"theme": theme()}, "at most 1 themes")
    api.ok("/api/themes", "ann", {"theme": theme(name="Neon 2"), "id": tid})
    api.ok(f"/api/themes/{tid}/delete", "ann")


# -- deleting an account ------------------------------------------------------------------------------------------
def test_a_deleted_creator_leaves_public_work_and_no_name(api):
    public, own = (api.ok("/api/themes", "ann", {"theme": theme(name=n)})["id"] for n in ("Shared", "Mine"))
    api.ok(f"/api/themes/{public}/share", "ann", {"public": True})
    api.ok(f"/api/admin/themes/{public}/review", "boss", {"approve": True})
    api.ok("/api/feedback", "ann", {"text": "Nice"})
    api.ok("/api/feedback", "bob", {"text": "Also nice"})
    api.change("bob", roles=["join", "creator"])
    invited = api.game("bob", [{"kind": "open"}, {"kind": "invite", "invite": "ann"}])
    running = api.game("ann", [{"kind": "open"}, {"kind": "open"}, {"kind": "ai"}])
    api.ok(f"/api/games/{running}/join", "bob", {"seat": 1})
    api.ok(f"/api/games/{running}/start", "ann")
    api.ok("/api/me/delete", "ann", {"password": "password123"})
    left = api.svc.store.get_theme(public)
    assert left["owner"] is None and left["author"] == "former player" and api.svc.store.get_theme(own) is None
    assert sorted(f["user"] == "bob" for f in api.svc.store.list_feedback()) == [False, True]
    assert api.svc.store.get_game(invited)["meta"]["seats"][1]["kind"] == "open"
    game = api.svc.store.get_game(running)
    assert game["meta"]["creator"] != "ann" and '"ann"' not in json.dumps(game)


@pytest.mark.skipif(os.environ.get("STARFALL_TEST_STORAGE") == "dynamo", reason="only the local server has a database file")
def test_a_database_file_is_made_where_it_is_asked_for(tmp_path):
    s = SqliteStorage(tmp_path / "new" / "folder" / "s.db")
    Service(s).bootstrap("boss")
    assert SqliteStorage(tmp_path / "new" / "folder" / "s.db").get_user("boss")
