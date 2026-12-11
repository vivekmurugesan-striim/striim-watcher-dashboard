-- Function: get_cluster_uptime
-- Postgres port of ../../Dashboard-Queries/get_cluster_uptime.sql — see that file for the
-- uptime_pct (time-weighted) vs avg_of_app_uptime_pct (unweighted) distinction. Depends on
-- get_app_uptime.sql in this directory — deploy that one first. Syntax changes only:
--   SAFE_DIVIDE(a, b)             -> a / NULLIF(b, 0)
--   ROUND(double precision, int)  -> cast to numeric first
--
-- Usage: SELECT * FROM :schema.get_cluster_uptime(30);   -- last 30 days
-- Deploy with: psql "$DATABASE_URL" -v schema=YOUR_SCHEMA -f this_file.sql
-- (":schema" below is a psql variable, substituted at deploy time to match POSTGRES_SCHEMA)

CREATE OR REPLACE FUNCTION :schema.get_cluster_uptime(days_back integer)
RETURNS TABLE (
  "clusterName" text,
  app_count bigint,
  up_minutes bigint,
  down_minutes bigint,
  total_observed_minutes bigint,
  uptime_pct double precision,
  avg_of_app_uptime_pct double precision
)
LANGUAGE sql STABLE AS $$
SELECT
  "clusterName",
  COUNT(DISTINCT "appName") AS app_count,
  SUM(up_minutes)::bigint AS up_minutes,
  SUM(down_minutes)::bigint AS down_minutes,
  SUM(total_observed_minutes)::bigint AS total_observed_minutes,
  ROUND(
    (SUM(up_minutes)::numeric / NULLIF(SUM(up_minutes) + SUM(down_minutes), 0)) * 100,
    2
  )::double precision AS uptime_pct,
  ROUND(AVG(uptime_pct)::numeric, 2)::double precision AS avg_of_app_uptime_pct
FROM :schema.get_app_uptime(days_back)
GROUP BY "clusterName"
ORDER BY uptime_pct ASC NULLS LAST;
$$;

-- Example:
-- SELECT * FROM :schema.get_cluster_uptime(30);
