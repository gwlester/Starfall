"""Creators' themes (ToDo item 11): cleaning pictures, the checks, saving, review, and games keeping a copy."""
import pytest

from .engine_here import edit, page  # noqa: F401
from app import auth, themecheck
from app.service import Service
from app.storage import SqliteStorage

SHIP = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 28 28"><path d="M14 3 L24 24 L4 24 Z" fill="currentColor"/></svg>'


def theme(**over):
    return {"name": "Neon", "base": "hitech", "font": "mono", "ui": {"bg": "#000000", "accent": "#ff00ff"},
            "starColors": {"yellow": "#ffff00"}, "players": {"alp": "#00ff88"},
            "cloud": {"fill": "#ff00ff", "fill_opacity": 0.1, "dash": "2 3"}, "route": {"color": "#ff00ff", "width": 2},
            "pictures": {"ship_scout": SHIP, "star": '<svg viewBox="-8 -8 16 16"><circle r="5" fill="currentColor"/></svg>'}} | over


# -- cleaning ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("bad, dropped", [
    ('<svg viewBox="0 0 9 9"><script>alert(1)</script><circle r="3"/></svg>', "<script>"),
    ('<svg viewBox="0 0 9 9" onload="alert(1)"><circle r="3"/></svg>', "scripts"),
    ('<svg viewBox="0 0 9 9"><circle r="3" onclick="x()"/></svg>', "scripts"),
    ('<svg viewBox="0 0 9 9"><style>circle{fill:red}</style><circle r="3"/></svg>', "<style>"),
    ('<svg viewBox="0 0 9 9"><circle r="3" style="fill:red"/></svg>', "style"),
    ('<svg viewBox="0 0 9 9"><image href="http://example.com/x.png" width="9" height="9"/><circle r="3"/></svg>', "<image>"),
    ('<svg viewBox="0 0 9 9"><a href="http://example.com"><circle r="3"/></a><circle r="2"/></svg>', "<a>"),
    ('<svg viewBox="0 0 9 9"><circle r="3" fill="url(http://example.com/#g)"/></svg>', "unsafe"),
    ('<svg viewBox="0 0 9 9"><circle r="3" fill="url(#nowhere)"/></svg>', "outside the picture"),
    ('<svg viewBox="0 0 9 9"><use href="#a"/><circle id="a" r="3"/></svg>', "<use>"),
    ('<svg viewBox="0 0 9 9"><foreignObject><div xmlns="http://www.w3.org/1999/xhtml">x</div></foreignObject><circle r="3"/></svg>', "<foreignObject>"),
    ('<svg viewBox="0 0 9 9"><rect width="3" height="3" fill="javascript:alert(1)"/></svg>', "unsafe"),
])
def test_unsafe_parts_are_dropped(bad, dropped):
    out, notes = themecheck.clean_svg(bad, "ship_scout", "p_")
    assert any(dropped in n for n in notes), notes
    out = out.replace('xmlns="http://www.w3.org/2000/svg"', "")
    for word in ("script", "onload", "onclick", "style", "http", "javascript", "href", "foreignObject", "<use", "<image", "<a "):
        assert word not in out


@pytest.mark.parametrize("bad", ['<!DOCTYPE svg [<!ENTITY x "y">]><svg viewBox="0 0 1 1">&x;</svg>', "not svg", "<html/>",
                                 '<svg><circle r="1"/></svg>', '<svg viewBox="0 0 9 9"><script>1</script></svg>',
                                 '<svg viewBox="0 0 9 9">' + '<circle r="1"/>' * 500 + "</svg>"])
def test_unusable_pictures_are_refused(bad):
    with pytest.raises(themecheck.PictureError):
        themecheck.clean_svg(bad, "ship_scout", "p_")


def test_ids_are_renamed_and_references_follow():
    src = '<svg viewBox="0 0 9 9"><defs><radialGradient id="g"><stop offset="0" stop-color="#fff"/></radialGradient></defs><circle r="3" fill="url(#g)"/></svg>'
    out, notes = themecheck.clean_svg(src, "planet_terran", "abc_")
    assert 'id="abc_0"' in out and "url(#abc_0)" in out and not notes


# -- the theme checks --------------------------------------------------------------------------------------

def test_a_good_theme_passes():
    r = themecheck.check(theme())
    assert r["ok"], r["errors"]
    assert set(r["theme"]["pictures"]) == {"ship_scout", "star"} and r["theme"]["font"] == "mono"


@pytest.mark.parametrize("over, err", [({"name": ""}, "name"), ({"base": "gothic"}, "base"), ({"font": "Comic Sans"}, "font"),
                                       ({"ui": {"bg": "red; background:url(x)"}}, "ui.bg"), ({"route": {"width": 50}}, "route.width"),
                                       ({"cloud": {"dash": "1 2 x"}}, "cloud.dash"),
                                       ({"pictures": {"ship_scout": "<svg/>"}}, "picture ship_scout")])
def test_bad_themes_say_why(over, err):
    r = themecheck.check(theme(**over))
    assert not r["ok"] and any(err in e for e in r["errors"]), r["errors"]


