"""The AWS side (ToDo 6 and 7) on moto: Cognito tokens, the Lambda handler, deadline jobs, TTL follow-up and the
subscription's rules."""
import base64
import json
import os
import time

import pytest

os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
boto3 = pytest.importorskip("boto3")
moto = pytest.importorskip("moto")

from cryptography.hazmat.primitives import hashes  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import padding, rsa  # noqa: E402

from app import auth, retention  # noqa: E402
from app.cloud import Cloud, Cognito, TimedStorage, Timers  # noqa: E402
from app.dynamo import DynamoStorage, create_table  # noqa: E402
from app.router import Request, route  # noqa: E402
from app.service import Service, cognito_name  # noqa: E402

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
POOL, CLIENT = "us-east-1_TEST", "client123"
ISS = f"https://cognito-idp.us-east-1.amazonaws.com/{POOL}"


def b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def token(user="ann", groups=(), aud=CLIENT, exp=None, auth_time=None, sub=None, kid="k1", **more):
    now = time.time()
    head = b64(json.dumps({"alg": "RS256", "kid": kid}).encode())
    body = b64(json.dumps({"iss": ISS, "aud": aud, "token_use": "id", "exp": exp or now + 3600, "sub": sub or f"sub-{user}",
                           "cognito:username": user, "cognito:groups": list(groups),
                           "auth_time": auth_time or now} | more).encode())
    sig = KEY.sign(f"{head}.{body}".encode(), padding.PKCS1v15(), hashes.SHA256())
    return f"{head}.{body}.{b64(sig)}"


class FakeTimers:
    def __init__(self):
        self.jobs = {}

    def set(self, gid, at):
        self.jobs[gid] = at

    def clear(self, gid):
        self.jobs.pop(gid, None)


@pytest.fixture
def aws():
    with moto.mock_aws():
        monkey = pytest.MonkeyPatch()
        monkey.setattr(auth, "ITERATIONS", 1000)
        res = boto3.resource("dynamodb")
        name = f"starfall-{time.time_ns()}"
        create_table(res, name)
        cognito = Cognito("us-east-1", POOL, CLIENT, "login.example", client=boto3.client("cognito-idp"),
                          keys={"k1": KEY.public_key()})
        timers = FakeTimers()
        svc = Service(TimedStorage(DynamoStorage(name, res), timers), cloud=Cloud(cognito, timers))
        svc.system_user()
        svc.timers = timers
        svc.terms_version = None                 # the players here have agreed; test_messages.py tests the terms
        yield svc
        monkey.undo()


def call(svc, method, path, tok=None, body=None):
    h = {"authorization": f"Bearer {tok}"} if tok else {}
    return route(svc, Request(method, path, {}, h, json.dumps(body or {}).encode(), "1.2.3.4"))


# -- Cognito ---------------------------------------------------------------------------------------------------
def test_tokens_are_checked_and_make_an_account_on_first_sign_in(aws):
    assert call(aws, "GET", "/api/me", token())[1]["user"]["name"] == "ann"
    u = aws.store.get_user("ann")
    assert u["roles"] == ["join", "creator"] and u["sub"] == "sub-ann" and u["cognito_user"] == "ann"
    for bad in (token(aud="other"), token(exp=time.time() - 1), token(kid="nope"), token()[:-4] + "AAAA", "a.b.c"):
        assert call(aws, "GET", "/api/me", bad)[1]["user"] is None
    assert call(aws, "GET", "/api/me", token("boss", groups=["admin"]))[1]["user"]["roles"] == list(auth.ROLES)
    me = call(aws, "GET", "/api/me")[1]
    assert me["cloud"]["mode"] == "aws" and me["cloud"]["cognito"]["client_id"] == CLIENT


