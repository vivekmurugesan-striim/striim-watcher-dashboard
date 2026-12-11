from __future__ import annotations

from app.config import Settings
from app.postgres import queries


def make_settings(**overrides) -> Settings:
    defaults = dict(db_backend="postgres", postgres_host="h", postgres_db="d", postgres_user="u", postgres_password="p")
    defaults.update(overrides)
    return Settings(**defaults)


def test_get_node_status_builds_schema_qualified_call(fake_pg_client):
    settings = make_settings()
    fake_pg_client.rows = [{"clusterName": "Bandhan", "nodeName": "N1"}]

    rows = queries.get_node_status(fake_pg_client, settings, 1)

    assert rows == [{"clusterName": "Bandhan", "nodeName": "N1"}]
    call = fake_pg_client.calls[0]
    assert "public.get_node_status(%s)" in call["sql"]
    assert call["params"] == (1,)


def test_get_node_status_summary(fake_pg_client):
    settings = make_settings()
    queries.get_node_status_summary(fake_pg_client, settings, 3)
    assert "public.get_node_status_summary(%s)" in fake_pg_client.calls[0]["sql"]
    assert fake_pg_client.calls[0]["params"] == (3,)


def test_get_node_resource_trend(fake_pg_client):
    settings = make_settings()
    queries.get_node_resource_trend(fake_pg_client, settings, 2)
    assert "public.get_node_resource_trend(%s)" in fake_pg_client.calls[0]["sql"]


def test_get_app_status_summary(fake_pg_client):
    settings = make_settings()
    queries.get_app_status_summary(fake_pg_client, settings, 1)
    assert "public.get_app_status_summary(%s)" in fake_pg_client.calls[0]["sql"]


def test_get_app_status_history_with_app_name(fake_pg_client):
    settings = make_settings()
    queries.get_app_status_history(fake_pg_client, settings, "admin.App1", 7)

    call = fake_pg_client.calls[0]
    assert "public.get_app_status_history(%s, %s)" in call["sql"]
    assert call["params"] == ("admin.App1", 7)


def test_get_app_status_history_with_null_app_name(fake_pg_client):
    settings = make_settings()
    queries.get_app_status_history(fake_pg_client, settings, None, 7)
    assert fake_pg_client.calls[0]["params"] == (None, 7)


def test_get_app_uptime(fake_pg_client):
    settings = make_settings()
    queries.get_app_uptime(fake_pg_client, settings, 30)
    assert "public.get_app_uptime(%s)" in fake_pg_client.calls[0]["sql"]


def test_get_cluster_uptime(fake_pg_client):
    settings = make_settings()
    queries.get_cluster_uptime(fake_pg_client, settings, 30)
    assert "public.get_cluster_uptime(%s)" in fake_pg_client.calls[0]["sql"]


def test_list_clusters(fake_pg_client):
    settings = make_settings()
    fake_pg_client.rows = [{"clusterName": "Bandhan"}, {"clusterName": "HDFC"}]

    result = queries.list_clusters(fake_pg_client, settings)

    assert result == ["Bandhan", "HDFC"]
    assert "public.striim_mon_table_runhistory" in fake_pg_client.calls[0]["sql"]
    assert fake_pg_client.calls[0]["params"] == ()


def test_health_check_true_when_ok_row_returned(fake_pg_client):
    fake_pg_client.rows = [{"ok": 1}]
    assert queries.health_check(fake_pg_client) is True


def test_health_check_false_when_no_rows(fake_pg_client):
    fake_pg_client.rows = []
    assert queries.health_check(fake_pg_client) is False


def test_schema_used_consistently_across_queries(fake_pg_client):
    settings = make_settings(postgres_schema="watcher")
    queries.get_app_uptime(fake_pg_client, settings, 1)
    assert "watcher.get_app_uptime(%s)" in fake_pg_client.calls[0]["sql"]
