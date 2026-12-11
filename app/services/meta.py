from __future__ import annotations

from app.cache import cached
from app.config import get_settings
from app.db import get_client, queries
from app.models.schemas import ClustersResponse, HealthResponse


@cached("clusters")
def get_clusters() -> ClustersResponse:
    client = get_client()
    settings = get_settings()
    return ClustersResponse(clusters=queries.list_clusters(client, settings))


def check_health() -> HealthResponse:
    """Deliberately NOT cached — a health check should reflect real, current connectivity."""
    client = get_client()
    settings = get_settings()
    ok = queries.health_check(client, settings)
    is_postgres = settings.db_backend == "postgres"
    return HealthResponse(
        status="ok" if ok else "degraded",
        backend=settings.db_backend,
        project_id=settings.postgres_host if is_postgres else settings.project_id,
        dataset=settings.postgres_db if is_postgres else settings.bq_dataset,
    )
