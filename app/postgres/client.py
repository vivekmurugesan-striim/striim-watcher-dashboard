"""Postgres client factory.

One auth model, unlike BigQuery's two — a plain username/password connection, pooled since
FastAPI's sync `def` route handlers (see app/api/routes_*.py) run in a threadpool and can call
this concurrently, which a single raw connection isn't safe for.

PostgresClient wraps the pool behind one `.query()` method shaped like
google.cloud.bigquery.Client.query(...).result() — a list of dict rows — so
app/postgres/queries.py reads almost identically to app/bigquery/queries.py, and tests can fake
this client the same way tests/conftest.py fakes the BigQuery one.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any, Sequence

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


class PostgresClient:
    def __init__(self, pool: ConnectionPool):
        self._pool = pool

    def query(self, sql: str, params: Sequence[Any] | None = None) -> list[dict[str, Any]]:
        with self._pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params or ())
            return cur.fetchall() if cur.description else []

    def close(self) -> None:
        self._pool.close()


def _build_conninfo(settings: Settings) -> str:
    # Settings._check_backend_requirements already validates these are non-empty when
    # db_backend=postgres — this only runs once that's already confirmed true.
    return (
        f"host={settings.postgres_host} port={settings.postgres_port} "
        f"dbname={settings.postgres_db} user={settings.postgres_user} "
        f"password={settings.postgres_password} sslmode={settings.postgres_sslmode}"
    )


@lru_cache
def get_pg_client() -> PostgresClient:
    settings = get_settings()
    logger.info(
        "Initializing Postgres connection pool: host=%s port=%s db=%s schema=%s",
        settings.postgres_host,
        settings.postgres_port,
        settings.postgres_db,
        settings.postgres_schema,
    )
    pool = ConnectionPool(_build_conninfo(settings), min_size=1, max_size=5, open=True)
    return PostgresClient(pool)