def test_unknown_parts_are_warnings():
    r = themecheck.check(theme(pictures={"ship_scout": SHIP, "spaceship": SHIP}, ui={"bg": "#000", "nope": "#fff"}))
    assert r["ok"] and any("spaceship" in w for w in r["warnings"]) and any("ui.nope" in w for w in r["warnings"])


def test_small_pictures_are_limited():
    big = '<svg viewBox="0 0 9 9">' + '<path d="M0 0 L1 1 L2 2 L3 3 L4 4 L5 5 L6 6 L7 7 L8 8"/>' * 120 + "</svg>"
    assert not themecheck.check(theme(pictures={"star": big}))["ok"]
    assert themecheck.check(theme(pictures={"background": big}))["ok"]


# -- in the service ------------------------------------------------------------------------------------------

@pytest.fixture
def svc(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    s = Service(SqliteStorage(":memory:"))
    s.bootstrap("boss")
    return s


def user(svc, name, roles=("join",)):
    svc.signup(name, f"{name}@x.org", "password123")
    u = svc.store.get_user(name)
    u["roles"] = list(roles)
    svc.store.put_user(u)
    return u


def test_creators_save_offer_and_admins_review(svc):
    boss = svc.store.get_user("boss")
    cat, joe = user(svc, "cat", ("join", "creator")), user(svc, "joe")
    assert svc.theme_save(joe, {"theme": theme()})[0] == 403
    assert not svc.theme_save(cat, {"theme": theme(name="")})[1]["ok"]
    out = svc.theme_save(cat, {"theme": theme()})[1]
    tid = out["id"]
    assert out["ok"] and out["theme"]["author"]
    assert [t["id"] for t in svc.themes_list(cat)[1]["mine"]] == [tid]
    assert svc.theme_get(joe, tid)[0] == 404 and svc.theme_get(cat, tid)[0] == 200
    assert svc.theme_share(cat, tid, True)[1]["status"] == "pending"
    assert [t["id"] for t in svc.admin_themes(boss)[1]["pending"]] == [tid]
    assert svc.admin_review_theme(cat, tid, True)[0] == 403
    assert svc.admin_review_theme(boss, tid, False, "Too bright")[1]["status"] == "rejected"
    assert "Too bright" in svc.store.list_notices("cat")[0]["text"]
    svc.theme_share(cat, tid, True)
    svc.admin_review_theme(boss, tid, True)
    assert tid in [t["id"] for t in svc.themes_list(joe)[1]["public"]]
    assert f"theme:{tid}" in [t["id"] for t in svc.creation_options(joe)[1]["themes"]]
    assert svc.theme_save(cat, {"id": tid, "theme": theme(name="Neon 2")})[1]["was_public"]
    assert svc.store.get_theme(tid)["status"] == "private"
    assert svc.theme_delete(joe, tid)[0] == 404 and svc.theme_delete(cat, tid)[1]["ok"]


def test_private_themes_only_in_invitation_games_and_games_keep_a_copy(svc):
    cat = user(svc, "cat", ("join", "creator"))
    tid = svc.theme_save(cat, {"theme": theme()})[1]["id"]
    seats = [{"kind": "open"}, {"kind": "ai", "ai_level": "cowardly"}]
    body = {"name": "Neon game", "seats": seats, "art_set": f"theme:{tid}", "settings": {"opening_purchase": False}}
    assert any("private theme" in e for e in svc.create_game(cat, body)[1]["errors"])
    assert any("no such theme" in e for e in svc.create_game(cat, body | {"art_set": "theme:nope", "visibility": "invite"})[1]["errors"])
    out = svc.create_game(cat, body | {"visibility": "invite"})[1]
    assert out["ok"], out
    gid = out["id"]
    lobby = next(g for g in svc.list_games(cat)[1]["mine"] if g["id"] == gid)
    assert lobby["art_set"] == f"theme:{tid}" and lobby["art_name"] == "Neon"
    svc.theme_delete(cat, tid)                                                     # the game keeps its copy
    assert svc.start(cat, gid)[1]["ok"]
    got = page(svc, cat, gid, "theme", {})[1]["theme"]
    assert got["name"] == "Neon" and "ship_scout" in got["pictures"]
    assert Service(svc.store).play(cat, gid, "theme", {})[1]["theme"]["name"] == "Neon"   # after a reload too
    assert page(svc, cat, gid, "view", {})[1]["game"]["art_set"] == f"theme:{tid}"


def test_built_in_looks_need_no_copy(svc):
    cat = user(svc, "cat", ("join", "creator"))
    out = svc.create_game(cat, {"seats": [{"kind": "open"}, {"kind": "ai"}], "art_set": "retro", "settings": {"opening_purchase": False}})[1]
    svc.start(cat, out["id"])
    assert page(svc, cat, out["id"], "theme", {})[1]["theme"] is None
    assert any("unknown look" in e for e in svc.create_game(cat, {"seats": [{"kind": "open"}, {"kind": "ai"}], "art_set": "gothic"})[1]["errors"])
