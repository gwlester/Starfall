"""Announcements and game chat (ToDo round 28)."""
import pytest

from .engine_here import edit, page  # noqa: F401
from app import auth
from app.service import Service
from app.storage import SqliteStorage


@pytest.fixture
def svc(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)
    s = Service(SqliteStorage(":memory:"))
    s.bootstrap("boss")
    return s


def U(svc, name):
    return svc.store.get_user(name)


def user(svc, name, roles=("join",)):
    svc.signup(name, f"{name}@x.org", "password123")
    u = U(svc, name)
    u["roles"] = list(roles)
    svc.store.put_user(u)
    return u


def started(svc, n=3, **settings):
    boss = U(svc, "boss")
    names = ["joe", "kim"][:n - 1]
    for x in names:
        user(svc, x)
    st, out = svc.create_game(boss, {"name": "G", "seats": [{"kind": "open"} for _ in range(n)] + [{"kind": "ai"}],
                                     "settings": {"opening_purchase": False} | settings})
    gid = out["id"]
    for i, x in enumerate(names):
        assert svc.join(U(svc, x), gid, i + 1, None)[1]["ok"]
    assert svc.start(boss, gid)[1]["ok"]
    return gid


def chat(svc, name, gid, **q):
    return svc.chat(U(svc, name), gid, "chat", {}, q)[1]


def post(svc, name, gid, text, to=None):
    return svc.chat(U(svc, name), gid, "chat_post", {"text": text, "to": to})[1]


def kinds(svc, name):
    return [n["kind"] for n in svc.notices(U(svc, name))[1]["notices"]]


def test_start_posts_an_event_and_tells_every_human(svc):
    gid = started(svc)
    msgs = chat(svc, "joe", gid)["messages"]
    assert [(m["kind"], m["text"], m["turn"]) for m in msgs] == [("event", "The game started.", 1)]
    for x in ("boss", "joe", "kim"):
        assert kinds(svc, x) == ["game_started"]


def test_senders_appear_as_each_reader_sees_them(svc):
    gid = started(svc)
    assert post(svc, "joe", gid, "hello all")["ok"]
    by_kim = chat(svc, "kim", gid)["messages"][-1]
    assert by_kim["from"]["name"].startswith("Unknown") and not by_kim["from"]["met"]
    by_joe = chat(svc, "joe", gid)["messages"][-1]
    assert by_joe["from"]["me"] and by_joe["from"]["name"] == "You" and by_joe["text"] == "hello all"


def test_private_messages_need_contact_and_stay_between_two(svc):
    gid = started(svc)
    assert not post(svc, "joe", gid, "psst", to="p3")["ok"]                 # not met yet
    with edit(svc, gid) as g:
        for a, b in (("p2", "p3"), ("p3", "p2")):
            g.seat(a).met.append(b)
            g.seat(a).met_at[b] = {"turn": 1, "site": "Canis"}
    svc._update(gid)
    assert chat(svc, "joe", gid)["private_to"][0]["id"] == "p3"
    assert post(svc, "joe", gid, "psst", to="p3")["ok"]
    assert chat(svc, "kim", gid)["messages"][-1]["text"] == "psst"
    assert chat(svc, "kim", gid)["messages"][-1]["to"]["me"]
    assert all(m.get("text") != "psst" for m in chat(svc, "boss", gid)["messages"])


def test_limits_length_rate_and_who_may_post(svc, monkeypatch):
    gid = started(svc)
    assert not post(svc, "joe", gid, "x" * 501)["ok"]
    assert not post(svc, "joe", gid, "   ")["ok"]
    for i in range(10):
        assert post(svc, "joe", gid, f"m{i}")["ok"]
    assert "a minute" in post(svc, "joe", gid, "one more")["errors"][0]
    stranger = user(svc, "zed")
    assert svc.chat(stranger, gid, "chat", {}, {})[0] == 403
    page(svc, U(svc, "kim"), gid, "resign", {"confirm": True})
    assert not chat(svc, "kim", gid)["can_post"]
    assert not post(svc, "kim", gid, "bye")["ok"]
    assert chat(svc, "kim", gid)["messages"]                                    # still reads


