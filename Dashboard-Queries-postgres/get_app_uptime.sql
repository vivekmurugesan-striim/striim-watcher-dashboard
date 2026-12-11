-- Function: get_app_uptime
-- Postgres port of ../../Dashboard-Queries/get_app_uptime.sql — see that file for full design
-- commentary (status mapping, the "spell duration until next poll or now" method). Logic
-- unchanged, syntax only:
--   LEAD(x) OVER (...)                          -> unchanged, same window function
--   TIMESTAMP_DIFF(a, b, MINUTE)                -> FLOOR(EXTRACT(EPOCH FROM (a - b)) / 60)
--     (floor, not round, to match BigQuery's truncating-toward-zero integer diff; safe here
--     since a >= b is always true — next_batchdate/now() is always after batchdate)
--   SAFE_DIVIDE(a, b)                           -> a / NULLIF(b, 0)
--   ROUND(double precision, int)                -> cast to numeric first: ROUND(x::numeric, 2)
--
-- Same column-casing assumption as get_app_status_summary.sql in this directory.
--
-- Usage: SELECT * FROM :schema.get_app_uptime(30);   -- last 30 days
-- Deploy with: psql "$DATABASE_URL" -v schema=YOUR_SCHEMA -f this_file.sql
-- (":schema" below is a psql variable, substituted at deploy time to match POSTGRES_SCHEMA)

CREATE OR REPLACE FUNCTION :schema.get_app_uptime(days_back integer)
RETURNS TABLE (
  "clusterName" text,
  "appName" text,
  up_minutes bigint,
  down_minutes bigint,
  total_observed_minutes bigint,
  uptime_pct double precision
)
LANGUAGE sql STABLE AS $$
WITH StatusHistory AS (
  SELECT
    smd.appname AS "appName",
    rh.clustername AS "clusterName",
    smd.batchdate,
    CASE
      WHEN UPPER(TRIM(smd.appstatus)) = 'RUNNING' THEN 'UP'
      WHEN UPPER(TRIM(smd.appstatus)) IN ('STOPPED', 'HALT', 'CRASH', 'CREATED') THEN 'DOWN'
      ELSE NULL
    END AS status_bucket,
    LEAD(smd.batchdate) OVER (PARTITION BY smd.appname ORDER BY smd.batchdate) AS next_batchdate
  FROM :schema.striim_mon_appdetail AS smd
  INNER JOIN :schema.striim_mon_table_runhistory AS rh
    ON smd.batchdate = rh.batchdate
  WHERE smd.batchdate >= now() - make_interval(days => days_back)
),
Durations AS (
  SELECT
    "appName",
    "clusterName",
    status_bucket,
    FLOOR(EXTRACT(EPOCH FROM (COALESCE(next_batchdate, now()) - batchdate)) / 60)::bigint
      AS duration_minutes
  FROM StatusHistory
  WHERE status_bucket IS NOT NULL
)
SELECT
  "clusterName",
  "appName",
  SUM(CASE WHEN status_bucket = 'UP' THEN duration_minutes ELSE 0 END)::bigint AS up_minutes,
  SUM(CASE WHEN status_bucket = 'DOWN' THEN duration_minutes ELSE 0 END)::bigint AS down_minutes,
  SUM(duration_minutes)::bigint AS total_observed_minutes,
  ROUND(
    (
      SUM(CASE WHEN status_bucket = 'UP' THEN duration_minutes ELSE 0 END)::numeric
      / NULLIF(SUM(duration_minutes), 0)
    ) * 100,
    2
  )::double precision AS uptime_pct
FROM Durations
GROUP BY "clusterName", "appName"
ORDER BY uptime_pct ASC NULLS LAST, "appName";
$$;

-- Example:
-- SELECT * FROM :schema.get_app_uptime(30);
