"""A game's description: who may write and remove it, until when, and who is told."""
import pytest

from app.describe import FIRST, MOST, clean, first_line
from .api import Api

SEATS = [{"kind": "open"}, {"kind": "open"}, {"kind": "ai"}]


@pytest.fixture
def api():
    a = Api()
    for n in ("ann", "bob", "cat"):
        a.user(n)
    a.change("cat", roles=["join", "view"])
    return a


def told(api, who):
    return [n["text"] for n in api.get("/api/notices", who)[1]["notices"] if n["kind"] == "description"]


def test_a_description_from_the_start_and_who_reads_it(api):
    text = "# Friendly\r\n\r\n- no chat\n    - *really*\n"
    gid = api.game("ann", SEATS, description=text)
    for who in ("ann", "bob"):
        assert api.get(f"/api/games/{gid}", who)[1]["description"] == "# Friendly\n\n- no chat\n    - *really*"
    row = api.get("/api/games", "bob")[1]["open"][0]
    assert row["about"] == "Friendly" and "description" not in row
    assert api.get(f"/api/games/{api.game('ann', SEATS)}", "bob")[1]["description"] == ""


def test_the_limit_counts_characters(api):
    many = "ä\n" * (MOST // 2 - 1) + "😀x"
    assert len(many) == MOST == 2048
    gid = api.game("ann", SEATS, description=many)
    d = f"/api/games/{gid}/description"
    assert api.get(f"/api/games/{gid}", "ann")[1]["description"] == many
    api.refused(d, "ann", {"description": many + "x"}, "2049 characters; at most 2048")
    api.refused("/api/games", "ann", {"name": "G", "seats": SEATS, "creator_plays": True, "description": "y" * 2049}, "at most 2048")
    for bad in (None, 5, ["x"]):
        api.refused(d, "ann", {"description": bad}, "must be text")


def test_only_the_creator_changes_it_and_only_before_the_start(api):
    gid = api.game("ann", SEATS)
    d = f"/api/games/{gid}/description"
    api.ok(f"/api/games/{gid}/join", "bob", {"seat": 1})
    for who in ("bob", "cat", "boss"):
        assert api.refused(d, who, {"description": "Mine"}, "only the creator") == 403
    assert api.refused(d, "cat", {"description": ""}, "only the creator") == 403
    assert api.refused("/api/games/abc/description", "ann", {"description": "x"}) == 404
    api.ok(d, "ann", {"description": "First"})
    api.ok(f"/api/games/{gid}/start", "ann")
    api.refused(d, "ann", {"description": "Second"}, "has started")
    api.refused(d, "ann", {"description": ""}, "has started")
    assert api.get(f"/api/games/{gid}", "bob")[1]["description"] == "First"


def test_players_who_joined_are_told_once(api):
    gid = api.game("ann", SEATS)
    d = f"/api/games/{gid}/description"
    api.ok(d, "ann", {"description": "One"})
    api.ok(f"/api/games/{gid}/join", "bob", {"seat": 1})
    assert told(api, "bob") == []
    api.ok(d, "ann", {"description": "One\n"})                                      # nothing new
    assert told(api, "bob") == []
    for text in ("Two", "Three"):
        api.ok(d, "ann", {"description": text})
    assert told(api, "bob") == ["The creator of 'G' changed its description."] and told(api, "ann") == told(api, "cat") == []
    api.ok(d, "ann", {"description": " \n"})
    assert told(api, "bob") == ["The creator of 'G' removed its description."]


@pytest.mark.parametrize("started", [False, True])
def test_an_admin_may_remove_it_at_any_time(api, started):
    gid = api.game("ann", SEATS, description="Rude", start=started)
    d = f"/api/games/{gid}/description"
    assert api.refused(d, "boss", {"description": "Polite"}, "only the creator") == 403
    api.ok(d, "boss", {"description": ""})
    m = api.svc.store.get_game(gid)["meta"]
    assert m["description"] == "" and m["status"] == ("running" if started else "lobby")
    assert told(api, "ann") == ["An admin removed the description of your game 'G'."]


def test_what_is_kept_and_the_line_in_the_list():
    assert clean("a\x00b\u202ec\r\nd\re\tf\n\n") == "abc\nd\ne\tf"
    for text, line in {"": "", "---\n\n## **Big** *game*": "Big game", "> - 1. ~~old~~ x": "old x", "\\*as is\\* snake_case_name": "*as is* snake_case_name", "| a | b |": "a b", "\n\n  Hello  there": "Hello there"}.items():
        assert first_line(text) == line
    assert len(first_line("word " * 100)) <= FIRST + 1