def test_names_from_google_and_clashes(aws):
    assert cognito_name({"cognito:username": "Google_1234567890"}) == "google_1234567890"
    assert cognito_name({"cognito:username": "7f3a@x"}) == "u7f3a-x"
    call(aws, "GET", "/api/me", token("dup", sub="s-1"))
    other = call(aws, "GET", "/api/me", token("dup", sub="s-2"))[1]["user"]["name"]
    assert other != "dup" and other.startswith("dup-")
    g = call(aws, "GET", "/api/me", token("Google_42", email="g@example.org", email_verified=True,
                                          identities=[{"providerName": "Google", "userId": "42"}]))[1]["user"]
    assert g["via"] == "google" and g["email"] == "g@example.org"
    assert call(aws, "GET", "/api/me", token("pat", email="p@example.org"))[1]["user"]["email"] == ""   # not verified


def test_passwords_and_passkeys_are_cognitos_job_on_aws(aws):
    for p in ("/api/signin", "/api/signup", "/api/me/password", "/api/me/passkeys/begin"):
        assert call(aws, "POST", p, token())[0] == 400


def test_deleting_an_account_needs_a_recent_sign_in_and_removes_it_from_cognito(aws):
    c = aws.cloud.cognito.client
    pool = c.create_user_pool(PoolName="p")["UserPool"]["Id"]
    aws.cloud.cognito.pool_id = pool
    c.admin_create_user(UserPoolId=pool, Username="ann")
    old = token(auth_time=time.time() - 3600)
    out = call(aws, "POST", "/api/me/delete", old)[1]
    assert not out["ok"] and out["reauth"]
    assert call(aws, "POST", "/api/me/delete", token())[1]["ok"]
    assert aws.store.get_user("ann") is None
    assert c.list_users(UserPoolId=pool)["Users"] == []


# -- deadline jobs and TTL ---------------------------------------------------------------------------------------
def make_game(svc, tok, **settings):
    body = {"name": "G", "creator_plays": True, "seats": [{"kind": "open"}, {"kind": "ai", "ai_level": "cowardly"}],
            "settings": {"opening_purchase": False} | settings}
    st, out = call(svc, "POST", "/api/games", tok, body)
    assert out.get("ok"), out
    return out["id"]


def test_each_running_game_with_a_time_limit_has_one_deadline_job(aws):
    boss = token("boss", groups=["admin"])
    gid = make_game(aws, boss, deadline_days=3, missed_turn="skip")
    assert gid not in aws.timers.jobs                                           # not started: no job
    assert call(aws, "POST", f"/api/games/{gid}/start", boss)[1]["ok"]
    at = aws.timers.jobs[gid]
    assert abs(at - (time.time() + 3 * 86400)) < 60
    aws.deadline_job(gid)                                                       # fired early: nothing to play
    assert aws.store.get_game(gid)["meta"]["turn"] == 1
    rec = aws.store.get_game(gid)
    before = (rec["meta"]["turn"], rec["meta"]["phase"])
    rec["meta"]["deadline"] = time.time() - 1                                    # now overdue
    aws.store.put_game(rec)
    assert aws.deadline_job(gid)
    m = aws.store.get_game(gid)["meta"]
    assert (m["turn"], m["phase"]) != before, m                                  # played on (the opening, or a turn)
    assert aws.timers.jobs[gid] > time.time() + 86400                           # replaced by the next turn's
    call(aws, "POST", f"/api/admin/games/{gid}/end", boss)
    assert gid not in aws.timers.jobs                                           # finished: gone


def test_real_scheduler_jobs_on_moto():
    with moto.mock_aws():
        c = boto3.client("scheduler")
        c.create_schedule_group(Name="starfall")
        t = Timers("starfall", "arn:aws:iam::123456789012:role/r", "arn:aws:lambda:us-east-1:123456789012:function:f", client=c)
        t.set("ab12", time.time() + 600)
        t.set("ab12", time.time() + 900)                                        # replaced, not doubled
        jobs = c.list_schedules(GroupName="starfall")["Schedules"]
        assert [j["Name"] for j in jobs] == ["starfall-deadline-ab12"]
        got = c.get_schedule(Name="starfall-deadline-ab12", GroupName="starfall")
        assert json.loads(got["Target"]["Input"]) == {"starfall": "deadline", "game": "ab12"}
        t.clear("ab12"), t.clear("ab12")                                        # clearing twice is fine
        assert c.list_schedules(GroupName="starfall")["Schedules"] == []


