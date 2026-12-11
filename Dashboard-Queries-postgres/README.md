# Dashboard-Queries-postgres

Postgres port of the eight `Dashboard-Queries` / `Dashboard-Queries-additions` BigQuery table
functions this app depends on, for deployments where StriimWatcher's DatabaseWriter target is
Postgres instead of BigQuery. Same role, same function names and column names as their
BigQuery originals — only the SQL dialect differs — so `app/postgres/queries.py` calls these
exactly the way `app/bigquery/queries.py` calls the BigQuery versions, and the rest of the app
(services, Pydantic models, the frontend) needs no backend-specific code at all.

## ⚠️ Before you deploy these: verify the column-casing assumption

Every function here assumes its source `striim_mon_*` tables have **plain lowercase** column
names (`appname`, `clustername`, `componentname`, `sourcetype`, ...) — Postgres's own default
when a writer creates tables without quoting identifiers, and the common case for most
DatabaseWriter targets. This has **not** been confirmed against a real Postgres-backed
StriimWatcher deployment, unlike the BigQuery versions (whose exact column casing — a genuine
mix of `nodename` lowercase and `clusterName` camelCase in the same dataset — was confirmed
against real production data; see `../../Dashboard-Queries-additions/get_app_status_summary.sql`'s
own header comment).

**Run this first, against your own database:**

```sql
\d striim_mon_appdetail
\d striim_mon_table_runhistory
\d striim_mon_node_cluster
\d striim_mon_lee
\d striim_mon_source_information
\d striim_mon_target_information
\d striim_mon_ojet_metrics
\d striim_mon_oracle_open_trx
\d striim_mon_datawarehouse_detail
```

If any of those come back quoted/mixed-case (e.g. `"appName"` instead of `appname`), every
reference to that column in the matching `.sql` file below needs the same quoting before you
deploy. This is the direct Postgres equivalent of the BigQuery suite's own existing requirement
to adapt the hardcoded `Vivek.` dataset prefix to your own dataset name — these files hardcode
the `public` schema and lowercase source-column names the same way, as a starting point to
adapt, not a guarantee that matches every deployment.

The **output** columns of every function here (what `app/postgres/queries.py` and
`app/models/schemas.py` actually consume) are already double-quoted camelCase
(`"clusterName"`, `"appName"`, ...) specifically so they match the BigQuery versions'
output field names exactly — that part does not depend on your source tables' own casing and
should not need adapting.

## Deploy, in this order (later ones depend on earlier ones)

```bash
psql "$DATABASE_URL" -f get_node_status.sql
psql "$DATABASE_URL" -f get_node_status_summary.sql      # depends on get_node_status
psql "$DATABASE_URL" -f get_node_resource_trend.sql
psql "$DATABASE_URL" -f get_app_status_summary.sql
psql "$DATABASE_URL" -f get_app_status_history.sql
psql "$DATABASE_URL" -f get_app_uptime.sql
psql "$DATABASE_URL" -f get_cluster_uptime.sql            # depends on get_app_uptime
```

If your `Dashboard-Queries-postgres` functions live in a schema other than `public`, either
`search_path`-qualify your session before running these, or find-and-replace `public.` with
your schema name throughout each file — and set `POSTGRES_SCHEMA` to match in `.env` (see the
main [README.md](../README.md)'s configuration table), since `app/postgres/queries.py`
schema-qualifies every call it makes using that setting.

## What each one is a port of

| This file | Ports | Notes |
|---|---|---|
| `get_node_status.sql` | `../../Dashboard-Queries/get_node_status.sql` | `IF()` → `CASE`, `COUNTIF()` → `COUNT(*) FILTER (WHERE ...)` |
| `get_node_status_summary.sql` | `../../Dashboard-Queries/get_node_status_summary.sql` | straight port, built on the function above |
| `get_node_resource_trend.sql` | `../../Dashboard-Queries-additions/get_node_resource_trend.sql` | `REGEXP_EXTRACT` → `substring(... from ...)`, `ARRAY_AGG(...LIMIT 1)[OFFSET(0)]` → `(array_agg(...))[1]` |
| `get_app_status_summary.sql` | `../../Dashboard-Queries-additions/get_app_status_summary.sql` | the big one (12 CTEs, 4 source/target-type signals) — logic is a line-for-line port, see its own header for the casing caveat specifics |
| `get_app_status_history.sql` | `../../Dashboard-Queries-additions/get_app_status_history.sql` | straight port |
| `get_app_uptime.sql` | `../../Dashboard-Queries/get_app_uptime.sql` | `TIMESTAMP_DIFF(...,MINUTE)` → `FLOOR(EXTRACT(EPOCH FROM ...) / 60)`, `SAFE_DIVIDE` → `NULLIF`-guarded division |
| `get_cluster_uptime.sql` | `../../Dashboard-Queries/get_cluster_uptime.sql` | straight port, built on `get_app_uptime` above |

Every file's own header comment documents its specific BigQuery→Postgres syntax
translations — read those before changing anything, so a future edit stays faithful to the
original's intent rather than just its surface syntax.

## Smoke-testing after deploying

Same idea as the BigQuery suite's own examples — run each function directly and eyeball the
shape before pointing the app at it:

```sql
SELECT * FROM public.get_node_status(1) LIMIT 5;
SELECT * FROM public.get_app_status_summary(1) LIMIT 5;
SELECT * FROM public.get_app_status_history(NULL, 7) LIMIT 5;
```

Then set `DB_BACKEND=postgres` plus `POSTGRES_HOST`/`POSTGRES_DB`/`POSTGRES_USER`/
`POSTGRES_PASSWORD` in `.env` and hit `GET /api/meta/health` — it runs a trivial `SELECT 1`
against whichever backend is configured, confirming connectivity before you check the full UI.
