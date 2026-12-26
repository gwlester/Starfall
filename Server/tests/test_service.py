import pytest

from .engine_here import edit, page  # noqa: F401
from app import auth
from app.service import Service
from app.storage import ConflictError, SqliteStorage


@pytest.fixture
def svc(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)                     # fast hashing in tests
    s = Service(SqliteStorage(":memory:"))
    s.bootstrap("boss")
    return s


def user(svc, name, roles=("join",)):
    svc.signup(name, f"{name}@x.org", "password123")
    u = svc.store.get_user(name)
    u["roles"] = list(roles)
    svc.store.put_user(u)
    return u


def seat(svc, gid, pid):
    """A seat as housekeeping knows it."""
    return svc.store.get_game(gid)["body"]["table"]["seats"][pid]


def test_bootstrap_makes_one_pam_user_with_every_role(svc):
    u = svc.store.get_user("boss")
    assert u["roles"] == list(auth.ROLES) and u["system_auth"] and u["pw_hash"] is None
    assert svc.bootstrap("other") is None and svc.store.count_users() == 1


def test_signup_gives_join_only_and_signin_checks_the_password(svc):
    st, out = svc.signup("Alice", "alice@x.org", "password123")
    assert out["ok"] and out["user"]["roles"] == ["join"] and out["token"]
    assert svc.session_user(out["token"])["name"] == "alice"
    assert not svc.signup("alice", "a@x.org", "password123")[1]["ok"]          # names are case-insensitive
    assert not svc.signup("bo", "a@x.org", "password123")[1]["ok"]
    assert not svc.signup("carol", "nope", "password123")[1]["ok"]
    assert not svc.signup("carol", "c@x.org", "short")[1]["ok"]
    assert not svc.signin("alice", "wrong-password", local=True)[1]["ok"]
    assert svc.signin("ALICE", "password123", local=False)[1]["ok"]


def test_pam_users_use_pam_only_from_anywhere(svc, monkeypatch):
    calls = []
    monkeypatch.setattr(auth, "system_password_ok", lambda n, p, service="login": calls.append((n, p)) or p == "os-pw")
    assert svc.signin("boss", "os-pw", local=False)[1]["ok"]
    assert not svc.signin("boss", "nope", local=True)[1]["ok"]
    assert calls == [("boss", "os-pw"), ("boss", "nope")]
    boss = svc.store.get_user("boss")
    user(svc, "dave")
    assert svc.admin_update_user(boss, "dave", system_auth=True)[1]["ok"]
    assert not svc.signin("dave", "password123", local=False)[1]["ok"]          # the game password no longer works
    assert svc.signin("dave", "os-pw", local=False)[1]["ok"]
    assert not svc.change_password(svc.store.get_user("dave"), "os-pw", "newpassword1", True)[1]["ok"]


def test_admin_roles_disable_reset_and_self_protection(svc):
    boss = svc.store.get_user("boss")
    eve = user(svc, "eve")
    assert svc.admin_users(eve)[0] == 403
    assert svc.admin_update_user(boss, "eve", roles=["join", "creator", "bogus"])[1]["user"]["roles"] == ["join", "creator"]
    assert not svc.admin_update_user(boss, "boss", roles=["join"])[1]["ok"]
    assert not svc.admin_update_user(boss, "boss", disabled=True)[1]["ok"]
    tok = svc.signin("eve", "password123", local=True)[1]["token"]
    svc.admin_update_user(boss, "eve", disabled=True)
    assert svc.session_user(tok) is None and not svc.signin("eve", "password123", local=True)[1]["ok"]
    svc.admin_update_user(boss, "eve", disabled=False)
    pw = svc.admin_reset_password(boss, "eve")[1]["password"]
    assert svc.signin("eve", pw, local=False)[1]["ok"]


