import os
import time

import boto3
import django
from django.conf import settings
from django.test import Client
from dmr.settings import Settings, resolve_setting
from moto import mock_aws

# moto fakes AWS in-process: no network, no credentials.
mock = mock_aws()
mock.start()
secrets = boto3.client("secretsmanager", region_name="us-east-1")
secrets.create_secret(Name="django/flags", SecretString='{"debug": true}')

os.environ.update(
    DJANGO_SECRET_KEY="dev-secret",
    DJANGO_SERVICE_NAME="billing-api",
    DJANGO_ALLOWED_HOSTS='["api.example.com"]',
    DJANGO_DATABASE__HOST="db.internal",
    DJANGO_SETTINGS_MODULE="sources.settings",
)

django.setup()

response = Client(SERVER_NAME="api.example.com").get("/health/")

assert response.json() == {"service": "billing-api", "debug": True}
assert resolve_setting(Settings.validate_responses) is True
assert settings.SESSION_COOKIE_SECURE is False

secrets.put_secret_value(
    SecretId="django/flags", SecretString='{"debug": false}'
)
deadline = time.monotonic() + 5.0
while time.monotonic() < deadline:
    if not resolve_setting(Settings.validate_responses):
        break
    time.sleep(0.01)

assert settings.SESSION_COOKIE_SECURE is True
assert resolve_setting(Settings.validate_responses) is False

mock.stop()
