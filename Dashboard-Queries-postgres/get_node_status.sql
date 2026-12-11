-- Function: get_node_status
-- Postgres port of ../../Dashboard-Queries/get_node_status.sql — see that file for full
-- design-decision commentary (status inference, cpurate/freemem conventions, RAG_status rule).
-- Logic is unchanged; only syntax differs:
--   TIMESTAMP_SUB(..., INTERVAL n DAY)  -> now() - make_interval(days => n)
--   IF(cond, a, b)                      -> CASE WHEN cond THEN a ELSE b END
--   COUNTIF(cond)                       -> COUNT(*) FILTER (WHERE cond)
-- Output columns are double-quoted to preserve camelCase — Postgres otherwise folds unquoted
-- identifiers to lowercase, and app/models/schemas.py expects camelCase keys verbatim.
--
-- Usage: SELECT * FROM :schema.get_node_status(1);   -- last 1 day
-- Deploy with: psql "$DATABASE_URL" -v schema=YOUR_SCHEMA -f this_file.sql
-- (":schema" below is a psql variable, substituted at deploy time to match POSTGRES_SCHEMA)

CREATE OR REPLACE FUNCTION :schema.get_node_status(days_back integer)
RETURNS TABLE (
  "clusterName" text,
  "nodeName" text,
  status text,
  cpurate double precision,
  freemem text,
  striimversion text,
  uptime text,
  last_seen_batchdate timestamptz,
  latest_cluster_batchdate timestamptz,
  "RAG_status" text
)
LANGUAGE sql STABLE AS $$
WITH LatestBatch AS (
  SELECT MAX(batchdate) AS latest_batchdate FROM :schema.striim_mon_table_runhistory
),
NodeHistory AS (
  SELECT
    nc.nodename AS "nodeName",
    rh.clustername AS "clusterName",
    nc.batchdate,
    nc.cpurate,
    nc.freemem,
    nc.striimversion,
    nc.uptime,
    ROW_NUMBER() OVER (PARTITION BY nc.nodename ORDER BY nc.batchdate DESC) AS rn
  FROM :schema.striim_mon_node_cluster AS nc
  INNER JOIN :schema.striim_mon_table_runhistory AS rh
    ON nc.batchdate = rh.batchdate
  WHERE nc.batchdate >= now() - make_interval(days => days_back)
),
NodeRows AS (
  SELECT
    nh."clusterName",
    nh."nodeName",
    CASE WHEN nh.batchdate = lb.latest_batchdate THEN 'UP' ELSE 'DOWN' END AS status,
    nh.cpurate,
    nh.freemem,
    nh.striimversion,
    nh.uptime,
    nh.batchdate AS last_seen_batchdate,
    lb.latest_batchdate AS latest_cluster_batchdate
  FROM NodeHistory AS nh
  CROSS JOIN LatestBatch AS lb
  WHERE nh.rn = 1
),
ClusterNodeCounts AS (
  SELECT
    "clusterName",
    COUNT(*) AS total_nodes,
    COUNT(*) FILTER (WHERE status = 'DOWN') AS nodes_down
  FROM NodeRows
  GROUP BY "clusterName"
)
SELECT
  nr."clusterName",
  nr."nodeName",
  nr.status,
  nr.cpurate,
  nr.freemem,
  nr.striimversion,
  nr.uptime,
  nr.last_seen_batchdate,
  nr.latest_cluster_batchdate,
  CASE
    WHEN cnc.nodes_down = cnc.total_nodes THEN 'Red'
    WHEN cnc.nodes_down = 0 THEN 'Green'
    ELSE 'Amber'
  END AS "RAG_status"
FROM NodeRows AS nr
INNER JOIN ClusterNodeCounts AS cnc ON nr."clusterName" = cnc."clusterName"
ORDER BY nr.status DESC, nr."nodeName";
$$;

-- Example:
-- SELECT * FROM :schema.get_node_status(1);