def test_feedback_goes_to_the_admin_list(svc):
    boss = svc.store.get_user("boss")
    eve = user(svc, "eve")
    assert svc.feedback(eve, None, {"kind": "idea", "text": "more stars"})[1]["ok"]
    fb = svc.admin_feedback(boss)[1]["feedback"]
    assert fb[0]["text"] == "more stars" and not fb[0]["done"]
    svc.admin_feedback_done(boss, fb[0]["id"], True)
    assert svc.admin_feedback(boss)[1]["feedback"][0]["done"]


def make_game(svc, creator, **kw):
    body = {"name": "G", "seats": [{"kind": "open"}, {"kind": "open"}, {"kind": "ai", "ai_level": "cowardly"}],
            "settings": {"opening_purchase": False}} | kw
    st, out = svc.create_game(creator, body)
    assert out.get("ok"), out
    return out["id"]


def test_lobby_visibility_join_and_start(svc):
    boss = svc.store.get_user("boss")
    joe = user(svc, "joe")
    viewer = user(svc, "vic", roles=("join", "view"))
    assert svc.create_game(joe, {"seats": [{}, {}]})[0] == 403                    # join only: may not create
    gid = make_game(svc, boss)
    assert [g["id"] for g in svc.list_games(joe)[1]["open"]] == [gid]
    assert not svc.join(joe, gid, 0, None)[1]["ok"]                               # boss sits there
    assert svc.join(joe, gid, 1, 2)[1]["ok"]
    assert not svc.join(viewer, gid, 1, None)[1]["ok"]
    assert svc.start(joe, gid)[0] == 403
    assert svc.start(boss, gid)[1]["ok"]
    assert svc.list_games(joe)[1]["mine"][0]["status"] == "running"
    assert svc.list_games(viewer)[1]["others"][0]["id"] == gid                    # view role lists started games
    assert svc.list_games(user(svc, "kim"))[1] == {"mine": [], "open": [], "others": []}
    assert not svc.join(viewer, gid, 1, None)[1]["ok"]                            # too late to join
    v = page(svc, joe, gid, "view", {})[1]
    assert v["me"]["id"] == "p2" and v["turn"] == 1 and v["players"][1]["me"] and v["players"][1]["side_name"]


def test_invite_only_games_and_empty_seats(svc):
    boss = svc.store.get_user("boss")
    ann, bob = user(svc, "ann"), user(svc, "bob")
    gid = make_game(svc, boss, visibility="invite",
                    seats=[{"kind": "open"}, {"kind": "invite", "invite": "ann"}, {"kind": "open"}])
    assert svc.list_games(bob)[1]["open"] == [] and svc.list_games(ann)[1]["open"][0]["id"] == gid
    assert not svc.join(bob, gid, 2, None)[1]["ok"]
    assert svc.join(ann, gid, 1, None)[1]["ok"]
    assert svc.start(boss, gid, "drop")[1]["ok"]
    rec = svc.store.get_game(gid)
    assert len(rec["meta"]["seats"]) == 2                                          # the empty open seat was dropped


def test_turn_resolves_when_every_human_has_ended_it_and_state_survives_a_restart(svc):
    boss = svc.store.get_user("boss")
    joe = user(svc, "joe")
    gid = make_game(svc, boss)
    svc.join(joe, gid, 1, None)
    svc.start(boss, gid)
    out = page(svc, boss, gid, "end_turn", {})[1]
    assert out["turn"] == 1 and out["waiting"] == ["p2"]
    assert page(svc, joe, gid, "end_turn", {})[1]["turn"] >= 2
    fresh = Service(svc.store, engine=svc.engine)                                   # a new process, same database
    assert page(fresh, joe, gid, "view")[1]["turn"] == page(svc, joe, gid, "view")[1]["turn"]
    assert page(fresh, joe, gid, "report")[1]["turns"]


