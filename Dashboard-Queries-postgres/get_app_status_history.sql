-- Function: get_app_status_history
-- Postgres port of ../../Dashboard-Queries-additions/get_app_status_history.sql — see that
-- file for full design commentary (hourly downsampling, NULL app_name meaning "every app",
-- the "no row = StriimWatcher didn't poll that hour" caveat). Logic unchanged, syntax only:
--   TIMESTAMP_SUB(..., INTERVAL n DAY)  -> now() - make_interval(days => n)
--   TIMESTAMP_TRUNC(ts, HOUR)           -> date_trunc('hour', ts)
--
-- Same column-casing assumption as get_app_status_summary.sql in this directory (source
-- columns referenced lowercase) — verify against your own deployment first.
--
-- Usage:
--   SELECT * FROM :schema.get_app_status_history('admin.NAV_CDC', 7);  -- one app, last 7 days
--   SELECT * FROM :schema.get_app_status_history(NULL, 7);               -- every app
-- Deploy with: psql "$DATABASE_URL" -v schema=YOUR_SCHEMA -f this_file.sql
-- (":schema" below is a psql variable, substituted at deploy time to match POSTGRES_SCHEMA)

CREATE OR REPLACE FUNCTION :schema.get_app_status_history(app_name text, days_back integer)
RETURNS TABLE (
  "clusterName" text,
  "appName" text,
  hour timestamptz,
  "appStatus" text,
  batchdate timestamptz
)
LANGUAGE sql STABLE AS $$
WITH AppHistory AS (
  SELECT
    smd.appname AS "appName",
    rh.clustername AS "clusterName",
    smd.batchdate,
    date_trunc('hour', smd.batchdate) AS hour,
    UPPER(TRIM(smd.appstatus)) AS "appStatus",
    ROW_NUMBER() OVER (
      PARTITION BY smd.appname, date_trunc('hour', smd.batchdate)
      ORDER BY smd.batchdate DESC
    ) AS rn
  FROM :schema.striim_mon_appdetail AS smd
  INNER JOIN :schema.striim_mon_table_runhistory AS rh
    ON smd.batchdate = rh.batchdate
  WHERE smd.batchdate >= now() - make_interval(days => days_back)
    AND (app_name IS NULL OR smd.appname = app_name)
)
SELECT
  "clusterName",
  "appName",
  hour,
  "appStatus",
  batchdate
FROM AppHistory
WHERE rn = 1
ORDER BY "appName", hour;
$$;

-- Example:
-- SELECT * FROM :schema.get_app_status_history('admin.NAV_CDC', 7);
