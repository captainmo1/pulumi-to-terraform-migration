"""Runtime configuration, read from the environment.

Locally (docker compose, tests) the DB is given as DATABASE_URL. On EC2 the instance role reads the
connection details from the Secrets Manager secret named by DB_SECRET_ID, so no credential is ever
written to disk or user data.
"""

import json
import os
import socket
from dataclasses import dataclass

from psycopg.conninfo import make_conninfo


@dataclass(frozen=True)
class Settings:
    conninfo: str
    instance_id: str


def conninfo_from_secret(secret: dict, sslmode: str) -> str:
    """Build a libpq conninfo from an RDS-style secret (host, port, username, password, dbname)."""
    return make_conninfo(
        host=secret["host"],
        port=str(secret.get("port", 5432)),
        user=secret["username"],
        password=secret["password"],
        dbname=secret.get("dbname", "postgres"),
        sslmode=sslmode,
        connect_timeout="5",
    )


def _read_secret(secret_id: str, region: str | None) -> dict:
    import boto3  # imported lazily: not needed locally or in tests

    # Region passed explicitly: botocore reads AWS_DEFAULT_REGION, not the AWS_REGION that user
    # data writes (and that most other AWS SDKs use). Without this the app can't start on EC2.
    client = boto3.client("secretsmanager", region_name=region)
    return json.loads(client.get_secret_value(SecretId=secret_id)["SecretString"])


def load_settings(env: dict[str, str] | None = None) -> Settings:
    env = dict(os.environ) if env is None else env
    instance_id = env.get("INSTANCE_ID") or socket.gethostname()

    if url := env.get("DATABASE_URL"):
        return Settings(conninfo=url, instance_id=instance_id)
    if secret_id := env.get("DB_SECRET_ID"):
        region = env.get("AWS_REGION") or env.get("AWS_DEFAULT_REGION")
        secret = _read_secret(secret_id, region)
        return Settings(
            conninfo=conninfo_from_secret(secret, env.get("DB_SSLMODE", "require")),
            instance_id=instance_id,
        )
    raise RuntimeError("set DATABASE_URL (local) or DB_SECRET_ID (AWS)")