def test_opening_purchase_option(svc):
    boss = svc.store.get_user("boss")
    gid = make_game(svc, boss, seats=[{"kind": "open"}, {"kind": "ai"}], settings={"opening_purchase": True})
    svc.start(boss, gid)
    v = page(svc, boss, gid, "view", {})[1]
    assert v["phase"] == "opening" and v["opening"] == {"ip": 25}
    assert not page(svc, boss, gid, "end_turn", {})[1]["ok"]
    assert not page(svc, boss, gid, "opening", {"buy": {"corvettes": 9}})[1]["ok"]
    assert page(svc, boss, gid, "opening", {"buy": {"scouts": 2, "corvettes": 2}})[1]["ok"]
    v = page(svc, boss, gid, "view", {})[1]
    assert v["phase"] == "orders" and v["opening"] is None


def test_deadline_kicks_who_did_not_move(svc):
    boss = svc.store.get_user("boss")
    joe = user(svc, "joe")
    kim = user(svc, "kim")
    gid = make_game(svc, boss, seats=[{"kind": "open"}, {"kind": "open"}, {"kind": "open"}],
                    settings={"opening_purchase": False, "deadline_days": 1, "kicked_policy": "ai"})
    svc.join(joe, gid, 1, None)
    svc.join(kim, gid, 2, None)
    svc.start(boss, gid)
    page(svc, boss, gid, "end_turn", {})
    page(svc, kim, gid, "end_turn", {})
    assert svc.check_deadlines() == []
    import time
    assert svc.check_deadlines(now=time.time() + 2 * 86400) == [gid]
    v = page(svc, boss, gid, "view", {})[1]
    assert v["turn"] >= 2 and seat(svc, gid, "p2")["ai"]


def test_real_time_turns_skip_who_did_not_move(svc):
    import time
    boss = svc.store.get_user("boss")
    joe = user(svc, "joe")
    bad = {"opening_purchase": False, "deadline_minutes": 20}
    out = svc.create_game(boss, {"seats": [{"kind": "open"}, {"kind": "open"}], "settings": bad})[1]
    assert any("1 to 15 minutes" in e for e in out["errors"])
    out = svc.create_game(boss, {"seats": [{"kind": "open"}, {"kind": "open"}],
                                 "settings": {"opening_purchase": False, "deadline_minutes": 2, "deadline_days": 1}})[1]
    assert any("not both" in e for e in out["errors"])
    gid = make_game(svc, boss, seats=[{"kind": "open"}, {"kind": "open"}],
                    settings={"opening_purchase": False, "deadline_minutes": 2, "missed_turn": "skip"})
    svc.join(joe, gid, 1, None)
    svc.start(boss, gid)
    m = svc.store.get_game(gid)["meta"]
    assert 115 < m["deadline"] - time.time() <= 120                              # two minutes
    lobby = next(g for g in svc.list_games(joe)[1]["mine"] if g["id"] == gid)
    assert lobby["deadline_minutes"] == 2 and lobby["settings"]["missed_turn"] == "skip"
    page(svc, boss, gid, "end_turn", {})
    assert svc.check_deadlines(now=time.time() + 121) == [gid]
    joe_p = seat(svc, gid, "p2")
    assert svc.store.get_game(gid)["meta"]["turn"] == 2 and not joe_p["left"] and not joe_p["ai"]               # skipped, still playing
    v = page(svc, joe, gid, "view", {})[1]
    assert v["game"]["settings"]["deadline_minutes"] == 2 and v["game"]["map"]["name"]
    assert any(e["type"] == "turn_skipped" for h in page(svc, joe, gid, "report", {})[1]["turns"] for e in h["events"])


