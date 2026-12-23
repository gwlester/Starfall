"""STARFALL_TEST_STORAGE=dynamo runs every test with DynamoDB (moto, in memory) in place of SQLite: the tests make
`SqliteStorage(":memory:")`, which then gives a fresh DynamoDB table instead."""
import itertools
import os

if os.environ.get("STARFALL_TEST_STORAGE") == "dynamo":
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
