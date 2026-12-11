"""Thin Postgres query layer — same role as app/bigquery/queries.py (see its docstring for the
thin-client philosophy this mirrors): no business logic, no shaping, no caching here, just calls
to already-deployed Postgres functions kept in Dashboard-Queries-postgres/, the Postgres port of
the equivalent Dashboard-Queries/ BigQuery table function.

Every function here returns rows with exactly the same field names the BigQuery versions do
(camelCase intact, e.g. "clusterName" not "clustername") — every function in
Dashboard-Queries-postgres/ double-quotes its camelCase output columns for exactly this reason
(Postgres otherwise folds unquoted identifiers to lowercase), so app/models/schemas.py needs no
backend-specific branching and app/db/queries.py can dispatch between this module and
app/bigquery/queries.py transparently.
"""

from __future__ import annotations

from typing import Any

from app.config import Settings
from app.postgres.client import PostgresClient


def _schema(settings: Settings) -> str:
    return settings.postgres_schema


# -- Node health --------------------------------------------------------------


def get_node_status(client: PostgresClient, settings: Settings, days_back: int) -> list[dict[str, Any]]:
    sql = f'SELECT * FROM {_schema(settings)}.get_node_status(%s) ORDER BY "clusterName", "nodeName"'
    return client.query(sql, (days_back,))


def get_node_status_summary(
    client: PostgresClient, settings: Settings, days_back: int
) -> list[dict[str, Any]]:
    sql = f'SELECT * FROM {_schema(settings)}.get_node_status_summary(%s) ORDER BY "clusterName"'
    return client.query(sql, (days_back,))


def get_node_resource_trend(
    client: PostgresClient, settings: Settings, days_back: int
) -> list[dict[str, Any]]:
    sql = f"SELECT * FROM {_schema(settings)}.get_node_resource_trend(%s)"
    return client.query(sql, (days_back,))


# -- Applications ---------------------------------------------------------------


def get_app_status_summary(
    client: PostgresClient, settings: Settings, days_back: int
) -> list[dict[str, Any]]:
    sql = f"SELECT * FROM {_schema(settings)}.get_app_status_summary(%s)"
    return client.query(sql, (days_back,))


def get_app_status_history(
    client: PostgresClient, settings: Settings, app_name: str | None, days_back: int
) -> list[dict[str, Any]]:
    sql = f"SELECT * FROM {_schema(settings)}.get_app_status_history(%s, %s)"
    return client.query(sql, (app_name, days_back))


def get_app_uptime(client: PostgresClient, settings: Settings, days_back: int) -> list[dict[str, Any]]:
    sql = f"SELECT * FROM {_schema(settings)}.get_app_uptime(%s)"
    return client.query(sql, (days_back,))


def get_cluster_uptime(
    client: PostgresClient, settings: Settings, days_back: int
) -> list[dict[str, Any]]:
    sql = f"SELECT * FROM {_schema(settings)}.get_cluster_uptime(%s)"
    return client.query(sql, (days_back,))


# -- Meta -----------------------------------------------------------------------


def list_clusters(client: PostgresClient, settings: Settings) -> list[str]:
    sql = (
        f'SELECT DISTINCT "clusterName" FROM {_schema(settings)}.striim_mon_table_runhistory '
        'ORDER BY "clusterName"'
    )
    rows = client.query(sql)
    return [r["clusterName"] for r in rows]


def health_check(client: PostgresClient) -> bool:
    rows = client.query("SELECT 1 AS ok")
    return bool(rows) and rows[0]["ok"] == 1