def test_an_overdue_turn_is_played_when_a_player_looks(svc, monkeypatch):
    import app.playing as service
    boss = svc.store.get_user("boss")
    joe = user(svc, "joe")
    gid = make_game(svc, boss, seats=[{"kind": "open"}, {"kind": "open"}, {"kind": "open"}],
                    settings={"opening_purchase": False, "deadline_minutes": 1})
    kim = user(svc, "kim")
    svc.join(joe, gid, 1, None)
    svc.join(kim, gid, 2, None)
    svc.start(boss, gid)
    page(svc, boss, gid, "end_turn", {})
    page(svc, kim, gid, "end_turn", {})
    t = service._now() + 61
    monkeypatch.setattr(service, "_now", lambda: t)
    v = page(svc, boss, gid, "view", {})[1]                                       # no tick needed
    assert v["turn"] == 2
    assert not seat(svc, gid, "p1")["left"] and seat(svc, gid, "p2")["left"] == "kicked"   # kick is the default


def test_optimistic_locking():
    st = SqliteStorage(":memory:")
    g = {"id": "a1", "meta": {}, "body": {}}
    st.put_game(g)
    st.put_game(g, expect_version=1)
    with pytest.raises(ConflictError):
        st.put_game(g, expect_version=1)


def test_session_ends_after_15_idle_minutes_and_actions_extend_it(svc, monkeypatch):
    import app.service as service
    t = [1_000_000.0]
    monkeypatch.setattr(service, "_now", lambda: t[0])
    monkeypatch.setattr(auth.time, "time", lambda: t[0])
    user(svc, "pat")
    tok = svc.signin("pat", "password123", local=False)[1]["token"]
    t[0] += 14 * 60
    assert svc.session_user(tok)                                     # an action at 14 minutes ...
    t[0] += 14 * 60
    assert svc.session_user(tok, active=False)                       # ... keeps it alive 15 more; a background check
    t[0] += 2 * 60                                                   # does not extend it
    assert svc.session_user(tok) is None                             # 16 idle minutes after the last action: gone
    assert svc.store.get_session(tok) is None


def test_session_hard_limit_and_cleanup(svc, monkeypatch):
    import app.service as service
    t = [2_000_000.0]
    monkeypatch.setattr(service, "_now", lambda: t[0])
    monkeypatch.setattr(auth.time, "time", lambda: t[0])
    user(svc, "pat")
    tok = svc.signin("pat", "password123", local=False)[1]["token"]
    for _ in range(12 * 6 + 1):                                      # busy every 10 minutes for just over 12 hours
        t[0] += 600
        alive = svc.session_user(tok)
    assert alive is None                                             # the 12-hour limit
    tok2 = svc.signin("pat", "password123", local=False)[1]["token"]
    t[0] += 3600
    svc.check_deadlines(now=t[0])
    assert svc.store.get_session(tok2) is None                       # expired sessions are cleaned up


def test_lobby_race_and_human_choices_are_private_and_used_at_start(svc):
    boss = svc.store.get_user("boss")
    ann, bob = user(svc, "ann"), user(svc, "bob")
    st, out = svc.create_game(boss, {"seats": [{"kind": "open"}, {"kind": "open"}, {"kind": "open"}],
                                     "me": {"race": "alp"}, "settings": {"opening_purchase": False}})
    gid = out["id"]
    assert not svc.join(ann, gid, 1, None, {"race": "alp"})[1]["ok"]                 # taken
    assert not svc.join(ann, gid, 1, None, {"race": "human", "name": "Badgers", "color": "#b48cff"})[1]["ok"]
    assert svc.join(ann, gid, 1, None, {"race": "human", "name": "Terrans", "color": "#b48cff"})[1]["ok"]
    assert not svc.join(bob, gid, 2, None, {"race": "human", "name": "Others", "color": "#b58dfe"})[1]["ok"]  # too alike
    assert svc.join(bob, gid, 2, None, None)[1]["ok"]
    lob = svc.get_lobby(bob, gid)[1]
    assert lob["taken"]["races"] == ["alp"]                                           # taken, but not by whom
    assert all(s["race"] is None for s in lob["seats"] if not s["mine"])
    assert svc.set_identity(bob, gid, None, {"race": "badgers"})[1]["ok"]
    svc.start(boss, gid)
    with edit(svc, gid) as g:
        assert [s.info["race"] for s in g.seats] == ["alp", None, "badgers"]
    assert seat(svc, gid, "p2")["name"] == "Terrans"
    v = page(svc, bob, gid, "view", {})[1]
    assert [p["side_name"] for p in v["players"]] == ["Unknown 1", "Unknown 2", "Badgers"]
    assert not page(svc, bob, gid, "label", {"player": "p1", "name": "Green"})[1]["ok"]   # not met yet