def test_ttl_follow_up_for_games_users_and_guests(aws):
    boss = token("boss", groups=["admin"])
    gid = make_game(aws, boss)
    aws.store.add_chat(gid, {"text": "hi"})
    aws.ttl_removed(f"game#{gid}", {})
    assert aws.store.get_game(gid) is None and aws.store.list_chat(gid) == []
    call(aws, "GET", "/api/me", token("ann"))
    aws.ttl_removed("user#ann", aws.store.get_user("ann"))
    assert aws.store.get_user("ann") is None
    g = aws.start_guest("9.9.9.9")[1]
    gname = aws.session_user(g["token"])["name"]
    aws.ttl_removed(f"session#{g['token']}", aws.store.get_session(g["token"]))
    assert aws.store.get_user(gname) is None


def test_lambda_handler_api_deadline_and_stream(monkeypatch):
    with moto.mock_aws():
        res = boto3.resource("dynamodb")
        create_table(res, "starfall-h")
        boto3.client("scheduler").create_schedule_group(Name="starfall")
        monkeypatch.setenv("STARFALL_TABLE", "starfall-h")
        monkeypatch.setenv("SCHEDULER_GROUP", "starfall")
        monkeypatch.setenv("SCHEDULER_ROLE_ARN", "arn:aws:iam::123456789012:role/r")
        monkeypatch.setenv("COGNITO_POOL_ID", POOL)
        monkeypatch.setenv("COGNITO_CLIENT_ID", CLIENT)
        monkeypatch.setenv("COGNITO_DOMAIN", "login.example")
        monkeypatch.setenv("ORIGIN_SECRET", "s3cret")
        monkeypatch.setenv("ENGINE_URL", "https://engine.example"), monkeypatch.setenv("ENGINE_KEY", "k" * 40)
        from aws import handlers
        monkeypatch.setattr(handlers, "_svc", None)
        ev = {"requestContext": {"http": {"method": "GET", "sourceIp": "1.1.1.1"}}, "rawPath": "/api/me",
              "headers": {"X-Origin-Verify": "s3cret"}, "body": None}
        ctx = type("C", (), {"invoked_function_arn": "arn:aws:lambda:us-east-1:123456789012:function:starfall"})()
        out = handlers.handler(ev, ctx)
        assert out["statusCode"] == 200 and json.loads(out["body"])["cloud"]["mode"] == "aws"
        assert handlers.handler(ev | {"headers": {}}, ctx)["statusCode"] == 403      # not through CloudFront
        seen, real = [], handlers.route
        monkeypatch.setattr(handlers, "route", lambda svc, req: (seen.append(req.ip), (200, {}))[1])
        handlers.handler(ev | {"headers": {"X-Origin-Verify": "s3cret", "X-Forwarded-For": "6.6.6.6, 2.2.2.2",
                                           "CloudFront-Viewer-Address": "2001:db8::1:443"}}, ctx)
        handlers.handler(ev | {"headers": {"X-Origin-Verify": "s3cret", "CloudFront-Viewer-Address": "2.2.2.2:5555"}}, ctx)
        assert seen == ["2001:db8::1", "2.2.2.2"]                                    # the viewer, not a forged header
        monkeypatch.setattr(handlers, "route", real)
        assert handlers.handler({"starfall": "deadline", "game": "nope"}, ctx) == {"played": False}
        assert handlers.handler({"starfall": "feedback_digest"}, ctx)["why"] == "no mail settings"      # MAIL_FROM is not set
        svc = handlers._svc
        svc.store.add_chat("g9", {"text": "x"})
        rec = {"eventName": "REMOVE", "userIdentity": {"type": "Service", "principalId": "dynamodb.amazonaws.com"},
               "dynamodb": {"OldImage": {"pk": {"S": "game#g9"}, "j": {"S": json.dumps({"status": "lobby"})}}}}
        manual = rec | {"userIdentity": {}}
        assert handlers.handler({"Records": [rec, manual]}, ctx) == {"handled": 1}
        assert svc.store.list_chat("g9") == []


