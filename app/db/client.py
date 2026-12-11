"""Picks the right already-cached client singleton for the configured DB_BACKEND.

services/*.py call get_client() instead of app.bigquery.client.get_bq_client /
app.postgres.client.get_pg_client directly, so they stay backend-agnostic — the actual backend
choice lives in one place (Settings.db_backend), not scattered across every service module.
"""

from __future__ import annotations

from typing import Union

from google.cloud import bigquery

from app.bigquery.client import get_bq_client
from app.config import get_settings
from app.postgres.client import PostgresClient, get_pg_client

Client = Union[bigquery.Client, PostgresClient]


def get_client() -> Client:
    settings = get_settings()
    if settings.db_backend == "postgres":
        return get_pg_client()
    return get_bq_client()