def test_resign_readmit_and_game_end(svc):
    boss = svc.store.get_user("boss")
    joe, kim = user(svc, "joe"), user(svc, "kim")
    gid = make_game(svc, boss, seats=[{"kind": "open"}, {"kind": "open"}, {"kind": "open"}],
                    settings={"opening_purchase": False, "rejoin_limit": 1, "takeover_level": "cowardly"})
    svc.join(joe, gid, 1, None)
    svc.join(kim, gid, 2, None)
    svc.start(boss, gid)
    assert not page(svc, joe, gid, "resign", {})[1]["ok"]                                # needs confirm
    assert page(svc, joe, gid, "resign", {"confirm": True})[1]["ok"]
    assert not page(svc, joe, gid, "end_turn", {})[1]["ok"]                             # no longer playing
    v = page(svc, joe, gid, "view", {})[1]
    assert v["me"]["left"] == "resigned" and v["me"]["ai_level"] == "cowardly"
    lob = svc.get_lobby(boss, gid)[1]
    assert lob["left"] == [{"player": "p2", "user": "joe", "display": "joe", "how": "resigned", "turn": 1, "rejoin": None}]
    assert svc.readmit(joe, gid, "p2")[0] == 403
    assert svc.readmit(boss, gid, "p2")[1]["ok"]
    assert page(svc, joe, gid, "view", {})[1]["me"]["left"] is None
    page(svc, joe, gid, "resign", {"confirm": True})
    assert not svc.readmit(boss, gid, "p2")[1]["ok"]                                   # used up
    page(svc, kim, gid, "resign", {"confirm": True})                                     # only boss is left
    assert svc.store.get_game(gid)["meta"]["status"] == "finished"
    assert any(e["type"] == "game_over" for t in page(svc, boss, gid, "report", {})[1]["turns"] for e in t["events"])


def test_a_game_without_a_chosen_look_leaves_it_to_each_player(svc):
    boss = svc.store.get_user("boss")
    look = lambda gid: svc.get_lobby(boss, gid)[1]["art_set"]   # noqa: E731
    gid = make_game(svc, boss)
    assert look(gid) == "any"
    assert look(make_game(svc, boss, art_set="any")) == "any"
    assert look(make_game(svc, boss, art_set="minimal")) == "minimal"          # picked on purpose
    rec = svc.store.get_game(gid)                                               # made before "any": the form's default
    rec["meta"]["art_set"] = "minimal"
    del rec["meta"]["art_fixed"]
    svc.store.put_game(rec)
    assert look(gid) == "any"


def test_creator_chooses_the_art_set_players_see(svc):
    boss = svc.store.get_user("boss")
    assert "parchment" in svc.creation_options(boss)[1]["art_sets"]
    gid = make_game(svc, boss, art_set="parchment")
    assert svc.list_games(boss)[1]["mine"][0]["art_set"] == "parchment"
    assert svc.start(boss, gid)[1]["ok"]
    assert page(svc, boss, gid, "view", {})[1]["game"]["art_set"] == "parchment"
    opts = page(svc, boss, gid, "view", {})[1]["game"]["options"]          # for the in-game help
    assert opts == {"expanded_tech": False, "shared_research": True, "disasters": "off", "bioweapons": False, "capture_the_flag": False, "optional_rules": []}
    out = svc.create_game(boss, {"seats": [{"kind": "open"}, {"kind": "ai"}], "art_set": "<script>"})[1]    # unknown: refused
    assert "look: unknown look" in out["errors"]