# -- the subscription's rules (ToDo 7) -----------------------------------------------------------------------------
def subscribe(svc, name, days=30):
    u = svc.store.get_user(name)
    u["subscribed_until"] = time.time() + days * 86400
    svc.store.put_user(u)


def test_real_time_games_need_a_subscription_to_create_and_to_join(aws):
    ann, bob = token("ann"), token("bob")
    call(aws, "GET", "/api/me", bob)
    out = call(aws, "POST", "/api/games", ann, {"name": "R", "creator_plays": True, "seats": [{"kind": "open"}, {"kind": "open"}],
                                                 "settings": {"deadline_minutes": 5, "deadline_days": None}})[1]
    assert not out["ok"] and out["subscription"] and "real-time" in out["errors"][0]
    subscribe(aws, "ann")
    gid = make_game(aws, ann, deadline_minutes=5, deadline_days=None)
    rec = aws.store.get_game(gid)
    rec["meta"]["seats"][1] = {"kind": "open", "user": None, "invite": None}
    aws.store.put_game(rec)
    out = call(aws, "POST", f"/api/games/{gid}/join", bob, {"seat": 1})[1]
    assert not out["ok"] and out["subscription"]
    listed = lambda: [g["needs_subscription"] for g in call(aws, "GET", "/api/games", bob)[1]["open"]]
    assert listed() == [True]
    subscribe(aws, "bob")
    assert listed() == [False]
    assert call(aws, "POST", "/api/here", ann)[1]["waiting"][0]["id"] == gid          # ann is there
    assert aws.store.last_here("ann") > time.time() - 5 and aws.store.last_here("bob") is None
    assert call(aws, "POST", f"/api/games/{gid}/join", bob, {"seat": 1})[1]["ok"]


def test_one_game_a_week_without_a_subscription(aws):
    ann = token("ann")
    make_game(aws, ann)
    out = call(aws, "POST", "/api/games", ann, {"name": "2", "creator_plays": True,
                                                 "seats": [{"kind": "open"}, {"kind": "ai", "ai_level": "cowardly"}]})[1]
    assert not out["ok"] and "one new game a week" in out["errors"][0]
    plan = call(aws, "GET", "/api/me", ann)[1]["plan"]
    assert plan["next_free_game"] > time.time() + 6 * 86400 and not plan["subscribed"]
    gid = aws.store.list_games()[0]["id"]
    call(aws, "POST", f"/api/games/{gid}/delete", ann)
    assert "one new game a week" in call(aws, "POST", "/api/games", ann, {"name": "3", "creator_plays": True,
           "seats": [{"kind": "open"}, {"kind": "open"}]})[1]["errors"][0]          # deleting does not give it back
    u = aws.store.get_user("ann")
    u["games_created"] = [time.time() - 8 * 86400]
    aws.store.put_user(u)
    make_game(aws, ann)                                                          # a week later
    subscribe(aws, "ann")
    make_game(aws, ann), make_game(aws, ann)                                     # subscribers: as many as they like


