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
deploy. The schema these functions get created in is a deploy-time parameter (see below), not
hardcoded, but the lowercase source-column assumption is a starting point to adapt, not a
guarantee that matches every deployment.

The **output** columns of every function here (what `app/postgres/queries.py` and
`app/models/schemas.py` actually consume) are already double-quoted camelCase
(`"clusterName"`, `"appName"`, ...) specifically so they match the BigQuery versions'
output field names exactly — that part does not depend on your source tables' own casing and
should not need adapting.

## Deploy, in this order (later ones depend on earlier ones)

Every file references its schema as the placeholder `:schema`, substituted at deploy time —
**no manual find-and-replace needed.** Two ways to deploy, depending on whether you have the
`psql` CLI installed.

### Option A — `deploy.py` (no `psql` required)

A pure-Python deploy script using `psycopg` (already a project dependency — no extra install
needed if you've already run `pip install -r requirements.txt`). Run it from the **project
root** (same directory as `.env`), not from inside this folder:

```bash
cd /path/to/striim-watcher-dashboard
python Dashboard-Queries-postgres/deploy.py
```

By default it reads connection details (`POSTGRES_HOST`/`PORT`/`DB`/`USER`/`PASSWORD`) and the
target schema (`POSTGRES_SCHEMA`) straight from `.env` via the app's own `Settings` — the same
config the running app uses, so the two can never silently disagree. It creates the schema if
it doesn't already exist, then deploys all 7 functions in dependency order, printing OK/FAILED
per file and stopping on the first failure.

Flags, for use outside of `.env` (e.g. deploying to a schema other than your configured one, or
without `DB_BACKEND=postgres` set yet):

```bash
python Dashboard-Queries-postgres/deploy.py --schema mon
python Dashboard-Queries-postgres/deploy.py --database-url "postgresql://user:password@host:5432/dbname" --schema mon
python Dashboard-Queries-postgres/deploy.py --no-create-schema   # if your DB user lacks CREATE privilege
```

To check what's already deployed without changing anything:

```bash
python Dashboard-Queries-postgres/deploy.py --verify-only
```

### Option B — `psql`, if you have it installed

Pass `-v schema=yourschema`, matching whatever you set `POSTGRES_SCHEMA` to in `.env` (default
`public`; see the main [README.md](../README.md)'s configuration table — `app/postgres/queries.py`
schema-qualifies every call it makes using that same setting, so these two have to agree):

```bash
SCHEMA=public   # match POSTGRES_SCHEMA in .env — e.g. SCHEMA=mon if that's what you use

psql "$DATABASE_URL" -v schema=$SCHEMA -f get_node_status.sql
psql "$DATABASE_URL" -v schema=$SCHEMA -f get_node_status_summary.sql      # depends on get_node_status
psql "$DATABASE_URL" -v schema=$SCHEMA -f get_node_resource_trend.sql
psql "$DATABASE_URL" -v schema=$SCHEMA -f get_app_status_summary.sql
psql "$DATABASE_URL" -v schema=$SCHEMA -f get_app_status_history.sql
psql "$DATABASE_URL" -v schema=$SCHEMA -f get_app_uptime.sql
psql "$DATABASE_URL" -v schema=$SCHEMA -f get_cluster_uptime.sql            # depends on get_app_uptime
```

**If you forget `-v schema=...`**, psql leaves the literal text `:schema.` in the SQL it sends
(it only substitutes variables it actually knows about), which fails loudly at deploy time
rather than silently creating the function in the wrong place — so a typo here surfaces
immediately, not later as a confusing "function does not exist" from the running app.

### After deploying (either option)

Confirm the functions actually landed in the schema you expect:

```sql
SELECT proname, pronamespace::regnamespace FROM pg_proc WHERE proname LIKE 'get_%' ORDER BY 1;
```

or equivalently, `python Dashboard-Queries-postgres/deploy.py --verify-only`.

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
shape before pointing the app at it (substitute whatever schema you deployed to for `public`):

```sql
SELECT * FROM public.get_node_status(1) LIMIT 5;
SELECT * FROM public.get_app_status_summary(1) LIMIT 5;
SELECT * FROM public.get_app_status_history(NULL, 7) LIMIT 5;
```

Then set `DB_BACKEND=postgres` plus `POSTGRES_HOST`/`POSTGRES_DB`/`POSTGRES_USER`/
`POSTGRES_PASSWORD` in `.env` and hit `GET /api/meta/health` — it runs a trivial `SELECT 1`
against whichever backend is configured, confirming connectivity before you check the full UI.
