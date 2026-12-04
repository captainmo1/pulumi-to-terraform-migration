"""Runs PostgresStore against a real Postgres. `make app-test-integration` provides one."""

import os
import uuid

import pytest
from write_counter.store import PostgresStore

pytestmark = pytest.mark.integration

URL = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture
def pg():
    if not URL:
        pytest.skip("TEST_DATABASE_URL not set")
    store = PostgresStore(URL, max_size=2)
    store.open()
    yield store
    store.close()


def test_round_trip(pg):
    run = f"it-{uuid.uuid4().hex[:8]}"
    assert pg.insert(run, 0, "i-a") is True
    assert pg.insert(run, 0, "i-b") is False
    assert pg.insert(run, 2, "i-a") is True
    assert pg.count(run) == 2
    assert pg.missing(run, [0, 1, 2, 3]) == [1, 3]
    pg.ping()


def test_checksum_matches_the_documented_formula(pg):
    import hashlib

    with pg.pool.connection() as conn:
        pairs = conn.execute("SELECT run_id, seq FROM writes ORDER BY run_id, seq").fetchall()
    expected = hashlib.md5(",".join(f"{r}:{s}" for r, s in pairs).encode()).hexdigest()  # noqa: S324
    assert pg.checksum() == (len(pairs), expected)
    others = [(r, s) for r, s in pairs if r != pairs[0][0]] if pairs else []
    expected_excl = hashlib.md5(",".join(f"{r}:{s}" for r, s in others).encode()).hexdigest()  # noqa: S324
    assert pg.checksum(exclude_run=pairs[0][0] if pairs else "none") == (len(others), expected_excl)
