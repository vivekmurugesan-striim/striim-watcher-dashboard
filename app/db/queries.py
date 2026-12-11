"""Dispatches each query to app.bigquery.queries or app.postgres.queries by Settings.db_backend.

Every function here has the exact same name and signature in both backend modules (by design —
see each module's own docstring), so this is pure routing, no shaping. services/*.py import
this module instead of either backend module directly, so adding a backend never means touching
the service layer again.
"""

from __future__ import annotations

from typing import Any

from app.bigquery import queries as bq_queries
from app.config import Settings
from app.db.client import Client
from app.postgres import queries as pg_queries

# -- Node health --------------------------------------------------------------


def get_node_status(client: Client, settings: Settings, days_back: int) -> list[dict[str, Any]]:
    if settings.db_backend == "postgres":
        return pg_queries.get_node_status(client, settings, days_back)
    return bq_queries.get_node_status(client, settings, days_back)


def get_node_status_summary(
    client: Client, settings: Settings, days_back: int
) -> list[dict[str, Any]]:
    if settings.db_backend == "postgres":
        return pg_queries.get_node_status_summary(client, settings, days_back)
    return bq_queries.get_node_status_summary(client, settings, days_back)


def get_node_resource_trend(
    client: Client, settings: Settings, days_back: int
) -> list[dict[str, Any]]:
    if settings.db_backend == "postgres":
        return pg_queries.get_node_resource_trend(client, settings, days_back)
    return bq_queries.get_node_resource_trend(client, settings, days_back)


# -- Applications ---------------------------------------------------------------


def get_app_status_summary(
    client: Client, settings: Settings, days_back: int
) -> list[dict[str, Any]]:
    if settings.db_backend == "postgres":
        return pg_queries.get_app_status_summary(client, settings, days_back)
    return bq_queries.get_app_status_summary(client, settings, days_back)


def get_app_status_history(
    client: Client, settings: Settings, app_name: str | None, days_back: int
) -> list[dict[str, Any]]:
    if settings.db_backend == "postgres":
        return pg_queries.get_app_status_history(client, settings, app_name, days_back)
    return bq_queries.get_app_status_history(client, settings, app_name, days_back)


def get_app_uptime(client: Client, settings: Settings, days_back: int) -> list[dict[str, Any]]:
    if settings.db_backend == "postgres":
        return pg_queries.get_app_uptime(client, settings, days_back)
    return bq_queries.get_app_uptime(client, settings, days_back)


def get_cluster_uptime(client: Client, settings: Settings, days_back: int) -> list[dict[str, Any]]:
    if settings.db_backend == "postgres":
        return pg_queries.get_cluster_uptime(client, settings, days_back)
    return bq_queries.get_cluster_uptime(client, settings, days_back)


# -- Meta -----------------------------------------------------------------------


def list_clusters(client: Client, settings: Settings) -> list[str]:
    if settings.db_backend == "postgres":
        return pg_queries.list_clusters(client, settings)
    return bq_queries.list_clusters(client, settings)


def health_check(client: Client, settings: Settings) -> bool:
    if settings.db_backend == "postgres":
        return pg_queries.health_check(client)
    return bq_queries.health_check(client)
