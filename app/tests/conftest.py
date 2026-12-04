import hashlib

import pytest
from fastapi.testclient import TestClient
from write_counter.main import create_app


class FakeStore:
    """In-memory Store with the same semantics as PostgresStore."""

    def __init__(self) -> None:
        self.rows: dict[tuple[str, int], str] = {}
        self.down = False

    def _check(self) -> None:
        if self.down:
            import psycopg

            raise psycopg.OperationalError("connection refused")

    def insert(self, run_id: str, seq: int, instance_id: str) -> bool:
        self._check()
        if (run_id, seq) in self.rows:
            return False
        self.rows[(run_id, seq)] = instance_id
        return True

    def count(self, run_id: str) -> int:
        self._check()
        return sum(1 for r, _ in self.rows if r == run_id)

    def missing(self, run_id: str, seqs: list[int]) -> list[int]:
        self._check()
        return [s for s in sorted(seqs) if (run_id, s) not in self.rows]

    def checksum(self, exclude_run: str | None = None) -> tuple[int, str]:
        self._check()
        # Mirrors the SQL: md5 of "run_id:seq" joined by "," in (run_id, seq) order.
        keys = sorted(k for k in self.rows if k[0] != exclude_run)
        payload = ",".join(f"{r}:{s}" for r, s in keys)
        return len(keys), hashlib.md5(payload.encode()).hexdigest()  # noqa: S324

    def ping(self) -> None:
        self._check()


@pytest.fixture
def store() -> FakeStore:
    return FakeStore()


@pytest.fixture
def client(store: FakeStore):
    with TestClient(create_app(store=store, instance_id="i-test")) as c:
        yield c
