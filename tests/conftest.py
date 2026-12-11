"""Shared test fakes. No test in this suite talks to real BigQuery or Postgres — every test
either mocks the client object directly (test_queries.py / test_postgres_queries.py) or mocks
the services/ layer (test_api.py).
"""

from __future__ import annotations

import os
from typing import Any

import pytest

from app.config import Settings

# Settings requires PROJECT_ID at minimum; set a harmless default before anything imports
# app.config, so collection doesn't fail for whoever runs pytest without a real .env.
os.environ.setdefault("PROJECT_ID", "test-project")
os.environ.setdefault("BQ_DATASET", "test_dataset")

# Settings' model_config normally reads a real ".env" file (relative to cwd) as a fallback for
# any field a test doesn't explicitly pass — including this project's own real .env, which has
# real credentials pointing at a real cluster. Without this, running pytest from this directory
# silently picks up whatever backend/host/schema the developer's own .env happens to have
# configured at the time (e.g. DB_BACKEND=postgres against a real server), making test results
# depend on host-machine state instead of the fixtures below. Disabling it here, once, for the
# whole test session is far more robust than remembering `_env_file=None` at every call site.
Settings.model_config["env_file"] = None


class FakeRow:
    """Mimics just enough of google.cloud.bigquery.table.Row for `dict(row)` to work —
    Row supports the mapping protocol via .keys()/__getitem__, which is what dict()'s
    keys()-based construction path relies on.
    """

    def __init__(self, data: dict[str, Any]):
        self._data = data

    def keys(self):
        return self._data.keys()

    def __getitem__(self, key):
        return self._data[key]


class FakeJob:
    def __init__(self, rows: list[dict[str, Any]]):
        self._rows = [FakeRow(r) for r in rows]

    def result(self):
        return self._rows


class FakeBigQueryClient:
    """Records every query() call (sql + params) and returns pre-seeded rows."""

    def __init__(self, rows: list[dict[str, Any]] | None = None):
        self.rows = rows or []
        self.calls: list[dict[str, Any]] = []

    def query(self, sql: str, job_config=None):
        params = list(job_config.query_parameters) if job_config else []
        self.calls.append({"sql": sql, "params": params})
        return FakeJob(self.rows)


@pytest.fixture
def fake_client():
    return FakeBigQueryClient()


class FakePostgresClient:
    """Mirrors app.postgres.client.PostgresClient's one public method — query() returning
    plain dicts directly, no job-wrapper indirection needed since psycopg is already
    synchronous (see app/postgres/client.py's own docstring on why it's shaped this way).
    """

    def __init__(self, rows: list[dict[str, Any]] | None = None):
        self.rows = rows or []
        self.calls: list[dict[str, Any]] = []

    def query(self, sql: str, params=None):
        self.calls.append({"sql": sql, "params": tuple(params) if params else ()})
        return self.rows


@pytest.fixture
def fake_pg_client():
    return FakePostgresClient()


@pytest.fixture(autouse=True)
def _clear_service_cache():
    """The @cached decorator in app/cache.py uses one process-wide TTL cache. Without this,
    a test that seeds different fake data than an earlier test (but calls a service with the
    same args, e.g. days_back=1) would silently get back the earlier test's cached result.
    """
    from app.cache import clear_cache

    clear_cache()
    yield
    clear_cache()
