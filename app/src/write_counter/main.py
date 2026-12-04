"""HTTP API.

POST /api/write                 insert (run_id, seq); idempotent, so client retries are safe
GET  /api/runs/{run_id}/count   rows stored for a run
POST /api/runs/{run_id}/missing which of the given seqs are NOT stored (the lost-writes check)
GET  /api/checksum              deterministic checksum over all rows (?exclude_run= skips one run)
GET  /healthz                   app + DB (what k6 reads)
GET  /livez                     app only, no DB (for load balancer / ASG health checks)
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import psycopg
from fastapi import FastAPI, Path, Query, Request, status
from fastapi.responses import JSONResponse
from psycopg_pool import PoolTimeout
from pydantic import BaseModel, Field

from .config import load_settings
from .store import PostgresStore, Store

RunId = Annotated[str, Path(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")]


class WriteIn(BaseModel):
    run_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    seq: int = Field(ge=0)


class MissingIn(BaseModel):
    seqs: list[Annotated[int, Field(ge=0)]] = Field(max_length=100_000)


def create_app(store: Store | None = None, instance_id: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if store is None:
            settings = load_settings()
            pg = PostgresStore(settings.conninfo)
            pg.open()  # creates the table if missing; failing here lets systemd restart us
            app.state.store, app.state.instance_id = pg, settings.instance_id
            yield
            pg.close()
        else:
            app.state.store, app.state.instance_id = store, instance_id or "test"
            yield

    app = FastAPI(title="write-counter", lifespan=lifespan, docs_url=None, redoc_url=None)

    @app.exception_handler(psycopg.Error)
    @app.exception_handler(PoolTimeout)
    async def db_unavailable(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            {"error": "database unavailable", "detail": type(exc).__name__},
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    @app.post("/api/write", status_code=status.HTTP_201_CREATED)
    def write(body: WriteIn, request: Request) -> dict:
        s = request.app.state
        inserted = s.store.insert(body.run_id, body.seq, s.instance_id)
        return {
            "run_id": body.run_id,
            "seq": body.seq,
            "inserted": inserted,
            "instance_id": s.instance_id,
        }

    @app.get("/api/runs/{run_id}/count")
    def count(run_id: RunId, request: Request) -> dict:
        return {"run_id": run_id, "count": request.app.state.store.count(run_id)}

    @app.post("/api/runs/{run_id}/missing")
    def missing(run_id: RunId, body: MissingIn, request: Request) -> dict:
        unique = sorted(set(body.seqs))
        gone = request.app.state.store.missing(run_id, unique) if unique else []
        return {"run_id": run_id, "checked": len(unique), "missing": gone}

    @app.get("/api/checksum")
    def checksum(
        request: Request,
        exclude_run: Annotated[
            str | None, Query(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
        ] = None,
    ) -> dict:
        rows, digest = request.app.state.store.checksum(exclude_run)
        return {"rows": rows, "checksum": digest, "excluded_run": exclude_run}

    @app.get("/healthz")
    def healthz(request: Request) -> dict:
        request.app.state.store.ping()  # raises -> 503 via the handler above
        return {"status": "ok", "db": "ok", "instance_id": request.app.state.instance_id}

    @app.get("/livez")
    def livez(request: Request) -> dict:
        return {"status": "ok", "instance_id": request.app.state.instance_id}

    return app


app = create_app()
