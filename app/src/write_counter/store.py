"""Persistence. One table, keyed by (run_id, seq), so a retried write can never double-count."""

from typing import Protocol

from psycopg_pool import ConnectionPool

SCHEMA = """
CREATE TABLE IF NOT EXISTS writes (
    run_id      text        NOT NULL,
    seq         bigint      NOT NULL,
    instance_id text        NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, seq)
)
"""


class Store(Protocol):
    def insert(self, run_id: str, seq: int, instance_id: str) -> bool: ...
    def count(self, run_id: str) -> int: ...
    def missing(self, run_id: str, seqs: list[int]) -> list[int]: ...
    def checksum(self, exclude_run: str | None = None) -> tuple[int, str]: ...
    def ping(self) -> None: ...


class PostgresStore:
    def __init__(self, conninfo: str, max_size: int = 10) -> None:
        # check_connection on checkout: after a DB restart or failover, a request gets a fresh
        # connection instead of a dead pooled one (one cheap round trip per request).
        self.pool = ConnectionPool(
            conninfo,
            min_size=1,
            max_size=max_size,
            open=False,
            check=ConnectionPool.check_connection,
        )

    def open(self, timeout: float = 30.0) -> None:
        self.pool.open(wait=True, timeout=timeout)
        with self.pool.connection() as conn:
            conn.execute(SCHEMA)

    def close(self) -> None:
        self.pool.close()

    def insert(self, run_id: str, seq: int, instance_id: str) -> bool:
        with self.pool.connection() as conn:
            cur = conn.execute(
                "INSERT INTO writes (run_id, seq, instance_id) VALUES (%s, %s, %s)"
                " ON CONFLICT (run_id, seq) DO NOTHING",
                (run_id, seq, instance_id),
            )
            return cur.rowcount == 1

    def count(self, run_id: str) -> int:
        with self.pool.connection() as conn:
            row = conn.execute(
                "SELECT count(*) FROM writes WHERE run_id = %s", (run_id,)
            ).fetchone()
            return row[0]

    def missing(self, run_id: str, seqs: list[int]) -> list[int]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                "SELECT s FROM unnest(%s::bigint[]) AS s"
                " WHERE NOT EXISTS (SELECT 1 FROM writes w WHERE w.run_id = %s AND w.seq = s)"
                " ORDER BY s",
                (seqs, run_id),
            ).fetchall()
            return [r[0] for r in rows]

    def checksum(self, exclude_run: str | None = None) -> tuple[int, str]:
        # Only the identity of each row (run_id, seq) is hashed, so the checksum is deterministic
        # and independent of which instance served the write or when. `exclude_run` leaves out the
        # run being written during a wave, so before/after snapshots of older rows are comparable.
        with self.pool.connection() as conn:
            row = conn.execute(
                "SELECT count(*),"
                " md5(coalesce(string_agg(run_id || ':' || seq, ',' ORDER BY run_id, seq), ''))"
                " FROM writes WHERE %s::text IS NULL OR run_id <> %s",
                (exclude_run, exclude_run),
            ).fetchone()
            return row[0], row[1]

    def ping(self) -> None:
        with self.pool.connection(timeout=2.0) as conn:
            conn.execute("SELECT 1")