def test_big_games_ai_seats_maps_and_themes_need_a_subscription(aws):
    ann = token("ann")
    six_ai = {"name": "AI", "creator_plays": True, "seats": [{"kind": "open"}] + [{"kind": "ai", "ai_level": "cowardly"}] * 5,
              "settings": {"map_id": "real-alpha-persei"}}
    out = call(aws, "POST", "/api/games", ann, six_ai)[1]
    assert not out["ok"] and "more than 3 AI" in out["errors"][0]
    out = call(aws, "POST", "/api/games", ann, six_ai | {"seats": six_ai["seats"][:4] + [{"kind": "open"}] * 3,
                                                          "settings": {"map_id": "real-forty"}})[1]
    assert not out["ok"] and "more than 6 players" in out["errors"][0]
    big = {"name": "B", "creator_plays": True, "seats": [{"kind": "open"}, {"kind": "open"}], "settings": {"map_id": "real-lmc"}}
    assert "stars or more" in call(aws, "POST", "/api/games", ann, big)[1]["errors"][0]
    assert call(aws, "POST", "/api/maps", ann, {"name": "x"})[1]["subscription"]
    assert call(aws, "POST", "/api/themes", ann, {"name": "x"})[1]["subscription"]
    subscribe(aws, "ann")
    assert call(aws, "POST", "/api/games", ann, six_ai)[1]["ok"]


def test_an_admin_sets_a_subscription_by_hand_and_the_system_user_needs_none(aws):
    boss = token("boss", groups=["admin"])
    call(aws, "GET", "/api/me", token("ann"))
    until = time.time() + 86400
    assert call(aws, "POST", "/api/admin/users/ann", boss, {"subscribed_until": until})[1]["ok"]
    assert call(aws, "GET", "/api/me", token("ann"))[1]["plan"]["subscribed"]
    call(aws, "POST", "/api/admin/users/ann", boss, {"subscribed_until": 0})
    assert not call(aws, "GET", "/api/me", token("ann"))[1]["plan"]["subscribed"]
    out = aws.admin_quick_games(aws.store.get_user("boss"), [{"players": 2, "map_id": "frontier"}], "m5")[1]
    assert out["ok"]                                                              # real-time quick games by Sun Barons


def bought(svc, name, days, state="active", renews=True, paid_to=None):
    """What the billing Lambda (in another, private repo) writes."""
    svc.store.t.put_item(Item={"pk": f"subscription#sub-{name}", "subscribed_until": int(time.time() + days * 86400),
                               "state": state, "auto_renew": renews, "paid_to": int(paid_to or time.time() + days * 86400), "fastspring_subscription": "s1", "live": True, "changed": 1})


def plan(svc, name, **more):
    return call(svc, "GET", "/api/me", token(name, **more))[1]["plan"]


def test_a_bought_subscription_counts_until_it_ends(aws):
    assert not plan(aws, "ann")["subscribed"] and plan(aws, "ann")["bought"] is None
    bought(aws, "ann", 30)
    p = plan(aws, "ann")
    assert p["subscribed"] and p["bought"] == "active" and p["free_ai_seats"] is None
    make_game(aws, token("ann")), make_game(aws, token("ann"))
    subscribe(aws, "ann", 90)                                                      # the later of the two dates counts
    assert plan(aws, "ann")["subscribed_until"] > time.time() + 89 * 86400
    subscribe(aws, "ann", -1)
    assert plan(aws, "ann")["subscribed"]
    bought(aws, "ann", -1, "deactivated")
    p = plan(aws, "ann")
    assert not p["subscribed"] and p["bought"] == "deactivated" and p["next_free_game"]
    assert not plan(aws, "bob")["subscribed"]


def test_whether_a_bought_subscription_renews_by_itself(aws):
    assert not plan(aws, "ann")["renews"]
    for state, auto, want in (("active", True, True), ("overdue", True, True), ("active", False, False), ("canceled", True, False)):
        bought(aws, "ann", 30, state, auto)
        assert plan(aws, "ann")["renews"] is want