def test_users_sign_in_by_name_and_others_see_their_display_name(svc):
    out = svc.signup("ann", "ann@x.org", "password123", "  Ann   of Vega ")[1]
    assert out["ok"] and out["user"]["name"] == "ann" and out["user"]["display"] == "Ann of Vega"
    assert user(svc, "ben")["name"] == "ben" and svc.me(svc.store.get_user("ben"))[1]["user"]["display"] == "ben"
    assert not svc.signup("cal", "c@x.org", "password123", "x" * 40)[1]["ok"]
    ann = svc.store.get_user("ann")
    assert not svc.set_display(ann, "   ")[1]["ok"]
    assert svc.set_display(ann, "Captain Ann")[1]["user"]["display"] == "Captain Ann"
    assert svc.signin("ann", "password123", local=False)[1]["ok"]                # still signs in by user name
    gid = make_game(svc, svc.store.get_user("boss"))
    assert svc.join(svc.store.get_user("ann"), gid, 1, None)[1]["ok"]
    seat = svc.get_lobby(svc.store.get_user("ann"), gid)[1]["seats"][1]
    assert seat["user"] == "ann" and seat["display"] == "Captain Ann"
    assert svc.set_display(None, "x")[0] == 401


def test_an_invitation_link_code_lets_a_friend_take_an_open_seat(svc):
    boss, ann = svc.store.get_user("boss"), user(svc, "ann")
    joe = user(svc, "joe")
    gid = make_game(svc, boss, visibility="invite", seats=[{"kind": "open"}] * 3 + [{"kind": "ai"}])
    code = svc.get_lobby(boss, gid)[1]["invite_code"]
    assert code and svc.get_lobby(ann, gid)[1]["invite_code"] is None          # only for those in the game
    assert not svc.join(ann, gid, 1, None)[1]["ok"]                             # by invitation
    assert not svc.join(ann, gid, 1, None, code="wrong")[1]["ok"]
    assert svc.join(ann, gid, 1, None, code=code)[1]["ok"]
    assert svc.get_lobby(ann, gid)[1]["invite_code"] == code                     # now she can pass it on
    assert svc.invite_code(ann, gid, "new")[0] == 403
    new = svc.invite_code(boss, gid, "new")[1]["invite_code"]
    assert new != code
    assert svc.invite_code(boss, gid, "off")[1]["invite_code"] is None
    assert not svc.join(joe, gid, 2, None, code=new)[1]["ok"]                   # off: no way in
    svc.invite_code(boss, gid, "new")
    assert svc.join(joe, gid, 2, None, code=svc.get_lobby(boss, gid)[1]["invite_code"])[1]["ok"]


def test_public_games_have_no_link_code(svc):
    boss = svc.store.get_user("boss")
    gid = make_game(svc, boss)
    assert svc.get_lobby(boss, gid)[1]["invite_code"] is None
    assert not svc.invite_code(boss, gid, "new")[1]["ok"]


def test_the_games_list_has_start_and_last_turn_times_for_sorting(svc):
    boss = svc.store.get_user("boss")
    gid = svc.create_game(boss, {"name": "T", "creator_plays": True,
                                 "seats": [{"kind": "open"}, {"kind": "ai", "ai_level": "cowardly"}],
                                 "settings": {"opening_purchase": False}})[1]["id"]
    row = lambda: next(g for g in svc.list_games(boss)[1]["mine"] if g["id"] == gid)
    assert row()["started"] is None and row()["last_turn_at"] is None
    svc.start(boss, gid)
    assert row()["started"] and row()["last_turn_at"] == row()["started"]
    page(svc, boss, gid, "end_turn", {})
    assert row()["turn"] == 2 and row()["last_turn_at"] >= row()["started"]