def test_creator_removes_a_comment_and_a_player_mutes_another(svc):
    gid = started(svc)
    mid = post(svc, "joe", gid, "rude")["id"]
    assert svc.chat(U(svc, "kim"), gid, "chat_delete", {"id": mid})[0] == 403
    assert svc.chat(U(svc, "boss"), gid, "chat_delete", {"id": mid})[1]["ok"]
    m = [x for x in chat(svc, "kim", gid)["messages"] if x["id"] == mid][0]
    assert m["deleted"] and m["text"] is None
    post(svc, "joe", gid, "again")
    assert svc.chat(U(svc, "kim"), gid, "chat_mute", {"player": "p2", "on": True})[1]["muted"] == ["p2"]
    assert all(x.get("text") != "again" for x in chat(svc, "kim", gid)["messages"])
    assert any(x.get("text") == "again" for x in chat(svc, "boss", gid)["messages"])
    svc.chat(U(svc, "kim"), gid, "chat_mute", {"player": "p2", "on": False})
    assert any(x.get("text") == "again" for x in chat(svc, "kim", gid)["messages"])


def test_unread_counts_and_marking_read(svc):
    gid = started(svc)
    post(svc, "joe", gid, "one")
    post(svc, "joe", gid, "two")
    assert chat(svc, "kim", gid)["unread"] == 3                                 # the start event and two comments
    assert chat(svc, "joe", gid)["unread"] == 1                                 # your own comments do not count
    assert svc.list_games(U(svc, "kim"))[1]["mine"][0]["unread"] == 3
    assert page(svc, U(svc, "kim"), gid, "view", {})[1]["game"]["chat_unread"] == 3
    chat(svc, "kim", gid, mark=1)
    assert chat(svc, "kim", gid)["unread"] == 0
    last = chat(svc, "kim", gid)["messages"][-1]["id"]
    post(svc, "joe", gid, "three")
    new = chat(svc, "kim", gid, after=last)["messages"]
    assert [m["text"] for m in new] == ["three"]


def test_leaving_events_and_notices(svc):
    gid = started(svc, rejoin_limit=1)
    page(svc, U(svc, "kim"), gid, "resign", {"confirm": True})
    texts = [m["text"] for m in chat(svc, "joe", gid)["messages"]]
    assert texts[-1] == "An unknown empire left the game."                      # joe never met kim
    assert chat(svc, "kim", gid)["messages"][-1]["text"] == "You resigned."
    assert chat(svc, "boss", gid)["messages"][-1]["text"] == "An unknown empire left the game."
    assert svc.readmit(U(svc, "boss"), gid, "p3")[1]["ok"]
    assert chat(svc, "kim", gid)["messages"][-1]["text"] == "You are back in the game."
    assert "back" in kinds(svc, "kim")


def test_met_players_are_named_in_events(svc):
    gid = started(svc)
    with edit(svc, gid) as g:
        for a, b in (("p2", "p3"), ("p3", "p2")):
            g.seat(a).met.append(b)
            g.seat(a).met_at[b] = {"turn": 1, "site": "Canis"}
    svc._update(gid)
    page(svc, U(svc, "kim"), gid, "resign", {"confirm": True})
    t = chat(svc, "joe", gid)["messages"][-1]["text"]
    assert t.endswith("resigned; an AI now plays their empire.") and not t.startswith("An unknown")


def test_kicked_player_and_turn_ready_notices(svc):
    gid = started(svc, deadline_days=1)
    page(svc, U(svc, "boss"), gid, "end_turn", {})
    page(svc, U(svc, "joe"), gid, "end_turn", {})
    svc.check_deadlines(now=svc.store.get_game(gid)["meta"]["deadline"] + 1)    # kim missed it
    assert "kicked" in kinds(svc, "kim")
    assert kinds(svc, "joe").count("your_turn") == 1
    page(svc, U(svc, "joe"), gid, "end_turn", {})
    page(svc, U(svc, "boss"), gid, "end_turn", {})
    assert kinds(svc, "joe").count("your_turn") == 1                            # replaced, not piled up
    page(svc, U(svc, "joe"), gid, "view", {})                                    # opening the game clears it
    assert "your_turn" not in kinds(svc, "joe")


