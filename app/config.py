"""All app configuration, sourced from environment variables / a mounted .env file.

Every value here is read exactly once per process (see get_settings()'s lru_cache) and is
documented in full in .env.example at the project root — that file is the reference a reader
should check first for defaults and meaning.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # -- Which store StriimWatcher's own metrics are landing in -----------------
    # "bigquery" (default, preserves every existing deployment's behaviour unchanged) or
    # "postgres" — StriimWatcher is a Striim source like any other, so a DatabaseWriter target
    # pointed at Postgres instead of BigQueryWriter is an equally valid landing spot for the
    # same striim_mon_* tables. Only one of the two connection blocks below is required,
    # whichever this selects — see _check_backend_requirements.
    db_backend: Literal["bigquery", "postgres"] = "bigquery"

    # -- BigQuery connection (required when db_backend=bigquery) ----------------
    project_id: str | None = None
    bq_dataset: str = "Vivek"
    bq_auth_mode: Literal["adc", "service_account"] = "adc"
    google_application_credentials: str | None = None

    # -- Postgres connection (required when db_backend=postgres) ----------------
    postgres_host: str | None = None
    postgres_port: int = 5432
    postgres_db: str | None = None
    postgres_user: str | None = None
    postgres_password: str | None = None
    # Schema the Dashboard-Queries-postgres/ functions and striim_mon_* tables live in — the
    # Postgres equivalent of bq_dataset above.
    postgres_schema: str = "public"
    postgres_sslmode: str = "prefer"

    # -- Scope -------------------------------------------------------------
    # The one Striim cluster this instance watches. When set, every service-layer function
    # filters its rows to clusterName == cluster_name before returning them — the underlying
    # Dashboard-Queries functions stay generic/multi-cluster-aware and are untouched; only this
    # app's own response shaping is single-cluster. When unset, responses are unfiltered
    # (useful for a dataset already scoped to one cluster, or local testing) — see
    # GET /api/meta/clusters, which stays unfiltered in both cases as a diagnostic check.
    cluster_name: str | None = None

    # -- Default lookback windows (all overridable per-request via query params) --
    # node_trend_days_back doubles as both the Node Health snapshot window and the CPU-trend
    # chart window (see app/web/static/js/main.js). 7, not 1: get_node_status/get_app_status_
    # summary only look back this many days from *now* for the latest poll — a value too close
    # to StriimWatcher's own polling interval means any brief gap (restart, maintenance, a
    # dev/test cluster that's simply idle) makes the whole panel look empty rather than showing
    # the last known state. 7 days tolerates that without making the trend chart unreadable.
    node_trend_days_back: int = 7
    app_history_default_days: int = 7
    app_uptime_default_days: int = 30

    # -- Behaviour -------------------------------------------------------------
    query_cache_ttl_seconds: int = 60
    auto_refresh_seconds: int = 60

    # -- Server ----------------------------------------------------------------
    app_port: int = 8080
    log_level: str = "INFO"

    @property
    def dataset_ref(self) -> str:
        """Fully-qualified `project.dataset` prefix, e.g. 'my-gcp-project.Vivek'. BigQuery-only —
        Postgres's equivalent is just postgres_schema, since a connection is already scoped to
        one database.
        """
        return f"{self.project_id}.{self.bq_dataset}"

    @model_validator(mode="after")
    def _check_backend_requirements(self) -> "Settings":
        """Fail fast at startup with a clear message, rather than a confusing error the first
        time a query actually runs (the same philosophy app/bigquery/client.py's own
        RuntimeError on a missing service-account key already follows).
        """
        if self.db_backend == "bigquery" and not self.project_id:
            raise ValueError("DB_BACKEND=bigquery (the default) requires PROJECT_ID to be set.")
        if self.db_backend == "postgres":
            missing = [
                name
                for name, value in [
                    ("POSTGRES_HOST", self.postgres_host),
                    ("POSTGRES_DB", self.postgres_db),
                    ("POSTGRES_USER", self.postgres_user),
                    ("POSTGRES_PASSWORD", self.postgres_password),
                ]
                if not value
            ]
            if missing:
                raise ValueError(f"DB_BACKEND=postgres requires {', '.join(missing)} to be set.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
