"""Verifies app.db.queries/app.db.client route to the right backend module by
Settings.db_backend — the one piece of real logic app/db/ owns (everything else is pass-through
to app.bigquery.* or app.postgres.*, already covered by test_queries.py / test_postgres_queries.py).
"""

from __future__ import annotations

from app.bigquery import queries as bq_queries
from app.config import Settings
from app.db import client as db_client
from app.db import queries as db_queries
from app.postgres import queries as pg_queries


def make_settings(**overrides) -> Settings:
    defaults = dict(project_id="proj", bq_dataset="Vivek")
    defaults.update(overrides)
    return Settings(**defaults)


def test_dispatches_to_bigquery_by_default(monkeypatch, fake_client):
    settings = make_settings()
    monkeypatch.setattr(bq_queries, "get_node_status", lambda client, settings, days_back: ["bq"])
    assert db_queries.get_node_status(fake_client, settings, 1) == ["bq"]


def test_dispatches_to_postgres_when_configured(monkeypatch, fake_pg_client):
    settings = make_settings(
        db_backend="postgres",
        postgres_host="h",
        postgres_db="d",
        postgres_user="u",
        postgres_password="p",
    )
    monkeypatch.setattr(pg_queries, "get_node_status", lambda client, settings, days_back: ["pg"])
    assert db_queries.get_node_status(fake_pg_client, settings, 1) == ["pg"]


def test_get_client_picks_bigquery_by_default(monkeypatch):
    monkeypatch.setattr(db_client, "get_settings", lambda: make_settings())
    monkeypatch.setattr(db_client, "get_bq_client", lambda: "bq-client")
    assert db_client.get_client() == "bq-client"


def test_get_client_picks_postgres_when_configured(monkeypatch):
    monkeypatch.setattr(
        db_client,
        "get_settings",
        lambda: make_settings(
            db_backend="postgres",
            postgres_host="h",
            postgres_db="d",
            postgres_user="u",
            postgres_password="p",
        ),
    )
    monkeypatch.setattr(db_client, "get_pg_client", lambda: "pg-client")
    assert db_client.get_client() == "pg-client"
