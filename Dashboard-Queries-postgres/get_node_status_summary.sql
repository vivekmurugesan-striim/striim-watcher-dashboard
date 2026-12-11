-- Function: get_node_status_summary
-- Postgres port of ../../Dashboard-Queries/get_node_status_summary.sql. Built on
-- get_node_status.sql — deploy that one first.
--
-- Usage: SELECT * FROM public.get_node_status_summary(1);   -- last 1 day
-- Schema: public (or whatever POSTGRES_SCHEMA is set to)

CREATE OR REPLACE FUNCTION public.get_node_status_summary(days_back integer)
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
FROM public.get_node_status(days_back)
GROUP BY "clusterName";
$$;

-- Example:
-- SELECT * FROM public.get_node_status_summary(1);
