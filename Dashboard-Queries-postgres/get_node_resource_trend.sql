-- Function: get_node_resource_trend
-- Postgres port of ../../Dashboard-Queries-additions/get_node_resource_trend.sql — see that
-- file for full design commentary (freemem's "<number>Gb" format assumption, why CPU is the
-- only numeric trend line). Syntax changes:
--   TIMESTAMP_TRUNC(ts, HOUR)                          -> date_trunc('hour', ts)
--   REGEXP_EXTRACT(x, r'^([0-9]+\.?[0-9]*)Gb$')        -> substring(x from '^([0-9]+\.?[0-9]*)Gb$')
--     (returns NULL, not an error, on no match — same "NULL means unparsed" behaviour as
--     BigQuery's SAFE_CAST(REGEXP_EXTRACT(...)) combo, so no explicit "safe" cast is needed:
--     casting a NULL is always NULL, never an error)
--   ARRAY_AGG(x ORDER BY y DESC LIMIT 1)[OFFSET(0)]    -> (array_agg(x ORDER BY y DESC))[1]
--     (Postgres arrays are 1-indexed; array_agg has no in-aggregate LIMIT, so this takes the
--     first element of the full ordered array instead — same result, same row counts in play)
--   ROUND(double precision, int)                        -> not supported directly in Postgres;
--     cast to numeric first: ROUND(x::numeric, 2)
--
-- Usage: SELECT * FROM :schema.get_node_resource_trend(1);   -- last 1 day, hourly buckets
-- Deploy with: psql "$DATABASE_URL" -v schema=YOUR_SCHEMA -f this_file.sql
-- (":schema" below is a psql variable, substituted at deploy time to match POSTGRES_SCHEMA)

CREATE OR REPLACE FUNCTION :schema.get_node_resource_trend(days_back integer)
RETURNS TABLE (
  "clusterName" text,
  "nodeName" text,
  hour timestamptz,
  avg_cpurate double precision,
  avg_freemem_gb double precision,
  sample_count bigint,
  latest_freemem text
)
LANGUAGE sql STABLE AS $$
WITH NodeHistory AS (
  SELECT
    nc.nodename AS "nodeName",
    rh.clustername AS "clusterName",
    nc.batchdate,
    date_trunc('hour', nc.batchdate) AS hour,
    nc.cpurate,
    nc.freemem,
    -- NULL (not 0, not an error) whenever freemem isn't exactly `<number>Gb`.
    CAST(substring(nc.freemem from '^([0-9]+\.?[0-9]*)Gb$') AS double precision) AS freemem_gb
  FROM :schema.striim_mon_node_cluster AS nc
  INNER JOIN :schema.striim_mon_table_runhistory AS rh
    ON nc.batchdate = rh.batchdate
  WHERE nc.batchdate >= now() - make_interval(days => days_back)
)
SELECT
  "clusterName",
  "nodeName",
  hour,
  ROUND(AVG(cpurate)::numeric, 2)::double precision AS avg_cpurate,
  ROUND(AVG(freemem_gb)::numeric, 2)::double precision AS avg_freemem_gb,
  COUNT(*) AS sample_count,
  (array_agg(freemem ORDER BY batchdate DESC))[1] AS latest_freemem
FROM NodeHistory
GROUP BY "clusterName", "nodeName", hour
ORDER BY "nodeName", hour;
$$;

-- Example:
-- SELECT * FROM :schema.get_node_resource_trend(1);
