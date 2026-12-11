from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.config import Settings


def test_bigquery_backend_requires_project_id():
    with pytest.raises(ValidationError, match="PROJECT_ID"):
        Settings(db_backend="bigquery", project_id=None)


def test_bigquery_backend_defaults_and_is_valid_with_project_id():
    settings = Settings(project_id="proj", bq_dataset="Vivek")
    assert settings.db_backend == "bigquery"
    assert settings.dataset_ref == "proj.Vivek"


def test_postgres_backend_requires_connection_fields():
    with pytest.raises(ValidationError, match="POSTGRES_HOST, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD"):
        Settings(db_backend="postgres")


def test_postgres_backend_valid_with_all_fields_set():
    settings = Settings(
        db_backend="postgres",
        postgres_host="h",
        postgres_db="d",
        postgres_user="u",
        postgres_password="p",
    )
    assert settings.postgres_schema == "public"


def test_postgres_backend_does_not_require_project_id():
    # project_id is only required for the bigquery backend — postgres mode shouldn't force it.
    # Explicitly set to None here to isolate from conftest.py's PROJECT_ID env default, which
    # would otherwise mask this (env vars fill unset fields, same as any real deployment would).
    settings = Settings(
        db_backend="postgres",
        project_id=None,
        postgres_host="h",
        postgres_db="d",
        postgres_user="u",
        postgres_password="p",
    )
    assert settings.project_id is None
