"""The one Lambda function on AWS (ToDo 6). `handler` takes four kinds of event:

- a web request from CloudFront to the function URL (/api/..., the game engine's news among them): `app/router.py`, as on the local server. CloudFront
  adds a secret header (X-Origin-Verify); requests without it (someone calling the function URL directly) are refused;
- {"starfall": "deadline", "game": id} from a game's EventBridge Scheduler job: play its overdue turn;
- {"starfall": "feedback_digest"} from a daily schedule: email the admins the new feedback (app/digest.py);
- {"starfall": "subscription_reminders"} from a daily schedule: tell players whose subscription is up soon (app/plans.py);
- {"starfall": "check"}: before a new version goes live: can it read its table and reach the engine and our plugin? It changes nothing;
- {"starfall": "put_back_old"}: before going back to the server from before the game engine (`Playing.put_back_old`);
- DynamoDB stream records: items TTL deleted (old image), for the follow-up work (`Service.ttl_removed`).

Each release is a new version of this function; its alias "live" says which one is in use (Infrastructure/scripts/release.py). Timers and
schedules call the alias. A job that calls the function itself (timers from before there were versions) is handed on to the version in use.

Settings come from environment variables that Terraform sets (see `Infrastructure/modules/starfall/lambda.tf`).
"""
from __future__ import annotations

import base64
import hmac
import json
import os
import time
from datetime import datetime, timezone

from app.cloud import Cloud, Cognito, TimedStorage, Timers
from app.digest import SesMailer
from app.dynamo import DynamoStorage
from app.engine import Engine
from app.router import Request, route
from app.service import Service

_svc: Service | None = None


def log(event: str, level: str = "info", **fields):
    """JSON lines to CloudWatch."""
    rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "level": level, "event": event, **fields}
    print(json.dumps(rec, default=str), flush=True)


def service(function_arn: str = "") -> Service:
    """One service per Lambda instance, made on its first event."""
    global _svc
    if _svc is None:
        env = os.environ
        region = env.get("AWS_REGION", "us-east-1")
        store = DynamoStorage(env["STARFALL_TABLE"])
        timers = Timers(env["SCHEDULER_GROUP"], env["SCHEDULER_ROLE_ARN"], function_arn, region=region)
        stage = env.get("STAGE", "live")
        cognito = Cognito(region, env["COGNITO_POOL_ID"], env["COGNITO_CLIENT_ID"], env["COGNITO_DOMAIN"], ours=stage == "live")
        cloud = Cloud(cognito, timers, env.get("SUBSCRIPTIONS", "soon"), json.loads(env.get("BILLING") or "null"), stage)
        _svc = Service(TimedStorage(store, timers, log), log=log, cloud=cloud, engine=Engine(env["ENGINE_URL"], env["ENGINE_KEY"]))
        _svc.system_user()
        if env.get("MAIL_FROM"):
            _svc.mailer, _svc.site_url = SesMailer(env["MAIL_FROM"], region), env.get("SITE_URL", "")
    return _svc


def _api(event: dict, svc: Service) -> dict:
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    secret = os.environ.get("ORIGIN_SECRET", "")
    if secret and not hmac.compare_digest(headers.get("x-origin-verify", ""), secret):
        return {"statusCode": 403, "body": json.dumps({"error": "forbidden"})}
    http = event["requestContext"]["http"]
    raw = event.get("body") or ""
    raw = base64.b64decode(raw) if event.get("isBase64Encoded") else raw.encode()
    viewer = headers.get("cloudfront-viewer-address", "")          # "ip:port", set by CloudFront (cannot be forged)
    ip = viewer.rsplit(":", 1)[0].strip("[]") if viewer else http.get("sourceIp", "")
    req = Request(http["method"], event.get("rawPath", http.get("path", "/")), event.get("queryStringParameters") or {},
                  headers, raw, ip)
    t0 = time.time()
    if not req.path.startswith("/api/"):
        status, body = 404, {"error": "not found"}
    else:
        try:
            status, body = route(svc, req)
        except Exception:
            import traceback
            log("exception", "error", method=req.method, path=req.path, traceback=traceback.format_exc())
            status, body = 500, {"error": "something went wrong on the server"}
    log("request", method=req.method, path=req.path, status=status, user=req.user, viewer=bool(viewer), ms=round((time.time() - t0) * 1000, 1))
    return {"statusCode": status, "headers": {"content-type": "application/json", "cache-control": "no-store"},
            "body": json.dumps(body)}


def _stream(event: dict, svc: Service) -> dict:
    done = 0
    for r in event["Records"]:
        if r.get("eventName") != "REMOVE" or (r.get("userIdentity") or {}).get("type") != "Service":
            continue                                    # only TTL deletions (DynamoDB itself removing an item)
        old = r["dynamodb"].get("OldImage") or {}
        pk = old.get("pk", {}).get("S", "")
        rec = json.loads(old["j"]["S"]) if "j" in old else {}
        svc.ttl_removed(pk, rec)
        done += 1
    return {"handled": done}


def _daily(svc: Service, **when) -> dict:
    """The daily job: subscription reminders, and games for people to join. One failing does not stop the other."""
    out = {}
    for job in (svc.remind_subscribers, svc.keep_games_open):
        try:
            out |= job(**when)
        except Exception:
            import traceback
            log("daily_job_failed", "error", job=job.__name__, traceback=traceback.format_exc())
    return out


def _hand_on(event: dict, arn: str) -> None:
    import boto3
    boto3.client("lambda").invoke(FunctionName=arn, InvocationType="Event", Payload=json.dumps(event).encode())
    log("handed_on", to=arn)


def handler(event: dict, context=None):
    arn, in_use = getattr(context, "invoked_function_arn", "") or "", os.environ.get("IN_USE_ARN", "")
    if in_use and arn.count(":") == 6 and "requestContext" not in event:     # called without a version
        _hand_on(event, in_use)
        return {"handed_on": True}
    svc = service(in_use or arn)
    if event.get("starfall") == "check":
        svc.store.get_setting("check")
        return {"ok": True, "pack": svc.engine.call("GET", "/about")["pack"]}
    if event.get("starfall") == "put_back_old":
        return svc.put_back_old()
    if event.get("starfall") == "deadline":
        played = svc.deadline_job(str(event.get("game", "")))
        log("deadline_job", game=event.get("game"), played=played)
        return {"played": played}
    if event.get("starfall") == "feedback_digest":
        return svc.feedback_digest()
    if event.get("starfall") == "subscription_reminders":
        return _daily(svc)
    if "Records" in event:
        return _stream(event, svc)
    if "requestContext" in event:
        return _api(event, svc)
    log("unknown_event", "warning", keys=list(event))
    return {"error": "unknown event"}
