"""Inspect available source partitions without exposing customer data."""

from sqlalchemy import text

from core.database import get_engine
from settings.database import PostgresConfig


def check_db_status() -> None:
    """List source and feature tables visible to this role."""
    engine = get_engine(PostgresConfig.from_env())
    query = text("""
        SELECT table_schema,table_name FROM information_schema.tables
        WHERE (table_schema='label' AND table_name ~ '^label_[0-9]{4}$')
           OR (table_schema='data_window' AND table_name LIKE 'cus_feature_%')
           OR (table_schema='public' AND table_name IN ('cas_customer','cas_info','cms_complaint'))
           OR (table_schema='ingest' AND table_name='ingest_log')
        ORDER BY 1,2
    """)
    with engine.connect() as conn:
        for schema, table in conn.execute(query):
            print(f"{schema}.{table}")


if __name__ == "__main__":
    check_db_status()
