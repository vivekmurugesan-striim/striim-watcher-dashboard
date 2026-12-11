-- Function: get_app_status_summary
-- Postgres port of ../../Dashboard-Queries-additions/get_app_status_summary.sql — see that
-- file for the full design commentary on status_bucket's mapping and, most importantly, the
-- sourceTypes/targetTypes coverage caveats (which signals are combined, and why a NULL means
-- "not detected", not "none configured"). Logic is unchanged; only syntax differs:
--   TIMESTAMP_SUB(..., INTERVAL n DAY)         -> now() - make_interval(days => n)
--   STRING_AGG(DISTINCT x, ', ' ORDER BY x)    -> string_agg(DISTINCT x, ', ' ORDER BY x)
--     (Postgres supports DISTINCT + ORDER BY together on any aggregate, same syntax)
--
-- *** COLUMN-CASING ASSUMPTION — VERIFY AGAINST YOUR OWN DEPLOYMENT BEFORE RELYING ON THIS. ***
-- Every source-table column below is referenced in plain lowercase (appname, clustername,
-- componentname, sourcetype, targettype, ...) on the assumption that StriimWatcher's Postgres
-- DatabaseWriter target created these tables without quoting identifiers — Postgres's own
-- default, and the common case for most writers. This has NOT been confirmed against a real
-- Postgres-backed StriimWatcher deployment (unlike the BigQuery versions, whose exact column
-- casing was confirmed against real production data in this project's `Vivek` dataset — see
-- ../../Dashboard-Queries-additions/get_app_status_summary.sql's own header). Run
-- `\d striim_mon_appdetail` (etc.) in psql first; if your columns are quoted/mixed-case, adjust
-- every reference in this file to match before deploying.
--
-- Usage: SELECT * FROM :schema.get_app_status_summary(1);   -- latest poll within the last day
-- Deploy with: psql "$DATABASE_URL" -v schema=YOUR_SCHEMA -f this_file.sql
-- (":schema" below is a psql variable, substituted at deploy time to match POSTGRES_SCHEMA)

CREATE OR REPLACE FUNCTION :schema.get_app_status_summary(days_back integer)
RETURNS TABLE (
  "clusterName" text,
  "appName" text,
  "appStatus" text,
  status_bucket text,
  "isBackpressured" boolean,
  "checkpointStatus" text,
  "isRecoveryEnabled" boolean,
  "totalInput" bigint,
  "totalOutput" bigint,
  "deploymentOn" text,
  "latestActivity" timestamptz,
  latest_batchdate timestamptz,
  "sourceTypes" text,
  "targetTypes" text
)
LANGUAGE sql STABLE AS $$
WITH AppHistory AS (
  SELECT
    smd.appname AS "appName",
    rh.clustername AS "clusterName",
    smd.batchdate,
    smd.appstatus AS "appStatus",
    smd.isbackpressured AS "isBackpressured",
    smd.checkpointstatus AS "checkpointStatus",
    smd.isrecoveryenabled AS "isRecoveryEnabled",
    smd.totalinput AS "totalInput",
    smd.totaloutput AS "totalOutput",
    smd.deploymenton AS "deploymentOn",
    smd.latestactivity AS "latestActivity",
    ROW_NUMBER() OVER (PARTITION BY smd.appname ORDER BY smd.batchdate DESC) AS rn
  FROM :schema.striim_mon_appdetail AS smd
  INNER JOIN :schema.striim_mon_table_runhistory AS rh
    ON smd.batchdate = rh.batchdate
  WHERE smd.batchdate >= now() - make_interval(days => days_back)
),
-- Bridge: component name -> appName, from the platform's own per-app polling.
SourceComponentApp AS (
  SELECT DISTINCT appname AS "appName", componentname AS "componentName"
  FROM :schema.striim_mon_source_information
  WHERE batchdate >= now() - make_interval(days => days_back)
),
TargetComponentApp AS (
  SELECT DISTINCT appname AS "appName", componentname AS "componentName"
  FROM :schema.striim_mon_target_information
  WHERE batchdate >= now() - make_interval(days => days_back)
),
LeeTypes AS (
  SELECT sourcename AS "sourceName", sourcetype AS "sourceType",
         targetname AS "targetName", targettype AS "targetType"
  FROM :schema.striim_mon_lee
  WHERE batchdate >= now() - make_interval(days => days_back)
),
-- Signal 2: OJet-reader presence.
OjetApps AS (
  SELECT DISTINCT appname AS "appName"
  FROM :schema.striim_mon_ojet_metrics
  WHERE batchdate >= now() - make_interval(days => days_back)
),
-- Signal 3: generic Oracle-CDC presence, only for apps signal 2 didn't already cover.
OracleOpenTrxOnlyApps AS (
  SELECT DISTINCT appname AS "appName"
  FROM :schema.striim_mon_oracle_open_trx
  WHERE batchdate >= now() - make_interval(days => days_back)
    AND appname NOT IN (SELECT "appName" FROM OjetApps)
),
SourceTypesFromLee AS (
  SELECT sca."appName", lt."sourceType" AS "sourceType"
  FROM SourceComponentApp sca
  INNER JOIN LeeTypes lt ON sca."componentName" = lt."sourceName"
  WHERE lt."sourceType" IS NOT NULL AND lt."sourceType" != ''
),
SourceTypesFromOjet AS (
  SELECT "appName", 'OJet' AS "sourceType" FROM OjetApps
),
SourceTypesFromOracleTrx AS (
  SELECT "appName", 'Oracle CDC' AS "sourceType" FROM OracleOpenTrxOnlyApps
),
SourceTypesByApp AS (
  SELECT "appName", string_agg(DISTINCT "sourceType", ', ' ORDER BY "sourceType") AS "sourceTypes"
  FROM (
    SELECT * FROM SourceTypesFromLee
    UNION ALL SELECT * FROM SourceTypesFromOjet
    UNION ALL SELECT * FROM SourceTypesFromOracleTrx
  ) u
  GROUP BY "appName"
),
-- Target type: LEE-bridged (signal 1) and datawarehouse_detail (signal 4) — unioned per app.
TargetTypesFromLee AS (
  SELECT tca."appName", lt."targetType" AS "targetType"
  FROM TargetComponentApp tca
  INNER JOIN LeeTypes lt ON tca."componentName" = lt."targetName"
  WHERE lt."targetType" IS NOT NULL AND lt."targetType" != ''
),
TargetTypesFromDW AS (
  SELECT appname AS "appName", target_adaptername AS "targetType"
  FROM :schema.striim_mon_datawarehouse_detail
  WHERE batchdate >= now() - make_interval(days => days_back)
    AND target_adaptername IS NOT NULL AND target_adaptername != ''
),
TargetTypesByApp AS (
  SELECT "appName", string_agg(DISTINCT "targetType", ', ' ORDER BY "targetType") AS "targetTypes"
  FROM (
    SELECT * FROM TargetTypesFromLee
    UNION ALL SELECT * FROM TargetTypesFromDW
  ) u
  GROUP BY "appName"
)
SELECT
  ah."clusterName",
  ah."appName",
  ah."appStatus",
  CASE
    WHEN UPPER(TRIM(ah."appStatus")) = 'RUNNING' THEN 'UP'
    WHEN UPPER(TRIM(ah."appStatus")) IN ('STOPPED', 'HALT', 'CRASH', 'CREATED') THEN 'DOWN'
    ELSE 'OTHER'
  END AS status_bucket,
  ah."isBackpressured",
  ah."checkpointStatus",
  ah."isRecoveryEnabled",
  ah."totalInput",
  ah."totalOutput",
  ah."deploymentOn",
  ah."latestActivity",
  ah.batchdate AS latest_batchdate,
  st."sourceTypes",
  tt."targetTypes"
FROM AppHistory ah
LEFT JOIN SourceTypesByApp st ON ah."appName" = st."appName"
LEFT JOIN TargetTypesByApp tt ON ah."appName" = tt."appName"
WHERE ah.rn = 1
ORDER BY ah."clusterName", ah."appName";
$$;

-- Example:
-- SELECT * FROM :schema.get_app_status_summary(1);
