"""STARFALL_TEST_STORAGE=dynamo runs every test with DynamoDB (moto, in memory) in place of SQLite: the tests make
`SqliteStorage(":memory:")`, which then gives a fresh DynamoDB table instead."""
import itertools
import os

import pytest

from app.service import Service

from .engine_here import Here

ON_AWS = os.environ.get("STARFALL_TEST_STORAGE") == "dynamo"

if ON_AWS:
    os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
    os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
    os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
    import boto3
    from moto import mock_aws

    import app.storage
    from app.dynamo import DynamoStorage, create_table

    _mock = mock_aws()
    _mock.start()
    _n = itertools.count()

    def _dynamo_storage(path=":memory:"):
        res = boto3.resource("dynamodb")
        name = f"starfall-test-{next(_n)}"
        create_table(res, name)
        return DynamoStorage(name, res)

    app.storage.SqliteStorage = _dynamo_storage


_init = Service.__init__


def _with_engine(self, store, *a, engine=None, **kw):
    """Every service in the tests has an engine of its own, which starts when a game does."""
    _init(self, store, *a, engine=engine or Here(), **kw)


Service.__init__ = _with_engine


def _local_night(svc, now: float) -> dict:
    """The local server's daily run does everything itself."""
    return svc.daily(now)


def _aws_night(svc, now: float) -> dict:
    """On AWS nothing calls `Service.daily`: DynamoDB deletes the items that have expired and hands each to the Lambda, and
    schedules start the daily jobs."""
    from aws import handlers
    table = svc.store.t
    gone = [i for i in table.scan(ConsistentRead=True)["Items"] if "expires" in i and i["expires"] < now]
    for i in gone:
        table.delete_item(Key={"pk": i["pk"]})
    old = [{"pk": {"S": i["pk"]}} | ({"j": {"S": i["j"]}} if "j" in i else {}) for i in gone]
    handlers._stream({"Records": [{"eventName": "REMOVE", "userIdentity": {"type": "Service"}, "dynamodb": {"OldImage": x}} for x in old]}, svc)
    handlers._daily(svc, now=now)
    svc.feedback_digest(now)
    names = lambda kind: [i["pk"].split("#", 1)[1] for i in gone if i["pk"].startswith(kind + "#")]             # noqa: E731
    return {"games_expired": names("game"), "accounts_deleted": names("user")}


@pytest.fixture
def overnight():
    """The daily housekeeping as it is done where the tests run: overnight(svc, now). Both sides must come to the same."""
    return _aws_night if ON_AWS else _local_night
