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
    monkeypatch.setattr(config, "_read_secret", lambda secret_id: secret)
    s = config.load_settings({"DB_SECRET_ID": "wc/db", "INSTANCE_ID": "i-1"})
    for part in ("host=db.internal", "user=app", "dbname=wc", "sslmode=require"):
        assert part in s.conninfo


def test_no_config_fails_loudly():
    with pytest.raises(RuntimeError):
        config.load_settings({})