def test_reminders_before_a_subscription_is_up(aws):
    day, end = 86400, 1829606400                                                # up on 24 December 2027
    said = lambda name="ann": [n["text"] for n in aws.store.list_notices(name) if n["kind"] == "admin_message"]
    run = lambda before: aws.remind_subscribers(end - before * day + 45000)["sent"]
    for name in ("ann", "bob", "cat", "dan"):
        plan(aws, name)
    bought(aws, "ann", 0, renews=False, paid_to=end)
    bought(aws, "bob", 0, renews=True, paid_to=end)                              # renews by itself: another text
    bought(aws, "cat", 0, "canceled", renews=False, paid_to=end)                 # they know
    assert [run(d) for d in (60, 46, 31, 30, 29, 16, 15, 14, 8, 7, 6, 1)] == [0, 0, 1, 1, 0, 0, 2, 0, 0, 1, 0, 0]
    assert len(said()) == 1 and "up on December 24, 2027." in said()[0]     # the newest replaces the last
    assert run(0) == 1 and run(0) == 0 and "up today, December 24, 2027" in said()[0]
    assert run(-1) == 0 and "renews by itself" in said("bob")[0] and not said("cat")
    bought(aws, "ann", 0, renews=False, paid_to=end + 365 * day)                 # paid for the next year
    assert run(-2) == 0 and said() == [] and "sub_reminded" not in aws.store.get_user("ann")
    assert run(-365 + 12) == 1 and "December 23, 2028" in said()[0]              # the 30- and 15-day runs were missed
    sent = [m for m in aws.store.list_messages() if m["to"] == "ann"]             # the admins see all of them in their list
    assert len(sent) == 5 and {(m["by"], m["kind"]) for m in sent} == {("starfall", "message")}


def test_reminders_for_a_subscription_set_by_hand(aws):
    now = 1829606400
    plan(aws, "ann")
    u = aws.store.get_user("ann")
    said = lambda: [n["text"] for n in aws.store.list_notices("ann")]
    aws.store.put_user(u | {"subscribed_until": now + 7 * 86400 + 86399})
    assert aws.remind_subscribers(now + 45000)["sent"] == 1 and "up on December 31, 2027." in said()[0] and "Subscribe page" in said()[0]
    aws.store.put_user(aws.store.get_user("ann") | {"subscribed_until": now + 86399})     # the admin moves the date
    assert aws.remind_subscribers(now + 45001)["sent"] == 1 and len(said()) == 1 and "today, December 24" in said()[0]
    bought(aws, "ann", 0, paid_to=now + 300 * 86400)                              # one that renews by itself takes over
    assert aws.remind_subscribers(now + 45002)["sent"] == 0 and said() == []


def test_reminders_before_a_subscription_renews_by_itself(aws, monkeypatch):
    day, end = 86400, 1829606400                                                # renews on 24 December 2027
    said = lambda: [n["text"] for n in aws.store.list_notices("ann")]
    run = lambda before: aws.remind_subscribers(end - before * day + 45000)["sent"]
    plan(aws, "ann")
    bought(aws, "ann", 0, paid_to=end)
    assert [run(d) for d in (60, 46, 45, 44, 30, 16)] == [0, 0, 1, 0, 0, 0]
    assert len(said()) == 1 and "renews by itself on December 24, 2027." in said()[0] and "cancel before then" in said()[0] and "(" not in said()[0]
    monkeypatch.setattr(aws.cloud, "billing", {"price": "US$12 a year"})
    assert [run(d) for d in (15, 14, 7, 1, 0, -1)] == [1, 0, 0, 0, 0, 0]
    assert len(said()) == 1 and "(US$12 a year, plus tax where it applies)" in said()[0]
    bought(aws, "ann", 0, paid_to=end + 365 * day)                               # it renewed
    assert run(-2) == 0 and said() == []
    assert run(-365 + 45) == 1 and "December 23, 2028" in said()[0]
    bought(aws, "ann", 0, renews=False, paid_to=end + 365 * day)                 # the same date, but it no longer renews
    assert run(-365 + 30) == 1 and len(said()) == 1 and "does not renew by itself" in said()[0]
    bought(aws, "ann", 0, "canceled", paid_to=end + 365 * day)
    assert run(-365 + 15) == 0 and said() == []


