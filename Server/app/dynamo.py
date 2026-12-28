"""DynamoDB storage (ToDo 6): the same `Storage` interface as SQLite, in one table.

Layout (`Docs/dynamodb.md`):
- Key `pk` (string), e.g. `user#ann`, `game#3fa2c1d0`, `gamebody#3fa2c1d0`, `chat#17`.
- Record kinds that are listed carry `kind` and `k2` and so appear in the index `by_kind` (partition `kind`, sort
  `k2`): every list is a query on it, never a scan. Large parts (a game's body, a map, a theme) live in their own
  items without `kind`, so they stay out of the index and lists never read them.
- `j`: the record as JSON text; `b`: gzip-compressed JSON (game bodies, maps, themes).
- `expires`: the table's TTL attribute (Unix seconds), from `retention.py`. TTL deletes late (up to about 2 days); the
  service already treats out-of-date games as gone, and sessions carry their own end.
- Number ids (chat, notices, feedback) come from counter items (`counter#<name>`, an atomic ADD).
"""
from __future__ import annotations

import gzip
import json

from . import retention
from .storage import ConflictError, Storage


def _gz(x) -> bytes:
    return gzip.compress(json.dumps(x, separators=(",", ":")).encode(), 6)


def _ungz(b) -> object:
    return json.loads(gzip.decompress(bytes(b.value if hasattr(b, "value") else b)))


def _pad(n: int) -> str:
    return f"{n:012d}"


ENDED = ("canceled", "deactivated")          # FastSpring's states of a subscription that will not go on