def test_game_over_is_posted_and_announced(svc):
    gid = started(svc, n=2)
    page(svc, U(svc, "joe"), gid, "resign", {"confirm": True})
    t = chat(svc, "boss", gid)["messages"][-1]["text"]
    assert t.startswith("The game is over: one human player is left; ") and t.endswith(" won.")     # boss, the last human
    assert "game_over" in kinds(svc, "boss") and "game_over" in kinds(svc, "joe")
    assert chat(svc, "boss", gid)["can_post"]                                   # a finished game still talks


def test_elimination(svc):
    gid = started(svc)
    with edit(svc, gid) as g:
        for f in list(g.groups_of("p3")):
            del g.groups[f.id]
    for x in ("boss", "joe", "kim"):
        page(svc, U(svc, x), gid, "end_turn", {})
    assert svc.store.get_game(gid)["body"]["table"]["seats"]["p3"]["status"] == "eliminated"
    assert chat(svc, "kim", gid)["messages"][-1]["text"] == "Your empire was eliminated."
    assert "eliminated" in kinds(svc, "kim")


def test_dismissing_notices(svc):
    gid = started(svc)
    n = svc.notices(U(svc, "joe"))[1]["notices"][0]
    assert svc.dismiss(U(svc, "kim"), n["id"])[0] == 404                        # not yours
    assert svc.dismiss(U(svc, "joe"), n["id"])[1]["ok"]
    assert svc.notices(U(svc, "joe"))[1]["notices"] == [] and gid


def test_system_announcements_window_and_dismiss(svc, monkeypatch):
    import app.talk as talk
    boss, joe = U(svc, "boss"), user(svc, "joe")
    assert svc.admin_add_announcement(joe, "x")[0] == 403
    assert not svc.admin_add_announcement(boss, "")[1]["ok"]
    assert not svc.admin_add_announcement(boss, "x", 200, 100)[1]["ok"]
    now = talk._now()
    a = svc.admin_add_announcement(boss, "Down for maintenance", now - 10, now + 3600)[1]["id"]
    svc.admin_add_announcement(boss, "Later", now + 7200, None)
    assert [n["text"] for n in svc.notices(U(svc, "joe"))[1]["system"]] == ["Down for maintenance"]
    assert [x["active"] for x in svc.admin_announcements(boss)[1]["announcements"]] == [False, True]
    svc.dismiss(U(svc, "joe"), system_id=a)
    assert svc.notices(U(svc, "joe"))[1]["system"] == []
    assert len(svc.notices(U(svc, "boss"))[1]["system"]) == 1                   # dismissed for joe only
    monkeypatch.setattr(talk, "_now", lambda: now + 7300)
    assert [n["text"] for n in svc.notices(U(svc, "joe"))[1]["system"]] == ["Later"]
    svc.admin_delete_announcement(boss, a)
    assert len(svc.admin_announcements(boss)[1]["announcements"]) == 1


def test_deleting_a_game_deletes_its_chat(svc):
    gid = started(svc)
    post(svc, "joe", gid, "hi")
    svc.delete_game(U(svc, "boss"), gid)
    assert svc.store.list_chat(gid) == []


def test_turn_limit_ends_with_game_over_event(svc):
    gid = started(svc, n=2)
    with edit(svc, gid) as g:
        g.options["rounds"] = g.options["settings"]["turns"] = 1
    for x in ("boss", "joe"):
        page(svc, U(svc, x), gid, "end_turn", {})
    assert svc.store.get_game(gid)["meta"]["status"] == "finished"
    assert "the last turn (1) has been played" in chat(svc, "joe", gid)["messages"][-1]["text"]
    table = page(svc, U(svc, "joe"), gid, "view", {})[1]["result"]["table"]
    assert {r["user"] for r in table if r["user"]} == {"boss", "joe"} and all("display" in r for r in table)                # now everybody sees who was who
