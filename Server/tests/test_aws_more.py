"""AWS: keys fetched from Cognito, roles, disabled accounts, records in DynamoDB, failed timers, and odd Lambda events."""
import base64
import io
import json
import time

import pytest

boto3 = pytest.importorskip("boto3")
moto = pytest.importorskip("moto")

from app import cloud, digest
from app.cloud import Cloud, Cognito, TimedStorage
from app.dynamo import DynamoStorage
from app.storage import SqliteStorage
from .test_aws import CLIENT, KEY, POOL, aws, call, token  # noqa: F401  (the fixture)


def b64(n: int) -> str:
    return base64.urlsafe_b64encode(n.to_bytes((n.bit_length() + 7) // 8, "big")).rstrip(b"=").decode()


def test_the_pools_keys_are_fetched_once(monkeypatch):
    pub, asked = KEY.public_key().public_numbers(), []

    def urlopen(url, timeout):
        asked.append(url)
        return io.BytesIO(json.dumps({"keys": [{"kid": "k1", "kty": "RSA", "n": b64(pub.n), "e": b64(pub.e)}, {"kid": "ec", "kty": "EC"}]}).encode())
    monkeypatch.setattr(cloud.urllib.request, "urlopen", urlopen)
    c = Cognito("us-east-1", POOL, CLIENT, "login.example")
    assert c.verify(token())["cognito:username"] == "ann" and c.verify(token("bob"))
    assert len(asked) == 1 and asked[0].endswith(f"{POOL}/.well-known/jwks.json")
    assert c.verify(token(kid="other")) is None and len(asked) == 2                  # perhaps a new key: asks again
    head = base64.urlsafe_b64encode(b'{"alg":"none"}').decode().rstrip("=")
    assert c.verify(head + "." + token().split(".", 1)[1]) is None


def test_clients_are_made_when_first_needed():
    with moto.mock_aws():
        c = Cognito("us-east-1", POOL, CLIENT, "x")
        assert c.client is c.client
        m = digest.SesMailer("a@x.org", "us-east-1")
        assert m.client is m.client


def test_admins_by_group_disabled_accounts_and_last_seen(aws):  # noqa: F811
    call(aws, "GET", "/api/me", token("ann"))
    assert "admin" in call(aws, "GET", "/api/me", token("ann", groups=["admin"]))[1]["user"]["roles"]        # joined the group later
    old = time.time() - 3 * 86400
    aws.store.put_user(aws.store.get_user("ann") | {"last_seen": old})
    call(aws, "GET", "/api/me", token("ann"))
    assert aws.store.get_user("ann")["last_seen"] > old + 86400
    aws.store.put_user(aws.store.get_user("ann") | {"disabled": True})
    assert call(aws, "GET", "/api/me", token("ann"))[1]["user"] is None


def test_an_admin_has_cognito_email_a_new_password_code(aws):  # noqa: F811
    c = aws.cloud.cognito.client
    aws.cloud.cognito.pool_id = c.create_user_pool(PoolName="p")["UserPool"]["Id"]
    c.admin_create_user(UserPoolId=aws.cloud.cognito.pool_id, Username="ann",
                        UserAttributes=[{"Name": "email", "Value": "ann@x.org"}, {"Name": "email_verified", "Value": "true"}])
    c.admin_set_user_password(UserPoolId=aws.cloud.cognito.pool_id, Username="ann", Password="Passw0rd!x", Permanent=True)
    boss = token("boss", groups=["admin"])
    call(aws, "GET", "/api/me", token("ann"))
    assert call(aws, "POST", "/api/admin/users/ann/reset", boss)[1] == {"ok": True, "emailed": True}
    assert c.admin_get_user(UserPoolId=aws.cloud.cognito.pool_id, Username="ann")["UserStatus"] == "RESET_REQUIRED"


def test_an_unused_account_goes_even_if_cognito_has_lost_it(aws):  # noqa: F811
    call(aws, "GET", "/api/me", token("ann"))
    aws.ttl_removed("user#ann", aws.store.get_user("ann"))                              # the pool is not real here
    assert aws.store.get_user("ann") is None
    aws.ttl_removed("user#old", {})                                                    # never had a Cognito sign-in
    aws.ttl_removed("session#x", {"user": "ann"})                                      # not a guest's: nothing follows
    aws.ttl_removed("setting#x", {})


def test_a_guests_lessons_go_with_the_guest(aws):  # noqa: F811
    t = aws.start_guest("9.9.9.8")[1]["token"]
    gid = call(aws, "POST", "/api/tutorial", t, {})[1]["id"]
    aws.ttl_removed(f"session#{t}", aws.store.get_session(t))
    assert aws.store.get_game(gid) is None


def test_records_in_dynamodb(aws):  # noqa: F811
    db: DynamoStorage = aws.store._store
    now = time.time()
    for name, ends in (("live", now + 60), ("dead", now - 60)):
        db.put_session({"token": name, "user": "ann", "expires": ends, "max": ends})
    assert db.delete_expired_sessions(now) == 1 and db.get_session("live") and db.session_users(now) == {"ann"}
    db.delete_session("live")
    assert db.get_session("live") is None
    nid = db.add_system_notice({"text": "x"})
    assert [n["id"] for n in db.list_system_notices()] == [nid]
    db.delete_system_notice(nid)
    assert db.list_system_notices() == [] and not db.set_feedback_done(99, True)
    assert db.get_map("none") is None and db.get_theme("none") is None


def test_a_long_list_comes_in_pages(aws, monkeypatch):  # noqa: F811
    db = aws.store._store
    for i in range(5):
        db.add_feedback({"text": str(i), "time": i})
    real, asked = db.t.query, []

    def two(**kw):
        asked.append(kw.get("ExclusiveStartKey"))
        return real(**kw | {"Limit": 2})
    monkeypatch.setattr(db.t, "query", two)
    assert len(db.list_feedback()) == 5 and len(asked) >= 3 and asked[0] is None and asked[1]


def test_a_timer_that_fails_does_not_lose_the_game():
    class Broken:
        def set(self, *a):
            raise RuntimeError("no scheduler")
        clear = set
    log = []
    s = TimedStorage(SqliteStorage(":memory:"), Broken(), lambda event, level="info", **k: log.append((event, level, k["error"])))
    s.put_game({"id": "g", "meta": {"status": "running", "deadline": time.time() + 60}, "body": {}})
    assert s.get_game("g")
    s.delete_game("g")
    assert s.get_game("g") is None and log == [("timer_failed", "error", "no scheduler")] * 2


def test_the_lambdas_other_events(monkeypatch):
    from aws import handlers
    seen, lines = [], []

    class Svc:
        def remind_subscribers(self):
            return {"sent": 2}

        def keep_games_open(self):
            return {"made": 3}

        def feedback_digest(self):
            return {"sent": 0}
    monkeypatch.setattr(handlers, "service", lambda arn: (seen.append(arn), Svc())[1])
    monkeypatch.setattr(handlers, "log", lambda event, *a, **k: lines.append((event, k)))
    monkeypatch.delenv("ORIGIN_SECRET", raising=False)
    fn = "arn:aws:lambda:us-east-1:123456789012:function:starfall"
    ctx = type("C", (), {"invoked_function_arn": fn + ":live"})()
    assert handlers.handler({"starfall": "subscription_reminders"}, ctx) == {"sent": 2, "made": 3}
    def broken(self):
        raise RuntimeError("no")
    with monkeypatch.context() as m:                                                    # one failing does not stop the other
        m.setattr(Svc, "remind_subscribers", broken)
        assert handlers.handler({"starfall": "subscription_reminders"}, ctx) == {"made": 3}
        assert lines[-1][0] == "daily_job_failed" and lines[-1][1]["job"] == "broken"
    seen.clear()
    assert handlers.handler({"starfall": "feedback_digest"}, ctx) == {"sent": 0} and seen == [fn + ":live"]
    assert handlers.handler({"what": 1}) == {"error": "unknown event"} and lines[-1][0] == "unknown_event"
    ev = {"requestContext": {"http": {"method": "GET", "sourceIp": "1.1.1.1"}}, "headers": {}}
    assert handlers.handler(ev | {"rawPath": "/etc"}, ctx)["statusCode"] == 404
    monkeypatch.setattr(handlers, "route", lambda *a: 1 / 0)
    out = handlers.handler(ev | {"rawPath": "/api/me"}, ctx)
    assert out["statusCode"] == 500 and "ZeroDivision" not in out["body"]                                     # the details are only in the log
    assert any(e == "exception" and "ZeroDivisionError" in k["traceback"] for e, k in lines)


def test_the_lambda_mails_when_a_sender_is_set(monkeypatch):
    from aws import handlers
    with moto.mock_aws():
        from app.dynamo import create_table
        create_table(boto3.resource("dynamodb"), "starfall-m")
        for k, v in {"STARFALL_TABLE": "starfall-m", "SCHEDULER_GROUP": "g", "SCHEDULER_ROLE_ARN": "arn:aws:iam::123456789012:role/r", "COGNITO_POOL_ID": POOL,
                     "COGNITO_CLIENT_ID": CLIENT, "COGNITO_DOMAIN": "x", "MAIL_FROM": "starfall@x.org", "SITE_URL": "https://s.example", "ENGINE_URL": "https://engine.example", "ENGINE_KEY": "k" * 40}.items():
            monkeypatch.setenv(k, v)
        monkeypatch.setattr(handlers, "_svc", None)
        svc = handlers.service("arn")
        assert svc.mailer.sender == "starfall@x.org" and svc.site_url == "https://s.example" and handlers.service("arn") is svc


def test_a_job_for_no_version_goes_to_the_one_in_use(monkeypatch):
    """Timers from before there were versions call the function itself, where the newest code is, live or not."""
    from aws import handlers
    fn, given = "arn:aws:lambda:us-east-1:123456789012:function:starfall", []
    monkeypatch.setenv("IN_USE_ARN", fn + ":live")
    monkeypatch.setattr(handlers, "_hand_on", lambda event, arn: given.append((event, arn)))
    monkeypatch.setattr(handlers, "service", lambda arn: 1 / 0)
    ctx = lambda arn: type("C", (), {"invoked_function_arn": arn})()                     # noqa: E731
    event = {"starfall": "deadline", "game": "g"}
    assert handlers.handler(event, ctx(fn)) == {"handed_on": True} and given == [(event, fn + ":live")]
    with pytest.raises(ZeroDivisionError):                                               # a version does its own work
        handlers.handler(event, ctx(fn + ":7"))


def test_the_test_site_leaves_accounts_alone():
    class Never:
        def __getattr__(self, name):
            raise AssertionError(name)
    c = Cognito("us-east-1", "p", "c", "d", client=Never(), ours=False)
    c.delete_user("ann"), c.reset_password("ann")
    assert Cloud(c, None, stage="test").public()["stage"] == "test"
