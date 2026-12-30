"""DynamoDB storage (ToDo 6) on moto. The whole suite also runs on it with STARFALL_TEST_STORAGE=dynamo."""
import os
import time

import pytest

os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
boto3 = pytest.importorskip("boto3")
moto = pytest.importorskip("moto")

from app.dynamo import DynamoStorage, create_table  # noqa: E402
from app.storage import ConflictError  # noqa: E402


@pytest.fixture
def store():
    with moto.mock_aws():
        res = boto3.resource("dynamodb")
        name = f"starfall-{time.time_ns()}"
        create_table(res, name)
        yield DynamoStorage(name, res)


def test_games_lock_compress_and_list_without_bodies(store):
    g = {"id": "ab12", "meta": {"name": "G", "status": "lobby", "created": 1000.0}, "body": {"state": {"x": [1.5] * 5000}}}
    store.put_game(g)
    assert g["version"] == 1
    got = store.get_game("ab12")
    assert got["body"] == g["body"] and got["meta"]["name"] == "G"
    store.put_game(got, expect_version=1)
    with pytest.raises(ConflictError):
        store.put_game(got | {"meta": got["meta"]}, expect_version=1)                  # someone saved in between
    assert [r["id"] for r in store.list_games()] == ["ab12"] and "body" not in store.list_games()[0]
    item = store.t.get_item(Key={"pk": "gamebody#ab12"})["Item"]
    assert len(bytes(item["b"].value)) < 2000                                            # gzip
    assert int(store.t.get_item(Key={"pk": "game#ab12"})["Item"]["expires"]) == 1000 + 30 * 86400
    got = store.get_game("ab12")
    store.put_game(got | {"meta": got["meta"] | {"creator": "starfall"}}, expect_version=got["version"])                    # Sun Barons' own games wait on
    assert all("expires" not in store.t.get_item(Key={"pk": f"{k}#ab12"})["Item"] for k in ("game", "gamebody"))
    store.delete_game("ab12")
    assert store.get_game("ab12") is None and store.list_games() == []


def test_users_sessions_and_expiry_times(store):
    now = time.time()
    store.put_user({"name": "Ann", "roles": ["join"], "created": now, "last_seen": now, "sub": "s-1"})
    store.put_user({"name": "boss", "roles": ["admin"], "created": now})
    assert store.get_user("ann")["name"] == "Ann" and store.count_users() == 2
    it = store.t.get_item(Key={"pk": "user#ann"})["Item"]
    assert int(it["expires"]) == int(now + 183 * 86400) and it["sub"] == "s-1"
    assert "expires" not in store.t.get_item(Key={"pk": "user#boss"})["Item"]           # admins are kept
    store.put_session({"token": "t1", "user": "ann", "expires": now + 60, "max": now + 600})
    store.put_session({"token": "t2", "user": "ann", "expires": now - 1, "max": now + 600})
    assert store.get_session("t1")["user"] == "ann" and store.session_users(now) == {"ann"}
    store.delete_sessions_of("ann")
    assert store.get_session("t1") is None and store.get_session("t2") is None


def test_numbered_records_chat_notices_feedback_and_settings(store):
    a, b = store.add_chat("g1", {"text": "hi"}), store.add_chat("g1", {"text": "yo"})
    store.add_chat("g2", {"text": "other"})
    assert b > a and [m["text"] for m in store.list_chat("g1")] == ["hi", "yo"]
    store.put_chat(store.list_chat("g1")[0] | {"text": "edited"})
    assert store.list_chat("g1")[0]["text"] == "edited"
    store.delete_chat_of("g1")
    assert store.list_chat("g1") == [] and len(store.list_chat("g2")) == 1
    n1, n2 = store.add_notice({"user": "ann", "text": "1"}), store.add_notice({"user": "ann", "text": "2"})
    assert [n["id"] for n in store.list_notices("ann")] == [n2, n1]                     # newest first
    store.delete_notice(n1)
    fid = store.add_feedback({"text": "idea"})
    assert store.set_feedback_done(fid, True) and store.list_feedback()[0]["done"]
    assert store.get_setting("quick_keep", 0) == 0
    store.put_setting("quick_keep", 5)
    assert store.get_setting("quick_keep") == 5


def test_maps_and_themes_keep_their_body_apart(store):
    store.put_map({"id": "m1", "owner": "ann", "status": "private", "name": "M", "map": {"stars": [1] * 100}})
    assert store.list_maps() == [{"owner": "ann", "status": "private", "name": "M", "id": "m1"}]
    assert store.get_map("m1")["map"]["stars"][0] == 1
    store.put_theme({"id": "t1", "owner": "ann", "status": "public", "theme": {"css": "x"}})
    assert store.get_theme("t1")["theme"] == {"css": "x"}
    store.delete_map("m1"), store.delete_theme("t1")
    assert store.list_maps() == [] and store.list_themes() == []
