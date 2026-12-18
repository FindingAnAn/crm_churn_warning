"""Initialize pipeline-owned schemas. Monthly labels are managed by CSKH/DE."""

from sqlalchemy import text

from core.database import get_engine
from settings.database import PostgresConfig


def init_schemas() -> None:
    """Create the ingestion log before the first scan."""
    engine = get_engine(PostgresConfig.from_env())
    with engine.begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS data_static"))
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS data_window"))
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS ingest"))
        conn.execute(
            text("""
            CREATE TABLE IF NOT EXISTS ingest.ingest_log (
              id bigserial PRIMARY KEY, zip_name text NOT NULL, base text NOT NULL,
              table_name text NOT NULL, period_key_month varchar(6), prod_schema text NOT NULL,
              staging_rows bigint, prod_rows bigint, file_size bigint, file_mtime double precision,
              status text NOT NULL, started_at timestamptz DEFAULT now(),
              finished_at timestamptz DEFAULT now()
            )
        """)
        )
        conn.execute(
            text("""
            ALTER TABLE ingest.ingest_log
            ADD COLUMN IF NOT EXISTS file_size bigint,
            ADD COLUMN IF NOT EXISTS file_mtime double precision
        """)
        )


if __name__ == "__main__":
    init_schemas()