class DynamoStorage(Storage):
    def __init__(self, table_name: str, resource=None):
        import boto3
        from boto3.dynamodb.conditions import Key
        self._Key = Key
        self.ddb = resource or boto3.resource("dynamodb")
        self.t = self.ddb.Table(table_name)
        self.client = self.t.meta.client

    # -- helpers ------------------------------------------------------------------------------------------
    def _get(self, pk: str) -> dict | None:
        return self.t.get_item(Key={"pk": pk}, ConsistentRead=True).get("Item")

    def _put(self, pk: str, rec: dict, kind: str | None = None, k2: str | None = None, expires: float | None = None,
             **extra):
        item = {"pk": pk, "j": json.dumps(rec), **extra}
        if kind:
            item |= {"kind": kind, "k2": k2 or pk}
        if expires:
            item["expires"] = int(expires)
        self.t.put_item(Item=item)

    def _query(self, kind: str, newest_first: bool = False) -> list[dict]:
        out, kw = [], {"IndexName": "by_kind", "KeyConditionExpression": self._Key("kind").eq(kind),
                       "ScanIndexForward": not newest_first}
        while True:
            r = self.t.query(**kw)
            out += r["Items"]
            if "LastEvaluatedKey" not in r:
                return out
            kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]

    def _delete(self, *pks: str) -> None:
        with self.t.batch_writer() as w:
            for pk in pks:
                w.delete_item(Key={"pk": pk})

    def _next_id(self, name: str) -> int:
        r = self.t.update_item(Key={"pk": f"counter#{name}"}, UpdateExpression="ADD n :one",
                               ExpressionAttributeValues={":one": 1}, ReturnValues="UPDATED_NEW")
        return int(r["Attributes"]["n"])

    @staticmethod
    def _j(item) -> dict:
        return json.loads(item["j"])

    # -- users --------------------------------------------------------------------------------------------
    def get_user(self, name):
        it = self._get(f"user#{name.lower()}")
        return self._j(it) if it else None

    def put_user(self, user):
        n = user["name"].lower()
        extra = {"sub": user["sub"]} if user.get("sub") else {}
        self._put(f"user#{n}", user, "user", n, retention.user_delete_at(user), **extra)

    def list_users(self):
        return [self._j(i) for i in self._query("user")]

    def count_users(self):
        r = self.t.query(IndexName="by_kind", KeyConditionExpression=self._Key("kind").eq("user"), Select="COUNT")
        return int(r["Count"])

    def delete_user(self, name):
        self._delete(f"user#{name.lower()}")

    def get_subscription(self, sub):
        it = self._get(f"subscription#{sub}")
        if not it:
            return None
        state = it.get("state", "")
        return {"until": int(it["subscribed_until"]), "state": state, "id": it.get("fastspring_subscription"),
                "renews": bool(it.get("auto_renew", True)) and state not in ENDED,
                "manual": not it.get("auto_renew", True) and state not in ENDED,
                "paid_to": int(it["paid_to"]) if it.get("paid_to") else None}

    def note_here(self, user, now):
        self._put(f"here#{user}", {"t": now}, expires=now + 86400)

    def last_here(self, user):
        it = self._get(f"here#{user}")
        return self._j(it)["t"] if it else None

    def delete_subscription(self, sub):
        self._delete(f"subscription#{sub}")

    # -- sessions (guests' only on AWS; everyone signs in through Cognito) ---------------------------------
    def get_session(self, token):
        it = self._get(f"session#{token}")
        return self._j(it) if it else None

    def put_session(self, s):
        self._put(f"session#{s['token']}", s, "session", f"{s['user'].lower()}#{s['token']}",
                  retention.session_delete_at(s))

    def delete_session(self, token):
        self._delete(f"session#{token}")

    def delete_sessions_of(self, user):
        self._delete(*[i["pk"] for i in self._query("session") if i["k2"].startswith(user.lower() + "#")])

    def delete_expired_sessions(self, now):
        """TTL deletes them too, but late (up to about 2 days)."""
        gone = [i["pk"] for i in self._query("session") if retention.session_delete_at(self._j(i)) < now]
        self._delete(*gone)
        return len(gone)

    def session_users(self, now):
        return {self._j(i)["user"] for i in self._query("session") if retention.session_delete_at(self._j(i)) >= now}

    # -- games: the lobby record (`game#id`, listed) and the body (`gamebody#id`, not listed) ---------------
    def get_game(self, gid):
        it = self._get(f"game#{gid}")
        if not it:
            return None
        body = self._get(f"gamebody#{gid}")
        return {"id": gid, "version": int(it["version"]), "meta": self._j(it), "body": _ungz(body["b"]) if body else {}}

    def put_game(self, g, expect_version=None):
        gid, meta = g["id"], g["meta"]
        new = (expect_version or 0) + 1
        if expect_version is None:
            cur = self._get(f"game#{gid}")
            new = (int(cur["version"]) if cur else 0) + 1
        exp = retention.game_delete_at(meta)
        game = {"pk": f"game#{gid}", "kind": "game", "k2": gid, "version": new, "j": json.dumps(meta)}
        body = {"pk": f"gamebody#{gid}", "b": _gz(g["body"])}
        if exp:
            game["expires"] = body["expires"] = int(exp)
        put = {"TableName": self.t.name, "Item": game}
        if expect_version is not None:
            put |= {"ConditionExpression": "version = :v", "ExpressionAttributeValues": {":v": expect_version}}
        try:
            self.client.transact_write_items(TransactItems=[{"Put": put}, {"Put": {"TableName": self.t.name, "Item": body}}])
        except self.client.exceptions.TransactionCanceledException as e:
            raise ConflictError(f"game {gid} changed (expected version {expect_version})") from e
        g["version"] = new

    def list_games(self):
        return sorted(({"id": i["k2"], "version": int(i["version"]), "meta": self._j(i)} for i in self._query("game")),
                      key=lambda r: r["id"])

    def delete_game(self, gid):
        self._delete(f"game#{gid}", f"gamebody#{gid}", f"oldgame#{gid}")

    def keep_old_game(self, rec, until):
        self.t.put_item(Item={"pk": f"oldgame#{rec['id']}", "b": _gz(rec), "expires": int(until)})

    def old_game(self, gid):
        it = self._get(f"oldgame#{gid}")
        return _ungz(it["b"]) if it else None

    # -- feedback ------------------------------------------------------------------------------------------
    def add_feedback(self, f):
        fid = self._next_id("feedback")
        self._put(f"feedback#{fid}", f, "feedback", _pad(fid))
        return fid

    def list_feedback(self):
        return [dict(self._j(i), id=int(i["k2"])) for i in self._query("feedback", newest_first=True)]

    def put_feedback(self, f):
        self._put(f"feedback#{f['id']}", {k: v for k, v in f.items() if k != "id"}, "feedback", _pad(f["id"]))

    def set_feedback_done(self, fid, done):
        it = self._get(f"feedback#{fid}")
        if not it:
            return False
        self.put_feedback(dict(self._j(it), id=fid, done=bool(done)))
        return True

    # -- how a player did in a game (user names have no '#') --------------------------------------------------
    def put_result(self, user, gid, r):
        self._put(f"result#{user}#{gid}", r, f"result:{user}", gid)

    def list_results(self, user):
        return [self._j(i) for i in self._query(f"result:{user}")]

    def delete_result(self, user, gid):
        self._delete(f"result#{user}#{gid}")

    # -- settings kept under a name -------------------------------------------------------------------------
    def put_template(self, user, key, t):
        self._put(f"template#{user}#{key}", t, f"template:{user}", key)

    def list_templates(self, user):
        return [self._j(i) for i in self._query(f"template:{user}")]

    def delete_template(self, user, key):
        self._delete(f"template#{user}#{key}")

    # -- notices -------------------------------------------------------------------------------------------
    def add_notice(self, n):
        nid = self._next_id("notice")
        self._put(f"notice#{nid}", n, f"notice:{n['user'].lower()}", _pad(nid))
        return nid

    def list_notices(self, user):
        return [dict(self._j(i), id=int(i["k2"])) for i in self._query(f"notice:{user.lower()}", newest_first=True)]

    def delete_notice(self, nid):
        self._delete(f"notice#{nid}")

    def add_message(self, m):
        mid = self._next_id("message")
        self._put(f"message#{mid}", m, "message", _pad(mid))
        return mid

    def list_messages(self):
        return [dict(self._j(i), id=int(i["k2"])) for i in self._query("message", newest_first=True)]

    def put_message(self, m):
        self._put(f"message#{m['id']}", {k: v for k, v in m.items() if k != "id"}, "message", _pad(m["id"]))

    def delete_message(self, mid):
        self._delete(f"message#{mid}")

    def add_system_notice(self, n):
        nid = self._next_id("sysnotice")
        self._put(f"sysnotice#{nid}", n, "sysnotice", _pad(nid))
        return nid

    def list_system_notices(self):
        return [dict(self._j(i), id=int(i["k2"])) for i in self._query("sysnotice", newest_first=True)]

    def delete_system_notice(self, nid):
        self._delete(f"sysnotice#{nid}")

    # -- star maps and themes: the summary (listed) and the thing itself (`mapbody#`, `themebody#`) ----------
    def _get_big(self, what, rid, field):
        it = self._get(f"{what}#{rid}")
        if not it:
            return None
        body = self._get(f"{what}body#{rid}")
        return dict(self._j(it), id=rid, **{field: _ungz(body["b"]) if body else None})

    def _put_big(self, what, rec, field):
        meta = {k: v for k, v in rec.items() if k not in ("id", field)}
        self._put(f"{what}#{rec['id']}", meta, what, rec["id"])
        self.t.put_item(Item={"pk": f"{what}body#{rec['id']}", "b": _gz(rec[field])})

    def get_map(self, mid):
        return self._get_big("map", mid, "map")

    def put_map(self, rec):
        self._put_big("map", rec, "map")

    def list_maps(self):
        return [dict(self._j(i), id=i["k2"]) for i in self._query("map")]

    def delete_map(self, mid):
        self._delete(f"map#{mid}", f"mapbody#{mid}")

    def get_theme(self, tid):
        return self._get_big("theme", tid, "theme")

    def put_theme(self, rec):
        self._put_big("theme", rec, "theme")

    def list_themes(self):
        return [dict(self._j(i), id=i["k2"]) for i in self._query("theme")]

    def delete_theme(self, tid):
        self._delete(f"theme#{tid}", f"themebody#{tid}")

    # -- chat ----------------------------------------------------------------------------------------------
    def add_chat(self, gid, msg):
        cid = self._next_id("chat")
        self._put(f"chat#{cid}", dict(msg, game=gid), f"chat:{gid}", _pad(cid))
        return cid

    def list_chat(self, gid):
        return [dict(self._j(i), id=int(i["k2"])) for i in self._query(f"chat:{gid}")]

    def put_chat(self, msg):
        d = {k: v for k, v in msg.items() if k != "id"}
        self._put(f"chat#{msg['id']}", d, f"chat:{d['game']}", _pad(msg["id"]))

    def delete_chat_of(self, gid):
        self._delete(*[i["pk"] for i in self._query(f"chat:{gid}")])

    # -- settings (admin choices kept in the database, e.g. the quick-game threshold) -----------------------
    def get_setting(self, key: str, default=None):
        it = self._get(f"setting#{key}")
        return self._j(it)["v"] if it else default

    def put_setting(self, key: str, value) -> None:
        self._put(f"setting#{key}", {"v": value})


def create_table(resource, name: str, provisioned: bool = False) -> None:
    """The table as Terraform makes it (`Infrastructure/modules/starfall/data.tf`); used by the tests with moto."""
    cap = {"ProvisionedThroughput": {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5}} if provisioned else {}
    resource.create_table(
        TableName=name,
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": a, "AttributeType": "S"} for a in ("pk", "kind", "k2")],
        GlobalSecondaryIndexes=[{"IndexName": "by_kind", "KeySchema": [{"AttributeName": "kind", "KeyType": "HASH"},
                                                                       {"AttributeName": "k2", "KeyType": "RANGE"}],
                                 "Projection": {"ProjectionType": "ALL"}} | cap],
        BillingMode="PROVISIONED" if provisioned else "PAY_PER_REQUEST", **cap)