def test_one_players_trouble_does_not_stop_the_reminders(aws, monkeypatch):
    for name in ("ann", "bob"):
        plan(aws, name)
        bought(aws, name, 5, renews=False)
    real = aws.store.get_subscription
    monkeypatch.setattr(aws.store._store, "get_subscription", lambda s: 1 / 0 if s == "sub-ann" else real(s))
    assert aws.remind_subscribers() == {"sent": 1}


def test_a_paying_account_is_kept_while_its_subscription_runs(aws):
    plan(aws, "ann")
    before = retention.user_delete_at(aws.store.get_user("ann"))
    bought(aws, "ann", 365)
    plan(aws, "ann")
    u = aws.store.get_user("ann")
    assert retention.user_delete_at(u) > before + 364 * 86400
    boss = token("boss", groups=["admin"])
    row = [x for x in call(aws, "GET", "/api/admin/users", boss)[1]["users"] if x["name"] == "ann"][0]
    assert row["bought_until"] == u["bought_until"] and not row["subscribed_until"]
    aws.delete_user("ann", "test")
    assert aws.store.get_subscription("sub-ann") is None


def test_who_is_offered_the_sale(aws):
    sale = {"url": "https://b.example/?claim=1", "store": "s.example/popup", "product": "p", "price": "US$12 a year"}
    aws.cloud.billing = sale
    cloud = lambda: call(aws, "GET", "/api/me")[1]["cloud"]["subscriptions"]
    assert plan(aws, "ann")["billing"] is None and cloud() == "soon"
    aws.cloud.subscriptions = "test"
    assert plan(aws, "ann")["billing"] is None and cloud() == "soon"
    assert plan(aws, "boss", groups=["admin"])["billing"] == sale | {"player": "sub-boss"}
    aws.cloud.subscriptions = "live"
    assert plan(aws, "ann")["billing"] == sale | {"player": "sub-ann"} and cloud() == "live"


def test_the_local_server_keeps_everything_free():
    from app.storage import SqliteStorage
    svc = Service(SqliteStorage(":memory:"))
    u = {"name": "ann", "roles": ["join", "creator"]}
    assert svc.subscribed(u) and svc.plan(u)["free"] and svc.next_free_game(u) is None
    assert svc.check_making(u, "themes") is None


# -- games kept open ---------------------------------------------------------------------------------------------------
KEEP = [{"players": n, "time_limit": t, "games": 3} for n, t in ((2, "d3"), (4, "d3"), (6, "d3"), (2, "m5"), (4, "m5"))]


def test_the_list_of_games_to_keep_open_is_checked(aws):
    boss = token("boss", groups=["admin"])
    row = KEEP[0]
    for bad in (None, "x", [row] * 2, [row | {"players": 9}], [row | {"games": 11}], [row | {"games": "many"}], [row | {"time_limit": "m16"}],
                [{}], ["x"], [row] * 13):
        assert call(aws, "POST", "/api/admin/quick_settings", boss, {"keep": bad})[1]["ok"] is False, bad
    assert call(aws, "GET", "/api/admin/quick_settings", boss)[1]["keep"] == [] and aws.keep_games_open() == {"made": 0}
    assert not aws._open_games()


def test_trouble_making_games_does_not_undo_a_deletion(aws, monkeypatch):
    boss = token("boss", groups=["admin"])
    call(aws, "POST", "/api/admin/quick_settings", boss, {"keep": [KEEP[0] | {"games": 1}]})
    gid = aws.store.list_games()[0]["meta"].get("id") or aws.store.list_games()[0]["id"]
    monkeypatch.setattr(aws, "keep_games_open", lambda: 1 / 0)
    assert call(aws, "POST", f"/api/games/{gid}/delete", boss)[1]["ok"] and not aws._open_games()


