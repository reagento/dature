import json
import os
from collections.abc import Callable

# Read once, at the first @dature.load: must be set before `config` is imported.
# Without it a decorated class caches its first load for the whole process.
os.environ["DATURE_LOADING__CACHE"] = "false"

import boto3
import pytest
from moto import mock_aws

# Started once and never stopped: the dature-reload thread of `Flags` keeps
# polling until the process exits, and must never reach the real AWS.
mock_aws().start()

SECRETS = {
    "myapp/db": {"host": "db.test"},
    "myapp/settings": {"greeting": "hello"},
    "myapp/flags": {"beta": False},
}

PutSecret = Callable[..., None]


@pytest.fixture(autouse=True)
def secrets() -> PutSecret:
    client = boto3.client("secretsmanager", region_name="us-east-1")

    def put(name: str, **values: object) -> None:
        body = json.dumps(values)
        try:
            client.put_secret_value(SecretId=name, SecretString=body)
        except client.exceptions.ResourceNotFoundException:
            client.create_secret(Name=name, SecretString=body)

    for name, values in SECRETS.items():
        put(name, **values)
    return put
