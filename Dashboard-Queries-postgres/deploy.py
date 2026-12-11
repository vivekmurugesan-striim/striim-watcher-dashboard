#!/usr/bin/env python3
"""Deploy the Dashboard-Queries-postgres functions without needing the `psql` CLI.

Reads each .sql file in this directory, substitutes the ":schema" placeholder
(the same one a `psql -v schema=...` deploy would substitute) with the target
schema, and runs each one against a Postgres database via psycopg. Order
matters -- see FILES_IN_ORDER, which matches this folder's own README.

Usage:
    python deploy.py                               # reads connection info from ../app/.env via Settings
    python deploy.py --schema mon
    python deploy.py --database-url "postgresql://user:password@host:5432/dbname" --schema mon
    python deploy.py --verify-only                 # just lists which of the 7 functions already exist
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import psycopg
from psycopg import sql

FILES_IN_ORDER = [
    "get_node_status.sql",
    "get_node_status_summary.sql",
    "get_node_resource_trend.sql",
    "get_app_status_summary.sql",
    "get_app_status_history.sql",
    "get_app_uptime.sql",
    "get_cluster_uptime.sql",
]

HERE = Path(__file__).resolve().parent


def _conninfo_and_schema_from_settings() -> tuple[str, str]:
    sys.path.insert(0, str(HERE.parent))
    from app.config import get_settings

    settings = get_settings()
    if settings.db_backend != "postgres":
        raise SystemExit(
            "DB_BACKEND is not 'postgres' in .env. Either set DB_BACKEND=postgres "
            "(plus the POSTGRES_* vars) in .env, or pass --database-url/--schema explicitly."
        )
    conninfo = (
        f"host={settings.postgres_host} port={settings.postgres_port} "
        f"dbname={settings.postgres_db} user={settings.postgres_user} "
        f"password={settings.postgres_password} sslmode={settings.postgres_sslmode}"
    )
    return conninfo, settings.postgres_schema


def deploy(conninfo: str, schema: str, create_schema: bool) -> None:
    with psycopg.connect(conninfo, autocommit=True) as conn:
        with conn.cursor() as cur:
            if create_schema:
                cur.execute(
                    sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema))
                )
                print(f"Schema '{schema}' ready.")

            for filename in FILES_IN_ORDER:
                path = HERE / filename
                sql_text = path.read_text().replace(":schema", schema)
                print(f"Deploying {filename} into schema '{schema}' ...", end=" ", flush=True)
                try:
                    cur.execute(sql_text)
                except Exception as exc:
                    print("FAILED")
                    raise SystemExit(f"{filename} failed: {exc}") from exc
                print("OK")

    print(f"\nAll {len(FILES_IN_ORDER)} functions deployed into schema '{schema}'.")


def verify(conninfo: str, schema: str) -> None:
    expected = {f.removesuffix(".sql") for f in FILES_IN_ORDER}
    with psycopg.connect(conninfo) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT proname FROM pg_proc "
                "WHERE pronamespace = %s::regnamespace AND proname = ANY(%s)",
                (schema, list(expected)),
            )
            found = {row[0] for row in cur.fetchall()}

    print(f"Schema '{schema}':")
    for name in sorted(expected):
        print(f"  [{'x' if name in found else ' '}] {name}")
    missing = expected - found
    if missing:
        raise SystemExit(f"\n{len(missing)} function(s) missing: {', '.join(sorted(missing))}")
    print("\nAll 7 functions present.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--database-url",
        help="postgresql://user:password@host:port/dbname -- overrides .env entirely",
    )
    parser.add_argument("--schema", help="Target schema (overrides POSTGRES_SCHEMA from .env)")
    parser.add_argument(
        "--no-create-schema",
        action="store_true",
        help="Skip CREATE SCHEMA IF NOT EXISTS (e.g. if your DB user lacks CREATE privilege "
        "and the schema already exists)",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Don't deploy -- just report which of the 7 functions already exist in the schema",
    )
    args = parser.parse_args()

    if args.database_url:
        if not args.schema:
            parser.error("--schema is required when --database-url is given")
        conninfo, schema = args.database_url, args.schema
    else:
        conninfo, schema = _conninfo_and_schema_from_settings()
        schema = args.schema or schema

    if args.verify_only:
        verify(conninfo, schema)
    else:
        deploy(conninfo, schema, create_schema=not args.no_create_schema)


if __name__ == "__main__":
    main()