def test_games_are_kept_open(aws):
    import collections
    boss = token("boss", groups=["admin"])
    call(aws, "GET", "/api/me", boss)
    kinds = lambda: collections.Counter((len(m["seats"]), m["settings"].get("deadline_days"), m["settings"].get("deadline_minutes")) for m in aws._open_games())
    want = {(2, 3, None): 3, (4, 3, None): 3, (6, 3, None): 3, (2, None, 5): 3, (4, None, 5): 3}
    out = call(aws, "POST", "/api/admin/quick_settings", boss, {"keep": KEEP})[1]                      # saving the list makes them
    assert out["made"] == 15 and out["keep"] == KEEP and kinds() == want
    for n, top in ((2, 4), (6, 6)):                                                # small maps, all different
        ids = [m["settings"]["map_id"] for m in aws._open_games() if len(m["seats"]) == n and m["settings"].get("deadline_days")]
        assert len(set(ids)) == 3 and all(m["max_players"] == top for m in aws._builtin_maps() if m["id"] in ids)
    assert aws.keep_games_open() == {"made": 0}
    two = [r for r in aws.store.list_games() if len(r["meta"]["seats"]) == 2 and r["meta"]["settings"].get("deadline_days")]
    call(aws, "POST", f"/api/games/{two[0]['id']}/delete", boss)
    assert kinds() == want                                                         # made again at once
    for name in ("ann", "bob"):                                                    # filled: it starts, and another takes its place
        plan(aws, name)
        assert call(aws, "POST", f"/api/games/{two[1]['id']}/join", token(name), {"seat": 0 if name == "ann" else 1})[1]["ok"]
    assert call(aws, "POST", f"/api/games/{two[2]['id']}/join", token("ann"), {"seat": 0})[1]["ok"]
    assert kinds() == want and aws.keep_games_open() == {"made": 0}                # one half full still counts
    aws.admin_quick_games(aws.store.get_user("boss"), [{"ais": 3}, {"players": 4}], "d7")                 # other kinds do not count
    assert aws.keep_games_open() == {"made": 0}
    assert aws.keep_games_open(now=time.time() + 31 * 86400)["made"] == 0            # they wait as long as it takes


class Box:
    def __init__(self):
        self.sent, self.fail = [], None

    def deliverable(self, addresses):
        return addresses

    def send(self, to, subject, text):
        if self.fail:
            raise self.fail
        self.sent.append((to, subject, text))


def test_the_admins_get_an_email_about_each_new_subscription(aws):
    aws.mailer, aws.site_url = Box(), "https://s.example"
    plan(aws, "ann")
    bought(aws, "ann", 365, paid_to=1829606400)
    plan(aws, "ann")
    assert not aws.mailer.sent                                                    # no admin yet: kept for the daily run
    plan(aws, "boss", groups=["admin"])
    boss = aws.store.get_user("boss")
    aws.store.put_user(boss | {"email": "boss@x.org"})
    aws.mailer.fail = RuntimeError("SES is down")
    assert aws.remind_subscribers()["sent"] == 0 and not aws.mailer.sent
    aws.mailer.fail = None
    aws.remind_subscribers(), aws.remind_subscribers(), plan(aws, "ann")
    (to, subject, text), = aws.mailer.sent
    assert to == ["boss@x.org"] and subject == "Sun Barons: new subscription, ann"
    assert "ann" in text and "Paid to December 24, 2027. It renews by itself." in text and "s1" in text and "https://s.example/admin" in text
    bought(aws, "ann", 400, renews=False)                                         # changes to the same one: no email
    plan(aws, "ann")
    assert len(aws.mailer.sent) == 1
    plan(aws, "bob")
    bought(aws, "bob", 365, "canceled")
    plan(aws, "bob")
    assert len(aws.mailer.sent) == 2 and "cancelled already" in aws.mailer.sent[1][2]                 # at once, when the buyer's page asks
    aws.mailer = None
    assert not aws.email_admins("x", "y", "sale_email")
