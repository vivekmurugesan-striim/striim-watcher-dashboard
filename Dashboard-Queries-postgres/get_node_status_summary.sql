-- Function: get_node_status_summary
-- Postgres port of ../../Dashboard-Queries/get_node_status_summary.sql. Built on
-- get_node_status.sql — deploy that one first.
--
-- Usage: SELECT * FROM :schema.get_node_status_summary(1);   -- last 1 day
-- Deploy with: psql "$DATABASE_URL" -v schema=YOUR_SCHEMA -f this_file.sql
-- (":schema" below is a psql variable, substituted at deploy time to match POSTGRES_SCHEMA)

CREATE OR REPLACE FUNCTION :schema.get_node_status_summary(days_back integer)
RETURNS TABLE (
  "clusterName" text,
  total_nodes bigint,
  nodes_up bigint,
  nodes_down bigint,
  latest_batchdate timestamptz
)
LANGUAGE sql STABLE AS $$
SELECT
  "clusterName",
  COUNT(*) AS total_nodes,
  COUNT(*) FILTER (WHERE status = 'UP') AS nodes_up,
  COUNT(*) FILTER (WHERE status = 'DOWN') AS nodes_down,
  MAX(latest_cluster_batchdate) AS latest_batchdate
FROM :schema.get_node_status(days_back)
GROUP BY "clusterName";
$$;

-- Example:
-- SELECT * FROM :schema.get_node_status_summary(1);
