import pytest
from write_counter import config


def test_database_url_wins():
    s = config.load_settings({"DATABASE_URL": "postgresql://u:p@h/db", "INSTANCE_ID": "i-1"})
    assert s.conninfo == "postgresql://u:p@h/db"
    assert s.instance_id == "i-1"


def test_secret_is_read_through_the_instance_role(monkeypatch):
    secret = {
        "host": "db.internal",
        "port": 5432,
        "username": "app",
        "password": "pw",
        "dbname": "wc",
    }
    monkeypatch.setattr(config, "_read_secret", lambda secret_id, region: secret)
    s = config.load_settings({"DB_SECRET_ID": "wc/db", "INSTANCE_ID": "i-1"})
    for part in ("host=db.internal", "user=app", "dbname=wc", "sslmode=require"):
        assert part in s.conninfo


def test_secrets_manager_client_gets_the_region_from_aws_region(monkeypatch):
    """Regression: botocore ignores AWS_REGION, and the app crashed on EC2 with NoRegionError."""
    import json
    import sys
    import types

    calls = {}

    class FakeClient:
        def get_secret_value(self, SecretId):
            calls["secret_id"] = SecretId
            return {"SecretString": json.dumps({"host": "h", "username": "u", "password": "p"})}

    def fake_client(service, **kwargs):
        calls["service"], calls["kwargs"] = service, kwargs
        return FakeClient()

    monkeypatch.setitem(sys.modules, "boto3", types.SimpleNamespace(client=fake_client))
    monkeypatch.delenv("AWS_DEFAULT_REGION", raising=False)
    config.load_settings({"DB_SECRET_ID": "arn:secret", "AWS_REGION": "eu-north-1"})
    assert calls == {
        "service": "secretsmanager",
        "kwargs": {"region_name": "eu-north-1"},
        "secret_id": "arn:secret",
    }


def test_no_config_fails_loudly():
    with pytest.raises(RuntimeError):
        config.load_settings({})
